from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from open_amica_prog.image.segments import IMAGE_SIZE

MAGIC = b"OAPIMG1\n"
CODES_WARNING = (
    "This file holds the panel programming, with the access codes and telephone numbers in clear "
    "text. Keep it private."
)
_HEADER_LEN_BYTES = 4
MAX_HEADER_BYTES = 64 * 1024


class ImageFormatError(ValueError):
    pass


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_header_types(header: object) -> None:
    if not isinstance(header, dict):
        raise ImageFormatError("header is not an object")
    checks = {
        "read_at": isinstance(header["read_at"], str),
        "duration_s": isinstance(header["duration_s"], int | float)
        and not isinstance(header["duration_s"], bool),
        "firmware": isinstance(header["firmware"], str),
        "hardware": isinstance(header["hardware"], str),
        "web_version": _is_int(header["web_version"]),
        "sections": isinstance(header["sections"], list)
        and all(isinstance(k, str) for k in header["sections"]),
        "ranges": isinstance(header["ranges"], list)
        and all(
            isinstance(r, list) and len(r) == 2 and all(_is_int(v) for v in r)
            for r in header["ranges"]
        ),
    }
    for key, ok in checks.items():
        if not ok:
            raise ImageFormatError(f"bad header: {key} has the wrong type")


@dataclass(frozen=True, slots=True)
class ProgrammingImage:
    data: bytes
    read_at: datetime
    duration_s: float
    firmware: str
    hardware: str
    web_version: int
    sections: tuple[str, ...]
    ranges: tuple[tuple[int, int], ...]

    def __post_init__(self) -> None:
        if len(self.data) != IMAGE_SIZE:
            raise ImageFormatError(f"image length {len(self.data)}, expected {IMAGE_SIZE}")
        if self.read_at.tzinfo is None:
            raise ImageFormatError("read_at must be timezone-aware")

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    def to_bytes(self) -> bytes:
        header = {
            "warning": CODES_WARNING,
            "format": 1,
            "read_at": self.read_at.astimezone(UTC).isoformat(),
            "duration_s": self.duration_s,
            "firmware": self.firmware,
            "hardware": self.hardware,
            "web_version": self.web_version,
            "sections": list(self.sections),
            "ranges": [list(r) for r in self.ranges],
            "length": len(self.data),
            "sha256": self.sha256,
        }
        raw = json.dumps(header, sort_keys=True).encode("ascii")
        return MAGIC + len(raw).to_bytes(_HEADER_LEN_BYTES, "big") + raw + self.data

    @classmethod
    def from_bytes(cls, blob: bytes) -> ProgrammingImage:
        if not blob.startswith(MAGIC):
            raise ImageFormatError("bad magic")
        start = len(MAGIC) + _HEADER_LEN_BYTES
        if len(blob) < start:
            raise ImageFormatError("truncated header")
        header_len = int.from_bytes(blob[len(MAGIC) : start], "big")
        if header_len > MAX_HEADER_BYTES:
            raise ImageFormatError(f"header length {header_len} is above {MAX_HEADER_BYTES}")
        body = start + header_len
        if len(blob) < body:
            raise ImageFormatError("truncated header")
        try:
            header = json.loads(blob[start:body])
            data = blob[body:]
            if header["format"] != 1:
                raise ImageFormatError(f"unsupported format {header['format']}")
            if len(data) != header["length"]:
                raise ImageFormatError(f"data length {len(data)}, header says {header['length']}")
            if hashlib.sha256(data).hexdigest() != header["sha256"]:
                raise ImageFormatError("SHA-256 mismatch")
            _check_header_types(header)
            return cls(
                data=data,
                read_at=datetime.fromisoformat(header["read_at"]),
                duration_s=float(header["duration_s"]),
                firmware=header["firmware"],
                hardware=header["hardware"],
                web_version=header["web_version"],
                sections=tuple(header["sections"]),
                ranges=tuple((a, n) for a, n in header["ranges"]),
            )
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            if isinstance(exc, ImageFormatError):
                raise
            raise ImageFormatError(f"bad header: {exc}") from exc

    def save(self, path: str | Path) -> None:
        Path(path).write_bytes(self.to_bytes())

    @classmethod
    def load(cls, path: str | Path) -> ProgrammingImage:
        return cls.from_bytes(Path(path).read_bytes())
