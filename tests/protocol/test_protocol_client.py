import asyncio
import logging

import pytest

from open_amica_prog.protocol import (
    AmicaClient,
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
from open_amica_prog.simulator import ALWAYS, Faults, PanelSimulator

OP_READ = 0x30


async def test_handshake_order_and_identify(panel, make_client):
    async with make_client() as session:
        assert panel.opcodes == [0x03, 0x02, 0x01]
        info = await session.identify()
    assert info.model == "Amica 64 GSM"
    assert info.firmware == "6.8"
    assert info.hardware == "1.0"
    assert info.web_version == 1
    assert info.device_type == 4
    assert session.web_version == 1


async def test_identify_on_web_version_0_panel(make_client):
    async with PanelSimulator(web_version=0) as sim:
        client = AmicaClient(
            sim.host,
            sim.port,
            "000000",
            "111111",
            timeout=1.0,
            settle_delay=0,
            step_delay=0,
        )
        async with client as session:
            info = await session.identify()
    assert info.web_version == 0


@pytest.mark.parametrize("length", [1, 237, 238, 239, 700, 1000])
async def test_read_memory(panel, make_client, length):
    async with make_client() as session:
        data = await session.read_memory(0x0192, length)
    assert data == bytes(panel.image[0x0192 : 0x0192 + length])
    blocks = -(-length // 238)
    assert panel.opcodes.count(OP_READ) == blocks


async def test_read_memory_zero_length(panel, make_client):
    async with make_client() as session:
        assert await session.read_memory(0x0192, 0) == b""
    assert OP_READ not in panel.opcodes


async def test_write_memory_applies_blocks(panel, make_client):
    payload = bytes(range(256)) * 3
    async with make_client() as session:
        await session.write_memory(0x0192, payload)
        assert await session.read_memory(0x0192, len(payload)) == payload
    assert panel.image[0x0192 : 0x0192 + len(payload)] == payload
    assert [len(data) for _, data in panel.write_log] == [230, 230, 230, 78]


async def test_write_memory_splits_at_page_boundary(panel, make_client):
    payload = bytes([0xAB] * 20)
    async with make_client() as session:
        await session.write_memory(4090, payload)
    assert [(address, len(data)) for address, data in panel.write_log] == [(4090, 6), (4096, 14)]
    assert panel.image[4090:4110] == payload


async def test_write_memory_across_several_pages(panel, make_client):
    payload = bytes(i % 251 for i in range(9000))
    async with make_client() as session:
        await session.write_memory(4000, payload)
    assert panel.image[4000:13000] == payload
    for address, data in panel.write_log:
        assert len(data) <= 230
        assert address // 4096 == (address + len(data) - 1) // 4096


async def test_end_programming(panel, make_client):
    async with make_client() as session:
        await session.end_programming()
    assert panel.programming_ended


async def test_programming_header_variant_for_firmware_6_8_web_1(panel, make_client):
    async with make_client() as session:
        reply = await session.begin_programming()
    assert reply == panel.header_reply


async def test_programming_header_variant_for_web_version_0():
    async with PanelSimulator(web_version=0, header_reply=bytes(range(20))) as sim:
        client = AmicaClient(
            sim.host, sim.port, "000000", "111111", timeout=1.0, settle_delay=0, step_delay=0
        )
        async with client as session:
            assert await session.begin_programming() == bytes(range(20))


async def test_session_works_with_an_image_from_a_file(tmp_path, make_client):
    image_path = tmp_path / "panel.bin"
    image_path.write_bytes(bytes(range(256)) * 32)
    async with PanelSimulator.from_file(image_path) as sim:
        client = AmicaClient(
            sim.host, sim.port, "000000", "111111", timeout=1.0, settle_delay=0, step_delay=0
        )
        async with client as session:
            assert await session.read_memory(250, 12) == bytes(
                [250, 251, 252, 253, 254, 255, 0, 1, 2, 3, 4, 5]
            )


async def test_busy_then_success_retries_with_a_new_connection(panel, make_client):
    panel.faults.busy = 2
    async with make_client() as session:
        await session.identify()
    assert panel.connections == 3


async def test_busy_exhausts_attempts(panel, make_client):
    panel.faults.busy = ALWAYS
    with pytest.raises(BusyError):
        async with make_client(busy_attempts=4):
            pass
    assert panel.connections == 4


async def test_busy_interval_is_waited_between_attempts(panel, make_client):
    panel.faults.busy = ALWAYS
    loop = asyncio.get_running_loop()
    started = loop.time()
    with pytest.raises(BusyError):
        async with make_client(busy_attempts=3, busy_interval=0.1):
            pass
    assert loop.time() - started >= 0.2


async def test_second_session_is_busy_while_the_first_is_open(panel, make_client):
    async with make_client() as first:
        with pytest.raises(BusyError):
            async with make_client(busy_attempts=2):
                pass
        await first.identify()
    async with make_client() as again:
        await again.identify()


async def test_one_session_per_client(panel, make_client):
    client = make_client()
    async with client:
        with pytest.raises(AmicaError, match="already open"):
            await client.__aenter__()
        assert client.connected
    assert not client.connected


async def test_wrong_remote_code(panel, make_client):
    with pytest.raises(RemoteCodeRefusedError):
        async with make_client(remote_code="999999"):
            pass
    assert panel.opcodes == [0x03, 0x02]


async def test_wrong_technician_code(panel, make_client):
    with pytest.raises(TechnicianCodeRefusedError):
        async with make_client(technician_code="123456"):
            pass
    assert panel.opcodes == [0x03, 0x02, 0x01]


async def test_rejecting_faults(panel, make_client):
    panel.faults.reject_remote_code = True
    with pytest.raises(RemoteCodeRefusedError):
        async with make_client():
            pass
    panel.faults.reject_remote_code = False
    panel.faults.reject_technician_code = True
    with pytest.raises(TechnicianCodeRefusedError):
        async with make_client():
            pass


async def test_no_reply_to_version_times_out(panel, make_client):
    panel.faults = Faults(no_reply=ALWAYS)
    with pytest.raises(ReplyTimeoutError):
        async with make_client(timeout=0.2):
            pass


async def test_read_retries_after_a_lost_reply(panel, make_client):
    panel.faults = Faults(no_reply=1, no_reply_opcode=OP_READ)
    async with make_client(timeout=0.2) as session:
        assert await session.read_memory(0x0192, 10) == bytes(panel.image[0x0192:0x019C])
    assert panel.opcodes.count(OP_READ) == 2


async def test_read_gives_up_after_three_attempts_without_reply(panel, make_client):
    panel.faults = Faults(no_reply=ALWAYS, no_reply_opcode=OP_READ)
    with pytest.raises(ReplyTimeoutError):
        async with make_client(timeout=0.1) as session:
            await session.read_memory(0x0192, 10)
    assert panel.opcodes.count(OP_READ) == 3


async def test_read_retries_after_a_corrupt_reply(panel, make_client):
    async with make_client() as session:
        panel.faults.corrupt_checksum = 2
        data = await session.read_memory(0x0192, 50)
    assert data == bytes(panel.image[0x0192 : 0x0192 + 50])
    assert panel.opcodes.count(OP_READ) == 3


async def test_read_checksum_error_after_three_attempts(panel, make_client):
    async with make_client() as session:
        panel.faults.corrupt_checksum = ALWAYS
        with pytest.raises(ChecksumError):
            await session.read_memory(0x0192, 50)
    assert panel.opcodes.count(OP_READ) == 3


async def test_read_retries_after_a_short_reply(panel, make_client):
    async with make_client() as session:
        panel.faults.short_reply = 1
        assert await session.read_memory(0x0192, 50) == bytes(panel.image[0x0192:0x01C4])
    assert panel.opcodes.count(OP_READ) == 2


async def test_read_short_reply_error_after_three_attempts(panel, make_client):
    async with make_client() as session:
        panel.faults.short_reply = ALWAYS
        with pytest.raises(ShortReplyError):
            await session.read_memory(0x0192, 50)
    assert panel.opcodes.count(OP_READ) == 3


async def test_corrupt_identification_reply(panel, make_client):
    async with make_client() as session:
        panel.faults.corrupt_checksum = 1
        with pytest.raises(ChecksumError):
            await session.identify()


async def test_corrupt_version_reply_fails_the_open(panel, make_client):
    panel.faults.corrupt_checksum = 1
    with pytest.raises(ChecksumError):
        async with make_client():
            pass


async def test_connection_dropped_after_n_write_blocks(panel, make_client):
    panel.faults.drop_after_writes = 2
    with pytest.raises(ConnectionClosedError):
        async with make_client() as session:
            await session.write_memory(0x0192, bytes(700))
    assert len(panel.write_log) == 2


async def test_refused_connection(make_client):
    async with PanelSimulator() as sim:
        port = sim.port
    client = AmicaClient("127.0.0.1", port, "000000", "111111", timeout=1.0)
    with pytest.raises(ConnectionClosedError):
        async with client:
            pass
    assert not client.connected


async def test_write_outside_the_image_is_not_acknowledged(make_client):
    async with PanelSimulator(bytes(0x1000)) as sim:
        client = AmicaClient(
            sim.host, sim.port, "000000", "111111", timeout=1.0, settle_delay=0, step_delay=0
        )
        async with client as session:
            with pytest.raises(UnexpectedReplyError):
                await session.write_memory(0x2000, b"\x01")
            with pytest.raises(UnexpectedReplyError):
                await session.read_memory(0x2000, 1)


@pytest.mark.parametrize(("address", "length"), [(-1, 4), (0xFFFF, 2), (0x10000, 1)])
async def test_out_of_range_is_a_value_error(make_client, address, length):
    async with make_client() as session:
        with pytest.raises(ValueError, match="address space"):
            await session.read_memory(address, length)
        with pytest.raises(ValueError, match="address space"):
            await session.write_memory(address, bytes(length))


FAILURES = {
    "wrong-remote-code": ({}, {"remote_code": "999999"}, "open"),
    "wrong-technician-code": ({}, {"technician_code": "999999"}, "open"),
    "busy": ({"busy": ALWAYS}, {"busy_attempts": 2}, "open"),
    "no-reply-on-open": ({"no_reply": ALWAYS}, {"timeout": 0.1}, "open"),
    "corrupt-on-open": ({"corrupt_checksum": 1}, {}, "open"),
    "no-reply-on-read": (
        {"no_reply": ALWAYS, "no_reply_opcode": OP_READ},
        {"timeout": 0.1},
        "read",
    ),
    "dropped-write": ({"drop_after_writes": 1}, {}, "write"),
}


@pytest.mark.parametrize(("faults", "client_args", "stage"), FAILURES.values(), ids=FAILURES)
async def test_socket_is_closed_after_an_error(panel, make_client, faults, client_args, stage):
    panel.faults = Faults(**faults)
    client = make_client(**client_args)
    with pytest.raises(AmicaError):
        async with client as session:
            if stage == "read":
                await session.read_memory(0x0192, 10)
            elif stage == "write":
                await session.write_memory(0x0192, bytes(600))
    assert not client.connected
    await panel.wait_idle()
    assert panel.open_connections == 0


async def test_socket_is_closed_after_a_clean_session(panel, make_client):
    client = make_client()
    async with client as session:
        await session.identify()
    assert not client.connected
    await panel.wait_idle()
    assert panel.open_connections == 0


async def test_socket_is_closed_when_the_body_raises(panel, make_client):
    client = make_client()
    with pytest.raises(RuntimeError):
        async with client:
            raise RuntimeError("caller failure")
    assert not client.connected
    await panel.wait_idle()
    assert panel.open_connections == 0


async def test_client_can_open_a_new_session_after_an_error(panel, make_client):
    client = make_client(remote_code="999999")
    with pytest.raises(RemoteCodeRefusedError):
        async with client:
            pass
    good = make_client()
    async with good as session:
        await session.identify()


async def test_negative_read_length_is_a_value_error(make_client):
    async with make_client() as session:
        with pytest.raises(ValueError, match="address space"):
            await session.read_memory(0, -1)


BLOCK = 238


async def test_late_reply_does_not_shift_the_next_blocks(panel, make_client):
    # The panel answers the first read after the client timeout. Taking that late reply for
    # the answer to the retry would store block 0 as block 1 without any error.
    panel.faults = Faults(late_reply=1, late_reply_delay=0.35, late_reply_opcode=OP_READ)
    client = make_client(timeout=0.2, busy_attempts=8, busy_interval=0.1)
    async with client as session:
        data = await session.read_memory(0, 3 * BLOCK)
    assert data == bytes(panel.image[: 3 * BLOCK])
    assert panel.connections >= 2
    assert panel.opcodes.count(OP_READ) == 4


async def test_timeout_reconnect_is_one_of_the_three_attempts(panel, make_client):
    panel.faults = Faults(no_reply=ALWAYS, no_reply_opcode=OP_READ)
    with pytest.raises(ReplyTimeoutError):
        async with make_client(timeout=0.1) as session:
            await session.read_memory(0, 10)
    assert panel.connections == 3
    assert panel.opcodes.count(OP_READ) == 3


async def test_reconnect_after_a_timeout_follows_the_busy_policy(panel, make_client):
    panel.faults = Faults(no_reply=1, no_reply_opcode=OP_READ)
    with pytest.raises(BusyError):
        async with make_client(timeout=0.1, busy_attempts=1) as session:
            # Not closed yet on the panel side: the first connection still owns the session.
            panel.faults.busy = ALWAYS
            await session.read_memory(0, 10)


async def test_reconnect_sends_the_programming_header_again(panel, make_client):
    panel.faults = Faults(no_reply=1, no_reply_opcode=OP_READ)
    async with make_client(timeout=0.1) as session:
        await session.begin_programming()
        await session.read_memory(0, 10)
    # identify and header on the first connection, header again on the second.
    assert panel.opcodes.count(0x80) == 3


async def test_session_lock_held_after_close_meets_busy_on_a_quick_reconnect():
    async with PanelSimulator(
        session_release_delay=0.3,
        faults=Faults(no_reply=1, no_reply_opcode=OP_READ),
    ) as sim:
        impatient = AmicaClient(
            sim.host,
            sim.port,
            "000000",
            "111111",
            timeout=0.1,
            busy_attempts=1,
            settle_delay=0,
            step_delay=0,
        )
        with pytest.raises(BusyError):
            async with impatient as session:
                await session.read_memory(0, 10)
        patient = AmicaClient(
            sim.host,
            sim.port,
            "000000",
            "111111",
            timeout=0.1,
            busy_attempts=10,
            busy_interval=0.1,
            settle_delay=0,
            step_delay=0,
        )
        async with patient as session:
            assert await session.read_memory(0, 10) == bytes(sim.image[:10])


@pytest.mark.parametrize("value", [0x41, 14, 0])
async def test_wrong_byte0_is_a_frame_length_error(panel, make_client, value):
    async with make_client() as session:
        panel.faults.wrong_byte0 = ALWAYS
        panel.faults.byte0_value = value
        with pytest.raises(FrameLengthError) as caught:
            await session.read_memory(0, 50)
    assert caught.value.byte0 == value
    assert len(caught.value.received) == 50 + 1 + 13
    assert isinstance(caught.value, ShortReplyError)
    assert panel.opcodes.count(OP_READ) == 3


async def test_wrong_byte0_is_retried(panel, make_client):
    async with make_client() as session:
        panel.faults.wrong_byte0 = 1
        panel.faults.byte0_value = 0x7F
        assert await session.read_memory(0, 50) == bytes(panel.image[:50])
    assert panel.opcodes.count(OP_READ) == 2


async def test_short_reply_is_a_frame_length_error(panel, make_client):
    async with make_client() as session:
        panel.faults.short_reply = ALWAYS
        with pytest.raises(FrameLengthError) as caught:
            await session.read_memory(0, 50)
    assert caught.value.byte0 == len(caught.value.received) == 50 + 13


async def test_debug_log_shows_byte0_and_size_never_the_payload(panel, make_client, caplog):
    with caplog.at_level(logging.DEBUG, logger="open_amica_prog.protocol"):
        async with make_client() as session:
            await session.read_memory(0, 20)
    messages = [r.getMessage() for r in caplog.records if r.name == "open_amica_prog.protocol"]
    assert messages[0] == "reply byte0=0x31 received=49"
    assert "reply byte0=0x22 received=34" in messages
    assert all(m.startswith("reply byte0=") for m in messages)
    assert "111111" not in caplog.text


@pytest.mark.parametrize(
    ("status", "error"), [(0x15, UnexpectedReplyError), (0x1B, BusyError)], ids=["nak", "busy"]
)
async def test_status_reply_to_a_read_is_retried_like_the_vendor(panel, make_client, status, error):
    async with make_client() as session:
        panel.faults.read_status = 1
        panel.faults.read_status_byte = status
        assert await session.read_memory(0x0192, 10) == bytes(panel.image[0x0192:0x019C])
        assert panel.opcodes.count(OP_READ) == 2
        panel.faults.read_status = ALWAYS
        with pytest.raises(error):
            await session.read_memory(0x0192, 10)
    assert panel.opcodes.count(OP_READ) == 5


async def test_eof_in_the_middle_of_a_frame_is_not_retried(panel, make_client):
    async with make_client() as session:
        panel.faults.truncate_reply = 1
        with pytest.raises(ConnectionClosedError):
            await session.read_memory(0, 50)
    assert panel.opcodes.count(OP_READ) == 1


async def test_drain_is_bounded_when_the_panel_keeps_sending():
    async def flood(reader, writer):
        try:
            while True:
                writer.write(b"\x00")
                await writer.drain()
                await asyncio.sleep(0.005)
        except ConnectionError:
            pass

    server = await asyncio.start_server(flood, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    client = AmicaClient("127.0.0.1", port, "000000", "111111", timeout=0.2)
    client._reader, client._writer = await asyncio.open_connection("127.0.0.1", port)
    loop = asyncio.get_running_loop()
    started = loop.time()
    try:
        await asyncio.wait_for(client._drain(), 2.0)
    finally:
        await client._close()
        server.close()
        await server.wait_closed()
    assert loop.time() - started < 1.0


@pytest.mark.parametrize("bad", ["", "12a456", "0" * 17, "\u0661\u0662\u0663", "12 34"])
@pytest.mark.parametrize("which", ["technician_code", "remote_code"])
def test_invalid_codes_are_refused_before_any_connection(bad, which):
    technician = bad if which == "technician_code" else "000000"
    remote = bad if which == "remote_code" else "111111"
    with pytest.raises(ValueError, match="panel code") as caught:
        AmicaClient("192.0.2.1", 5000, technician, remote)
    assert bad not in str(caught.value) or bad == ""
