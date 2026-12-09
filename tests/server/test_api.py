import asyncio
import secrets

from aiohttp import web
from server_helpers import (
    INDEX,
    finished,
    free_port,
    other_choice,
    read_snapshot,
    set_code,
    set_value,
    wait_for_session,
)

from open_amica_prog.image import IMAGE_SIZE, ProgrammingImage
from open_amica_prog.sections import TABLES
from open_amica_prog.server import create_app
from open_amica_prog.server.app import MANAGER, _peer_allowed
from open_amica_prog.simulator import ALWAYS, PanelSimulator

MASK = "******"


async def json_of(resp, status=200):
    assert resp.status == status, await resp.text()
    return await resp.json()


async def test_status_of_a_fresh_server(api):
    body = await json_of(await api.get("/api/status"))
    assert body["configured"] is True
    assert body["session"] == {"state": "closed", "busy": None, "error": None}
    assert body["operation"] is None
    assert body["write_lock"] == {"locked": True, "expires_at": None, "expires_in": None}
    assert body["last_snapshot"] is None
    assert (await json_of(await api.get("/api/operation"))) == {"operation": None}


async def test_settings_mask_the_codes_unless_asked(api):
    body = await json_of(await api.get("/api/settings"))
    assert body["host"] == "127.0.0.1"
    assert body["port"] > 0
    assert (body["technician_code"], body["remote_code"]) == (MASK, MASK)
    shown = await json_of(await api.get("/api/settings?show=codes"))
    assert (shown["technician_code"], shown["remote_code"]) == ("000000", "111111")


async def test_connection_test_identifies_the_panel(api, panel):
    started = await json_of(await api.post("/api/connection/test"), 202)
    assert started["operation"]["kind"] == "test"
    assert [s["id"] for s in started["operation"]["steps"]] == ["connection", "close"]
    op = await finished(api)
    assert op["state"] == "done"
    assert op["result"]["device"] == {
        "model": "Amica 64 GSM",
        "firmware": "6.8",
        "hardware": "1.0",
        "web_version": 1,
    }
    await panel.wait_idle()


async def test_read_stores_a_manual_snapshot_and_closes_the_session(api, panel):
    resp = await json_of(await api.post("/api/read", json={"note": "first"}), 202)
    assert resp["operation"]["kind"] == "read"
    assert [s["id"] for s in resp["operation"]["steps"]] == ["connection", "read", "close"]
    op = await finished(api)
    assert op["state"] == "done"
    assert op["error"] is None
    assert all(s["state"] == "done" for s in op["steps"])
    assert op["step"] is None
    assert op["blocks"] == {"done": 92, "total": 92}
    snapshot = op["result"]["snapshot"]
    assert (snapshot["kind"], snapshot["note"], snapshot["firmware"]) == ("manual", "first", "6.8")
    await panel.wait_idle()

    status = await json_of(await api.get("/api/status"))
    assert status["session"]["state"] == "closed"
    assert status["operation"] is None
    assert status["last_snapshot"]["id"] == snapshot["id"]

    blob = await (await api.get(f"/api/snapshots/{snapshot['id']}/export")).read()
    assert ProgrammingImage.from_bytes(blob).data == bytes(panel.image[:IMAGE_SIZE])


async def test_read_progress_only_grows(api):
    await api.post("/api/read")
    op = api.app[MANAGER].last
    counts = []
    while not op.finished.is_set():
        body = (await json_of(await api.get("/api/status")))["operation"]
        if body:
            assert body["state"] == "running"
            counts.append(body["blocks"]["done"])
        await asyncio.sleep(0)
    assert counts == sorted(counts)
    assert (await finished(api))["blocks"] == {"done": 92, "total": 92}


async def test_verify_returns_the_diff_and_stores_nothing(api, panel):
    snapshot_id = await read_snapshot(api)
    clean = await json_of(await api.post("/api/verify", json={"snapshot": snapshot_id}), 202)
    assert clean["operation"]["kind"] == "verify"
    op = await finished(api)
    assert op["state"] == "done"
    assert op["result"]["identical"] is True
    assert op["result"]["snapshot"] == snapshot_id

    new_type = other_choice(panel, "zones", "zone_type")
    await api.post("/api/verify", json={"snapshot": snapshot_id})
    result = (await finished(api))["result"]
    assert result["identical"] is False
    (change,) = [c for c in result["changes"] if c["param"] == "zone_type"]
    assert change["new"] == new_type
    assert change["danger"] == ["zone_type_changed"]
    listed = await json_of(await api.get("/api/snapshots"))
    assert [s["id"] for s in listed["snapshots"]] == [snapshot_id]


