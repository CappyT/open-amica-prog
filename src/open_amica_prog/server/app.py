"""The aiohttp application: JSON API under /api and the frontend build at /."""

import asyncio
import ipaddress
import json
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from aiohttp import web

from open_amica_prog.diff import diff
from open_amica_prog.protocol import AmicaClient
from open_amica_prog.snapshots import (
    SnapshotCorruptError,
    SnapshotImportError,
    SnapshotNotFoundError,
    SnapshotStore,
)
from open_amica_prog.write import PlanError, restore_plan

from .config import Settings
from .operations import (
    NoOperationError,
    OperationManager,
    OperationRunningError,
    log_unhandled,
)
from .serialize import (
    MASK,
    busy_json,
    diff_json,
    failure_json,
    iso,
    operation_json,
    plan_json,
    schema_json,
    snapshot_json,
    values_json,
)

log = logging.getLogger(__name__)

SETTINGS = web.AppKey("settings", Settings)
STORE = web.AppKey("store", SnapshotStore)
MANAGER = web.AppKey("manager", OperationManager)
SCHEMA = web.AppKey("schema", bytes)

NOTE_LIMIT = 1000
CODES_HEADER = "X-Oap-Contains-Codes"
routes = web.RouteTableDef()


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _error(status: int, code: str, message: str) -> web.Response:
    return web.json_response({"error": {"code": code, "message": message}}, status=status)


