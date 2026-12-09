import pytest

from open_amica_prog import write
from open_amica_prog.diff import RULE_ZONE_SIREN_OFF
from open_amica_prog.image import ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE
from open_amica_prog.protocol import AmicaClient
from open_amica_prog.sections import TABLES
from open_amica_prog.sections.model import encode
from open_amica_prog.simulator import synthetic_image
from open_amica_prog.snapshots import SnapshotStore
from open_amica_prog.write import PlanError, plan

BASE = synthetic_image()[:IMAGE_SIZE]

VENDOR_SEGMENTS = [
    ("bus_modprog", 394, 8),
    ("zones", 402, 5679),
    ("special_alarms", 6081, 18),
    ("communicator", 6099, 417),
    ("sms_messages", 6516, 288),
    ("digital_transmission", 6804, 240),
    ("general_functions", 7044, 59),
    ("codes", 7103, 1993),
    ("outputs", 9096, 1596),
    ("bus_modules", 10692, 4347),
    ("time_programs", 15039, 1432),
    ("scenarios", 16471, 1080),
    ("rooms", 17551, 768),
    ("clipsir", 18319, 82),
    ("zone_ex", 18401, 1),
    ("siren_rf", 18402, 33),
    ("general_ex", 18435, 256),
    ("ip_tx", 18691, 399),
    ("modbus_ex", 19090, 100),
    ("sensor_bus", 19190, 256),
    ("modbus_aux_ex", 19446, 320),
    ("zone_aux", 19766, 398),
    ("output_aux", 20164, 841),
    ("radio_wt", 21005, 706),
]


def flip(base: bytes, *addresses: int) -> bytes:
    data = bytearray(base)
    for address in addresses:
        data[address] ^= 0xFF
    return bytes(data)


def test_write_segments_are_the_vendor_write_segments():
    assert [(s.key, s.address, s.length) for s in write.WRITE_SEGMENTS] == VENDOR_SEGMENTS


def test_write_segments_cover_394_to_the_end_without_a_gap():
    end = write.WRITE_FLOOR
    for segment in write.WRITE_SEGMENTS:
        assert segment.address == end
        end = segment.end
    assert end == IMAGE_SIZE


# The segments that the vendor tool writes for each section.
ZONES_GROUP = ["zones", "zone_ex", "sensor_bus", "zone_aux"]
COMMUNICATOR_GROUP = ["communicator", "clipsir", "ip_tx"]
DIGITAL_GROUP = ["digital_transmission", "ip_tx"]
OUTPUTS_GROUP = ["outputs", "output_aux"]
BUS_GROUP = [
    "bus_modprog",
    "bus_modules",
    "siren_rf",
    "modbus_ex",
    "sensor_bus",
    "modbus_aux_ex",
    "output_aux",
    "radio_wt",
]


def keys_by_address(*groups: list[str]) -> list[str]:
    order = {s.key: s.address for s in write.WRITE_SEGMENTS}
    return sorted({k for g in groups for k in g}, key=order.__getitem__)


@pytest.mark.parametrize(
    ("address", "keys"),
    [
        (402, ZONES_GROUP),
        (6080, ZONES_GROUP),
        (18401, ZONES_GROUP),
        (19766, ZONES_GROUP),
        (6081, ["special_alarms"]),
        (6099, COMMUNICATOR_GROUP),
        (18319, COMMUNICATOR_GROUP),
        (6516, ["sms_messages"]),
        (6804, DIGITAL_GROUP),
        (7044, ["general_functions", "general_ex"]),
        (18435, ["general_functions", "general_ex"]),
        (7103, ["codes"]),
        (9096, OUTPUTS_GROUP),
        (10692, BUS_GROUP),
        (394, BUS_GROUP),
        (401, BUS_GROUP),
        (18402, BUS_GROUP),
        (19090, BUS_GROUP),
        (19446, BUS_GROUP),
        (21005, BUS_GROUP),
        (IMAGE_SIZE - 1, BUS_GROUP),
        (15039, ["time_programs"]),
        (16471, ["scenarios"]),
        (17551 + 767, ["rooms"]),
    ],
)
def test_a_changed_byte_selects_the_vendor_group_of_its_section(address, keys):
    result = plan(BASE, flip(BASE, address))
    assert [s.key for s in result.segments] == keys_by_address(keys)