async def test_verify_of_an_unknown_snapshot_is_404(api):
    body = await json_of(await api.post("/api/verify", json={"snapshot": "deadbeef"}), 404)
    assert body["error"]["code"] == "snapshot_not_found"
    assert (await api.post("/api/verify", json={})).status == 400
    assert (await api.post("/api/verify", data="nope")).status == 400


async def test_busy_panel_is_retried_with_a_countdown(make_api, panel):
    api = await make_api(busy_interval=0.3)
    panel.faults.busy = 1
    await api.post("/api/read")
    state = None
    async with asyncio.timeout(5):
        while True:
            status = await json_of(await api.get("/api/status"))
            if status["session"]["state"] == "busy" and status["session"]["busy"]:
                state = status
                if state["session"]["busy"]["next_retry_in"]:
                    break
            await asyncio.sleep(0.01)
    busy = state["session"]["busy"]
    assert (busy["attempt"], busy["attempts"]) == (1, 3)
    assert 0 < busy["next_retry_in"] <= 0.3
    assert busy["next_retry_at"]
    assert state["operation"]["step"] == "connection"
    assert (await finished(api))["state"] == "done"
    assert panel.connections == 2
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "closed"


async def test_busy_after_every_attempt_stops_and_says_so(api, panel):
    panel.faults.busy = ALWAYS
    await api.post("/api/read")
    op = await finished(api)
    assert op["state"] == "failed"
    assert op["error"]["code"] == "busy"
    assert op["steps"][0]["state"] == "failed"
    assert panel.connections == 3
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session["state"] == "busy"
    assert session["error"]["code"] == "busy"
    assert (session["busy"]["attempt"], session["busy"]["attempts"]) == (3, 3)
    assert session["busy"]["next_retry_in"] is None


async def test_technician_code_refused_stops_without_a_retry(make_api, panel):
    api = await make_api(technician_code="999999")
    await api.post("/api/read")
    op = await finished(api)
    assert op["state"] == "failed"
    assert op["error"]["code"] == "technician_code_refused"
    assert panel.connections == 1
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session["state"] == "refused"
    assert session["error"]["code"] == "technician_code_refused"
    assert "999999" not in str(session)


async def test_remote_code_refused(api, panel):
    panel.faults.reject_remote_code = True
    await json_of(await api.post("/api/connection/test"), 202)
    op = await finished(api)
    assert op["state"] == "failed"
    assert op["error"]["code"] == "remote_code_refused"
    assert op["result"] is None
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "refused"


async def test_panel_not_reachable(make_api):
    api = await make_api(port=free_port())
    await json_of(await api.post("/api/connection/test"), 202)
    op = await finished(api)
    assert op["error"]["code"] == "connection_failed"
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session["state"] == "unreachable"
    ok = await make_api()
    await json_of(await ok.post("/api/connection/test"), 202)
    assert (await finished(ok))["state"] == "done"


async def test_failure_state_clears_when_the_next_operation_starts(api, panel):
    panel.faults.reject_technician_code = True
    await api.post("/api/connection/test")
    await finished(api)
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session["state"] == "refused"
    panel.faults.reject_technician_code = False
    await api.post("/api/read")
    session = (await json_of(await api.get("/api/status")))["session"]
    assert session == {"state": "open", "busy": None, "error": None}
    assert (await finished(api))["state"] == "done"


async def test_unsupported_firmware_is_an_error_state(make_api, settings):
    async with PanelSimulator(firmware_id=67) as other:
        api = await make_api(host=other.host, port=other.port)
        await api.post("/api/read")
        op = await finished(api)
    assert op["error"]["code"] == "unsupported_version"
    assert (await json_of(await api.get("/api/status")))["session"]["state"] == "error"


async def test_not_configured_refuses_every_panel_operation(make_api, panel):
    api = await make_api(host="", technician_code="")
    status = await json_of(await api.get("/api/status"))
    assert status["configured"] is False
    assert status["session"]["state"] == "closed"
    settings = await json_of(await api.get("/api/settings"))
    assert settings["configured"] is False
    assert settings["technician_code"] == ""
    for path, body in (
        ("/api/connection/test", None),
        ("/api/read", {}),
        ("/api/verify", {"snapshot": "deadbeef"}),
    ):
        resp = await api.post(path, json=body)
        assert (await json_of(resp, 409))["error"]["code"] == "not_configured"
    assert panel.connections == 0


async def test_an_invalid_code_is_a_config_error_without_a_connection(make_api, panel):
    api = await make_api(technician_code="12ab")
    await api.post("/api/read")
    op = await finished(api)
    assert op["error"]["code"] == "invalid_config"
    assert "12ab" not in op["error"]["message"]
    assert panel.connections == 0