def _peer_allowed(remote: str | None, allowed: tuple[str, ...]) -> bool:
    if remote is None:
        return False
    try:
        address = ipaddress.ip_address(remote.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address in {ipaddress.ip_address(a) for a in allowed}


@web.middleware
async def guard(request: web.Request, handler: Callable[..., Awaitable[web.StreamResponse]]):
    """Only the ingress gateway and the loopback reach the app. The forwarding headers are not
    read: request.remote is the peer of the socket."""
    if not _peer_allowed(request.remote, request.app[SETTINGS].allowed_peers):
        return _error(403, "forbidden", "only the Home Assistant ingress may connect")
    return await handler(request)


@web.middleware
async def no_store(request: web.Request, handler: Callable[..., Awaitable[web.StreamResponse]]):
    """An answer that may carry codes is never cached."""
    response = await handler(request)
    if _show_codes(request):
        response.headers["Cache-Control"] = "no-store"
    return response


@web.middleware
async def errors(request: web.Request, handler: Callable[..., Awaitable[web.StreamResponse]]):
    try:
        return await handler(request)
    except ApiError as exc:
        return _error(exc.status, exc.code, exc.message)
    except SnapshotNotFoundError as exc:
        return _error(404, "snapshot_not_found", str(exc))
    except SnapshotCorruptError as exc:
        return _error(500, "snapshot_corrupt", str(exc))
    except SnapshotImportError as exc:
        return _error(400, "invalid_image", str(exc))
    except OperationRunningError as exc:
        return _error(409, "operation_running", str(exc))
    except NoOperationError as exc:
        return _error(409, "no_operation", str(exc))
    except web.HTTPException as exc:
        if request.path.startswith("/api/") or request.path == "/api":
            return _error(exc.status, "http_error", exc.reason)
        raise
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        log_unhandled(f"{request.method} {request.path}", exc)
        return _error(500, "internal", "internal error, see the App log")


def _show_codes(request: web.Request) -> bool:
    return request.query.get("show") == "codes"


async def _body(request: web.Request, *, required: bool = True) -> dict[str, Any]:
    if not required and not request.can_read_body:
        return {}
    try:
        body = await request.json()
    except (ValueError, RecursionError, LookupError):
        raise ApiError(400, "bad_request", "the body is not valid JSON") from None
    if not isinstance(body, dict):
        raise ApiError(400, "bad_request", "the body must be a JSON object")
    return body


def _note(body: dict[str, Any]) -> str:
    note = body.get("note", "")
    if not isinstance(note, str) or len(note) > NOTE_LIMIT:
        raise ApiError(400, "bad_request", f"note must be a string of at most {NOTE_LIMIT} chars")
    return note


def _require_configured(request: web.Request) -> None:
    if not request.app[SETTINGS].configured:
        raise ApiError(
            409,
            "not_configured",
            "set the host, the technician code and the remote code in the App options",
        )


@routes.get("/api/status")
async def status(request: web.Request) -> web.Response:
    manager = request.app[MANAGER]
    scan = await asyncio.to_thread(request.app[STORE].scan)
    last = scan.snapshots[0] if scan.snapshots else None
    running = manager.running
    return web.json_response(
        {
            "configured": request.app[SETTINGS].configured,
            "session": {
                "state": manager.session_state,
                "busy": busy_json(manager.session_busy),
                "error": failure_json(manager.session_error),
            },
            "operation": operation_json(running, False) if running else None,
            "last_snapshot": None
            if last is None
            else {
                "id": last.id,
                "created_at": iso(last.created_at),
                "kind": last.kind.value,
            },
        }
    )


@routes.get("/api/settings")
async def settings(request: web.Request) -> web.Response:
    s = request.app[SETTINGS]
    show = _show_codes(request)

    def code(value: str) -> str:
        return value if show or not value else MASK

    return web.json_response(
        {
            "configured": s.configured,
            "host": s.host,
            "port": s.port,
            "technician_code": code(s.technician_code),
            "remote_code": code(s.remote_code),
            "verify_after_write": s.verify_after_write,
        }
    )


@routes.post("/api/connection/test")
async def connection_test(request: web.Request) -> web.Response:
    _require_configured(request)
    op = request.app[MANAGER].start_test()
    return web.json_response({"operation": operation_json(op, False)}, status=202)


@routes.post("/api/read")
async def read(request: web.Request) -> web.Response:
    note = _note(await _body(request, required=False))
    _require_configured(request)
    op = request.app[MANAGER].start_read(note)
    return web.json_response({"operation": operation_json(op, False)}, status=202)


@routes.post("/api/verify")
async def verify(request: web.Request) -> web.Response:
    body = await _body(request)
    snapshot_id = body.get("snapshot")
    if not isinstance(snapshot_id, str):
        raise ApiError(400, "bad_request", "snapshot must be a snapshot id")
    _require_configured(request)
    store = request.app[STORE]
    snapshot = await asyncio.to_thread(store.get, snapshot_id)
    reference = await asyncio.to_thread(store.load, snapshot_id)
    op = request.app[MANAGER].start_verify(snapshot, reference)
    return web.json_response({"operation": operation_json(op, False)}, status=202)


def _ids(body: dict[str, Any]) -> tuple[str, str]:
    base, target = body.get("base"), body.get("target")
    if not isinstance(base, str) or not isinstance(target, str):
        raise ApiError(400, "bad_request", "base and target must be snapshot ids")
    return base, target


@routes.post("/api/plan")
async def write_plan(request: web.Request) -> web.Response:
    """What a restore of `target` sends to a panel that holds `base`. No session opens."""
    base, target = _ids(await _body(request))
    try:
        result = await asyncio.to_thread(restore_plan, request.app[STORE], base, target)
    except PlanError as exc:
        raise ApiError(400, exc.code, str(exc)) from None
    return web.json_response(plan_json(base, target, result, _show_codes(request)))


@routes.post("/api/restore")
async def restore(request: web.Request) -> web.Response:
    body = await _body(request)
    base, target = _ids(body)
    if body.get("confirmed") is not True:
        raise ApiError(400, "confirmation_required", "confirmed must be true")
    _require_configured(request)
    store = request.app[STORE]
    await asyncio.to_thread(store.get, base)
    await asyncio.to_thread(store.get, target)
    op = request.app[MANAGER].start_restore(base, target)
    return web.json_response({"operation": operation_json(op, False)}, status=202)


@routes.get("/api/operation")
async def operation(request: web.Request) -> web.Response:
    op = request.app[MANAGER].last
    return web.json_response(
        {"operation": None if op is None else operation_json(op, _show_codes(request))}
    )


@routes.post("/api/operation/cancel")
async def cancel(request: web.Request) -> web.Response:
    op = await request.app[MANAGER].cancel()
    return web.json_response({"operation": operation_json(op, False)})


@routes.get("/api/snapshots")
async def snapshots(request: web.Request) -> web.Response:
    scan = await asyncio.to_thread(request.app[STORE].scan)
    return web.json_response(
        {
            "snapshots": [snapshot_json(s) for s in scan.snapshots],
            "problems": [{"name": p.name, "reason": p.reason} for p in scan.problems],
        }
    )


@routes.post("/api/snapshots/import")
async def snapshot_import(request: web.Request) -> web.Response:
    note = _note(dict(request.query))
    blob = await request.read()
    snapshot = await asyncio.to_thread(request.app[STORE].import_image, blob, note)
    return web.json_response(snapshot_json(snapshot), status=201)


@routes.get("/api/snapshots/{id}")
async def snapshot_get(request: web.Request) -> web.Response:
    snapshot = await asyncio.to_thread(request.app[STORE].get, request.match_info["id"])
    return web.json_response(snapshot_json(snapshot))


@routes.patch("/api/snapshots/{id}")
async def snapshot_note(request: web.Request) -> web.Response:
    body = await _body(request)
    if "note" not in body:
        raise ApiError(400, "bad_request", "note is required")
    snapshot = await asyncio.to_thread(
        request.app[STORE].set_note, request.match_info["id"], _note(body)
    )
    return web.json_response(snapshot_json(snapshot))


@routes.delete("/api/snapshots/{id}")
async def snapshot_delete(request: web.Request) -> web.Response:
    await asyncio.to_thread(request.app[STORE].delete, request.match_info["id"])
    return web.Response(status=204)


@routes.get("/api/snapshots/{id}/export")
async def snapshot_export(request: web.Request) -> web.Response:
    snapshot_id = request.match_info["id"]
    store = request.app[STORE]

    def build() -> bytes:
        # Written again, so that a file imported without the warning leaves with it.
        return store.load(snapshot_id).to_bytes()

    blob = await asyncio.to_thread(build)
    name = f"open-amica-prog-{snapshot_id}-contains-codes.oapimg"
    return web.Response(
        body=blob,
        content_type="application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            CODES_HEADER: "true",
            "Cache-Control": "no-store",
        },
    )


