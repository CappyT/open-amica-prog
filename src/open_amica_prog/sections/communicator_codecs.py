"""Codecs and builders shared by the communicator, transmission, time, bus and room tables."""

import re
from collections.abc import Callable
from typing import Any

from .model import Bits, Choice, Kind, Param, Reader, Writer

Locate = Callable[[int], Bits]

UNSET = 0xFF
_NUMBER = re.compile(r"\+?[0-9*#PEI]*")
_HEX = re.compile(r"[0-9A-F]*")


def choice(raw: int, label_it: str, plain_it: str, label_en: str) -> Choice:
    return Choice(raw, label_it, plain_it, label_en)


def param(
    key: str,
    label_it: str,
    plain_it: str,
    label_en: str,
    kind: Kind,
    locate: Locate,
    **extra: Any,
) -> Param:
    return Param(key, label_it, plain_it, label_en, kind, locate, **extra)


def members(label_it: str, plain_it: str, label_en: str, count: int) -> tuple[Choice, ...]:
    """Labels of the members of a bitset: member `n` is bit `n - 1`."""
    return tuple(
        choice(n, f"{label_it} {n}", f"{plain_it} {n}", f"{label_en} {n}")
        for n in range(1, count + 1)
    )


def _slice(image: bytes | bytearray, bits: Bits) -> bytes:
    return bytes(image[bits.address : bits.address + bits.size])


def number_codec(locate: Locate) -> tuple[Reader, Writer]:
    """Telephone number: ASCII characters, ended by the first 0xFF, the rest filled with 0xFF."""

    def read(image: bytes, index: int) -> str:
        raw = _slice(image, locate(index))
        end = raw.find(UNSET)
        return (raw if end < 0 else raw[:end]).decode("latin-1")

    def write(buf: bytearray, index: int, value: str) -> None:
        bits = locate(index)
        if len(value) > bits.size or not _NUMBER.fullmatch(value):
            raise ValueError(f"{value!r} is not a telephone number of at most {bits.size} chars")
        buf[bits.address : bits.address + bits.size] = value.encode("ascii").ljust(
            bits.size, bytes([UNSET])
        )

    return read, write


def number_param(
    key: str, label_it: str, plain_it: str, label_en: str, locate: Locate, **extra: Any
) -> Param:
    read, write = number_codec(locate)
    return Param(
        key,
        label_it,
        plain_it,
        label_en,
        Kind.DIGITS,
        locate,
        sensitive=True,
        read=read,
        write=write,
        length=locate(0).size,
        **extra,
    )


def hex_param(
    key: str,
    label_it: str,
    plain_it: str,
    label_en: str,
    locate: Locate,
    *,
    blank_when_unset: bool,
    **extra: Any,
) -> Param:
    """Packed hexadecimal code, two digits per byte, upper case.

    With `blank_when_unset` a first byte of 0x00 or 0xFF reads as "" and "" writes 0xFF bytes.
    """

    def read(image: bytes, index: int) -> str:
        raw = _slice(image, locate(index))
        if blank_when_unset and raw[0] in (0x00, UNSET):
            return ""
        return raw.hex().upper()

    def write(buf: bytearray, index: int, value: str) -> None:
        bits = locate(index)
        if value == "" and blank_when_unset:
            data = bytes([UNSET]) * bits.size
        elif len(value) == 2 * bits.size and _HEX.fullmatch(value):
            data = bytes.fromhex(value)
        else:
            raise ValueError(f"{value!r} is not {2 * bits.size} hexadecimal digits")
        buf[bits.address : bits.address + bits.size] = data

    return Param(
        key,
        label_it,
        plain_it,
        label_en,
        Kind.TEXT,
        locate,
        read=read,
        write=write,
        length=2 * locate(0).size,
        **extra,
    )


def sentinel_int(locate: Locate, minimum: int, maximum: int) -> tuple[Reader, Writer]:
    """Integer in `minimum..maximum` or the byte 0xFF, which means "not set"."""

    def read(image: bytes, index: int) -> int:
        return locate(index).read(image)

    def write(buf: bytearray, index: int, value: int) -> None:
        raw = int(value)
        if raw != UNSET and not minimum <= raw <= maximum:
            raise ValueError(f"{raw} is outside {minimum}..{maximum} and is not 255 (not set)")
        locate(index).write(buf, raw)

    return read, write


def sentinel_param(
    key: str,
    label_it: str,
    plain_it: str,
    label_en: str,
    locate: Locate,
    minimum: int,
    maximum: int,
    **extra: Any,
) -> Param:
    read, write = sentinel_int(locate, minimum, maximum)
    return Param(
        key,
        label_it,
        plain_it,
        label_en,
        Kind.INT,
        locate,
        minimum=minimum,
        maximum=maximum,
        read=read,
        write=write,
        **extra,
    )


def enabled_param(
    key: str,
    label_it: str,
    plain_it: str,
    label_en: str,
    parts: tuple[tuple[Locate, int], ...],
    *,
    required: int = 2,
    also_set: Callable[[int], tuple[tuple[int, int], ...]] = lambda index: (),
    also_clear: Callable[[int], tuple[tuple[int, int], ...]] = lambda index: (),
    **extra: Any,
) -> Param:
    """Switch for a value kept in several bytes, each 0xFF when the value is not set.

    `parts` are (locate, default) of the bytes. The value is set when the first `required` bytes
    are not 0xFF. Setting it writes the default into each byte of `parts` that is 0xFF. Clearing
    it writes 0xFF into every byte of `parts`. `also_set` and `also_clear` give extra
    (address, byte) pairs that the same change writes.
    """

    def read(image: bytes, index: int) -> bool:
        return all(locate(index).read(image) != UNSET for locate, _ in parts[:required])

    def write(buf: bytearray, index: int, value: bool) -> None:
        for locate, default in parts:
            if not value:
                locate(index).write(buf, UNSET)
            elif locate(index).read(buf) == UNSET:
                locate(index).write(buf, default)
        for address, byte in (also_set if value else also_clear)(index):
            buf[address] = byte

    return Param(
        key, label_it, plain_it, label_en, Kind.BOOL, parts[0][0], read=read, write=write, **extra
    )
