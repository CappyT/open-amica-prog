"""Exception types raised by the Amica LAN protocol client."""


class AmicaError(Exception):
    """Base class for every protocol error."""


class BusyError(AmicaError):
    """The panel answered 0x1B (another session holds it) on every attempt."""


class RemoteCodeRefusedError(AmicaError):
    """The panel did not accept the remote code."""


class TechnicianCodeRefusedError(AmicaError):
    """The panel did not accept the technician code."""


class ReplyTimeoutError(AmicaError):
    """The panel did not answer within the timeout."""


class ShortReplyError(AmicaError):
    """The reply frame is shorter than the command requires."""


class FrameLengthError(ShortReplyError):
    """A reply frame has a length that the command cannot produce, or byte 0 disagrees with it.

    `byte0` is the raw first byte (the total length the panel declares). `received` holds the
    bytes that arrived (still encrypted).
    """

    def __init__(self, byte0: int, received: bytes, expected: str) -> None:
        super().__init__(
            f"reply frame: byte 0 = {byte0:#04x}, {len(received)} bytes received, "
            f"expected {expected}"
        )
        self.byte0 = byte0
        self.received = received


class ChecksumError(AmicaError):
    """The reply is corrupt: bad XOR checksum or undecodable frame."""


class ConnectionClosedError(AmicaError):
    """The panel closed the connection, or the connection failed."""


class UnexpectedReplyError(AmicaError):
    """The reply is well formed but is not the one the command expects."""
