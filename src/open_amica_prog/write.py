"""Write pipeline: write a target programming image to the panel, as the vendor tool does.

A restore is a write whose target is a snapshot. In v1 it is the only write. The module accepts any
complete target image, so that v2 editing uses the same procedure (DIRECTION "Write procedure").

A write uses separate sessions, each the sequence of one vendor operation (decision 23):

1. Read the whole panel and save the automatic backup (decision 4).
2. Identify, write the planned segments, send the end of programming.
3. Only with `verify`: read the written segments again and compare them.

Rules of this module:

- The panel is written only at the vendor write segments, never below address 394. For each section
  with a changed byte, the whole vendor group of that section is written.
- A write block is never retried. A failure ends in a state with evidence.
- A cancel acts only before the first write command. After it the plan and the end of programming
  run to the end, also when the task is cancelled.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol

from open_amica_prog.diff import ByteRange, ImageDiff, diff
from open_amica_prog.image import ProgrammingImage, ReadError, UnsupportedVersionError, read_image
from open_amica_prog.image.segments import EXTRA_SEGMENTS, IMAGE_SIZE, SECTIONS, Segment
from open_amica_prog.protocol import frames
from open_amica_prog.protocol.errors import (
    AmicaError,
    BusyError,
    ConnectionClosedError,
    RemoteCodeRefusedError,
    ReplyTimeoutError,
    TechnicianCodeRefusedError,
)
from open_amica_prog.snapshots import SnapshotError, SnapshotKind, SnapshotStore

log = logging.getLogger(__name__)

WRITE_FLOOR = frames.WRITE_FLOOR
END_DELAY = 1.0

# The vendor writes the bus module list (PRGMODPROG, 394..401) with the bus modules section. Its
# read segment "header" (10..401) is never written.
_MODPROG = Segment("bus_modprog", WRITE_FLOOR, 8)

# Vendor write segments, in address order. They cover 394..21710 without a gap.
WRITE_SEGMENTS: tuple[Segment, ...] = tuple(
    sorted(
        (
            _MODPROG,
            *(Segment(s.key, s.address, s.length) for s in SECTIONS),
            *(e for e in EXTRA_SEGMENTS if e.key != "header"),
        ),
        key=lambda s: s.address,
    )
)


def _group(section_key: str) -> frozenset[str]:
    """The segments that the vendor tool writes for a section."""
    section = next(s for s in SECTIONS if s.key == section_key)
    keys = {section.key, *(k for k in section.requires if k != "header")}
    if section.key == "bus_modules":
        keys.add(_MODPROG.key)
    return frozenset(keys)


WRITE_GROUPS: dict[str, frozenset[str]] = {s.key: _group(s.key) for s in SECTIONS}


class WriteState(StrEnum):
    WRITTEN = "written"
    # Every segment and the end of programming went through, but the read-back did not complete.
    WRITTEN_NOT_VERIFIED = "written_not_verified"
    READBACK_DIFFERENT = "readback_different"
    WRITE_INTERRUPTED = "write_interrupted"
    BUSY = "busy"
    REFUSED = "refused"
    UNREACHABLE = "unreachable"
    CANCELLED = "cancelled"
    # A failure before any write that is not busy, refused or unreachable (storage, protocol).
    ERROR = "error"


class Step(StrEnum):
    CONNECTION = "connection"
    READ = "read"
    WRITE = "write"
    READBACK = "readback"
    CLOSE = "close"


class SegmentStatus(StrEnum):
    WRITTEN = "written"
    # Some blocks are acknowledged and one more block may have reached the panel.
    PARTIAL = "partial"
    NOT_WRITTEN = "not_written"


class EndState(StrEnum):
    ACKED = "acked"
    # The command went out and the acknowledgement did not arrive: the panel may have taken it.
    IN_DOUBT = "in_doubt"
    NOT_SENT = "not_sent"


class PlanError(ValueError):
    """The images cannot be planned. `code` is a stable reason for the page."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _differing(old: bytes, new: bytes, offset: int) -> list[ByteRange]:
    ranges: list[ByteRange] = []
    start: int | None = None
    for i, (a, b) in enumerate(zip(old, new, strict=True)):
        if a != b and start is None:
            start = i
        elif a == b and start is not None:
            ranges.append(ByteRange(offset + start, i - start))
            start = None
    if start is not None:
        ranges.append(ByteRange(offset + start, len(old) - start))
    return ranges


