"""Regressions of the review of the HTTP backend (issue 10)."""

import asyncio
import dataclasses
import json
import logging
import time

import aiohttp
import pytest
from aiohttp import web
from server_helpers import finished, read_snapshot, wait_for_session

from open_amica_prog.image import ProgrammingImage
from open_amica_prog.image.image import MAGIC
from open_amica_prog.server import Settings, create_app
from open_amica_prog.server.app import MANAGER, STORE
from open_amica_prog.simulator import ALWAYS


async def test_cancel_right_after_start_does_not_hang(api, panel):
    manager = api.app[MANAGER]
    op = manager.start_read()
    async with asyncio.timeout(1):
        await manager.cancel()
    assert op.state == "cancelled"
    assert manager.running is None
    assert manager.session_state == "closed"
    await api.post("/api/read")
    assert (await finished(api))["state"] == "done"


async def test_read_and_cancel_in_the_same_loop_turn_do_not_wedge_the_server(api):
    host, port = api.server.host, api.server.port
    streams = [await asyncio.open_connection(host, port) for _ in range(2)]
    for (_, writer), path in zip(streams, ("/api/read", "/api/operation/cancel"), strict=True):
        writer.write(f"POST {path} HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\n".encode())
    for _, writer in streams:
        await writer.drain()
    try:
        for reader, _ in streams:
            async with asyncio.timeout(5):
                assert (await reader.readline()).startswith(b"HTTP/1.1 ")
    finally:
        for _, writer in streams:
            writer.close()
    manager = api.app[MANAGER]
    async with asyncio.timeout(5):
        while manager.running is not None:  # noqa: ASYNC110
            await asyncio.sleep(0.01)
    resp = await api.post("/api/read")
    assert resp.status == 202


async def test_shutdown_cancels_the_operation_before_waiting_for_open_requests(settings, panel):
    panel.faults.busy = ALWAYS
    app = create_app(dataclasses.replace(settings, busy_interval=30.0))
    runner = web.AppRunner(app, shutdown_timeout=3.0)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    async with aiohttp.ClientSession() as session:
        # A request that stays open: the stream of an unfinished upload.
        stalled = await asyncio.open_connection("127.0.0.1", port)
        stalled[1].write(
            b"POST /api/snapshots/import HTTP/1.1\r\nHost: x\r\nContent-Length: 9\r\n\r\n"
        )
        await stalled[1].drain()
        await session.post(f"http://127.0.0.1:{port}/api/read")
        async with asyncio.timeout(5):
            while app[MANAGER].session_state != "busy":  # noqa: ASYNC110
                await asyncio.sleep(0.01)
        started = time.monotonic()
        cleanup = asyncio.create_task(runner.cleanup())
        try:
            async with asyncio.timeout(5):
                while app[MANAGER].running is not None:  # noqa: ASYNC110
                    await asyncio.sleep(0.01)
            assert time.monotonic() - started < 1.0
        finally:
            await cleanup
            stalled[1].close()


async def test_cancel_during_the_save_is_refused_and_the_store_matches(api, monkeypatch):
    store = api.app[STORE]
    real_add = store.add
    saving = asyncio.Event()
    loop = asyncio.get_running_loop()

    def slow_add(*args, **kwargs):
        loop.call_soon_threadsafe(saving.set)
        time.sleep(0.3)
        return real_add(*args, **kwargs)

    monkeypatch.setattr(store, "add", slow_add)
    await api.post("/api/read")
    async with asyncio.timeout(10):
        await saving.wait()
    status = (await (await api.get("/api/status")).json())["operation"]
    assert status["step"] is None
    assert [s["state"] for s in status["steps"]] == ["done", "done", "done"]
    cancelled = await (await api.post("/api/operation/cancel")).json()
    stored = (await (await api.get("/api/snapshots")).json())["snapshots"]
    assert cancelled["operation"]["state"] == "done"
    assert len(stored) == 1


async def test_cancel_before_the_save_stores_nothing(make_api, panel):
    api = await make_api(busy_interval=30.0)
    panel.faults.busy = ALWAYS
    await api.post("/api/read")
    await wait_for_session(api, "busy")
    cancelled = await (await api.post("/api/operation/cancel")).json()
    assert cancelled["operation"]["state"] == "cancelled"
    assert (await (await api.get("/api/snapshots")).json())["snapshots"] == []


async def test_import_note_has_the_same_limit_as_the_other_notes(api):
    snapshot_id = await read_snapshot(api)
    blob = await (await api.get(f"/api/snapshots/{snapshot_id}/export")).read()
    resp = await api.post("/api/snapshots/import", params={"note": "n" * 5000}, data=blob)
    assert resp.status == 400
    assert len((await (await api.get("/api/snapshots")).json())["snapshots"]) == 1


