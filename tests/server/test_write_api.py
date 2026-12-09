import pytest
from server_helpers import (
    CLIENT_OPTIONS,
    finished,
    free_port,
    read_snapshot,
    set_value,
    wait_for_session,
)

from open_amica_prog.image import IMAGE_SIZE
from open_amica_prog.protocol import AmicaClient
from open_amica_prog.server import create_app
from open_amica_prog.server.app import MANAGER
from open_amica_prog.simulator import ALWAYS, Faults


async def json_of(resp, status=200):
    assert resp.status == status, await resp.text()
    return await resp.json()


async def two_snapshots(api, panel, *, siren_off=True):
    """Read the panel twice: the first snapshot has zone 1 siren on, the second has it off."""
    set_value(panel, "zones", "siren", True)
    first = await read_snapshot(api)
    set_value(panel, "zones", "siren", not siren_off)
    second = await read_snapshot(api)
    return first, second


def start(api, base, target, **extra):
    return api.post(
        "/api/restore", json={"base": base, "target": target, "confirmed": True, **extra}
    )


async def test_plan_previews_the_segments_the_changes_and_the_danger(api, panel):
    on, off = await two_snapshots(api, panel)
    body = await json_of(await api.post("/api/plan", json={"base": on, "target": off}))
    assert (body["base"], body["target"]) == (on, off)
    assert body["nothing_to_write"] is False
    assert body["sections"] == ["zones"]
    assert [s["key"] for s in body["segments"]] == ["zones", "zone_ex", "sensor_bus", "zone_aux"]
    assert body["bytes"] == 5679 + 1 + 256 + 398
    assert body["blocks"] > 0
    assert body["danger"] == ["zone_siren_off"]
    assert body["not_written"] == []
    assert body["identical"] is False
    assert [(c["table"], c["param"], c["old"], c["new"]) for c in body["changes"]] == [
        ("zones", "siren", True, False)
    ]
    assert "token" not in body
    assert panel.connections == 2


async def test_plan_of_equal_snapshots_has_nothing_to_write(api, panel):
    snapshot = await read_snapshot(api)
    body = await json_of(await api.post("/api/plan", json={"base": snapshot, "target": snapshot}))
    assert body["nothing_to_write"] is True
    assert body["segments"] == []


async def test_plan_lists_the_bytes_below_394_as_not_written(api, panel):
    first = await read_snapshot(api)
    panel.image[100] ^= 0xFF
    second = await read_snapshot(api)
    body = await json_of(await api.post("/api/plan", json={"base": first, "target": second}))
    assert body["segments"] == []
    assert body["not_written"] == [{"address": 100, "length": 1}]


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        ({}, 400, "bad_request"),
        ({"base": 1, "target": "x"}, 400, "bad_request"),
        ({"base": "00000000", "target": "00000001"}, 404, "snapshot_not_found"),
    ],
)
async def test_plan_rejects_bad_input(api, body, status, code):
    resp = await api.post("/api/plan", json=body)
    assert (await json_of(resp, status))["error"]["code"] == code


async def test_restore_needs_the_confirmation(api, panel):
    on, off = await two_snapshots(api, panel)
    connections = panel.connections
    for extra in ({"confirmed": False}, {"confirmed": "yes"}, {"confirmed": None}):
        resp = await api.post("/api/restore", json={"base": off, "target": on, **extra})
        assert (await json_of(resp, 400))["error"]["code"] == "confirmation_required"
    resp = await api.post("/api/restore", json={"base": off, "target": on})
    assert (await json_of(resp, 400))["error"]["code"] == "confirmation_required"
    assert panel.connections == connections