@dataclass(frozen=True, slots=True)
class WritePlan:
    """`sections` are the sections with a changed byte. `segments` are the vendor groups of those
    sections, in address order. `not_written` are the byte ranges below the write floor where the
    target differs from the base: the vendor tool does not write them."""

    base_sha256: str
    target_sha256: str
    sections: tuple[str, ...]
    segments: tuple[Segment, ...]
    diff: ImageDiff
    danger: tuple[str, ...]
    not_written: tuple[ByteRange, ...]

    @property
    def byte_count(self) -> int:
        return sum(s.length for s in self.segments)

    @property
    def runs(self) -> tuple[Segment, ...]:
        """The address ranges written one after the other. When the groups cover every write
        segment, the vendor writes them as one run."""
        if len(self.segments) == len(WRITE_SEGMENTS):
            return (Segment("full", WRITE_FLOOR, IMAGE_SIZE - WRITE_FLOOR),)
        return self.segments

    @property
    def block_count(self) -> int:
        return sum(len(frames.split_write(r.address, r.length)) for r in self.runs)


def plan(base: bytes, target: bytes) -> WritePlan:
    """What a write of `target` sends, for a panel that holds `base`. Raises PlanError for an
    image that is not complete."""
    base, target = bytes(base), bytes(target)
    for name, data in (("base", base), ("target", target)):
        if len(data) != IMAGE_SIZE:
            raise PlanError(
                "invalid_image", f"{name} image has {len(data)} bytes, expected {IMAGE_SIZE}"
            )
    changed = {
        s.key for s in WRITE_SEGMENTS if base[s.address : s.end] != target[s.address : s.end]
    }
    sections = tuple(s.key for s in SECTIONS if changed & WRITE_GROUPS[s.key])
    keys = set().union(*(WRITE_GROUPS[k] for k in sections))
    segments = tuple(s for s in WRITE_SEGMENTS if s.key in keys)
    image_diff = diff(base, target)
    return WritePlan(
        base_sha256=hashlib.sha256(base).hexdigest(),
        target_sha256=hashlib.sha256(target).hexdigest(),
        sections=sections,
        segments=segments,
        diff=image_diff,
        danger=tuple(sorted({rule for c in image_diff.changes for rule in c.danger})),
        not_written=tuple(_differing(base[:WRITE_FLOOR], target[:WRITE_FLOOR], 0)),
    )


def restore_plan(store: SnapshotStore, base_id: str, target_id: str) -> WritePlan:
    """The plan that restores snapshot `target_id` over a panel that holds snapshot `base_id`."""
    return plan(store.load(base_id).data, store.load(target_id).data)


@dataclass(frozen=True, slots=True)
class SegmentOutcome:
    key: str
    address: int
    length: int
    status: SegmentStatus
    acked_bytes: int = 0
    in_doubt: ByteRange | None = None


@dataclass(frozen=True, slots=True)
class Progress:
    step: Step
    done: int
    total: int
    segment: str | None = None


@dataclass(frozen=True, slots=True)
class WriteResult:
    """The outcome of one write, with its evidence.

    `backup_id` is the automatic snapshot of the panel before the write: the restore point.
    `segments` lists every planned segment with its status. `verified` is True only when a
    read-back ran and was equal. `readback_ranges` and `readback_diff` describe what read back
    different: in the diff, `old` is the target value and `new` is the value in the panel. `end` is
    the state of the end of programming. `step` is where the write stopped or failed. `cancelled`
    is True when the task was cancelled after the first write: the write ran on and this result
    holds what happened. `cancel_too_late` is True when a cancel request came after the first write.
    """

    state: WriteState
    reason: str
    message: str
    base_id: str
    started_at: datetime
    finished_at: datetime
    duration_s: float
    backup_id: str | None = None
    segments: tuple[SegmentOutcome, ...] = ()
    step: Step = Step.CONNECTION
    verified: bool = False
    end: EndState = EndState.NOT_SENT
    readback_ranges: tuple[ByteRange, ...] = ()
    readback_diff: ImageDiff | None = None
    cancelled: bool = False
    cancel_too_late: bool = False

    @property
    def ok(self) -> bool:
        return self.state is WriteState.WRITTEN


class CancelToken(Protocol):
    def is_set(self) -> bool: ...


class WriteSession(Protocol):
    async def identify(self): ...

    async def read_memory(self, address: int, length: int) -> bytes: ...

    async def write_memory(self, address: int, data: bytes) -> None: ...

    async def end_programming(self) -> None: ...