async def test_deeply_nested_json_is_400(api):
    resp = await api.post("/api/write-lock", data="[" * 100_000, headers={"Content-Type": "x"})
    assert resp.status == 400


async def test_huge_integer_json_is_400(api):
    resp = await api.post("/api/write-lock", data='{"unlocked": ' + "9" * 5000 + "}")
    assert resp.status == 400


async def test_unknown_charset_is_400(api):
    resp = await api.post(
        "/api/write-lock",
        data=b'{"unlocked": true}',
        headers={"Content-Type": "application/json; charset=nope"},
    )
    assert resp.status == 400


@pytest.mark.parametrize("path", ["/a%00b", "/" + "x" * 300])
async def test_odd_frontend_paths_are_404_not_500(api, path):
    resp = await api.get(path)
    assert resp.status == 404, await resp.text()


async def test_unlock_while_unlocked_keeps_the_first_expiry(aiohttp_client, settings):
    now = [0.0]
    api = await aiohttp_client(create_app(settings, clock=lambda: now[0]))
    await api.post("/api/write-lock", json={"unlocked": True})
    now[0] = 400.0
    again = await (await api.post("/api/write-lock", json={"unlocked": True})).json()
    assert again["locked"] is False
    assert again["expires_in"] == 200.0
    now[0] = 601.0
    assert (await (await api.get("/api/status")).json())["write_lock"]["locked"] is True
    await api.post("/api/write-lock", json={"unlocked": True})
    now[0] = 700.0
    await api.post("/api/write-lock", json={"unlocked": False})
    reopened = await (await api.post("/api/write-lock", json={"unlocked": True})).json()
    assert reopened["expires_in"] == 600.0


def _header(blob: bytes) -> dict:
    start = len(MAGIC) + 4
    return json.loads(blob[start : start + int.from_bytes(blob[len(MAGIC) : start], "big")])


async def test_export_carries_the_warning_even_for_a_file_imported_without_it(api):
    snapshot_id = await read_snapshot(api)
    blob = await (await api.get(f"/api/snapshots/{snapshot_id}/export")).read()
    assert "access codes" in _header(blob)["warning"]
    header = _header(blob)
    del header["warning"]
    raw = json.dumps(header, sort_keys=True).encode("ascii")
    start = len(MAGIC) + 4
    old = (
        MAGIC
        + len(raw).to_bytes(4, "big")
        + raw
        + blob[start + len(json.dumps(_header(blob), sort_keys=True)) :]
    )
    assert ProgrammingImage.from_bytes(old).sha256 == ProgrammingImage.from_bytes(blob).sha256
    imported = await (await api.post("/api/snapshots/import", data=old)).json()
    again = await (await api.get(f"/api/snapshots/{imported['id']}/export")).read()
    assert "access codes" in _header(again)["warning"]


async def test_an_internal_error_has_a_generic_body_and_a_log_without_values(
    api, monkeypatch, caplog
):
    secret = str(21 * 20202)

    def boom():
        raise ValueError(secret)

    monkeypatch.setattr(api.app[STORE], "scan", boom)
    with caplog.at_level(logging.ERROR):
        resp = await api.get("/api/status")
    assert resp.status == 500
    body = await resp.text()
    assert secret not in body
    assert "ValueError" not in body
    assert "ValueError" in caplog.text
    assert secret not in caplog.text


async def test_an_internal_operation_error_has_a_generic_message(api, monkeypatch):
    secret = str(21 * 20202)

    async def boom(*args, **kwargs):
        raise ValueError(secret)

    monkeypatch.setattr("open_amica_prog.server.operations.read_image", boom)
    await api.post("/api/read")
    op = await finished(api)
    assert op["error"]["code"] == "internal"
    assert secret not in op["error"]["message"]


async def test_answers_with_codes_are_not_cached(api):
    snapshot_id = await read_snapshot(api)
    for path in (
        "/api/settings?show=codes",
        f"/api/snapshots/{snapshot_id}/values?show=codes",
        f"/api/diff?from={snapshot_id}&to={snapshot_id}&show=codes",
        "/api/operation?show=codes",
        "/?show=codes",
    ):
        resp = await api.get(path)
        assert resp.headers["Cache-Control"] == "no-store", path
    assert (await api.get("/api/settings")).headers.get("Cache-Control") != "no-store"


def test_settings_repr_hides_the_codes():
    text = repr(Settings(host="h", technician_code="123456", remote_code="654321"))
    assert "123456" not in text
    assert "654321" not in text
