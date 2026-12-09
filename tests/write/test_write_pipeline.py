import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from open_amica_prog.image import ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE
from open_amica_prog.protocol import AmicaClient, frames
from open_amica_prog.protocol.frames import OP_READ, OP_WRITE
from open_amica_prog.simulator import ALWAYS, Faults, PanelSimulator
from open_amica_prog.snapshots import AUTOMATIC_KEEP, SnapshotKind, SnapshotStore
from open_amica_prog.write import (
    EndState,
    Progress,
    SegmentStatus,
    Step,
    WriteResult,
    WriteState,
    restore_image,
    write_image,
)

WRITTEN = WriteState.WRITTEN
OP_IDENTIFY = frames.OP_EXTENDED
NO_WRITE_STATES = {
    WriteState.BUSY,
    WriteState.REFUSED,
    WriteState.UNREACHABLE,
    WriteState.ERROR,
    WriteState.CANCELLED,
}


def flip(base: bytes, *addresses: int) -> bytes:
    data = bytearray(base)
    for address in addresses:
        data[address] ^= 0xFF
    return bytes(data)


def image_of(data: bytes) -> ProgrammingImage:
    return ProgrammingImage(
        data=data,
        read_at=datetime.now(UTC),
        duration_s=0.0,
        firmware="6.8",
        hardware="1.0",
        web_version=1,
        sections=(),
        ranges=((0, IMAGE_SIZE),),
    )


class FailingStore(SnapshotStore):
    """The automatic backup cannot be stored."""

    def add(self, image, kind=SnapshotKind.MANUAL, note="", **kwargs):
        if kind is SnapshotKind.AUTOMATIC:
            raise OSError("disk full")
        return super().add(image, kind, note, **kwargs)


class HookStore(SnapshotStore):
    """Calls `after_add` once an automatic snapshot is stored."""

    after_add: Callable[[], None] = staticmethod(lambda: None)

    def add(self, image, kind=SnapshotKind.MANUAL, note="", **kwargs):
        snapshot = super().add(image, kind, note, **kwargs)
        if kind is SnapshotKind.AUTOMATIC:
            self.after_add()
        return snapshot


@dataclass
class Env:
    panel: PanelSimulator
    make_client: Callable[..., AmicaClient]
    store: SnapshotStore
    base: bytes
    base_id: str

    def snapshot(self, data: bytes) -> str:
        return self.store.add(image_of(data)).id

    async def run(
        self,
        target: bytes,
        *,
        verify: bool = True,
        client: dict | None = None,
        factory: Callable | None = None,
        **kwargs,
    ) -> WriteResult:
        assert self.panel.host == "127.0.0.1"
        pre = bytes(self.panel.image)
        result = await write_image(
            target,
            base_id=self.base_id,
            base=self.base,
            store=kwargs.pop("store", self.store),
            client_factory=factory or (lambda: self.make_client(**(client or {}))),
            verify=verify,
            end_delay=kwargs.pop("end_delay", 0.0),
            **kwargs,
        )
        self.check(result, pre, target)
        return result

    def check(self, result: WriteResult, pre: bytes, target: bytes) -> None:
        """The panel holds the old image, the new one, or the result names the segments."""
        panel = self.panel
        image = bytes(panel.image)
        assert image[IMAGE_SIZE:] == pre[IMAGE_SIZE:]
        assert image[: frames.WRITE_FLOOR] == pre[: frames.WRITE_FLOOR]
        assert all(address >= frames.WRITE_FLOOR for address, _ in panel.write_log)
        match result.end:
            case EndState.ACKED:
                assert panel.programming_ended
            case EndState.NOT_SENT:
                assert not panel.programming_ended
        if result.state in NO_WRITE_STATES:
            assert panel.write_log == []
            assert image == pre
        covered = bytearray(IMAGE_SIZE)
        for out in result.segments:
            lo, hi = out.address, out.address + out.length
            covered[lo:hi] = b"\x01" * out.length
            now, old, new = image[lo:hi], pre[lo:hi], target[lo:hi]
            match out.status:
                case SegmentStatus.NOT_WRITTEN:
                    assert now == old, out.key
                case SegmentStatus.WRITTEN:
                    if result.state is not WriteState.READBACK_DIFFERENT:
                        assert now == new, out.key
                case SegmentStatus.PARTIAL:
                    assert all(n in (o, t) for n, o, t in zip(now, old, new, strict=True)), out.key
        for address, data in panel.write_log:
            assert all(covered[address : address + len(data)])
        for i in range(IMAGE_SIZE):
            if not covered[i]:
                assert image[i] == pre[i]


