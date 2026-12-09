"""Fault switches of the panel simulator. Counters decrement on each use."""

from dataclasses import dataclass

ALWAYS = 1_000_000


@dataclass
class Faults:
    # Answer the next N remote-code requests with 0x1B (busy).
    busy: int = 0
    # Refuse every remote code or technician code, whatever the client sends.
    reject_remote_code: bool = False
    reject_technician_code: bool = False
    # Do not answer the next N commands (any opcode, or only `no_reply_opcode`).
    no_reply: int = 0
    no_reply_opcode: int | None = None
    # Close the connection when a write block arrives after N blocks were applied.
    drop_after_writes: int | None = None
    # Flip the checksum of the next N replies that carry one.
    corrupt_checksum: int = 0
    # Answer the next N commands late: sleep `late_reply_delay` s, then send the normal reply.
    # The panel serves requests in order, so a retry is answered after the late reply. Use a
    # delay longer than the client timeout. `late_reply_opcode` limits it to one opcode.
    late_reply: int = 0
    late_reply_delay: float = 0.0
    late_reply_opcode: int | None = None
    # Answer the next N 0x30 reads with the status byte `read_status_byte` (NAK or busy).
    read_status: int = 0
    read_status_byte: int = 0x15
    # Send the next N replies with byte 0 set to `byte0_value` (the length byte is plain text).
    wrong_byte0: int = 0
    byte0_value: int = 0
    # Send half of the next N replies, then close the connection.
    truncate_reply: int = 0
    # Drop the last data byte of the next N replies that carry data (a short, valid frame).
    short_reply: int = 0
