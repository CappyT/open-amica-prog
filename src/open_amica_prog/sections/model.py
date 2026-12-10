"""Typed parameters of the programming image: where each value lives and how it reads."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

TEXT_FILL = 0xFF

Image = bytes | bytearray


class Kind(StrEnum):
    INT = "int"
    BOOL = "bool"
    ENUM = "enum"
    BITSET = "bitset"
    TEXT = "text"
    DIGITS = "digits"


@dataclass(frozen=True, slots=True)
class Bits:
    """Raw unsigned value: `size` bytes little endian at `address`, `width` bits at `shift`."""

    address: int
    size: int = 1
    shift: int = 0
    width: int | None = None

    @property
    def mask(self) -> int:
        width = self.size * 8 - self.shift if self.width is None else self.width
        return (1 << width) - 1

    def read(self, image: Image) -> int:
        word = int.from_bytes(image[self.address : self.address + self.size], "little")
        return (word >> self.shift) & self.mask

    def write(self, buf: bytearray, raw: int) -> None:
        if not 0 <= raw <= self.mask:
            raise ValueError(f"raw value {raw} does not fit in {self.mask.bit_length()} bits")
        end = self.address + self.size
        word = int.from_bytes(buf[self.address : end], "little")
        word = (word & ~(self.mask << self.shift)) | (raw << self.shift)
        buf[self.address : end] = word.to_bytes(self.size, "little")


@dataclass(frozen=True, slots=True)
class Choice:
    raw: int
    label_it: str
    plain_it: str
    label_en: str


Reader = Callable[[Image, int], Any]
Writer = Callable[[bytearray, int, Any], None]


@dataclass(frozen=True, slots=True)
class Param:
    """One parameter of an element. `locate(index)` gives its bits for element `index` (0-based).

    `label_it` is the vendor term, `plain_it` the plain name shown first (DIRECTION decision 12).
    `applies` says, from the decoded values of the same element, whether the panel uses the
    parameter in that configuration. A parameter that does not apply still decodes and encodes,
    so that the round trip stays byte-identical.
    `read` and `write` replace the default codec of the kind, for layouts that the kinds do not
    cover (a value that depends on another field, packed digits).
    `length` is the most characters of a TEXT or DIGITS value with its own codec; see
    `max_length`.
    """

    key: str
    label_it: str
    plain_it: str
    label_en: str
    kind: Kind
    locate: Callable[[int], Bits]
    choices: tuple[Choice, ...] = ()
    minimum: int | None = None
    maximum: int | None = None
    unit: str | None = None
    sensitive: bool = False
    advanced: str | None = None
    applies: Callable[[Mapping[str, Any]], bool] | None = None
    read: Reader | None = None
    write: Writer | None = None
    length: int | None = None

    def choice(self, raw: int) -> Choice | None:
        return next((c for c in self.choices if c.raw == raw), None)


@dataclass(frozen=True, slots=True)
class Table:
    """A list of `count` elements of the same type inside one programming section."""

    key: str
    section: str
    label_it: str
    plain_it: str
    label_en: str
    count: int
    params: tuple[Param, ...]

    def param(self, key: str) -> Param:
        for p in self.params:
            if p.key == key:
                return p
        raise KeyError(f"{self.key}: no parameter {key!r}")


def _read_text(bits: Bits, image: Image) -> str:
    raw = image[bits.address : bits.address + bits.size]
    out = bytearray()
    for b in raw:
        if b in (0x00, TEXT_FILL):
            break
        out.append(b)
    return out.decode("latin-1")


def _write_text(bits: Bits, buf: bytearray, value: str) -> None:
    data = value.encode("latin-1")
    if len(data) > bits.size or any(b in (0x00, TEXT_FILL) for b in data):
        raise ValueError(f"text {value!r} does not fit {bits.size} latin-1 characters")
    buf[bits.address : bits.address + bits.size] = data.ljust(bits.size, bytes([TEXT_FILL]))


def max_length(param: Param) -> int | None:
    """The most characters of a TEXT or DIGITS value, or None when the image decides it (the code
    length of the codes) or the codec does not say."""
    if param.length is not None:
        return param.length
    if param.kind is Kind.TEXT and param.read is None:
        return param.locate(0).size
    return None


def read_value(param: Param, image: Image, index: int) -> Any:
    if param.read is not None:
        return param.read(image, index)
    bits = param.locate(index)
    if param.kind is Kind.TEXT:
        return _read_text(bits, image)
    raw = bits.read(image)
    if param.kind is Kind.BOOL:
        return bool(raw)
    if param.kind is Kind.BITSET:
        return frozenset(n + 1 for n in range(raw.bit_length()) if raw >> n & 1)
    if param.kind is Kind.DIGITS:
        raise TypeError(f"{param.key}: DIGITS needs its own read and write")
    return raw


def write_value(param: Param, buf: bytearray, index: int, value: Any) -> None:
    if param.write is not None:
        param.write(buf, index, value)
        return
    bits = param.locate(index)
    if param.kind is Kind.TEXT:
        _write_text(bits, buf, value)
        return
    if param.kind is Kind.BOOL:
        raw = int(bool(value))
    elif param.kind is Kind.BITSET:
        raw = sum(1 << (n - 1) for n in value)
    elif param.kind is Kind.DIGITS:
        raise TypeError(f"{param.key}: DIGITS needs its own read and write")
    else:
        raw = int(value)
        if param.minimum is not None and raw < param.minimum:
            raise ValueError(f"{param.key}: {raw} is below {param.minimum}")
        if param.maximum is not None and raw > param.maximum:
            raise ValueError(f"{param.key}: {raw} is above {param.maximum}")
        if param.kind is Kind.ENUM and param.choices and param.choice(raw) is None:
            raise ValueError(f"{param.key}: {raw} is not a known choice")
    bits.write(buf, raw)


def decode(table: Table, image: bytes) -> list[dict[str, Any]]:
    return [
        {p.key: read_value(p, image, index) for p in table.params} for index in range(table.count)
    ]


def encode(table: Table, image: bytes, changes: Mapping[tuple[int, str], Any]) -> bytes:
    """Apply `changes` ({(element index, param key): value}); all other bytes stay as they are.

    A value equal to the decoded one in `image` is not written, so an unknown raw value, an
    out-of-range value or a label padded with 0x00 survives a re-encode byte for byte. The
    comparison uses `image`, not the buffer in progress: two keys can share bits (a byte whose
    meaning depends on another field), and the stale alias of a changed key must not write back.
    Each written value must read back unchanged, else two changes overlap and the call fails.
    """
    buf = bytearray(image)
    written: list[tuple[Param, int, Any]] = []
    for (index, key), value in changes.items():
        if not 0 <= index < table.count:
            raise IndexError(f"{table.key}: element {index} out of 0..{table.count - 1}")
        param = table.param(key)
        if read_value(param, image, index) == value:
            continue
        write_value(param, buf, index, value)
        written.append((param, index, value))
    for param, index, value in written:
        if read_value(param, buf, index) != value:
            raise ValueError(
                f"{table.key}: element {index}: {param.key} does not read back as written; "
                "another change in the same call overlaps it"
            )
    return bytes(buf)