async def test_restore_writes_the_target_in_two_sessions(api, panel):
    on, off = await two_snapshots(api, panel)
    connections = panel.connections
    resp = await json_of(await start(api, off, on), 202)
    assert resp["operation"]["kind"] == "restore"
    assert [s["id"] for s in resp["operation"]["steps"]] == [
        "connection",
        "read",
        "write",
        "close",
    ]
    op = await finished(api)
    assert op["state"] == "done", op
    assert all(s["state"] == "done" for s in op["steps"])
    result = op["result"]
    assert (result["state"], result["verified"], result["end"]) == ("written", False, "acked")
    assert (result["base"], result["target"]) == (off, on)
    assert [s["key"] for s in result["segments"]] == ["zones", "zone_ex", "sensor_bus", "zone_aux"]
    assert {s["status"] for s in result["segments"]} == {"written"}
    assert panel.connections == connections + 2
    assert panel.programming_ended
    assert bytes(panel.image[:IMAGE_SIZE]) == await _snapshot_bytes(api, on)
    snapshots = (await json_of(await api.get("/api/snapshots")))["snapshots"]
    backup = next(s for s in snapshots if s["id"] == result["backup"])
    assert backup["kind"] == "automatic"
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session == {"state": "closed", "busy": None, "error": None}
    await panel.wait_idle()


async def _snapshot_bytes(api, snapshot_id):
    blob = await (await api.get(f"/api/snapshots/{snapshot_id}/export")).read()
    from open_amica_prog.image import ProgrammingImage

    return ProgrammingImage.from_bytes(blob).data


async def test_restore_with_verify_after_write_reads_back_in_a_third_session(make_api, panel):
    api = await make_api(verify_after_write=True)
    on, off = await two_snapshots(api, panel)
    connections = panel.connections
    resp = await json_of(await start(api, off, on), 202)
    assert [s["id"] for s in resp["operation"]["steps"]] == [
        "connection",
        "read",
        "write",
        "readback",
        "close",
    ]
    op = await finished(api)
    assert op["state"] == "done"
    assert (op["result"]["state"], op["result"]["verified"]) == ("written", True)
    assert panel.connections == connections + 3


async def test_a_restore_of_an_unknown_snapshot_is_404(api, panel):
    snapshot = await read_snapshot(api)
    resp = await start(api, snapshot, "00000000")
    assert (await json_of(resp, 404))["error"]["code"] == "snapshot_not_found"


async def test_a_restore_while_an_operation_runs_is_409(make_api, panel):
    api = await make_api(busy_interval=30.0)
    on, off = await two_snapshots(api, panel)
    panel.faults.busy = ALWAYS
    await api.post("/api/read")
    resp = await start(api, off, on)
    assert (await json_of(resp, 409))["error"]["code"] == "operation_running"
    await api.post("/api/operation/cancel")


async def test_restore_of_equal_snapshots_is_refused_without_a_session(api, panel):
    snapshot = await read_snapshot(api)
    connections = panel.connections
    await json_of(await start(api, snapshot, snapshot), 202)
    op = await finished(api)
    assert op["state"] == "failed"
    assert op["error"]["code"] == "nothing_to_write"
    assert op["result"]["state"] == "refused"
    assert panel.connections == connections


async def test_busy_panel_ends_in_the_busy_state_with_nothing_written(api, panel):
    on, off = await two_snapshots(api, panel)
    panel.faults = Faults(busy=ALWAYS)
    await start(api, off, on)
    op = await finished(api)
    assert op["state"] == "failed"
    assert op["error"]["code"] == "busy"
    assert op["result"]["state"] == "busy"
    assert op["result"]["backup"] is None
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session["state"] == "busy"
    assert panel.write_log == []


async def test_refused_codes_end_in_the_refused_state(make_api, panel):
    api = await make_api(technician_code="999999")
    on, off = await two_snapshots(await make_api(), panel)
    await start(api, off, on)
    op = await finished(api)
    assert op["error"]["code"] == "technician_code_refused"
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "refused"
    assert panel.write_log == []


async def test_an_unreachable_panel_ends_in_the_unreachable_state(make_api, panel):
    on, off = await two_snapshots(await make_api(), panel)
    api = await make_api(port=free_port())
    await start(api, off, on)  # both apps share the data dir, so they share the snapshots
    op = await finished(api)
    assert op["state"] == "failed"
    assert op["result"]["state"] == "unreachable"
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "unreachable"


def _clients(settings, panel, hooks):
    """A make_client that counts the sessions and runs `hooks[n]` before the n-th one (1-based)."""
    calls = [0]

    def make_client() -> AmicaClient:
        calls[0] += 1
        if hook := hooks.get(calls[0]):
            hook()
        return AmicaClient(
            panel.host, panel.port, "000000", "111111", busy_attempts=1, **CLIENT_OPTIONS
        )

    return make_client