@pytest.mark.parametrize(
    ("address", "sections"),
    [
        (19190, ["zones", "bus_modules"]),
        (18691, ["communicator", "digital_transmission"]),
        (20164, ["outputs", "bus_modules"]),
    ],
)
def test_a_segment_shared_by_two_sections_selects_both_groups(address, sections):
    result = plan(BASE, flip(BASE, address))
    assert list(result.sections) == sections
    groups = {"zones": ZONES_GROUP, "bus_modules": BUS_GROUP}
    groups |= {"communicator": COMMUNICATOR_GROUP, "digital_transmission": DIGITAL_GROUP}
    groups |= {"outputs": OUTPUTS_GROUP}
    assert [s.key for s in result.segments] == keys_by_address(*(groups[x] for x in sections))


def test_groups_match_the_vendor_segment_flags():
    assert {k: sorted(v) for k, v in write.WRITE_GROUPS.items()} == {
        "zones": sorted(ZONES_GROUP),
        "special_alarms": ["special_alarms"],
        "communicator": sorted(COMMUNICATOR_GROUP),
        "sms_messages": ["sms_messages"],
        "digital_transmission": sorted(DIGITAL_GROUP),
        "general_functions": sorted(["general_functions", "general_ex"]),
        "codes": ["codes"],
        "outputs": sorted(OUTPUTS_GROUP),
        "bus_modules": sorted(BUS_GROUP),
        "time_programs": ["time_programs"],
        "scenarios": ["scenarios"],
        "rooms": ["rooms"],
    }


def test_segments_are_in_address_order_and_each_appears_once():
    result = plan(BASE, flip(BASE, 21100, 402, 6090, 5000, 6085, 400))
    keys = [s.key for s in result.segments]
    assert keys == keys_by_address(ZONES_GROUP, ["special_alarms"], BUS_GROUP)
    assert len(keys) == len(set(keys))
    assert result.sections == ("zones", "special_alarms", "bus_modules")


def test_byte_and_block_counts():
    result = plan(BASE, flip(BASE, 7103, 6081))
    assert result.byte_count == 1993 + 18
    assert result.block_count == 9 + 1


@pytest.mark.parametrize("address", [0, 9, 10, 100, 393])
def test_a_difference_below_394_is_listed_and_never_written(address):
    result = plan(BASE, flip(BASE, address, 7200))
    assert [s.key for s in result.segments] == ["codes"]
    assert [(r.address, r.length) for r in result.not_written] == [(address, 1)]
    assert plan(BASE, flip(BASE, address)).segments == ()


@pytest.mark.parametrize("length", [0, 100, IMAGE_SIZE - 1, IMAGE_SIZE + 1, 0x10000])
def test_an_incomplete_target_is_refused(length):
    wrong = (BASE + bytes(0x10000))[:length]
    with pytest.raises(PlanError) as info:
        plan(BASE, wrong)
    assert info.value.code == "invalid_image"
    with pytest.raises(PlanError):
        plan(wrong, BASE)


def test_equal_images_give_an_empty_plan():
    result = plan(BASE, BASE)
    assert result.segments == ()
    assert result.sections == ()
    assert result.byte_count == 0


def test_plan_reports_changed_parameters_and_danger():
    zones = next(t for t in TABLES if t.key == "zones")
    on = encode(zones, BASE, {(0, "siren"): True})
    off = encode(zones, on, {(0, "siren"): False})
    result = plan(on, off)
    assert [(c.table, c.param, c.old, c.new) for c in result.diff.changes] == [
        ("zones", "siren", True, False)
    ]
    assert result.danger == (RULE_ZONE_SIREN_OFF,)


def test_restore_plan_uses_the_stored_bytes(tmp_path):
    store = SnapshotStore(tmp_path)

    def snapshot(data: bytes) -> str:
        from datetime import UTC, datetime

        image = ProgrammingImage(
            data=data,
            read_at=datetime.now(UTC),
            duration_s=0.0,
            firmware="6.8",
            hardware="1.0",
            web_version=1,
            sections=(),
            ranges=((0, IMAGE_SIZE),),
        )
        return store.add(image).id

    old, new = snapshot(BASE), snapshot(flip(BASE, 7200))
    result = write.restore_plan(store, new, old)
    assert result == plan(flip(BASE, 7200), BASE)
    assert [s.key for s in result.segments] == ["codes"]


async def test_client_refuses_a_write_below_the_floor_unless_asked(panel):
    client = AmicaClient(
        panel.host, panel.port, "000000", "111111", timeout=1.0, settle_delay=0, step_delay=0
    )
    async with client as session:
        with pytest.raises(ValueError, match="below 394"):
            await session.write_memory(393, b"\x01")
        with pytest.raises(ValueError, match="below 394"):
            await session.write_memory(0, b"\x01")
        assert panel.write_log == []
        await session.write_memory(394, b"\x01")
        await session.write_memory(10, b"\x02", allow_below_floor=True)
    assert [a for a, _ in panel.write_log] == [394, 10]
