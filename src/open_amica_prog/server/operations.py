"""One panel operation at a time, run in the background and observed by polling.

The session closes after each operation (PRODUCT principle 4). The busy attempts (DIRECTION
decision 5) run here, one client for each attempt, so that the page can show the attempt and the
time to the next one.
"""

import asyncio
import logging
import secrets
import time
import traceback
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import AsyncExitStack, asynccontextmanager, suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any

from open_amica_prog.diff import diff
from open_amica_prog.image import ProgrammingImage, ReadError, UnsupportedVersionError, read_image
from open_amica_prog.protocol import (
    AmicaClient,
    AmicaError,
    BusyError,
    ConnectionClosedError,
    RemoteCodeRefusedError,
    ReplyTimeoutError,
    TechnicianCodeRefusedError,
)
from open_amica_prog.snapshots import Snapshot, SnapshotError, SnapshotKind, SnapshotStore
from open_amica_prog.write import Progress, WriteResult, WriteState, restore_image

from .config import Settings

log = logging.getLogger(__name__)


def log_unhandled(where: str, exc: BaseException) -> None:
    """Log the failure site and the exception type, never the message: it can hold a value."""
    log.error(
        "unhandled %s at %s\n%s",
        type(exc).__name__,
        where,
        "".join(traceback.format_tb(exc.__traceback__)),
    )


STEP_CONNECTION = "connection"
STEP_READ = "read"
STEP_WRITE = "write"
STEP_READBACK = "readback"
STEP_CLOSE = "close"

SESSION_CLOSED = "closed"
SESSION_OPEN = "open"
SESSION_BUSY = "busy"
SESSION_REFUSED = "refused"
SESSION_UNREACHABLE = "unreachable"
SESSION_ERROR = "error"
SESSION_WRITE_INTERRUPTED = "write_interrupted"
SESSION_WRITTEN_NOT_VERIFIED = "written_not_verified"
SESSION_READBACK_DIFFERENT = "readback_different"

RUNNING = "running"
DONE = "done"
FAILED = "failed"
CANCELLED = "cancelled"


class OperationRunningError(Exception):
    """A second operation was requested while one runs."""


class NoOperationError(Exception):
    """A cancel was requested with no operation running."""


class ConfigError(Exception):
    """The App options do not allow a connection."""


@dataclass(frozen=True, slots=True)
class Failure:
    """`state` is the session state that the page shows after the failure."""

    state: str
    code: str
    message: str


def classify(exc: BaseException) -> Failure:
    text = str(exc)
    match exc:
        case ConfigError():
            return Failure(SESSION_ERROR, "invalid_config", text)
        case BusyError():
            return Failure(SESSION_BUSY, "busy", text)
        case RemoteCodeRefusedError():
            return Failure(SESSION_REFUSED, "remote_code_refused", text)
        case TechnicianCodeRefusedError():
            return Failure(SESSION_REFUSED, "technician_code_refused", text)
        case ReplyTimeoutError():
            return Failure(SESSION_UNREACHABLE, "timeout", text)
        case ConnectionClosedError():
            return Failure(SESSION_UNREACHABLE, "connection_failed", text)
        case UnsupportedVersionError():
            return Failure(SESSION_ERROR, "unsupported_version", text)
        case ReadError():
            return Failure(SESSION_ERROR, "read_error", text)
        case AmicaError():
            return Failure(SESSION_ERROR, "protocol_error", f"{type(exc).__name__}: {text}")
        case SnapshotError() | OSError():
            return Failure(SESSION_ERROR, "storage_error", f"{type(exc).__name__}: {text}")
    log_unhandled("operation", exc)
    return Failure(SESSION_ERROR, "internal", "internal error, see the App log")


_WRITE_FAILURES = {
    WriteState.BUSY: SESSION_BUSY,
    WriteState.REFUSED: SESSION_REFUSED,
    WriteState.UNREACHABLE: SESSION_UNREACHABLE,
    WriteState.ERROR: SESSION_ERROR,
    WriteState.WRITE_INTERRUPTED: SESSION_WRITE_INTERRUPTED,
    WriteState.WRITTEN_NOT_VERIFIED: SESSION_WRITTEN_NOT_VERIFIED,
    WriteState.READBACK_DIFFERENT: SESSION_READBACK_DIFFERENT,
}


def _write_failure(result: WriteResult) -> Failure:
    return Failure(_WRITE_FAILURES[result.state], result.reason, result.message)


@dataclass(slots=True)
class BusyInfo:
    attempt: int
    attempts: int
    retry_at: datetime | None = None
    retry_mono: float | None = None

    def wait_for(self, seconds: float) -> None:
        self.retry_at = datetime.now(UTC) + timedelta(seconds=seconds)
        self.retry_mono = time.monotonic() + seconds

    def clear_wait(self) -> None:
        self.retry_at = self.retry_mono = None

    def retry_in(self) -> float | None:
        if self.retry_mono is None:
            return None
        return max(0.0, self.retry_mono - time.monotonic())