async def prepared(aiohttp_client, settings, panel, hooks=None, **overrides):
    """An app on a data dir that holds two snapshots, with hooks for the sessions of the write."""
    import dataclasses

    settings = dataclasses.replace(settings, **overrides)
    api = await aiohttp_client(create_app(settings))
    on, off = await two_snapshots(api, panel)
    await panel.wait_idle()
    api.app[MANAGER]._make_client = _clients(settings, panel, hooks or {})
    return api, on, off


async def test_an_interrupted_write_ends_in_the_write_interrupted_state(
    aiohttp_client, settings, panel
):
    api, on, off = await prepared(aiohttp_client, settings, panel)
    panel.faults = Faults(drop_after_writes=2)
    await start(api, off, on)
    op = await finished(api)
    assert op["state"] == "failed"
    result = op["result"]
    assert (result["state"], result["reason"]) == ("write_interrupted", "failed_at_write")
    assert result["end"] == "not_sent"
    assert result["backup"]
    assert [s["status"] for s in result["segments"]] == [
        "partial",
        "not_written",
        "not_written",
        "not_written",
    ]
    assert result["segments"][0]["acked_bytes"] == 2 * 230
    assert result["segments"][0]["in_doubt"]["address"] == 402 + 2 * 230
    session = (await json_of(await api.get("/api/status")))["session"]
    assert (session["state"], session["error"]["code"]) == ("write_interrupted", "failed_at_write")


async def test_a_busy_panel_before_the_write_session_writes_nothing(
    aiohttp_client, settings, panel
):
    hooks = {2: lambda: setattr(panel, "faults", Faults(busy=ALWAYS))}
    api, on, off = await prepared(aiohttp_client, settings, panel, hooks, busy_attempts=2)
    await start(api, off, on)
    op = await finished(api)
    assert op["result"]["state"] == "busy"
    assert op["result"]["backup"]
    assert panel.write_log == []


async def test_a_read_back_that_cannot_start_is_written_not_verified(
    aiohttp_client, settings, panel
):
    hooks = {3: lambda: setattr(panel, "faults", Faults(busy=ALWAYS))}
    api, on, off = await prepared(
        aiohttp_client, settings, panel, hooks, verify_after_write=True, busy_attempts=2
    )
    await start(api, off, on)
    op = await finished(api)
    assert op["state"] == "failed"
    result = op["result"]
    assert (result["state"], result["end"]) == ("written_not_verified", "acked")
    assert {s["status"] for s in result["segments"]} == {"written"}
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session["state"] == "written_not_verified"


async def test_a_different_read_back_ends_in_the_readback_different_state(
    aiohttp_client, settings, panel
):
    hooks = {3: lambda: panel.image.__setitem__(1000, panel.image[1000] ^ 0x01)}
    api, on, off = await prepared(aiohttp_client, settings, panel, hooks, verify_after_write=True)
    await start(api, off, on)
    op = await finished(api)
    result = op["result"]
    assert result["state"] == "readback_different"
    assert result["verified"] is False
    assert result["readback"]["ranges"] == [{"address": 1000, "length": 1}]
    assert result["end"] == "acked"
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "readback_different"


async def test_cancel_before_the_write_session_ends_cancelled(aiohttp_client, settings, panel):
    holder = []
    hooks = {2: lambda: holder[0].app[MANAGER].running.cancel_event.set()}
    api, on, off = await prepared(aiohttp_client, settings, panel, hooks)
    holder.append(api)
    await start(api, off, on)
    op = await finished(api)
    assert op["state"] == "cancelled"
    assert panel.write_log == []
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "closed"


async def test_cancel_during_a_busy_wait_of_a_write_ends_cancelled(make_api, panel):
    api = await make_api(busy_interval=30.0)
    on, off = await two_snapshots(api, panel)
    panel.faults = Faults(busy=ALWAYS)
    await start(api, off, on)
    await wait_for_session(api, "busy")
    body = await json_of(await api.post("/api/operation/cancel"))
    assert body["operation"]["state"] == "cancelled"
    assert panel.write_log == []
