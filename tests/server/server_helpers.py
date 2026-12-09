"""Helpers of the server tests. A plain module, so that no test imports a conftest by name."""

import asyncio
import socket

from open_amica_prog.sections import TABLES
from open_amica_prog.sections.model import read_value, write_value
from open_amica_prog.server.app import MANAGER

CLIENT_OPTIONS = {"timeout": 1.0, "retry_delay": 0.0, "settle_delay": 0.0, "step_delay": 0.0}
INDEX = "<!doctype html><title>build</title><div id=app></div>"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def finished(api):
    """Wait for the running operation and return it as the API shows it."""
    op = api.app[MANAGER].last
    async with asyncio.timeout(10):
        await op.finished.wait()
    return (await (await api.get("/api/operation")).json())["operation"]


async def read_snapshot(api, note=""):
    resp = await api.post("/api/read", json={"note": note})
    assert resp.status == 202
    op = await finished(api)
    assert op["state"] == "done", op
    return op["result"]["snapshot"]["id"]


def table(key):
    return next(t for t in TABLES if t.key == key)


def set_value(panel, table_key, param_key, value, index=0):
    write_value(table(table_key).param(param_key), panel.image, index, value)


def other_choice(panel, table_key, param_key, index=0):
    """Set an enum parameter of the simulated panel to a different known choice."""
    param = table(table_key).param(param_key)
    current = read_value(param, panel.image, index)
    new = next(c.raw for c in param.choices if c.raw != current)
    write_value(param, panel.image, index, new)
    return new


def set_code(panel, table_key, value, index=0):
    """Write a code in the digit mode of the image (4 or 6 digits). Returns what reads back."""
    param = table(table_key).param("code")
    for candidate in (value, value[:4]):
        try:
            write_value(param, panel.image, index, candidate)
        except ValueError:
            continue
        return read_value(param, panel.image, index)
    raise AssertionError("no digit mode accepts the code")


async def wait_for_session(api, state):
    for _ in range(500):
        status = await (await api.get("/api/status")).json()
        if status["session"]["state"] == state:
            return status
        await asyncio.sleep(0.01)
    raise AssertionError(f"the session never reached {state!r}")
