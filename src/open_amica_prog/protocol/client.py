"""asyncio client of the Amica LAN protocol (AmicaWEB PLUS, TCP port 5000)."""

import asyncio
import contextlib
import logging
from collections.abc import Container
from types import TracebackType
from typing import Self

from . import frames
from .cipher import (
    KEY_FRAME_LENGTH,
    PAYLOAD_OFFSET,
    decrypt_frame,
    decrypt_key_frame,
    encrypt_frame,
)
from .device import DeviceInfo
from .errors import (
    AmicaError,
    BusyError,
    ChecksumError,
    ConnectionClosedError,
    FrameLengthError,
    RemoteCodeRefusedError,
    ReplyTimeoutError,
    ShortReplyError,
    TechnicianCodeRefusedError,
    UnexpectedReplyError,
)

log = logging.getLogger("open_amica_prog.protocol")

# A read block is retried after any of these, as the vendor programmer does: a reply of the
# wrong size (this includes a status byte) costs one attempt. A timeout is handled apart: the
# stream is out of sync, so the session is reopened.
_RETRIED_READ_ERRORS = (
    ShortReplyError,
    ChecksumError,
    BusyError,
    UnexpectedReplyError,
)
_DRAIN_IDLE = 0.05
_RECV_SIZE = 1000
_STATUS_FRAME = PAYLOAD_OFFSET + 1


def _frame_lengths(*payload_lengths: int) -> frozenset[int]:
    """Frame sizes a command can be answered with: a status byte, or data of these sizes."""
    return frozenset({_STATUS_FRAME, *(PAYLOAD_OFFSET + n for n in payload_lengths)})