async def test_cancel_during_the_busy_wait_closes_the_session(make_api, panel):
    api = await make_api(busy_interval=30.0)
    panel.faults.busy = ALWAYS
    await api.post("/api/read")
    await wait_for_session(api, "busy")
    body = await json_of(await api.post("/api/operation/cancel"))
    assert body["operation"]["state"] == "cancelled"
    assert body["operation"]["error"] is None
    assert body["operation"]["steps"][0]["state"] == "cancelled"
    status = await json_of(await api.get("/api/status"))
    assert status["session"] == {"state": "closed", "busy": None, "error": None}
    assert status["operation"] is None
    await panel.wait_idle()
    assert (await json_of(await api.get("/api/snapshots")))["snapshots"] == []


async def test_cancel_without_an_operation_is_409(api):
    body = await json_of(await api.post("/api/operation/cancel"), 409)
    assert body["error"]["code"] == "no_operation"


async def test_a_second_operation_while_one_runs_is_409(make_api, panel):
    api = await make_api(busy_interval=30.0)
    snapshot_id = await read_snapshot(api)
    panel.faults.busy = ALWAYS
    await api.post("/api/read")
    for path, body in (
        ("/api/read", {}),
        ("/api/connection/test", None),
        ("/api/verify", {"snapshot": snapshot_id}),
    ):
        resp = await api.post(path, json=body)
        assert (await json_of(resp, 409))["error"]["code"] == "operation_running"
    await api.post("/api/operation/cancel")


async def test_snapshot_crud(api, panel):
    snapshot_id = await read_snapshot(api, "base")
    listed = await json_of(await api.get("/api/snapshots"))
    assert listed["problems"] == []
    assert listed["snapshots"][0]["id"] == snapshot_id
    assert "format" not in listed["snapshots"][0]

    one = await json_of(await api.get(f"/api/snapshots/{snapshot_id}"))
    assert one["note"] == "base"

    patched = await json_of(await api.patch(f"/api/snapshots/{snapshot_id}", json={"note": "x"}))
    assert patched["note"] == "x"
    assert (await api.patch(f"/api/snapshots/{snapshot_id}", json={})).status == 400
    assert (
        await api.patch(f"/api/snapshots/{snapshot_id}", json={"note": "n" * 1001})
    ).status == 400
    assert (await api.patch("/api/snapshots/deadbeef", json={"note": "x"})).status == 404

    assert (await api.delete(f"/api/snapshots/{snapshot_id}")).status == 204
    assert (await api.get(f"/api/snapshots/{snapshot_id}")).status == 404
    assert (await api.delete(f"/api/snapshots/{snapshot_id}")).status == 404
    assert (await api.get("/api/snapshots/not-an-id")).status == 404


async def test_export_is_an_attachment_that_warns_about_codes_and_imports_back(api, panel):
    snapshot_id = await read_snapshot(api)
    resp = await api.get(f"/api/snapshots/{snapshot_id}/export")
    assert resp.status == 200
    assert resp.headers["Content-Disposition"].startswith("attachment;")
    assert resp.headers["Content-Disposition"].endswith(
        f'open-amica-prog-{snapshot_id}-contains-codes.oapimg"'
    )
    assert resp.headers["Cache-Control"] == "no-store"
    assert resp.headers["X-Oap-Contains-Codes"] == "true"
    blob = await resp.read()
    imported = await json_of(await api.post("/api/snapshots/import?note=copy", data=blob), 201)
    assert imported["id"] != snapshot_id
    assert (imported["kind"], imported["note"]) == ("manual", "copy")
    assert (
        imported["sha256"]
        == (await json_of(await api.get(f"/api/snapshots/{snapshot_id}")))["sha256"]
    )


async def test_import_refuses_a_file_that_is_not_an_image(api):
    body = await json_of(await api.post("/api/snapshots/import", data=b"not an image"), 400)
    assert body["error"]["code"] == "invalid_image"
    assert (await json_of(await api.get("/api/snapshots")))["snapshots"] == []


async def test_values_decode_every_table_and_mask_the_codes(api, panel):
    code = set_code(panel, "technician_code", "123456")
    set_value(panel, "zones", "areas", frozenset({1, 3}))
    snapshot_id = await read_snapshot(api)

    body = await json_of(await api.get(f"/api/snapshots/{snapshot_id}/values"))
    assert body["snapshot"]["id"] == snapshot_id
    assert set(body["tables"]) == {t.key for t in TABLES}
    zones = body["tables"]["zones"]
    count = next(t.count for t in TABLES if t.key == "zones")
    assert len(zones["rows"]) == len(zones["inactive"]) == count
    assert zones["rows"][0]["areas"] == [1, 3]
    assert body["tables"]["technician_code"]["rows"][0]["code"] == MASK

    shown = await json_of(await api.get(f"/api/snapshots/{snapshot_id}/values?show=codes"))
    assert shown["tables"]["technician_code"]["rows"][0]["code"] == code
    assert code not in str(body["tables"]["technician_code"])