ClientFactory = Callable[[], AbstractAsyncContextManager[WriteSession]]


class _CancelRequest(Exception):
    pass


class _Stop(Exception):
    """A planned stop before the first write, with the state to report."""

    def __init__(self, state: WriteState, reason: str, message: str) -> None:
        super().__init__(message)
        self.state, self.reason = state, reason


class _WriteTaskCancelled(Exception):
    """The inner write task was cancelled (an event loop shutdown): a failure of the phase."""


def _classify(exc: Exception) -> tuple[WriteState, str]:
    """The state of a failure before the first write command."""
    match exc:
        case BusyError():
            return WriteState.BUSY, "busy"
        case RemoteCodeRefusedError():
            return WriteState.REFUSED, "remote_code_refused"
        case TechnicianCodeRefusedError():
            return WriteState.REFUSED, "technician_code_refused"
        case UnsupportedVersionError():
            return WriteState.REFUSED, "unsupported_version"
        case ReplyTimeoutError():
            return WriteState.UNREACHABLE, "timeout"
        case ConnectionClosedError():
            return WriteState.UNREACHABLE, "connection_failed"
        case AmicaError() | ReadError():
            return WriteState.ERROR, "protocol_error"
        case SnapshotError() | OSError():
            return WriteState.ERROR, "storage_error"
    log.error("write failed before any write command", exc_info=exc)
    return WriteState.ERROR, "internal"