@dataclass(slots=True)
class Operation:
    id: str
    kind: str
    steps: tuple[str, ...]
    started_at: datetime
    state: str = RUNNING
    finished_at: datetime | None = None
    step_states: dict[str, str] = field(default_factory=dict)
    blocks_done: int = 0
    blocks_total: int = 0
    busy: BusyInfo | None = None
    result: dict[str, Any] | None = None
    failure: Failure | None = None
    finished: asyncio.Event = field(default_factory=asyncio.Event)
    task: asyncio.Task[None] | None = None
    cancellable: bool = True
    cancel_event: asyncio.Event | None = None

    def __post_init__(self) -> None:
        self.step_states = {step: "pending" for step in self.steps}

    @property
    def active_step(self) -> str | None:
        return next((s for s in self.steps if self.step_states[s] == "active"), None)

    def begin(self, step: str) -> None:
        """Mark the step active and the one before it done. A step this kind lacks is skipped."""
        if step not in self.step_states:
            return
        if (current := self.active_step) is not None:
            self.step_states[current] = "done"
        self.step_states[step] = "active"

    def close_steps(self) -> None:
        self.step_states = dict.fromkeys(self.steps, "done")

    def progress(self, done: int, total: int) -> None:
        self.blocks_done, self.blocks_total = done, total


Inside = Callable[[Operation, AmicaClient], Awaitable[Any]]
After = Callable[[Any], Awaitable[dict[str, Any]]]