class AmicaClient:
    """One programming session with a panel: `async with AmicaClient(...) as session:`.

    The pauses (`settle_delay` after the key frame, `step_delay` between the codes) are the
    ones the vendor programmer uses; the panel is reported to need them.
    """

    def __init__(
        self,
        host: str,
        port: int,
        technician_code: str,
        remote_code: str,
        *,
        busy_attempts: int = 5,
        busy_interval: float = 20.0,
        timeout: float = 8.0,
        read_attempts: int = 3,
        retry_delay: float = 0.1,
        settle_delay: float = 3.0,
        step_delay: float = 1.0,
    ) -> None:
        self._host = host
        self._port = port
        for name, code in (("technician", technician_code), ("remote", remote_code)):
            try:
                frames.validate_code(code)
            except ValueError as exc:
                raise ValueError(f"invalid {name} code: {exc}") from None
        self._technician_code = technician_code
        self._remote_code = remote_code
        self._busy_attempts = busy_attempts
        self._busy_interval = busy_interval
        self._timeout = timeout
        self._read_attempts = read_attempts
        self._retry_delay = retry_delay
        self._settle_delay = settle_delay
        self._step_delay = step_delay
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._session_key = b""
        self._device: DeviceInfo | None = None
        self._header_sent = False
        self.web_version: int | None = None

    @property
    def connected(self) -> bool:
        return self._writer is not None

    async def __aenter__(self) -> Self:
        if self._writer is not None:
            raise AmicaError("a session is already open on this client")
        try:
            await self._open_session()
        except BaseException:
            await self._close()
            raise
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self._close()

    async def identify(self) -> DeviceInfo:
        reply = await self._data_exchange(frames.identify_request(), _frame_lengths(4))
        if len(reply) != 3:
            raise ShortReplyError(f"identification reply has {len(reply)} data bytes, expected 3")
        self._device = DeviceInfo.from_reply(reply, self.web_version or 0)
        return self._device

    async def begin_programming(self) -> bytes:
        """Send the programming header (80 05 or 80 07) and return the module map it answers.

        The vendor sends it before every read. A plain 0x30 read also worked on a real panel
        without it. After a reconnect during a read the header is sent again.
        """
        device = self._device or await self.identify()
        subcommand = frames.programming_subcommand(device.web_version, device.firmware_id)
        reply = await self._data_exchange(
            frames.programming_header_request(subcommand), range(_STATUS_FRAME, 256)
        )
        self._header_sent = True
        return reply

    async def read_memory(self, address: int, length: int) -> bytes:
        self._check_range(address, length)
        data = bytearray()
        for block_address, block_length in frames.split_read(address, length):
            data += await self._read_block(block_address, block_length)
        return bytes(data)

    async def write_memory(
        self, address: int, data: bytes, *, allow_below_floor: bool = False
    ) -> None:
        """Write `data` in blocks. A write below `frames.WRITE_FLOOR` needs `allow_below_floor`."""
        data = bytes(data)
        self._check_range(address, len(data))
        if address < frames.WRITE_FLOOR and not allow_below_floor:
            raise ValueError(
                f"write at {address:#06x} is below {frames.WRITE_FLOOR}, the lowest address "
                "the vendor programmer writes"
            )
        offset = 0
        for block_address, block_length in frames.split_write(address, len(data)):
            block = data[offset : offset + block_length]
            offset += block_length
            await self._expect_ack(frames.write_request(block_address, block))

    async def end_programming(self) -> None:
        await self._expect_ack(frames.end_programming_request())

    @staticmethod
    def _check_range(address: int, length: int) -> None:
        if address < 0 or length < 0 or address + length > frames.ADDRESS_LIMIT:
            raise ValueError(f"range {address:#x}+{length} is outside the 16-bit address space")

    async def _read_block(self, address: int, length: int) -> bytes:
        request = frames.read_request(address, length)
        for attempt in range(1, self._read_attempts + 1):
            last = attempt == self._read_attempts
            try:
                reply = await self._data_exchange(request, _frame_lengths(length + 1))
                if len(reply) != length:
                    raise ShortReplyError(
                        f"read of {length} bytes at {address:#06x} returned {len(reply)}"
                    )
            except ReplyTimeoutError:
                if last:
                    raise
                # A late reply would be taken for the answer to the next request.
                await self._reconnect()
            except _RETRIED_READ_ERRORS:
                if last:
                    raise
                await asyncio.sleep(self._retry_delay)
                await self._drain()
            else:
                return reply
        raise AssertionError("unreachable")

    async def _reconnect(self) -> None:
        await self._close_socket()
        await self._open_session()
        if self._header_sent:
            await self.begin_programming()

    async def _expect_ack(self, request: bytes) -> None:
        status = await self._status_exchange(request)
        if status == frames.BUSY:
            raise BusyError("panel busy")
        if status != frames.ACK:
            raise UnexpectedReplyError(f"expected ACK, got {status:#04x}")

    async def _open_session(self) -> None:
        for attempt in range(1, self._busy_attempts + 1):
            await self._connect()
            if await self._handshake():
                return
            await self._close_socket()
            if attempt == self._busy_attempts:
                raise BusyError(f"panel busy after {self._busy_attempts} attempts")
            await asyncio.sleep(self._busy_interval)

    async def _connect(self) -> None:
        try:
            async with asyncio.timeout(self._timeout):
                self._reader, self._writer = await asyncio.open_connection(self._host, self._port)
        except TimeoutError as exc:
            raise ReplyTimeoutError("connection timed out") from exc
        except OSError as exc:
            raise ConnectionClosedError(f"connection failed: {exc}") from exc
        key_frame = await self._read_frame(frozenset({KEY_FRAME_LENGTH}))
        self._session_key = decrypt_key_frame(key_frame)

    async def _handshake(self) -> bool:
        """Version, remote code, technician code. Returns False when the panel is busy."""
        await asyncio.sleep(self._settle_delay)
        version = await self._roundtrip(frames.version_request(), _frame_lengths(4))
        if len(version) == 1:
            if version[0] != frames.WEB_VERSION_0_REPLY:
                raise UnexpectedReplyError(f"unknown version reply {version.hex()}")
            self.web_version = 0
        elif len(version) == 4:
            frames.unseal(version)
            self.web_version = 1
        else:
            raise ShortReplyError(f"version reply has {len(version)} bytes, expected 1 or 4")

        remote = await self._status_exchange(
            frames.code_request(frames.OP_REMOTE_CODE, self._remote_code)
        )
        if remote == frames.BUSY:
            return False
        if remote != frames.ACK:
            raise RemoteCodeRefusedError(f"remote code refused (reply {remote:#04x})")

        await asyncio.sleep(self._step_delay)
        technician = await self._status_exchange(
            frames.code_request(frames.OP_TECHNICIAN_CODE, self._technician_code)
        )
        if technician == frames.BUSY:
            return False
        if technician != frames.ACK:
            raise TechnicianCodeRefusedError(f"technician code refused (reply {technician:#04x})")
        await asyncio.sleep(self._step_delay)
        return True

    async def _roundtrip(
        self, request: bytes, allowed: Container[int] = frozenset({_STATUS_FRAME})
    ) -> bytes:
        """Send a request and return the decrypted reply payload, checksum still attached.

        `allowed` lists the frame lengths that this command can be answered with.
        """
        writer = self._require_writer()
        try:
            writer.write(encrypt_frame(request, self._session_key))
            await writer.drain()
        except OSError as exc:
            raise ConnectionClosedError(f"send failed: {exc}") from exc
        return decrypt_frame(await self._read_frame(allowed), self._session_key)

    async def _status_exchange(self, request: bytes) -> int:
        """Send a request that the panel answers with one status byte."""
        reply = await self._roundtrip(request)
        if len(reply) != 1:
            raise UnexpectedReplyError(f"expected a status byte, got {len(reply)} bytes")
        return reply[0]

    async def _data_exchange(self, request: bytes, allowed: Container[int]) -> bytes:
        """Send a request that the panel answers with data (checksum verified and stripped)."""
        reply = await self._roundtrip(request, allowed)
        if len(reply) == 1:
            if reply[0] == frames.BUSY:
                raise BusyError("panel busy")
            raise UnexpectedReplyError(f"status {reply[0]:#04x} instead of data")
        return frames.unseal(reply)

    async def _read_frame(self, allowed: Container[int]) -> bytes:
        """Read one frame. Byte 0 is the total length and must be one of `allowed`.

        Like the vendor programmer, take what one read returns. If it is shorter than byte 0
        says, read the rest. Any other disagreement is a FrameLengthError.
        """
        reader = self._require_reader()
        try:
            async with asyncio.timeout(self._timeout):
                frame = await reader.read(_RECV_SIZE)
                if not frame:
                    raise ConnectionClosedError("connection closed by the panel")
                declared = frame[0]
                if declared in allowed and len(frame) < declared:
                    frame += await reader.readexactly(declared - len(frame))
        except TimeoutError as exc:
            raise ReplyTimeoutError(f"no reply within {self._timeout} s") from exc
        except asyncio.IncompleteReadError as exc:
            raise ConnectionClosedError("connection closed in the middle of a frame") from exc
        except OSError as exc:
            raise ConnectionClosedError(f"receive failed: {exc}") from exc
        log.debug("reply byte0=%#04x received=%d", declared, len(frame))
        if declared not in allowed or len(frame) != declared:
            raise FrameLengthError(declared, frame, self._describe(allowed))
        return frame

    @staticmethod
    def _describe(allowed: Container[int]) -> str:
        if isinstance(allowed, range):
            return f"{allowed.start}..{allowed.stop - 1} bytes"
        if isinstance(allowed, frozenset):
            return "one of " + ", ".join(str(n) for n in sorted(allowed)) + " bytes"
        return "a command-specific length"

    async def _drain(self) -> None:
        """Discard stale bytes so that a late reply is not taken for the next one.

        The whole drain is bounded: a panel that keeps sending cannot hold it forever.
        """
        reader = self._require_reader()
        try:
            async with asyncio.timeout(self._timeout):
                while True:
                    try:
                        async with asyncio.timeout(_DRAIN_IDLE):
                            if not await reader.read(4096):
                                return
                    except TimeoutError:
                        return
        except TimeoutError:
            return

    def _require_writer(self) -> asyncio.StreamWriter:
        if self._writer is None:
            raise AmicaError("no open session")
        return self._writer

    def _require_reader(self) -> asyncio.StreamReader:
        if self._reader is None:
            raise AmicaError("no open session")
        return self._reader

    async def _close_socket(self) -> None:
        writer, self._writer, self._reader = self._writer, None, None
        self._session_key = b""
        if writer is not None:
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()

    async def _close(self) -> None:
        self._device = None
        self._header_sent = False
        await self._close_socket()