class _Run:
    def __init__(
        self,
        target: bytes,
        base_id: str,
        base: bytes,
        target_id: str | None,
        store: SnapshotStore,
        client_factory: ClientFactory,
        verify: bool,
        end_delay: float,
        progress: Callable[[Progress], None] | None,
        cancel: CancelToken | None,
    ) -> None:
        self.target = bytes(target)
        self.base_id = base_id
        self.base = bytes(base)
        self.target_id = target_id
        self.store = store
        self.client_factory = client_factory
        self.verify = verify
        self._progress = progress
        self._cancel = cancel
        self.end_delay = end_delay
        self.started_at = datetime.now(UTC)
        self._t0 = time.monotonic()
        self.step = Step.CONNECTION
        self.plan: WritePlan | None = None
        self.backup_id: str | None = None
        self.write_started = False
        self.task_cancelled = False
        self.verifying = False
        self.phase = "write"
        self.acked: list[tuple[int, int]] = []
        self.in_doubt: ByteRange | None = None
        self.cancel_skipped = False
        self.end = EndState.NOT_SENT
        self.verified: bool | None = None
        self.readback_ranges: tuple[ByteRange, ...] = ()
        self.readback_diff: ImageDiff | None = None

    def emit(self, step: Step, done: int, total: int, segment: str | None = None) -> None:
        self.step = step
        if self._progress is None:
            return
        try:
            self._progress(Progress(step, done, total, segment))
        except Exception:
            log.exception("progress callback failed")

    def cancelled(self) -> bool:
        return self._cancel is not None and self._cancel.is_set()

    def outcomes(self) -> tuple[SegmentOutcome, ...]:
        if self.plan is None:
            return ()
        result = []
        for seg in self.plan.segments:
            acked = sum(max(0, min(a + n, seg.end) - max(a, seg.address)) for a, n in self.acked)
            block = self.in_doubt
            doubt = (
                block is not None
                and block.address < seg.end
                and (block.address + block.length > seg.address)
            )
            if acked == seg.length:
                status = SegmentStatus.WRITTEN
            elif acked or doubt:
                status = SegmentStatus.PARTIAL
            else:
                status = SegmentStatus.NOT_WRITTEN
            result.append(
                SegmentOutcome(
                    seg.key, seg.address, seg.length, status, acked, block if doubt else None
                )
            )
        return tuple(result)

    def result(self, state: WriteState, reason: str, message: str) -> WriteResult:
        too_late = self.write_started and self.cancelled()
        if too_late:
            message += " (a cancel request came after the first write and was ignored)"
        return WriteResult(
            state=state,
            reason=reason,
            message=message,
            base_id=self.base_id,
            started_at=self.started_at,
            finished_at=datetime.now(UTC),
            duration_s=time.monotonic() - self._t0,
            backup_id=self.backup_id,
            segments=self.outcomes(),
            step=self.step,
            verified=self.verified is True,
            end=self.end,
            readback_ranges=self.readback_ranges,
            readback_diff=self.readback_diff,
            cancelled=self.task_cancelled,
            cancel_too_late=too_late,
        )

    def finished(self) -> WriteResult:
        """The result of a write whose segments and end of programming all went through."""
        if self.verified is True:
            return self.result(WriteState.WRITTEN, "written", "written and read back equal")
        if self.verified is False:
            return self.result(
                WriteState.READBACK_DIFFERENT,
                "readback_different",
                f"{len(self.readback_ranges)} byte ranges read back different from the target; "
                "the end of programming was already sent",
            )
        if self.verify and not self.cancel_skipped:
            return self.result(
                WriteState.WRITTEN_NOT_VERIFIED, "not_verified", "written, but not read back"
            )
        return self.result(WriteState.WRITTEN, "written", "written, not read back")

    async def execute(self) -> WriteResult:
        try:
            await self._prepare()
            return await self._sessions()
        except _Stop as stop:
            return self.result(stop.state, stop.reason, str(stop))
        except _CancelRequest:
            return self.result(
                WriteState.CANCELLED, "cancelled", "cancelled before the first write"
            )
        except asyncio.CancelledError:
            if not self.write_started:
                raise
            # The write phase is shielded, so it is over: report it instead of discarding it.
            self._swallow_cancel()
            if self.end is EndState.ACKED:
                return self.finished()
            return self.result(
                WriteState.WRITE_INTERRUPTED, f"failed_at_{self.phase}", "the task was cancelled"
            )
        except Exception as exc:
            text = f"{type(exc).__name__}: {exc}"
            if self.verifying:
                return self.result(WriteState.WRITTEN_NOT_VERIFIED, "failed_at_readback", text)
            if self.write_started:
                return self.result(WriteState.WRITE_INTERRUPTED, f"failed_at_{self.phase}", text)
            state, reason = _classify(exc)
            return self.result(state, reason, text)

    def _swallow_cancel(self) -> None:
        self.task_cancelled = True
        if (task := asyncio.current_task()) is not None:
            task.uncancel()

    async def _prepare(self) -> None:
        if self.cancelled():
            raise _CancelRequest
        try:
            self.plan = await asyncio.to_thread(plan, self.base, self.target)
        except PlanError as exc:
            raise _Stop(WriteState.REFUSED, exc.code, str(exc)) from None
        if not self.plan.segments:
            raise _Stop(WriteState.REFUSED, "nothing_to_write", "the target equals the base")

    async def _sessions(self) -> WriteResult:
        self.emit(Step.CONNECTION, 0, 1)
        async with self.client_factory() as session:
            self.emit(Step.CONNECTION, 1, 1)
            await self._backup(session)
        async with self.client_factory() as session:
            await session.identify()
            if self.cancelled():
                raise _CancelRequest
            await self._shielded(self._write(session))
        self.cancel_skipped = self.cancelled()
        if self.verify and not self.task_cancelled and not self.cancel_skipped:
            self.verifying = True
            async with self.client_factory() as session:
                await self._readback(session)
            self.verifying = False
        self.emit(Step.CLOSE, 1, 1)
        return self.finished()

    async def _shielded(self, coroutine) -> None:
        """Run the write phase to its end, even if the task is cancelled meanwhile.

        A cancel that arrives during the phase is recorded in `task_cancelled`. The session stays
        open until the last segment and the end of programming are done.
        """
        task = asyncio.ensure_future(coroutine)
        while not task.done():
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                outer = asyncio.current_task()
                if outer is not None and outer.cancelling():
                    self._swallow_cancel()
                if task.done():
                    break
            except Exception:
                break
        if task.cancelled():
            raise _WriteTaskCancelled("the write task was cancelled")
        task.result()

    async def _backup(self, session: WriteSession) -> ProgrammingImage:
        self.emit(Step.READ, 0, 1)

        def on_block(done: int, total: int) -> None:
            self.emit(Step.READ, done, total)
            if self.cancelled():
                raise _CancelRequest

        image = await read_image(session, progress=on_block)
        keep = [i for i in (self.base_id, self.target_id) if i]
        snapshot = await asyncio.to_thread(
            self.store.add, image, SnapshotKind.AUTOMATIC, "before write", keep=keep
        )
        self.backup_id = snapshot.id
        return image

    async def _write(self, session: WriteSession) -> None:
        """Every planned segment, then the end of programming. Never stopped once started."""
        assert self.plan is not None
        total = self.plan.block_count
        done = 0
        self.emit(Step.WRITE, 0, total)
        for run in self.plan.runs:
            for address, length in frames.split_write(run.address, run.length):
                self.in_doubt = ByteRange(address, length)
                self.write_started = True
                await session.write_memory(address, self.target[address : address + length])
                self.acked.append((address, length))
                self.in_doubt = None
                done += 1
                self.emit(Step.WRITE, done, total, run.key)
        self.phase = "end"
        self.end = EndState.IN_DOUBT
        await session.end_programming()
        self.end = EndState.ACKED
        # The vendor tool waits one second before it closes the session.
        await asyncio.sleep(self.end_delay)

    async def _readback(self, session: WriteSession) -> None:
        assert self.plan is not None
        self.phase = "readback"
        blocks = [(seg, frames.split_read(seg.address, seg.length)) for seg in self.plan.segments]
        total = sum(len(b) for _, b in blocks)
        done = 0
        self.emit(Step.READBACK, 0, total)
        merged = bytearray(self.target)
        ranges: list[ByteRange] = []
        for seg, seg_blocks in blocks:
            chunk = bytearray()
            for address, length in seg_blocks:
                part = await session.read_memory(address, length)
                if len(part) != length:
                    raise ReadError(f"read-back at {address}: got {len(part)} bytes of {length}")
                chunk += part
                done += 1
                self.emit(Step.READBACK, done, total, seg.key)
            merged[seg.address : seg.end] = chunk
            ranges += _differing(self.target[seg.address : seg.end], bytes(chunk), seg.address)
        self.readback_ranges = tuple(ranges)
        if ranges:
            self.readback_diff = await asyncio.to_thread(diff, self.target, bytes(merged))
        self.verified = not ranges


