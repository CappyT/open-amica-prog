"""Read loop, client and simulator together, and the read-only command line."""

import logging

import pytest

from open_amica_prog import cli
from open_amica_prog.image import IMAGE_SIZE, SECTIONS, ProgrammingImage, ReadError, read_image
from open_amica_prog.simulator import ALWAYS, Faults, PanelSimulator

OP_EXTENDED = 0x80


async def test_full_read_matches_the_simulator_image(panel, make_client):
    async with make_client() as session:
        image = await read_image(session)
    assert image.data == bytes(panel.image[:IMAGE_SIZE])
    assert (image.firmware, image.hardware, image.web_version) == ("6.8", "1.0", 1)
    assert panel.opcodes.count(0x10) == 0


async def test_selected_section_reads_only_its_ranges(panel, make_client):
    zones = next(s for s in SECTIONS if s.key == "zones")
    async with make_client() as session:
        image = await read_image(session, ["zones"])
    assert image.sections == ("zones",)
    span = slice(zones.address, zones.address + zones.length)
    assert image.data[span] == bytes(panel.image[span])


async def test_read_without_header_sends_only_the_identification(panel, make_client):
    async with make_client() as session:
        await read_image(session, ["zones"])
    assert panel.opcodes.count(OP_EXTENDED) == 1


async def test_read_with_header_sends_it_once_before_the_reads(panel, make_client):
    async with make_client() as session:
        image = await read_image(session, ["zones"], send_header=True)
    zones = next(s for s in SECTIONS if s.key == "zones")
    assert image.data[zones.address : zones.address + zones.length] == bytes(
        panel.image[zones.address : zones.address + zones.length]
    )
    assert panel.opcodes.count(OP_EXTENDED) == 2
    first_read = panel.opcodes.index(0x30)
    assert panel.opcodes[:first_read].count(OP_EXTENDED) == 2


async def test_read_with_header_needs_a_session_that_can_send_it():
    class Bare:
        async def identify(self):
            raise AssertionError("must fail before any command")

        async def read_memory(self, address: int, length: int) -> bytes:
            raise AssertionError("must fail before any command")

    with pytest.raises(ReadError, match="programming header"):
        await read_image(Bare(), send_header=True)


async def test_cli_identify(panel, monkeypatch, capsys, fast_client):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    argv = ["--host", panel.host, "--port", str(panel.port), "identify"]
    assert await cli.run(argv, **fast_client) == 0
    assert "model=Amica 64 GSM firmware=6.8" in capsys.readouterr().out


async def test_cli_read_saves_a_loadable_image(panel, monkeypatch, tmp_path, fast_client):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    out = tmp_path / "panel.oapimg"
    argv = ["--host", panel.host, "--port", str(panel.port), "read", "--out", str(out)]
    assert await cli.run(argv, **fast_client) == 0
    assert ProgrammingImage.load(out).data == bytes(panel.image[:IMAGE_SIZE])


async def test_cli_wrong_code_exits_1(panel, monkeypatch, capsys, fast_client):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "999999")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    argv = ["--host", panel.host, "--port", str(panel.port), "identify"]
    assert await cli.run(argv, **fast_client) == 1
    assert "TechnicianCodeRefusedError" in capsys.readouterr().err


async def test_cli_needs_the_codes(monkeypatch):
    monkeypatch.delenv(cli.TECHNICIAN_CODE_ENV, raising=False)
    monkeypatch.delenv(cli.REMOTE_CODE_ENV, raising=False)
    assert await cli.run(["--host", "192.0.2.1", "identify"]) == 2


async def test_cli_read_with_header_flag(panel, monkeypatch, tmp_path, fast_client):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    out = tmp_path / "panel.oapimg"
    argv = ["--host", panel.host, "--port", str(panel.port)]
    assert await cli.run([*argv, "read", "--header", "--out", str(out)], **fast_client) == 0
    assert panel.opcodes.count(OP_EXTENDED) == 2
    assert ProgrammingImage.load(out).data == bytes(panel.image[:IMAGE_SIZE])


async def test_cli_trace_logs_byte0_and_size_on_stderr(panel, monkeypatch, capsys, fast_client):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    logger = logging.getLogger("open_amica_prog.protocol")
    handlers = list(logger.handlers)
    argv = ["--host", panel.host, "--port", str(panel.port), "--trace", "identify"]
    assert await cli.run(argv, **fast_client) == 0
    err = capsys.readouterr().err
    assert "reply byte0=0x31 received=49" in err
    assert "111111" not in err
    assert logger.handlers == handlers


async def test_cli_without_trace_logs_nothing(panel, monkeypatch, capsys, fast_client):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    argv = ["--host", panel.host, "--port", str(panel.port), "identify"]
    assert await cli.run(argv, **fast_client) == 0
    assert "byte0" not in capsys.readouterr().err


async def test_cli_reports_an_unsupported_firmware_without_a_traceback(
    monkeypatch, tmp_path, capsys, fast_client
):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    out = tmp_path / "panel.oapimg"
    async with PanelSimulator(firmware_id=67) as sim:
        argv = ["--host", sim.host, "--port", str(sim.port), "read", "--out", str(out)]
        assert await cli.run(argv, **fast_client) == 1
    err = capsys.readouterr().err
    assert err.startswith("UnsupportedVersionError: ")
    assert "Traceback" not in err
    assert not out.exists()


async def test_cli_reports_a_read_error_without_a_traceback(
    monkeypatch, tmp_path, capsys, fast_client
):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    out = tmp_path / "panel.oapimg"

    async def short_read(self, address, length):
        return b""

    monkeypatch.setattr("open_amica_prog.protocol.AmicaClient.read_memory", short_read)
    async with PanelSimulator() as sim:
        argv = ["--host", sim.host, "--port", str(sim.port), "read", "--out", str(out)]
        assert await cli.run(argv, **fast_client) == 1
    err = capsys.readouterr().err
    assert err.startswith("ReadError: ")
    assert "Traceback" not in err


async def test_cli_reports_a_protocol_error_after_the_retries(
    monkeypatch, tmp_path, capsys, fast_client
):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, "000000")
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    out = tmp_path / "panel.oapimg"
    faults = Faults(read_status=ALWAYS)
    async with PanelSimulator(faults=faults) as sim:
        argv = ["--host", sim.host, "--port", str(sim.port), "read", "--out", str(out)]
        assert await cli.run(argv, **fast_client) == 1
    assert "UnexpectedReplyError" in capsys.readouterr().err
    assert sim.opcodes.count(0x30) == 3


@pytest.mark.parametrize("bad", ["0" * 17, "12ab", "1 2"])
async def test_cli_refuses_an_invalid_code_before_it_connects(
    monkeypatch, capsys, bad, fast_client
):
    monkeypatch.setenv(cli.TECHNICIAN_CODE_ENV, bad)
    monkeypatch.setenv(cli.REMOTE_CODE_ENV, "111111")
    async with PanelSimulator() as sim:
        argv = ["--host", sim.host, "--port", str(sim.port), "identify"]
        assert await cli.run(argv, **fast_client) == 2
        assert sim.connections == 0
    err = capsys.readouterr().err
    assert "panel code" in err
    assert not bad or bad not in err