@pytest.fixture
def env(panel, make_client, tmp_path):
    base = bytes(panel.image[:IMAGE_SIZE])
    store = SnapshotStore(tmp_path / "snapshots")
    return Env(panel, make_client, store, base, store.add(image_of(base)).id)


def block_lengths(*segments: tuple[int, int]) -> list[tuple[int, int]]:
    return [b for address, length in segments for b in frames.split_write(address, length)]


ZONES = (402, 5679)
CODES = (7103, 1993)
TIME = (15039, 1432)
ROOMS = (17551, 768)
# The zones group of the vendor tool, in address order.
ZONES_GROUP = (ZONES, (18401, 1), (19190, 256), (19766, 398))
THREE = (CODES, TIME, ROOMS)
ZONE_BLOCKS = len(frames.split_write(*ZONES))
CODE_BLOCKS = len(frames.split_write(*CODES))
TIME_BLOCKS = len(frames.split_write(*TIME))
ROOM_BLOCKS = len(frames.split_write(*ROOMS))
THREE_BLOCKS = CODE_BLOCKS + TIME_BLOCKS + ROOM_BLOCKS


@pytest.fixture
def three(env):
    return flip(env.base, 7200, 15100, 17600)


def steps(events: list[Progress]) -> list[Step]:
    order: list[Step] = []
    for event in events:
        if not order or order[-1] != event.step:
            order.append(event.step)
    return order


def arm_at(
    step: Step, done: int, action: Callable[[], None], sink: list[Progress] | None = None
) -> Callable[[Progress], None]:
    def callback(event: Progress) -> None:
        if sink is not None:
            sink.append(event)
        if event.step is step and event.done == done:
            action()

    return callback


# Happy paths


async def test_a_write_is_three_sessions_with_the_vendor_sequence(env):
    target = flip(env.base, 7200)
    events: list[Progress] = []
    result = await env.run(target, progress=events.append)
    assert result.state is WRITTEN
    assert result.ok
    assert result.verified
    assert result.end is EndState.ACKED
    assert [(s.key, s.status) for s in result.segments] == [("codes", SegmentStatus.WRITTEN)]
    assert env.panel.write_log == [(a, target[a : a + n]) for a, n in block_lengths(CODES)]
    assert steps(events) == [Step.CONNECTION, Step.READ, Step.WRITE, Step.READBACK, Step.CLOSE]
    assert env.panel.connections == 3
    assert env.panel.opcodes.count(OP_IDENTIFY) == 2
    opcodes = env.panel.opcodes
    first_write = opcodes.index(OP_WRITE)
    assert OP_READ not in opcodes[first_write : len(opcodes) - opcodes[::-1].index(OP_WRITE)]
    backup = env.store.get(result.backup_id)
    assert backup.kind is SnapshotKind.AUTOMATIC
    assert env.store.load(result.backup_id).data == env.base
    assert bytes(env.panel.image[:IMAGE_SIZE]) == target


async def test_without_the_option_the_write_ends_unverified_in_two_sessions(env):
    target = flip(env.base, 7200)
    events: list[Progress] = []
    result = await env.run(target, verify=False, progress=events.append)
    assert result.state is WRITTEN
    assert not result.verified
    assert result.end is EndState.ACKED
    assert env.panel.connections == 2
    assert steps(events) == [Step.CONNECTION, Step.READ, Step.WRITE, Step.CLOSE]
    assert OP_READ not in env.panel.opcodes[env.panel.opcodes.index(OP_WRITE) :]
    assert bytes(env.panel.image[:IMAGE_SIZE]) == target