async def write_image(
    target: bytes,
    *,
    base_id: str,
    base: bytes,
    store: SnapshotStore,
    client_factory: ClientFactory,
    target_id: str | None = None,
    verify: bool = False,
    end_delay: float = END_DELAY,
    progress: Callable[[Progress], None] | None = None,
    cancel: CancelToken | None = None,
) -> WriteResult:
    """Write `target` to the panel. Never raises for a panel or a storage failure.

    `base` and `base_id` are the snapshot the owner reviewed the difference against. The automatic
    backup never prunes the base or the target snapshot. `client_factory` returns a new session
    context manager (an `AmicaClient`) each time it is called: a write opens up to three sessions.
    A cancel acts only before the first write command. After it the plan and the end of programming
    run to the end, also if the task is cancelled; a task cancel then returns the result with
    `cancelled` set.
    """
    run = _Run(
        target, base_id, base, target_id, store, client_factory, verify, end_delay, progress, cancel
    )
    return await run.execute()


async def restore_image(
    *,
    base_id: str,
    target_id: str,
    store: SnapshotStore,
    client_factory: ClientFactory,
    verify: bool = False,
    end_delay: float = END_DELAY,
    progress: Callable[[Progress], None] | None = None,
    cancel: CancelToken | None = None,
) -> WriteResult:
    """Restore snapshot `target_id` over a panel that holds snapshot `base_id`."""
    try:
        base, target = await asyncio.to_thread(
            lambda: (store.load(base_id).data, store.load(target_id).data)
        )
    except SnapshotError as exc:
        now = datetime.now(UTC)
        return WriteResult(
            state=WriteState.REFUSED,
            reason="snapshot_unreadable",
            message=f"{type(exc).__name__}: {exc}",
            base_id=base_id,
            started_at=now,
            finished_at=now,
            duration_s=0.0,
        )
    return await write_image(
        target,
        base_id=base_id,
        base=base,
        store=store,
        client_factory=client_factory,
        target_id=target_id,
        verify=verify,
        end_delay=end_delay,
        progress=progress,
        cancel=cancel,
    )


__all__ = [
    "END_DELAY",
    "WRITE_FLOOR",
    "WRITE_GROUPS",
    "WRITE_SEGMENTS",
    "CancelToken",
    "EndState",
    "PlanError",
    "Progress",
    "SegmentOutcome",
    "SegmentStatus",
    "Step",
    "WritePlan",
    "WriteResult",
    "WriteSession",
    "WriteState",
    "plan",
    "restore_image",
    "restore_plan",
    "write_image",
]