async def test_an_empty_code_is_not_masked(api, panel):
    set_code(panel, "user_codes", "123456", index=0)
    set_value(panel, "user_codes", "code", "", index=1)
    snapshot_id = await read_snapshot(api)
    rows = (await json_of(await api.get(f"/api/snapshots/{snapshot_id}/values")))["tables"][
        "user_codes"
    ]["rows"]
    assert (rows[0]["code"], rows[1]["code"]) == (MASK, "")


async def test_diff_between_snapshots_with_danger_ids_masking_and_unmodelled(api, panel):
    old_code = set_code(panel, "technician_code", "123456")
    before = await read_snapshot(api)
    other_choice(panel, "zones", "zone_type", index=2)
    new_code = set_code(panel, "technician_code", "654321")
    panel.image[0] ^= 0xFF
    after = await read_snapshot(api)

    body = await json_of(await api.get(f"/api/diff?from={before}&to={after}"))
    assert (body["from"], body["to"], body["identical"]) == (before, after, False)
    by_param = {(c["table"], c["param"]): c for c in body["changes"]}
    zone = by_param[("zones", "zone_type")]
    assert (zone["index"], zone["danger"]) == (2, ["zone_type_changed"])
    code = by_param[("technician_code", "code")]
    assert (code["old"], code["new"], code["sensitive"]) == (MASK, MASK, True)
    assert code["danger"] == ["access_code_changed"]
    assert {"address": 0, "length": 1} in body["unmodelled"]
    assert old_code not in str(body["changes"])
    assert new_code not in str(body["changes"])

    shown = await json_of(await api.get(f"/api/diff?from={before}&to={after}&show=codes"))
    revealed = {(c["table"], c["param"]): c for c in shown["changes"]}[("technician_code", "code")]
    assert (revealed["old"], revealed["new"]) == (old_code, new_code)

    same = await json_of(await api.get(f"/api/diff?from={before}&to={before}"))
    assert same["identical"] is True
    assert same["changes"] == []


async def test_diff_needs_two_known_snapshots(api):
    assert (await api.get("/api/diff?from=deadbeef")).status == 400
    assert (await api.get("/api/diff?from=deadbeef&to=cafebabe")).status == 404


async def test_schema(api):
    resp = await api.get("/api/schema")
    body = await json_of(resp)
    from open_amica_prog.image import SECTIONS

    assert [s["key"] for s in body["sections"]] == [s.key for s in SECTIONS]
    assert sum(len(s["tables"]) for s in body["sections"]) == len(TABLES)
    assert "zone_type_changed" in body["danger_rules"]
    zones = next(t for s in body["sections"] for t in s["tables"] if t["key"] == "zones")
    assert zones["count"] == next(t.count for t in TABLES if t.key == "zones")
    zone_type = next(p for p in zones["params"] if p["key"] == "zone_type")
    assert zone_type["kind"] == "enum"
    assert {"raw": 0, "label_it": "Istantanea"}.items() <= zone_type["choices"][0].items()
    assert zone_type["help"]["it"]["what"]
    assert zone_type["help"]["en"]["what"]
    assert zone_type["help"]["unverified"] is False
    params = [p for s in body["sections"] for t in s["tables"] for p in t["params"]]
    assert any(p["conditional"] for p in params)
    assert any(p["sensitive"] for p in params)
    assert any(p["advanced"] for p in params)
    assert any(p["range"] for p in params)
    assert any(p["help"] and p["help"]["unverified"] for p in params)
    assert len(body["danger_rules"]) == len(set(body["danger_rules"]))
    assert resp.headers["Content-Encoding"] in {"gzip", "deflate"}
    assert await (await api.get("/api/schema")).json() == body