class OperationManager:
    def __init__(
        self,
        settings: Settings,
        store: SnapshotStore,
        make_client: Callable[[], AmicaClient] | None = None,
    ) -> None:
        self._settings = settings
        self._store = store
        self._make_client = make_client or self._default_client
        self._current: Operation | None = None
        self._last: Operation | None = None
        self._state = SESSION_CLOSED
        self._error: Failure | None = None

    def _default_client(self) -> AmicaClient:
        s = self._settings
        if not s.configured:
            raise ConfigError("set the panel host, the technician code and the remote code")
        try:
            return AmicaClient(
                s.host,
                s.port,
                s.technician_code,
                s.remote_code,
                busy_attempts=1,
                **s.client_options,
            )
        except ValueError as exc:
            raise ConfigError(str(exc)) from None

    @property
    def running(self) -> Operation | None:
        return self._current

    @property
    def last(self) -> Operation | None:
        return self._last

    @property
    def session_state(self) -> str:
        return self._state

    @property
    def session_error(self) -> Failure | None:
        return self._error

    @property
    def session_busy(self) -> BusyInfo | None:
        if self._state == SESSION_BUSY and self._last is not None:
            return self._last.busy
        return None

    def start_test(self) -> Operation:
        async def inside(op: Operation, session: AmicaClient) -> Any:
            return await session.identify()

        async def after(device: Any) -> dict[str, Any]:
            return {"device": device}

        return self._start(
            "test", (STEP_CONNECTION, STEP_CLOSE), partial(self._run, inside=inside, after=after)
        )

    def start_read(self, note: str = "") -> Operation:
        async def inside(op: Operation, session: AmicaClient) -> ProgrammingImage:
            return await read_image(session, progress=op.progress)

        async def after(image: ProgrammingImage) -> dict[str, Any]:
            snapshot: Snapshot = await asyncio.to_thread(
                self._store.add, image, SnapshotKind.MANUAL, note
            )
            return {"snapshot": snapshot, "duration_s": image.duration_s}

        return self._start(
            "read",
            (STEP_CONNECTION, STEP_READ, STEP_CLOSE),
            partial(self._run, inside=inside, after=after),
        )

    def start_verify(self, snapshot: Snapshot, reference: ProgrammingImage) -> Operation:
        async def inside(op: Operation, session: AmicaClient) -> ProgrammingImage:
            return await read_image(session, progress=op.progress)

        async def after(image: ProgrammingImage) -> dict[str, Any]:
            result = await asyncio.to_thread(diff, reference.data, image.data)
            return {"snapshot": snapshot.id, "diff": result, "read_at": image.read_at}

        return self._start(
            "verify",
            (STEP_CONNECTION, STEP_READ, STEP_CLOSE),
            partial(self._run, inside=inside, after=after),
        )

    def start_restore(self, base_id: str, target_id: str) -> Operation:
        """Write snapshot `target_id` to the panel. `base_id` is the snapshot the owner reviewed."""
        verify = self._settings.verify_after_write
        steps = (
            STEP_CONNECTION,
            STEP_READ,
            STEP_WRITE,
            *((STEP_READBACK,) if verify else ()),
            STEP_CLOSE,
        )
        return self._start(
            "restore",
            steps,
            partial(self._run_restore, base_id=base_id, target_id=target_id, verify=verify),
            cancel_event=asyncio.Event(),
        )

    def _start(
        self,
        kind: str,
        steps: tuple[str, ...],
        run: Callable[[Operation], Awaitable[None]],
        cancel_event: asyncio.Event | None = None,
    ) -> Operation:
        if self._current is not None:
            raise OperationRunningError(f"operation {self._current.id} is running")
        op = Operation(
            secrets.token_hex(4), kind, steps, datetime.now(UTC), cancel_event=cancel_event
        )
        self._current = self._last = op
        self._state, self._error = SESSION_OPEN, None
        op.task = asyncio.get_running_loop().create_task(run(op))
        op.task.add_done_callback(lambda task: self._task_done(op, task))
        return op

    def _task_done(self, op: Operation, task: asyncio.Task[None]) -> None:
        """A task cancelled before its first step never runs `_run`, so it ends the operation."""
        if op.finished.is_set():
            return
        if task.cancelled():
            self._end(op, CANCELLED)
        else:
            exc = task.exception()
            failure = classify(exc) if exc else Failure(SESSION_ERROR, "internal", "task ended")
            self._end(op, FAILED, failure)

    async def _run(self, op: Operation, *, inside: Inside, after: After) -> None:
        try:
            async with AsyncExitStack() as stack:
                op.begin(STEP_CONNECTION)
                session = await self._connect(op, stack)
                self._state, op.busy = SESSION_OPEN, None
                op.begin(STEP_READ)
                value = await inside(op, session)
                op.begin(STEP_CLOSE)
            op.cancellable = False
            op.close_steps()
            op.result = await after(value)
        except asyncio.CancelledError:
            self._end(op, CANCELLED)
            raise
        except Exception as exc:
            self._end(op, FAILED, classify(exc))
        else:
            self._end(op, DONE)

    async def _run_restore(
        self, op: Operation, *, base_id: str, target_id: str, verify: bool
    ) -> None:
        def on_progress(event: Progress) -> None:
            op.begin(event.step.value)
            if event.step.value in (STEP_READ, STEP_WRITE, STEP_READBACK):
                op.progress(event.done, event.total)

        try:
            result = await restore_image(
                base_id=base_id,
                target_id=target_id,
                store=self._store,
                client_factory=partial(self._session, op),
                verify=verify,
                end_delay=self._settings.end_delay,
                progress=on_progress,
                cancel=op.cancel_event,
            )
        except asyncio.CancelledError:
            self._end(op, CANCELLED)
            raise
        except Exception as exc:
            self._end(op, FAILED, classify(exc))
            return
        op.result = {"base": base_id, "target": target_id, "write": result}
        op.cancellable = False
        if result.state is WriteState.WRITTEN:
            self._end(op, DONE)
        elif result.state is WriteState.CANCELLED:
            self._end(op, CANCELLED)
        else:
            self._end(op, FAILED, _write_failure(result))

    @asynccontextmanager
    async def _session(self, op: Operation) -> AsyncIterator[AmicaClient]:
        """One session of a write, with the busy attempts of decision 5."""
        async with AsyncExitStack() as stack:
            client = await self._connect(op, stack)
            self._state, op.busy = SESSION_OPEN, None
            yield client

    def _end(self, op: Operation, state: str, failure: Failure | None = None) -> None:
        active = op.active_step
        if state == DONE:
            op.close_steps()
        elif active is not None:
            op.step_states[active] = "failed" if state == FAILED else CANCELLED
        op.state, op.failure = state, failure
        op.finished_at = datetime.now(UTC)
        self._state = failure.state if failure else SESSION_CLOSED
        self._error = failure
        if failure is not None and failure.state == SESSION_BUSY and op.busy is not None:
            op.busy.clear_wait()
        else:
            op.busy = None
        self._current = None
        op.finished.set()

    async def _connect(self, op: Operation, stack: AsyncExitStack) -> AmicaClient:
        attempts = max(1, self._settings.busy_attempts)
        interval = self._settings.busy_interval
        for attempt in range(1, attempts + 1):
            client = self._make_client()
            try:
                return await stack.enter_async_context(client)
            except BusyError as exc:
                self._state = SESSION_BUSY
                busy = op.busy = BusyInfo(attempt, attempts)
                if attempt == attempts:
                    raise BusyError(f"panel busy after {attempts} attempts") from exc
                busy.wait_for(interval)
                await self._wait(op, interval)
                busy.clear_wait()
        raise AssertionError("unreachable")

    @staticmethod
    async def _wait(op: Operation, seconds: float) -> None:
        """Sleep between busy attempts. A cancel of a write ends the wait like a task cancel."""
        if op.cancel_event is None:
            await asyncio.sleep(seconds)
            return
        with suppress(TimeoutError):
            await asyncio.wait_for(op.cancel_event.wait(), seconds)
        if op.cancel_event.is_set():
            raise asyncio.CancelledError

    async def cancel(self) -> Operation:
        op = self._current
        if op is None or op.task is None:
            raise NoOperationError("no operation is running")
        if op.cancel_event is not None:
            op.cancel_event.set()
        elif op.cancellable:
            op.task.cancel()
        await op.finished.wait()
        return op

    async def shutdown(self, app: object = None) -> None:
        if self._current is not None:
            await self.cancel()
