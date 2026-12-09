import asyncio
import random

import pytest

from open_amica_prog.protocol import frames
from open_amica_prog.protocol.cipher import (
    KEY_FRAME_LENGTH,
    decrypt_frame,
    decrypt_key_frame,
    encrypt_frame,
)
from open_amica_prog.simulator import ALWAYS, Faults, PanelSimulator, synthetic_image


class RawSession:
    """Speaks the protocol by hand, so that the simulator is tested without the client."""

    def __init__(self, reader, writer, key):
        self.reader, self.writer, self.key = reader, writer, key
        self.rng = random.Random(7)

    @classmethod
    async def open(cls, sim):
        reader, writer = await asyncio.open_connection(sim.host, sim.port)
        key_frame = await reader.readexactly(KEY_FRAME_LENGTH)
        return cls(reader, writer, decrypt_key_frame(key_frame))

    async def send(self, request: bytes):
        self.writer.write(encrypt_frame(request, self.key, self.rng))
        await self.writer.drain()

    async def receive(self) -> bytes:
        length = (await self.reader.readexactly(1))[0]
        frame = bytes([length]) + await self.reader.readexactly(length - 1)
        return decrypt_frame(frame, self.key)

    async def ask(self, request: bytes) -> bytes:
        await self.send(request)
        return await asyncio.wait_for(self.receive(), 1.0)

    async def login(self):
        assert await self.ask(frames.code_request(frames.OP_REMOTE_CODE, "111111")) == b"\x06"
        assert await self.ask(frames.code_request(frames.OP_TECHNICIAN_CODE, "000000")) == b"\x06"

    async def close(self):
        self.writer.close()
        await self.writer.wait_closed()


@pytest.fixture
async def raw(panel):
    session = await RawSession.open(panel)
    yield session
    await session.close()


def test_synthetic_image_is_deterministic():
    assert synthetic_image(64, seed=3) == synthetic_image(64, seed=3)
    assert synthetic_image(64, seed=3) != synthetic_image(64, seed=4)


def test_image_from_file(tmp_path):
    path = tmp_path / "image.bin"
    path.write_bytes(b"\x01\x02\x03")
    assert bytes(PanelSimulator.from_file(path).image) == b"\x01\x02\x03"


async def test_version_reply_depends_on_web_version(raw):
    reply = await raw.ask(frames.version_request())
    assert len(reply) == 4
    assert frames.unseal(reply)[0] == frames.WEB_VERSION_0_REPLY


async def test_identification_values(raw):
    await raw.login()
    reply = frames.unseal(await raw.ask(frames.identify_request()))
    assert reply == bytes([68, 10, 4])


async def test_commands_need_both_codes(raw):
    assert await raw.ask(frames.identify_request()) == bytes([frames.NAK])
    assert await raw.ask(frames.read_request(0, 4)) == bytes([frames.NAK])
    assert await raw.ask(frames.code_request(frames.OP_TECHNICIAN_CODE, "000000")) == bytes(
        [frames.NAK]
    )
    assert await raw.ask(frames.code_request(frames.OP_REMOTE_CODE, "111111")) == b"\x06"
    assert await raw.ask(frames.read_request(0, 4)) == bytes([frames.NAK])


async def test_wrong_programming_header_variant_is_refused(raw):
    await raw.login()
    assert await raw.ask(frames.programming_header_request(0x05)) == bytes([frames.NAK])
    reply = frames.unseal(await raw.ask(frames.programming_header_request(0x07)))
    assert len(reply) == 48


async def test_write_crossing_a_page_is_refused(panel, raw):
    await raw.login()
    before = bytes(panel.image[4090:4110])
    assert await raw.ask(frames.write_request(4090, bytes(20))) == bytes([frames.NAK])
    assert bytes(panel.image[4090:4110]) == before
    assert await raw.ask(frames.write_request(4090, bytes(6))) == b"\x06"


async def test_oversized_blocks_are_refused(raw):
    await raw.login()
    assert await raw.ask(frames.write_request(0, bytes(231))) == bytes([frames.NAK])
    assert await raw.ask(frames.read_request(0, 239)) == bytes([frames.NAK])


async def test_read_returns_the_image(panel, raw):
    await raw.login()
    reply = frames.unseal(await raw.ask(frames.read_request(0x0192, 238)))
    assert reply == bytes(panel.image[0x0192 : 0x0192 + 238])


