"""Combivox Amica LAN protocol (TCP port 5000): cipher, frames and asyncio client."""

from .client import AmicaClient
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

__all__ = [
    "AmicaClient",
    "AmicaError",
    "BusyError",
    "ChecksumError",
    "ConnectionClosedError",
    "DeviceInfo",
    "FrameLengthError",
    "RemoteCodeRefusedError",
    "ReplyTimeoutError",
    "ShortReplyError",
    "TechnicianCodeRefusedError",
    "UnexpectedReplyError",
]
