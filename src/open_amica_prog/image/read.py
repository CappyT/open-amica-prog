from __future__ import annotations

import time
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Protocol, cast, runtime_checkable

from open_amica_prog.image.image import ProgrammingImage
from open_amica_prog.image.segments import (
    IMAGE_SIZE,
    SECTIONS,
    SUPPORTED_FIRMWARE,
    SUPPORTED_WEB_VERSIONS,
    plan_ranges,
)


class UnsupportedVersionError(Exception):
    def __init__(self, firmware: str, web_version: int) -> None:
        super().__init__(f"memory map not valid for firmware {firmware}, web version {web_version}")
        self.firmware = firmware
        self.web_version = web_version


class ReadError(Exception):
    pass


class Session(Protocol):
    async def identify(self): ...

    async def read_memory(self, address: int, length: int) -> bytes: ...


@runtime_checkable
class HeaderSession(Protocol):
    async def begin_programming(self) -> bytes: ...


def _firmware_text(value: object) -> str:
    if isinstance(value, int):
        return f"{value // 10}.{value % 10}"
    return str(value)


async def read_image(
    session: Session, sections: Sequence[str] | None = None, *, send_header: bool = False
) -> ProgrammingImage:
    """Read the programming through the session. sections=None reads all 12 sections.

    send_header=True sends the programming header (80 05 or 80 07) once before the reads, as
    the vendor programmer does.
    """
    keys = tuple(sections) if sections is not None else tuple(s.key for s in SECTIONS)
    ranges = plan_ranges(keys)
    if send_header and not isinstance(session, HeaderSession):
        raise ReadError("this session cannot send the programming header")
    info = await session.identify()
    firmware = _firmware_text(info.firmware)
    web_version = int(info.web_version)
    if firmware not in SUPPORTED_FIRMWARE or web_version not in SUPPORTED_WEB_VERSIONS:
        raise UnsupportedVersionError(firmware, web_version)

    if send_header:
        await cast(HeaderSession, session).begin_programming()

    started = time.monotonic()
    read_at = datetime.now(UTC)
    data = bytearray(IMAGE_SIZE)
    for seg in ranges:
        chunk = await session.read_memory(seg.address, seg.length)
        if len(chunk) != seg.length:
            raise ReadError(
                f"read {seg.key} at {seg.address}: got {len(chunk)} bytes, expected {seg.length}"
            )
        data[seg.address : seg.end] = chunk
    return ProgrammingImage(
        data=bytes(data),
        read_at=read_at,
        duration_s=time.monotonic() - started,
        firmware=firmware,
        hardware=_firmware_text(info.hardware),
        web_version=web_version,
        sections=tuple(s.key for s in SECTIONS if s.key in keys),
        ranges=tuple((s.address, s.length) for s in ranges),
    )