async def test_write_lock_state_machine(aiohttp_client, settings):
    now = [1000.0]
    api = await aiohttp_client(create_app(settings, clock=lambda: now[0]))

    async def lock_state():
        return (await json_of(await api.get("/api/status")))["write_lock"]

    assert (await lock_state())["locked"] is True
    opened = await json_of(await api.post("/api/write-lock", json={"unlocked": True}))
    assert opened["locked"] is False
    assert opened["expires_in"] == 600.0
    assert opened["expires_at"]
    now[0] += 599
    assert (await lock_state())["locked"] is False
    now[0] += 2
    assert await lock_state() == {"locked": True, "expires_at": None, "expires_in": None}

    await api.post("/api/write-lock", json={"unlocked": True})
    closed = await json_of(await api.post("/api/write-lock", json={"unlocked": False}))
    assert closed == {"locked": True, "expires_at": None, "expires_in": None}
    for bad in ({}, {"unlocked": "yes"}, {"unlocked": 1}, []):
        assert (await api.post("/api/write-lock", json=bad)).status == 400


def test_peer_filter():
    allowed = ("172.30.32.2", "127.0.0.1", "::1")
    assert _peer_allowed("172.30.32.2", allowed)
    assert _peer_allowed("::ffff:172.30.32.2", allowed)
    assert _peer_allowed("127.0.0.1", allowed)
    assert _peer_allowed("::1", allowed)
    assert not _peer_allowed("172.30.32.3", allowed)
    assert not _peer_allowed("10.0.0.5", allowed)
    assert not _peer_allowed(None, allowed)
    assert not _peer_allowed("not an address", allowed)


async def test_a_client_that_is_not_the_ingress_gets_403(make_api):
    api = await make_api(allowed_peers=("172.30.32.2",))
    for method, path in (
        ("GET", "/api/status"),
        ("GET", "/api/snapshots"),
        ("POST", "/api/read"),
        ("GET", "/"),
        ("GET", "/_app/immutable/app.js"),
    ):
        resp = await api.request(method, path)
        assert resp.status == 403, path
        assert (await resp.json())["error"]["code"] == "forbidden"
    forwarded = await api.get("/api/status", headers={"X-Forwarded-For": "172.30.32.2"})
    assert forwarded.status == 403


async def test_frontend_index_and_assets(api, web_dir):
    index = await api.get("/")
    assert index.status == 200
    assert await index.text() == INDEX
    assert index.headers["Content-Type"].startswith("text/html")
    assert index.headers["Cache-Control"] == "no-cache"

    asset = await api.get("/_app/immutable/app.js")
    assert asset.status == 200
    assert await asset.text() == "console.log('app')"
    assert "javascript" in asset.headers["Content-Type"]
    assert "immutable" in asset.headers["Cache-Control"]


async def test_unknown_routes_fall_back_to_index_but_not_api_or_files(api):
    assert await (await api.get("/backup/zone")).text() == INDEX
    missing_api = await api.get("/api/nothing")
    assert missing_api.status == 404
    assert (await missing_api.json())["error"]["code"] == "not_found"
    assert (await api.get("/_app/immutable/missing.js")).status == 404
    wrong_method = await api.post("/api/status")
    assert wrong_method.status == 405
    assert "error" in await wrong_method.json()


async def test_frontend_does_not_leave_the_build_dir(api):
    for path in ("/..%2Fsecret.txt", "/%2e%2e/secret.txt", "/_app/../../secret.txt"):
        resp = await api.get(path)
        assert "outside the build" not in await resp.text(), path


async def test_missing_build_is_a_clear_404(make_api, tmp_path):
    api = await make_api(web_dir=tmp_path / "absent")
    resp = await api.get("/")
    assert resp.status == 404
    assert (await resp.json())["error"]["code"] == "no_frontend"
    assert (await api.get("/api/status")).status == 200


async def test_ingress_prefix_is_stripped_before_the_app(aiohttp_client, api):
    prefix = f"/api/hassio_ingress/{secrets.token_urlsafe(24)}"

    async def proxy(request: web.Request) -> web.Response:
        url = api.make_url("/" + request.match_info["tail"])
        async with api.session.request(
            request.method, url, params=request.query, headers={"X-Ingress-Path": prefix}
        ) as upstream:
            return web.Response(
                body=await upstream.read(),
                status=upstream.status,
                headers={"Content-Type": upstream.headers["Content-Type"]},
            )

    front = web.Application()
    front.router.add_route("*", prefix + "/{tail:.*}", proxy)
    client = await aiohttp_client(front)

    assert (await json_of(await client.get(prefix + "/api/status")))["configured"] is True
    assert await (await client.get(prefix + "/")).text() == INDEX
    assert (
        await (await client.get(prefix + "/_app/immutable/app.js")).text() == "console.log('app')"
    )
    assert (await client.get("/api/status")).status == 404


async def test_error_bodies_have_one_shape(api):
    for resp in (await api.get("/api/nothing"), await api.post("/api/write-lock", data="x")):
        body = await resp.json()
        assert set(body) == {"error"}
        assert set(body["error"]) == {"code", "message"}
