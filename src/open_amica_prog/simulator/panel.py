"""In-memory Amica 64 panel that speaks the LAN protocol on a TCP port."""

import asyncio
import contextlib
import random
from pathlib import Path
from types import TracebackType
from typing import Self

from open_amica_prog.protocol import frames
from open_amica_prog.protocol.cipher import (
    PAYLOAD_OFFSET,
    SESSION_KEY_LENGTH,
    decrypt_frame,
    encrypt_frame,
    encrypt_key_frame,
)
from open_amica_prog.protocol.errors import ChecksumError

from .faults import Faults

DEFAULT_IMAGE_SIZE = 0x10000


class _Drop:
    """Marker: close the connection without a reply."""


_DROP = _Drop()


def synthetic_image(size: int = DEFAULT_IMAGE_SIZE, seed: int = 0) -> bytes:
    """Deterministic pseudo-random image, so that wrong addresses show up in a comparison."""
    return random.Random(seed).randbytes(size)


class _Connection:
    def __init__(self) -> None:
        self.remote_ok = False
        self.technician_ok = False

    @property
    def authenticated(self) -> bool:
        return self.remote_ok and self.technician_ok


class PanelSimulator:
    """Amica 64 GSM, firmware 6.8, hardware 1.0, web version 1, device type 4 by default."""

    def __init__(
        self,
        image: bytes | bytearray | None = None,
        *,
        technician_code: str = "000000",
        remote_code: str = "111111",
        firmware_id: int = 68,
        hardware_id: int = 10,
        device_type: int = 4,
        web_version: int = 1,
        header_reply: bytes = bytes(48),
        faults: Faults | None = None,
        seed: int = 0,
        session_release_delay: float = 0.0,
    ) -> None:
        self.image = bytearray(synthetic_image() if image is None else image)
        self.technician_code = technician_code
        self.remote_code = remote_code
        self.firmware_id = firmware_id
        self.hardware_id = hardware_id
        self.device_type = device_type
        self.web_version = web_version
        self.header_reply = header_reply
        self.faults = faults or Faults()
        self.write_log: list[tuple[int, bytes]] = []
        self.opcodes: list[int] = []
        self.programming_ended = False
        self.connections = 0
        self.open_connections = 0
        self._rng = random.Random(seed)
        self._server: asyncio.Server | None = None
        self._session_owner: _Connection | None = None
        self._session_release_delay = session_release_delay
        self._release_timers: list[asyncio.TimerHandle] = []
        self._idle = asyncio.Event()
        self._idle.set()

    @classmethod
    def from_file(cls, path: str | Path, **kwargs) -> Self:
        return cls(Path(path).read_bytes(), **kwargs)

    @property
    def host(self) -> str:
        return "127.0.0.1"

    @property
    def port(self) -> int:
        assert self._server is not None, "simulator is not started"
        return self._server.sockets[0].getsockname()[1]

    async def start(self, port: int = 0) -> Self:
        self._server = await asyncio.start_server(self._serve, self.host, port)
        return self

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server.close_clients()
            for timer in self._release_timers:
                timer.cancel()
            await self._server.wait_closed()
            self._server = None

    async def __aenter__(self) -> Self:
        return await self.start()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.stop()

    async def wait_idle(self) -> None:
        """Wait until every client connection is closed."""
        async with asyncio.timeout(2.0):
            await self._idle.wait()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self.connections += 1
        self.open_connections += 1
        self._idle.clear()
        conn = _Connection()
        key = self._rng.randbytes(SESSION_KEY_LENGTH)
        try:
            writer.write(encrypt_key_frame(key, self._rng))
            await writer.drain()
            while True:
                length = (await reader.readexactly(1))[0]
                frame = bytes([length]) + await reader.readexactly(max(length - 1, 0))
                seen = len(self.opcodes)
                reply = self._handle(conn, frame, key)
                if isinstance(reply, _Drop):
                    return
                if reply is None:
                    continue
                if len(self.opcodes) > seen:
                    await self._maybe_delay(self.opcodes[-1])
                out = encrypt_frame(self._finish(reply), key, self._rng)
                if self.faults.truncate_reply > 0:
                    self.faults.truncate_reply -= 1
                    writer.write(out[: len(out) // 2])
                    await writer.drain()
                    return
                if self.faults.wrong_byte0 > 0:
                    self.faults.wrong_byte0 -= 1
                    out = bytes([self.faults.byte0_value]) + out[1:]
                writer.write(out)
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            if self._session_owner is conn:
                self._release_session(conn)
            writer.close()
            with contextlib.suppress(OSError):
                await writer.wait_closed()
            self.open_connections -= 1
            if self.open_connections == 0:
                self._idle.set()

    async def _maybe_delay(self, opcode: int) -> None:
        faults = self.faults
        if faults.late_reply > 0 and faults.late_reply_opcode in (None, opcode):
            faults.late_reply -= 1
            await asyncio.sleep(faults.late_reply_delay)

    def _release_session(self, conn: _Connection) -> None:
        if self._session_release_delay <= 0:
            self._session_owner = None
            return

        def release() -> None:
            if self._session_owner is conn:
                self._session_owner = None

        loop = asyncio.get_running_loop()
        self._release_timers.append(loop.call_later(self._session_release_delay, release))

    def _finish(self, reply: int | bytes) -> bytes:
        """Encode a status byte as it is, or seal a data reply and apply the reply faults."""
        if isinstance(reply, int):
            return bytes([reply])
        if self.faults.short_reply > 0 and len(reply) > 1:
            self.faults.short_reply -= 1
            reply = reply[:-1]
        sealed = frames.seal(reply)
        if self.faults.corrupt_checksum > 0:
            self.faults.corrupt_checksum -= 1
            sealed = sealed[:-1] + bytes([sealed[-1] ^ 0xFF])
        return sealed

    def _handle(self, conn: _Connection, frame: bytes, key: bytes) -> int | bytes | _Drop | None:
        try:
            payload = frames.unseal(decrypt_frame(frame, key))
        except ChecksumError:
            return frames.NAK
        if len(frame) <= PAYLOAD_OFFSET or not payload:
            return frames.NAK
        opcode = payload[0]
        self.opcodes.append(opcode)

        faults = self.faults
        if (
            opcode == frames.OP_WRITE
            and len(payload) > 5
            and faults.drop_after_writes is not None
            and len(self.write_log) >= faults.drop_after_writes
        ):
            return _DROP
        if faults.no_reply > 0 and faults.no_reply_opcode in (None, opcode):
            faults.no_reply -= 1
            return None

        match opcode:
            case frames.OP_VERSION:
                if self.web_version == 0:
                    return frames.WEB_VERSION_0_REPLY
                return bytes([frames.WEB_VERSION_0_REPLY, 0, 0])
            case frames.OP_REMOTE_CODE:
                return self._remote_code(conn, payload)
            case frames.OP_TECHNICIAN_CODE:
                return self._technician_code(conn, payload)
        if not conn.authenticated:
            return frames.NAK
        match opcode:
            case frames.OP_EXTENDED:
                return self._extended(payload)
            case frames.OP_READ:
                return self._read(payload)
            case frames.OP_WRITE:
                return self._write(payload)
        return frames.NAK

    def _code_matches(self, payload: bytes, expected: str) -> bool:
        return len(payload) >= 2 and payload[2 : 2 + payload[1]] == expected.encode("ascii")

    def _remote_code(self, conn: _Connection, payload: bytes) -> int:
        if self.faults.busy > 0:
            self.faults.busy -= 1
            return frames.BUSY
        if self._session_owner is not None and self._session_owner is not conn:
            return frames.BUSY
        if self.faults.reject_remote_code or not self._code_matches(payload, self.remote_code):
            return frames.NAK
        conn.remote_ok = True
        self._session_owner = conn
        return frames.ACK

    def _technician_code(self, conn: _Connection, payload: bytes) -> int:
        if not conn.remote_ok:
            return frames.NAK
        if self.faults.reject_technician_code or not self._code_matches(
            payload, self.technician_code
        ):
            return frames.NAK
        conn.technician_ok = True
        return frames.ACK

    def _extended(self, payload: bytes) -> int | bytes:
        match payload[1] if len(payload) > 1 else None:
            case frames.SUB_IDENTIFY:
                return bytes([self.firmware_id, self.hardware_id, self.device_type])
            case frames.SUB_PROGRAMMING_OLD | frames.SUB_PROGRAMMING_NEW as sub:
                expected = frames.programming_subcommand(self.web_version, self.firmware_id)
                return self.header_reply if sub == expected else frames.NAK
        return frames.NAK

    def _request_range(self, payload: bytes, minimum: int) -> tuple[int, int] | None:
        if len(payload) < 5 or payload[3] != 0:
            return None
        address, length = payload[1] | payload[2] << 8, payload[4]
        return (address, length) if length >= minimum else None

    def _read(self, payload: bytes) -> int | bytes:
        if self.faults.read_status > 0:
            self.faults.read_status -= 1
            return self.faults.read_status_byte
        parsed = self._request_range(payload, 1)
        if parsed is None or len(payload) != 5:
            return frames.NAK
        address, length = parsed
        if length > frames.MAX_READ_BLOCK or address + length > len(self.image):
            return frames.NAK
        return bytes(self.image[address : address + length])

    def _write(self, payload: bytes) -> int:
        parsed = self._request_range(payload, 0)
        nak = frames.NAK
        if parsed is None:
            return nak
        address, length = parsed
        data = payload[5:]
        if len(data) != length or length > frames.MAX_WRITE_BLOCK:
            return nak
        if length == 0:
            if address != frames.END_PROGRAMMING_ADDRESS:
                return nak
            self.programming_ended = True
            return frames.ACK
        crosses_page = address // frames.PAGE_SIZE != (address + length - 1) // frames.PAGE_SIZE
        if crosses_page or address + length > len(self.image):
            return nak
        self.image[address : address + length] = data
        self.write_log.append((address, data))
        return frames.ACK