@routes.get("/api/snapshots/{id}/values")
async def snapshot_values(request: web.Request) -> web.Response:
    store = request.app[STORE]
    snapshot_id = request.match_info["id"]
    show = _show_codes(request)

    def build() -> dict[str, Any]:
        snapshot = store.get(snapshot_id)
        image = store.load(snapshot_id)
        return {"snapshot": snapshot_json(snapshot), "tables": values_json(image.data, show)}

    return web.json_response(await asyncio.to_thread(build))


@routes.get("/api/diff")
async def diff_snapshots(request: web.Request) -> web.Response:
    old_id, new_id = request.query.get("from"), request.query.get("to")
    if not old_id or not new_id:
        raise ApiError(400, "bad_request", "from and to are snapshot ids")
    store = request.app[STORE]
    show = _show_codes(request)

    def build() -> dict[str, Any]:
        old, new = store.load(old_id), store.load(new_id)
        return {"from": old_id, "to": new_id, **diff_json(diff(old.data, new.data), show)}

    return web.json_response(await asyncio.to_thread(build))


@routes.get("/api/schema")
async def schema(request: web.Request) -> web.Response:
    resp = web.Response(body=request.app[SCHEMA], content_type="application/json")
    resp.enable_compression()
    return resp


def _file(path: Path) -> web.FileResponse:
    headers = {"Cache-Control": "no-cache"}
    if "/_app/immutable/" in path.as_posix():
        headers = {"Cache-Control": "public, max-age=31536000, immutable"}
    return web.FileResponse(path, headers=headers)


@routes.get("/{tail:.*}")
async def frontend(request: web.Request) -> web.StreamResponse:
    """A file of the build, or index.html for a route of the single page app."""
    tail = request.match_info["tail"]
    if tail == "api" or tail.startswith("api/"):
        raise ApiError(404, "not_found", "no such endpoint")
    root = request.app[SETTINGS].web_dir.resolve()
    try:
        candidate = (root / tail).resolve()
        found = candidate.is_relative_to(root) and candidate.is_file()
    except (ValueError, OSError):
        raise ApiError(404, "not_found", "no such file") from None
    if found:
        return _file(candidate)
    if Path(tail).suffix:
        raise ApiError(404, "not_found", "no such file")
    index = root / "index.html"
    if not index.is_file():
        raise ApiError(404, "no_frontend", f"the frontend build is missing in {root}")
    return _file(index)


def create_app(
    settings: Settings,
    *,
    make_client: Callable[[], AmicaClient] | None = None,
) -> web.Application:
    app = web.Application(middlewares=[guard, no_store, errors])
    store = SnapshotStore(settings.snapshots_dir)
    manager = OperationManager(settings, store, make_client)
    app[SETTINGS] = settings
    app[STORE] = store
    app[MANAGER] = manager
    app[SCHEMA] = json.dumps(schema_json()).encode("utf-8")
    app.on_shutdown.append(manager.shutdown)
    app.add_routes(routes)
    return app