async def test_end_of_programming_comes_after_the_last_segment_and_before_the_read_back(env):
    seen: list[bool] = []

    def at_read_back() -> None:
        seen.append(env.panel.programming_ended)

    result = await env.run(flip(env.base, 7200), progress=arm_at(Step.READBACK, 0, at_read_back))
    assert result.state is WRITTEN
    assert seen == [True]


async def test_the_whole_vendor_group_of_a_section_is_written(env):
    target = flip(env.base, 500, 5000)
    result = await env.run(target)
    assert result.state is WRITTEN
    assert [(a, len(d)) for a, d in env.panel.write_log] == block_lengths(*ZONES_GROUP)
    assert [s.key for s in result.segments] == ["zones", "zone_ex", "sensor_bus", "zone_aux"]
    assert all(a // 4096 == (a + len(d) - 1) // 4096 for a, d in env.panel.write_log)
    assert any(a + len(d) == 4096 for a, d in env.panel.write_log)
    assert len([d for _, d in env.panel.write_log if len(d) < 230]) >= 3
    assert bytes(env.panel.image[:IMAGE_SIZE]) == target


async def test_several_segments_are_written_in_address_order(env, three):
    result = await env.run(three)
    assert result.state is WRITTEN
    addresses = [a for a, _ in env.panel.write_log]
    assert addresses == sorted(addresses)
    assert [s.key for s in result.segments] == ["codes", "time_programs", "rooms"]
    assert bytes(env.panel.image[:IMAGE_SIZE]) == three


async def test_bytes_below_394_are_never_written(env):
    target = flip(env.base, 100, 9, 7200)
    result = await env.run(target)
    assert result.state is WRITTEN
    image = bytes(env.panel.image[:IMAGE_SIZE])
    assert image[:394] == env.base[:394]
    assert image[394:] == target[394:]


async def test_a_panel_that_differs_from_the_base_does_not_stop_the_write(env):
    env.panel.image[9000] ^= 0xFF
    changed = bytes(env.panel.image[:IMAGE_SIZE])
    target = flip(env.base, 7200)
    result = await env.run(target)
    assert result.state is WRITTEN
    assert env.store.load(result.backup_id).data == changed
    assert env.panel.image[7200] == target[7200]


async def test_busy_replies_to_the_backup_read_are_retried(env):
    env.panel.faults = Faults(read_status=2, read_status_byte=frames.BUSY)
    result = await env.run(flip(env.base, 7200))
    assert result.state is WRITTEN


async def test_a_late_reply_during_the_read_back_does_not_shift_the_blocks(env):
    def arm() -> None:
        env.panel.faults = Faults(late_reply=1, late_reply_delay=0.35, late_reply_opcode=OP_READ)

    result = await env.run(
        flip(env.base, 7200),
        progress=arm_at(Step.READBACK, 0, arm),
        client={"timeout": 0.2, "busy_attempts": 8, "busy_interval": 0.1},
    )
    assert result.state is WRITTEN
    assert result.verified


async def test_a_corrupt_checksum_during_the_read_back_is_retried(env):
    def arm() -> None:
        env.panel.faults = Faults(corrupt_checksum=2)

    result = await env.run(flip(env.base, 7200), progress=arm_at(Step.READBACK, 0, arm))
    assert result.state is WRITTEN
    assert result.verified


async def test_a_failing_progress_callback_does_not_stop_the_write(env):
    def broken(event: Progress) -> None:
        raise RuntimeError("page closed")

    result = await env.run(flip(env.base, 7200), progress=broken)
    assert result.state is WRITTEN


async def test_every_section_changed_is_written_as_one_vendor_run(env):
    target = flip(
        env.base, 402, 6081, 6099, 6516, 6804, 7044, 7103, 9096, 10692, 15039, 16471, 17551
    )
    result = await env.run(target)
    assert result.state is WRITTEN
    blocks = frames.split_write(394, IMAGE_SIZE - 394)
    assert len(blocks) == 95
    assert [(a, len(d)) for a, d in env.panel.write_log] == blocks
    assert len(result.segments) == 24
    assert {s.status for s in result.segments} == {SegmentStatus.WRITTEN}
    assert bytes(env.panel.image[:IMAGE_SIZE]) == target


@pytest.mark.parametrize("applied", [0, 40, 94])
async def test_a_drop_inside_the_full_run_names_the_segments_it_reached(env, applied):
    target = flip(
        env.base, 402, 6081, 6099, 6516, 6804, 7044, 7103, 9096, 10692, 15039, 16471, 17551
    )
    blocks = frames.split_write(394, IMAGE_SIZE - 394)
    env.panel.faults = Faults(drop_after_writes=applied)
    result = await env.run(target)
    assert result.state is WriteState.WRITE_INTERRUPTED
    assert len(env.panel.write_log) == applied
    acked_to = 394 + sum(n for _, n in blocks[:applied])
    lost = blocks[applied]
    for out in result.segments:
        covers_lost = out.address < lost[0] + lost[1] and lost[0] < out.address + out.length
        if out.address + out.length <= acked_to:
            assert out.status is SegmentStatus.WRITTEN
        elif out.address >= acked_to and not covers_lost:
            assert out.status is SegmentStatus.NOT_WRITTEN
        else:
            assert out.status is SegmentStatus.PARTIAL
            assert out.acked_bytes == max(0, min(acked_to, out.address + out.length) - out.address)


async def test_the_session_stays_open_after_the_end_of_programming(env):
    loop = asyncio.get_running_loop()
    marks: list[float] = []
    result = await env.run(
        flip(env.base, 7200),
        verify=False,
        end_delay=0.3,
        progress=lambda e: marks.append(loop.time()) if e.step is Step.CLOSE else None,
    )
    assert result.state is WRITTEN
    assert result.duration_s >= 0.3
    assert marks


# Restore and retention


async def test_restore_writes_a_snapshot_over_the_current_panel(env):
    new = flip(env.base, 7200, 15100)
    env.panel.image[:IMAGE_SIZE] = new
    new_id = env.snapshot(new)
    result = await restore_image(
        base_id=new_id,
        target_id=env.base_id,
        store=env.store,
        client_factory=lambda: env.make_client(),
    )
    assert result.state is WRITTEN
    assert bytes(env.panel.image[:IMAGE_SIZE]) == env.base
    assert [s.key for s in result.segments] == ["codes", "time_programs"]


async def test_restore_of_an_unknown_snapshot_is_refused(env):
    result = await restore_image(
        base_id=env.base_id,
        target_id="deadbeef",
        store=env.store,
        client_factory=lambda: env.make_client(),
    )
    assert (result.state, result.reason) == (WriteState.REFUSED, "snapshot_unreadable")
    assert env.panel.connections == 0


async def test_the_backup_of_a_restore_keeps_the_oldest_automatic_target(env):
    target = flip(env.base, 7200)
    target_id = env.store.add(image_of(target), SnapshotKind.AUTOMATIC).id
    for _ in range(AUTOMATIC_KEEP - 1):
        env.store.add(image_of(env.base), SnapshotKind.AUTOMATIC)
    result = await restore_image(
        base_id=env.base_id,
        target_id=target_id,
        store=env.store,
        client_factory=lambda: env.make_client(),
    )
    assert result.state is WRITTEN
    ids = {s.id for s in env.store.list()}
    assert target_id in ids
    assert env.base_id in ids
    assert result.backup_id in ids


# Refusals before any write


async def test_an_incomplete_target_is_refused(env):
    result = await env.run(env.base[:-1])
    assert (result.state, result.reason) == (WriteState.REFUSED, "invalid_image")
    assert env.panel.connections == 0


async def test_an_equal_target_is_nothing_to_write(env):
    result = await env.run(env.base)
    assert (result.state, result.reason) == (WriteState.REFUSED, "nothing_to_write")
    assert env.panel.connections == 0


async def test_a_difference_only_below_394_is_nothing_to_write(env):
    result = await env.run(flip(env.base, 100))
    assert (result.state, result.reason) == (WriteState.REFUSED, "nothing_to_write")
    assert env.panel.connections == 0


async def test_cancel_before_contact(env):
    cancel = asyncio.Event()
    cancel.set()
    result = await env.run(flip(env.base, 7200), cancel=cancel)
    assert result.state is WriteState.CANCELLED
    assert env.panel.connections == 0
    assert result.backup_id is None


async def test_a_refused_remote_code_is_refused(env):
    result = await env.run(flip(env.base, 7200), client={"remote_code": "999999"})
    assert (result.state, result.reason) == (WriteState.REFUSED, "remote_code_refused")


async def test_a_refused_technician_code_is_refused(env):
    result = await env.run(flip(env.base, 7200), client={"technician_code": "999999"})
    assert (result.state, result.reason) == (WriteState.REFUSED, "technician_code_refused")


async def test_an_unsupported_firmware_is_refused_before_any_write(env):
    env.panel.firmware_id = 69
    result = await env.run(flip(env.base, 7200))
    assert (result.state, result.reason) == (WriteState.REFUSED, "unsupported_version")


async def test_a_closed_port_is_unreachable(env):
    async with PanelSimulator() as gone:
        port = gone.port

    def factory():
        return AmicaClient("127.0.0.1", port, "000000", "111111", timeout=0.5)

    result = await env.run(flip(env.base, 7200), factory=factory)
    assert (result.state, result.reason) == (WriteState.UNREACHABLE, "connection_failed")


async def test_a_silent_panel_is_unreachable(env):
    env.panel.faults = Faults(no_reply=ALWAYS)
    result = await env.run(flip(env.base, 7200), client={"timeout": 0.1})
    assert (result.state, result.reason) == (WriteState.UNREACHABLE, "timeout")


async def test_a_busy_panel_at_open_is_busy(env):
    env.panel.faults = Faults(busy=ALWAYS)
    result = await env.run(flip(env.base, 7200), client={"busy_attempts": 2})
    assert result.state is WriteState.BUSY
    assert result.backup_id is None


async def test_busy_during_the_backup_read_is_busy(env):
    env.panel.faults = Faults(read_status=ALWAYS, read_status_byte=frames.BUSY)
    result = await env.run(flip(env.base, 7200))
    assert (result.state, result.reason) == (WriteState.BUSY, "busy")
    assert result.backup_id is None


async def test_busy_at_the_reconnect_of_the_backup_read_is_busy(env):
    def arm() -> None:
        env.panel.faults = Faults(no_reply=1, no_reply_opcode=OP_READ, busy=ALWAYS)

    result = await env.run(
        flip(env.base, 7200),
        progress=arm_at(Step.READ, 1, arm),
        client={"timeout": 0.1, "busy_attempts": 1},
    )
    assert (result.state, result.reason) == (WriteState.BUSY, "busy")


async def test_a_dropped_connection_during_the_backup_read_is_unreachable(env):
    def arm() -> None:
        env.panel.faults = Faults(truncate_reply=1)

    result = await env.run(flip(env.base, 7200), progress=arm_at(Step.READ, 1, arm))
    assert result.state is WriteState.UNREACHABLE


async def test_a_failing_backup_store_stops_before_any_write(env):
    failing = FailingStore(env.store._dir)
    result = await env.run(flip(env.base, 7200), store=failing)
    assert (result.state, result.reason) == (WriteState.ERROR, "storage_error")


async def test_busy_before_the_write_session_writes_nothing(env):
    def arm() -> None:
        env.panel.faults = Faults(busy=ALWAYS)

    total = 92
    result = await env.run(
        flip(env.base, 7200),
        progress=arm_at(Step.READ, total, arm),
        client={"busy_attempts": 2},
    )
    assert result.state is WriteState.BUSY
    assert result.backup_id
    assert env.store.load(result.backup_id).data == env.base
    assert result.end is EndState.NOT_SENT
    assert [s.status for s in result.segments] == [SegmentStatus.NOT_WRITTEN]


# Interruptions during the write


def expected_outcome(blocks: list[tuple[int, int]], applied: int, segments):
    """Status of each segment when the block after `applied` blocks is the one that fails."""
    lost = blocks[applied]
    expected = {}
    for address, length in segments:
        seg_blocks = frames.split_write(address, length)
        if lost in seg_blocks:
            before = seg_blocks.index(lost)
            expected[address] = (SegmentStatus.PARTIAL, sum(n for _, n in seg_blocks[:before]))
        elif blocks.index(seg_blocks[0]) < applied:
            expected[address] = (SegmentStatus.WRITTEN, length)
        else:
            expected[address] = (SegmentStatus.NOT_WRITTEN, 0)
    return lost, expected


DROPS = {
    "first-block": 0,
    "second-block": 1,
    "mid-segment": 5,
    "last-block-of-segment": CODE_BLOCKS - 1,
    "between-segments": CODE_BLOCKS,
    "mid-second-segment": CODE_BLOCKS + 3,
    "between-second-and-third": CODE_BLOCKS + TIME_BLOCKS,
    "last-block": THREE_BLOCKS - 1,
}


@pytest.mark.parametrize("applied", DROPS.values(), ids=DROPS)
async def test_a_dropped_connection_during_the_write_reports_the_segments(env, three, applied):
    blocks = block_lengths(*THREE)
    env.panel.faults = Faults(drop_after_writes=applied)
    result = await env.run(three)
    assert result.state is WriteState.WRITE_INTERRUPTED
    assert result.reason == "failed_at_write"
    assert result.end is EndState.NOT_SENT
    assert not result.verified
    lost, expected = expected_outcome(blocks, applied, THREE)
    got = {s.address: (s.status, s.acked_bytes) for s in result.segments}
    assert got == expected
    partial = [s for s in result.segments if s.status is SegmentStatus.PARTIAL]
    assert [s.in_doubt.address for s in partial] == [lost[0]]
    assert len(env.panel.write_log) == applied
    assert env.panel.connections == 2
    assert env.store.load(result.backup_id).data == env.base


async def test_an_unanswered_write_is_interrupted_and_in_doubt(env):
    env.panel.faults = Faults(no_reply=1, no_reply_opcode=OP_WRITE)
    result = await env.run(flip(env.base, 7200), client={"timeout": 0.1})
    assert result.state is WriteState.WRITE_INTERRUPTED
    (outcome,) = result.segments
    assert outcome.status is SegmentStatus.PARTIAL
    assert outcome.acked_bytes == 0


async def test_a_corrupt_write_ack_leaves_an_applied_block_in_doubt(env):
    def arm() -> None:
        env.panel.faults = Faults(wrong_byte0=1, byte0_value=0x40)

    result = await env.run(flip(env.base, 7200), progress=arm_at(Step.WRITE, 2, arm))
    assert result.state is WriteState.WRITE_INTERRUPTED
    (outcome,) = result.segments
    assert outcome.status is SegmentStatus.PARTIAL
    assert outcome.acked_bytes == 2 * 230
    assert outcome.in_doubt.address == 7103 + 2 * 230
    assert len(env.panel.write_log) == 3
    assert result.end is EndState.NOT_SENT


async def test_a_truncated_write_ack_is_interrupted(env):
    def arm() -> None:
        env.panel.faults = Faults(truncate_reply=1)

    result = await env.run(flip(env.base, 7200), progress=arm_at(Step.WRITE, 1, arm))
    assert result.state is WriteState.WRITE_INTERRUPTED


async def test_a_write_is_never_retried(env):
    env.panel.faults = Faults(drop_after_writes=2)
    await env.run(flip(env.base, 7200))
    assert env.panel.opcodes.count(OP_WRITE) == 3
    assert env.panel.connections == 2


async def test_an_unanswered_end_of_programming_is_in_doubt(env):
    def arm() -> None:
        env.panel.faults = Faults(no_reply=1, no_reply_opcode=OP_WRITE)

    result = await env.run(
        flip(env.base, 7200),
        progress=arm_at(Step.WRITE, CODE_BLOCKS, arm),
        client={"timeout": 0.1},
    )
    assert result.state is WriteState.WRITE_INTERRUPTED
    assert result.reason == "failed_at_end"
    assert [s.status for s in result.segments] == [SegmentStatus.WRITTEN]
    assert result.end is EndState.IN_DOUBT
    assert not env.panel.programming_ended
    assert env.panel.connections == 2


async def test_an_end_of_programming_with_a_lost_ack_is_in_doubt_and_was_applied(env):
    def arm() -> None:
        env.panel.faults = Faults(wrong_byte0=1, byte0_value=0x40)

    result = await env.run(flip(env.base, 7200), progress=arm_at(Step.WRITE, CODE_BLOCKS, arm))
    assert result.state is WriteState.WRITE_INTERRUPTED
    assert result.reason == "failed_at_end"
    assert result.end is EndState.IN_DOUBT
    assert env.panel.programming_ended


# Read-back


async def test_a_different_read_back_names_the_bytes_and_the_backup(env):
    target = flip(env.base, 7200)

    def corrupt() -> None:
        env.panel.image[7300] ^= 0x01

    result = await env.run(target, progress=arm_at(Step.READBACK, 0, corrupt))
    assert result.state is WriteState.READBACK_DIFFERENT
    assert [(r.address, r.length) for r in result.readback_ranges] == [(7300, 1)]
    assert result.readback_diff
    assert not result.verified
    assert result.end is EndState.ACKED
    assert "already sent" in result.message
    assert env.store.load(result.backup_id).data == env.base
    assert all(s.status is SegmentStatus.WRITTEN for s in result.segments)


async def test_read_back_ranges_are_merged_per_run_and_span_segments(env, three):
    def corrupt() -> None:
        for address in (7200, 7201, 7202, 15100, 17600):
            env.panel.image[address] ^= 0x01

    result = await env.run(three, progress=arm_at(Step.READBACK, 0, corrupt))
    assert result.state is WriteState.READBACK_DIFFERENT
    assert [(r.address, r.length) for r in result.readback_ranges] == [
        (7200, 3),
        (15100, 1),
        (17600, 1),
    ]


async def test_a_read_back_that_cannot_finish_is_written_not_verified(env):
    def arm() -> None:
        env.panel.faults = Faults(no_reply=ALWAYS, no_reply_opcode=OP_READ)

    result = await env.run(
        flip(env.base, 7200), progress=arm_at(Step.READBACK, 0, arm), client={"timeout": 0.1}
    )
    assert result.state is WriteState.WRITTEN_NOT_VERIFIED
    assert result.reason == "failed_at_readback"
    assert [s.status for s in result.segments] == [SegmentStatus.WRITTEN]
    assert result.end is EndState.ACKED
    assert not result.verified
    assert result.backup_id


async def test_a_busy_panel_at_the_read_back_session_is_written_not_verified(env):
    def arm() -> None:
        env.panel.faults = Faults(busy=ALWAYS)

    result = await env.run(
        flip(env.base, 7200),
        progress=arm_at(Step.WRITE, CODE_BLOCKS, arm),
        client={"busy_attempts": 2},
    )
    assert result.state is WriteState.WRITTEN_NOT_VERIFIED
    assert result.end is EndState.ACKED
    assert env.panel.programming_ended


# Cancel


async def test_cancel_during_the_backup_read(env):
    cancel = asyncio.Event()
    result = await env.run(
        flip(env.base, 7200), cancel=cancel, progress=arm_at(Step.READ, 2, cancel.set)
    )
    assert result.state is WriteState.CANCELLED
    assert result.backup_id is None
    assert not result.cancel_too_late


async def test_cancel_after_the_backup_and_before_the_first_write(env):
    cancel = asyncio.Event()
    store = HookStore(env.store._dir)
    store.after_add = cancel.set
    result = await env.run(flip(env.base, 7200), cancel=cancel, store=store)
    assert result.state is WriteState.CANCELLED
    assert result.backup_id
    assert env.panel.connections == 2
    assert OP_WRITE not in env.panel.opcodes


async def test_cancel_after_the_first_write_is_recorded_and_ignored(env, three):
    cancel = asyncio.Event()
    result = await env.run(three, cancel=cancel, progress=arm_at(Step.WRITE, 1, cancel.set))
    assert result.state is WRITTEN
    assert result.cancel_too_late
    assert "ignored" in result.message
    assert [s.status for s in result.segments] == [SegmentStatus.WRITTEN] * 3
    assert bytes(env.panel.image[:IMAGE_SIZE]) == three


async def test_cancel_after_the_first_write_skips_the_read_back(env):
    cancel = asyncio.Event()
    result = await env.run(
        flip(env.base, 7200),
        cancel=cancel,
        progress=arm_at(Step.WRITE, CODE_BLOCKS, cancel.set),
    )
    assert result.state is WRITTEN
    assert not result.verified
    assert result.cancel_too_late
    assert env.panel.connections == 2
    assert env.panel.programming_ended


async def test_cancel_during_the_read_back_is_too_late(env):
    cancel = asyncio.Event()
    result = await env.run(
        flip(env.base, 7200), cancel=cancel, progress=arm_at(Step.READBACK, 0, cancel.set)
    )
    assert result.state is WRITTEN
    assert result.verified
    assert result.cancel_too_late


async def test_a_cancel_and_a_failed_write_report_both(env, three):
    cancel = asyncio.Event()
    env.panel.faults = Faults(drop_after_writes=CODE_BLOCKS + 2)
    result = await env.run(three, cancel=cancel, progress=arm_at(Step.WRITE, 1, cancel.set))
    assert result.state is WriteState.WRITE_INTERRUPTED
    assert result.cancel_too_late


# A task cancel, as at the shutdown of the server


async def cancel_task_at(env, target, step: Step, done: int, **kwargs):
    holder: list[asyncio.Task] = []
    task = asyncio.create_task(
        env.run(target, progress=arm_at(step, done, lambda: holder[0].cancel()), **kwargs)
    )
    holder.append(task)
    try:
        return await task
    finally:
        await env.panel.wait_idle()
        assert env.panel.open_connections == 0


async def test_a_task_cancel_during_the_write_does_not_stop_it_and_returns_the_result(env, three):
    result = await cancel_task_at(env, three, Step.WRITE, 2)
    assert result.cancelled
    assert result.state is WriteState.WRITTEN_NOT_VERIFIED
    assert result.end is EndState.ACKED
    assert [s.status for s in result.segments] == [SegmentStatus.WRITTEN] * 3
    assert result.backup_id
    assert env.panel.write_log == [(a, three[a : a + n]) for a, n in block_lengths(*THREE)]
    assert bytes(env.panel.image[:IMAGE_SIZE]) == three
    assert env.panel.connections == 2


async def test_a_task_cancel_without_the_option_reports_written(env, three):
    result = await cancel_task_at(env, three, Step.WRITE, 2, verify=False)
    assert result.cancelled
    assert result.state is WRITTEN


async def test_a_task_cancel_during_the_end_of_programming_does_not_stop_it(env):
    result = await cancel_task_at(env, flip(env.base, 7200), Step.WRITE, CODE_BLOCKS)
    assert result.cancelled
    assert result.end is EndState.ACKED
    assert env.panel.programming_ended


async def test_a_task_cancel_during_the_read_back_returns_the_result(env, three):
    result = await cancel_task_at(env, three, Step.READBACK, 2)
    assert result.cancelled
    assert result.state is WriteState.WRITTEN_NOT_VERIFIED
    assert result.end is EndState.ACKED


async def test_a_task_cancel_during_the_backup_read_writes_nothing(env, three):
    with pytest.raises(asyncio.CancelledError):
        await cancel_task_at(env, three, Step.READ, 2)
    assert env.panel.write_log == []


async def test_a_task_cancel_does_not_hide_a_failed_write(env, three):
    env.panel.faults = Faults(drop_after_writes=3)
    result = await cancel_task_at(env, three, Step.WRITE, 1)
    assert result.cancelled
    assert result.state is WriteState.WRITE_INTERRUPTED
    assert len(env.panel.write_log) == 3
    assert result.end is EndState.NOT_SENT
