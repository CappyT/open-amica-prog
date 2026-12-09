from dataclasses import dataclass

import pytest

from open_amica_prog.image.read import ReadError, UnsupportedVersionError, read_image
from open_amica_prog.image.segments import BLOCK_SIZE, IMAGE_SIZE, SECTIONS, section

SYNTHETIC = bytes((i * 7 + 3) % 256 for i in range(IMAGE_SIZE))


@dataclass
class Info:
    model: str = "Amica 64 GSM"
    firmware: str = "6.8"
    hardware: str = "2.0"
    web_version: int = 1
    device_type: int = 4


class FakeSession:
    def __init__(self, info=None, image=SYNTHETIC, short=False):
        self.info = info or Info()
        self.image = image
        self.short = short
        self.calls: list[tuple[int, int]] = []

    async def identify(self):
        return self.info

    async def read_memory(self, address, length):
        self.calls.append((address, length))
        chunk = self.image[address : address + length]
        return chunk[:-1] if self.short else chunk


async def test_full_read():
    s = FakeSession()
    img = await read_image(s)
    assert img.data == SYNTHETIC
    assert s.calls == [(0, IMAGE_SIZE)]
    assert img.sections == tuple(x.key for x in SECTIONS)
    assert (img.firmware, img.hardware, img.web_version) == ("6.8", "2.0", 1)
    assert img.read_at.tzinfo is not None
    assert img.duration_s >= 0
    assert -(-IMAGE_SIZE // BLOCK_SIZE) == 92


async def test_selected_sections():
    s = FakeSession()
    img = await read_image(s, ["codes"])
    codes = section("codes")
    assert img.sections == ("codes",)
    assert s.calls == [(codes.address, codes.length)]
    assert img.data[codes.address : codes.end] == SYNTHETIC[codes.address : codes.end]
    assert img.data[: codes.address] == bytes(codes.address)


async def test_selected_section_reads_required_extras():
    s = FakeSession()
    img = await read_image(s, ["general_functions"])
    assert len(s.calls) == 2
    for a, n in s.calls:
        assert img.data[a : a + n] == SYNTHETIC[a : a + n]


@pytest.mark.parametrize(
    "info",
    [Info(firmware="6.7"), Info(firmware="7.0"), Info(web_version=0), Info(web_version=2)],
)
async def test_refused_version_reads_nothing(info):
    s = FakeSession(info)
    with pytest.raises(UnsupportedVersionError):
        await read_image(s)
    assert s.calls == []


async def test_firmware_as_id_byte():
    img = await read_image(FakeSession(Info(firmware=68)))
    assert img.firmware == "6.8"


async def test_short_read():
    with pytest.raises(ReadError):
        await read_image(FakeSession(short=True))


async def test_progress_counts_blocks_and_keeps_the_data():
    s = FakeSession()
    seen: list[tuple[int, int]] = []
    img = await read_image(s, progress=lambda done, total: seen.append((done, total)))
    assert img.data == SYNTHETIC
    assert seen[0] == (0, 92)
    assert seen[-1] == (92, 92)
    assert [done for done, _ in seen] == list(range(93))
    assert s.calls[0] == (0, BLOCK_SIZE)
    assert s.calls[-1] == (91 * BLOCK_SIZE, IMAGE_SIZE - 91 * BLOCK_SIZE)
    assert len(s.calls) == 92


async def test_progress_with_sections_totals_their_blocks():
    s = FakeSession()
    seen: list[tuple[int, int]] = []
    await read_image(s, ["codes"], progress=lambda done, total: seen.append((done, total)))
    codes = section("codes")
    assert seen[-1] == (-(-codes.length // BLOCK_SIZE), seen[0][1])
    assert sum(length for _, length in s.calls) == codes.length


async def test_progress_read_still_checks_the_block_length():
    with pytest.raises(ReadError):
        await read_image(FakeSession(short=True), progress=lambda done, total: None)
