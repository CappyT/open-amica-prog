from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from open_amica_prog.image.segments import IMAGE_SIZE

MAGIC = b"OAPIMG1\n"
_HEADER_LEN_BYTES = 4


class ImageFormatError(ValueError):
    pass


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
            return cls(
                data=data,
                read_at=datetime.fromisoformat(header["read_at"]),
                duration_s=float(header["duration_s"]),
                firmware=header["firmware"],
                hardware=header["hardware"],
                web_version=int(header["web_version"]),
                sections=tuple(header["sections"]),
                ranges=tuple((int(a), int(n)) for a, n in header["ranges"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            if isinstance(exc, ImageFormatError):
                raise
            raise ImageFormatError(f"bad header: {exc}") from exc

    def save(self, path: str | Path) -> None:
        Path(path).write_bytes(self.to_bytes())

    @classmethod
    def load(cls, path: str | Path) -> ProgrammingImage:
        return cls.from_bytes(Path(path).read_bytes())