async def test_end_programming_marker(panel, raw):
    await raw.login()
    assert await raw.ask(frames.end_programming_request()) == b"\x06"
    assert panel.programming_ended
    assert panel.write_log == []


async def test_request_with_bad_checksum_is_refused(raw):
    await raw.login()
    bad = frames.read_request(0, 4)[:-1] + b"\x00"
    assert await raw.ask(bad) == bytes([frames.NAK])


async def test_drop_closes_the_connection(panel, raw):
    panel.faults = Faults(drop_after_writes=1)
    await raw.login()
    assert await raw.ask(frames.write_request(0, b"\x01")) == b"\x06"
    await raw.send(frames.write_request(1, b"\x02"))
    with pytest.raises(asyncio.IncompleteReadError):
        await raw.reader.readexactly(1)
    assert panel.image[0] == 1
    assert panel.image[1] == synthetic_image()[1]


async def test_session_is_released_when_the_connection_closes(panel):
    first = await RawSession.open(panel)
    await first.login()
    second = await RawSession.open(panel)
    busy = await second.ask(frames.code_request(frames.OP_REMOTE_CODE, "111111"))
    assert busy == bytes([frames.BUSY])
    await first.close()
    for _ in range(50):
        if panel.open_connections == 1:
            break
        await asyncio.sleep(0.01)
    assert await second.ask(frames.code_request(frames.OP_REMOTE_CODE, "111111")) == b"\x06"
    await second.close()
    await panel.wait_idle()


async def test_late_reply_is_sent_after_the_delay_and_in_order(panel, raw):
    await raw.login()
    panel.faults = Faults(late_reply=1, late_reply_delay=0.2, late_reply_opcode=0x30)
    loop = asyncio.get_running_loop()
    started = loop.time()
    await raw.send(frames.read_request(0, 4))
    await raw.send(frames.read_request(4, 4))
    first = frames.unseal(await raw.receive())
    assert loop.time() - started >= 0.2
    second = frames.unseal(await raw.receive())
    assert first == bytes(panel.image[0:4])
    assert second == bytes(panel.image[4:8])


async def test_read_status_fault_answers_a_status_byte(panel, raw):
    await raw.login()
    panel.faults = Faults(read_status=2, read_status_byte=frames.BUSY)
    assert await raw.ask(frames.read_request(0, 4)) == bytes([frames.BUSY])
    assert await raw.ask(frames.read_request(0, 4)) == bytes([frames.BUSY])
    assert frames.unseal(await raw.ask(frames.read_request(0, 4))) == bytes(panel.image[0:4])


async def test_wrong_byte0_fault_changes_only_the_length_byte(panel, raw):
    await raw.login()
    panel.faults = Faults(wrong_byte0=1, byte0_value=0x55)
    await raw.send(frames.read_request(0, 4))
    frame = await asyncio.wait_for(raw.reader.read(1000), 1.0)
    assert frame[0] == 0x55
    assert len(frame) == 4 + 1 + 13
    assert frames.unseal(decrypt_frame(frame, raw.key)) == bytes(panel.image[0:4])
    assert frames.unseal(await raw.ask(frames.read_request(0, 4))) == bytes(panel.image[0:4])


async def test_truncate_reply_sends_half_a_frame_then_closes(panel, raw):
    await raw.login()
    panel.faults = Faults(truncate_reply=1)
    await raw.send(frames.read_request(0, 20))
    rest = await asyncio.wait_for(raw.reader.read(), 1.0)
    assert 0 < len(rest) < 20 + 1 + 13


async def test_session_lock_outlives_the_connection_by_the_release_delay():
    async with PanelSimulator(session_release_delay=0.3) as sim:
        first = await RawSession.open(sim)
        await first.login()
        await first.close()
        second = await RawSession.open(sim)
        request = frames.code_request(frames.OP_REMOTE_CODE, "111111")
        assert await second.ask(request) == bytes([frames.BUSY])
        await asyncio.sleep(0.35)
        assert await second.ask(request) == b"\x06"
        await second.close()


async def test_no_reply_fault_applies_to_the_chosen_opcode_only(panel, raw):
    panel.faults = Faults(no_reply=ALWAYS, no_reply_opcode=0x30)
    await raw.login()
    assert await raw.ask(frames.identify_request())
    await raw.send(frames.read_request(0, 4))
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(raw.receive(), 0.2)
