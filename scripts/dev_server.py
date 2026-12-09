"""Development harness: the real server on a simulated panel that holds an invented house.

Every name, code and number below is invented. No real installation data is used here.

    .venv/bin/python scripts/dev_server.py [--port 8099] [--control-port 8098] [--unconfigured]

It starts a PanelSimulator with a synthetic image, writes an options.json that points at it,
seeds four snapshots, and runs the server on loopback. A small control server on a second port
lets the browser checks inject faults (a busy panel, a refused code), change the image of the
panel, switch the panel off and reset the seed. The line "READY ..." on stdout says it is up.
"""

import argparse
import asyncio
import dataclasses
import json
import shutil
import signal
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from aiohttp import web

from open_amica_prog.image import IMAGE_SIZE, SECTIONS, ProgrammingImage
from open_amica_prog.sections import TABLES
from open_amica_prog.sections.model import encode
from open_amica_prog.server import create_app, load_settings
from open_amica_prog.simulator import ALWAYS, Faults, PanelSimulator
from open_amica_prog.snapshots import SnapshotKind, SnapshotStore

ROOT = Path(__file__).resolve().parent.parent
TABLE = {t.key: t for t in TABLES}

# Invented codes. They open the simulator only.
PANEL_TECHNICIAN_CODE = "482913"
PANEL_REMOTE_CODE = "735108"

# (name, zone type, areas, sirens on) of the 16 zones of the invented house. Zone types: 0 instant,
# 1 delayed, 2 follower, 3 tamper, 4 panic, 9 fire.
ZONES: list[tuple[str, int, tuple[int, ...], bool]] = [
    ("Porta ingresso", 1, (1,), True),
    ("Finestra cucina", 0, (1,), True),
    ("Finestra salotto", 0, (1,), True),
    ("Portafin. sala", 0, (1,), True),
    ("Finestra camera", 0, (1, 3), True),
    ("Finestra bagno", 0, (1, 3), True),
    ("IR ingresso", 2, (2,), True),
    ("IR soggiorno", 0, (2,), True),
    ("IR corridoio", 0, (2,), True),
    ("IR camera", 0, (2,), True),
    ("Basculante gar.", 0, (4,), True),
    ("IR garage", 2, (4,), True),
    ("Tamper sirena", 3, (1, 2, 3, 4), True),
    ("Fumo cucina", 9, (1, 2, 3, 4), True),
    ("Pulsante rapina", 4, (1, 2, 3, 4), False),
    ("Contatto cantina", 0, (4,), True),
]
AREAS = ["Perimetro", "Interno", "Notte", "Garage"]
SCENARIOS = ["Esco di casa", "Notte", "Rientro"]
ROOMS = ["Soggiorno", "Cucina", "Camera", "Garage"]
OUTPUTS = ["Sirena esterna", "Sirena interna", "Luce giardino", "Cancello"]

Changes = dict[str, dict[tuple[int, str], Any]]


def apply(image: bytes, changes: Changes) -> bytes:
    for table_key, rows in changes.items():
        image = encode(TABLE[table_key], image, rows)
    return image


def house_changes() -> Changes:
    zones: dict[tuple[int, str], Any] = {}
    for i, (name, kind, areas, siren) in enumerate(ZONES):
        zones[(i, "name")] = name
        zones[(i, "zone_type")] = kind
        zones[(i, "areas")] = frozenset(areas)
        zones[(i, "siren")] = siren
        zones[(i, "software_zone")] = i + 1
    return {
        "zones": zones,
        "areas": {(i, "name"): name for i, name in enumerate(AREAS)},
        "scenarios": {
            **{(i, "name"): name for i, name in enumerate(SCENARIOS)},
            **{(i, "enabled"): True for i in range(len(SCENARIOS))},
        },
        "rooms": {
            **{(i, "description"): name for i, name in enumerate(ROOMS)},
            **{(i, "programmed"): True for i in range(len(ROOMS))},
        },
        "outputs": {(i, "description"): name for i, name in enumerate(OUTPUTS)},
        "general_functions": {
            (0, "siren_duration"): 3,
            (0, "siren_areas"): frozenset({1, 2, 3, 4}),
            (0, "code_attempts"): 5,
            (0, "maintenance_message"): "Casa di prova",
        },
        "code_options": {(0, "digits"): 1},
        "technician_code": {(0, "code"): "246810"},
        "master_code": {(0, "code"): "135790"},
        "remote_code": {(0, "code"): "975318"},
        "user_codes": {
            (0, "code"): "112233",
            (0, "description"): "Anna",
            (1, "code"): "445566",
            (1, "description"): "Marco",
            (2, "code"): "778899",
            (2, "description"): "Pulizie",
        },
        "phone_numbers": {
            (0, "number"): "+390100000001",
            (1, "number"): "+390100000002",
            (2, "number"): "+390100000003",
        },
        "sirens": {(0, "installed"): True, (0, "areas"): frozenset({1, 2, 3, 4})},
        "keypads": {(0, "installed"): True, (1, "installed"): True},
        "time_programs": {(0, "description"): "Notte", (0, "enabled"): True},
    }


def merge(base: Changes, extra: Changes) -> Changes:
    out = {k: dict(v) for k, v in base.items()}
    for table, rows in extra.items():
        out.setdefault(table, {}).update(rows)
    return out


def versions() -> list[tuple[str, bytes]]:
    """Four images: the first backup, one after a garage sensor change, the state before that
    change was applied, and the current panel."""
    blank = bytes(IMAGE_SIZE)
    house = house_changes()
    first = apply(
        blank,
        merge(
            house,
            {
                "general_functions": {(0, "siren_duration"): 2},
                "zones": {(10, "zone_type"): 1, (9, "areas"): frozenset({2})},
                "user_codes": {(2, "exclusion"): False},
            },
        ),
    )
    after_garage = apply(
        first,
        {
            "zones": {(10, "zone_type"): 0, (10, "siren"): False},
            "general_functions": {(0, "siren_duration"): 3},
        },
    )
    current = apply(
        after_garage,
        {
            "zones": {(10, "siren"): True, (9, "areas"): frozenset({2, 3})},
            "user_codes": {(2, "exclusion"): True},
            "areas": {(2, "quick_arming"): True},
        },
    )
    return [("first", first), ("garage", after_garage), ("current", current)]


def make_image(data: bytes, read_at: datetime) -> ProgrammingImage:
    return ProgrammingImage(
        data=data,
        read_at=read_at,
        duration_s=14.2,
        firmware="6.8",
        hardware="1.0",
        web_version=1,
        sections=tuple(s.key for s in SECTIONS),
        ranges=((0, IMAGE_SIZE),),
    )


def seed(store_dir: Path, *, empty: bool = False) -> bytes:
    """Fill the snapshot folder and return the image that the panel holds. With `empty` the
    folder gets no snapshot: the first-use state."""
    now = datetime.now(UTC)
    first, after_garage, current = (data for _, data in versions())
    plan = [
        (now - timedelta(days=178), first, SnapshotKind.MANUAL, "Primo backup"),
        (now - timedelta(days=37, minutes=13), first, SnapshotKind.AUTOMATIC, ""),
        (now - timedelta(days=37), after_garage, SnapshotKind.MANUAL, "Dopo cambio sensore garage"),
        (now - timedelta(hours=6), current, SnapshotKind.MANUAL, "Controllo di dicembre"),
    ]
    for old in store_dir.glob("*"):
        old.unlink()
    for when, data, kind, note in [] if empty else plan:
        store = SnapshotStore(store_dir, clock=lambda when=when: when)
        store.add(make_image(data, when), kind, note)
    return current


async def serve(args: argparse.Namespace) -> None:
    data_dir = Path(args.data) if args.data else Path(tempfile.mkdtemp(prefix="oap-dev-"))
    snapshots = data_dir / "snapshots"
    snapshots.mkdir(parents=True, exist_ok=True)
    current = seed(snapshots, empty=args.empty)

    def base_faults() -> Faults:
        """A panel that answers each command after `--latency` seconds shows a read that moves."""
        if args.latency <= 0:
            return Faults()
        return Faults(late_reply=ALWAYS, late_reply_delay=args.latency)

    panel = PanelSimulator(
        current,
        technician_code=PANEL_TECHNICIAN_CODE,
        remote_code=PANEL_REMOTE_CODE,
        faults=base_faults(),
    )
    await panel.start()

    options = data_dir / "options.json"
    if args.unconfigured:
        options.write_text("{}")
    else:
        options.write_text(
            json.dumps(
                {
                    "host": panel.host,
                    "port": panel.port,
                    "technician_code": PANEL_TECHNICIAN_CODE,
                    "remote_code": PANEL_REMOTE_CODE,
                    "verify_after_write": args.verify_after_write,
                }
            )
        )
    settings = load_settings(
        {
            "OAP_OPTIONS": str(options),
            "OAP_DATA": str(data_dir),
            "OAP_WEB": str(Path(args.web)),
        }
    )
    settings = dataclasses.replace(
        settings,
        busy_attempts=args.busy_attempts,
        busy_interval=args.busy_interval,
        client_options={
            "timeout": 2.0,
            "retry_delay": 0.0,
            "settle_delay": 0.1,
            "step_delay": args.step_delay,
        },
    )
    app = create_app(settings)

    control = web.Application()
    state = {"current": current}

    async def faults(request: web.Request) -> web.Response:
        body = await request.json()
        valid = {f.name for f in dataclasses.fields(Faults)}
        for key, value in body.items():
            if key not in valid:
                return web.json_response({"error": f"unknown fault {key}"}, status=400)
            setattr(panel.faults, key, value)
        return web.json_response(dataclasses.asdict(panel.faults))

    async def mutate(request: web.Request) -> web.Response:
        body = await request.json()
        changes: Changes = {}
        for row in body["changes"]:
            value = frozenset(row["value"]) if isinstance(row["value"], list) else row["value"]
            changes.setdefault(row["table"], {})[(row["index"], row["param"])] = value
        panel.image[:] = apply(bytes(panel.image), changes)
        return web.json_response({"ok": True})

    async def power(request: web.Request) -> web.Response:
        up = bool((await request.json())["up"])
        if up and panel._server is None:
            await panel.start(port=panel_port)
        elif not up:
            await panel.stop()
        return web.json_response({"up": panel._server is not None})

    async def reset(request: web.Request) -> web.Response:
        panel.faults = base_faults()
        if panel._server is None:
            await panel.start(port=panel_port)
        state["current"] = seed(snapshots, empty=args.empty)
        panel.image[:] = state["current"]
        return web.json_response({"ok": True})

    async def info(request: web.Request) -> web.Response:
        return web.json_response(
            {
                "faults": dataclasses.asdict(panel.faults),
                "connections": panel.connections,
                "open_connections": panel.open_connections,
                "opcodes": len(panel.opcodes),
            }
        )

    panel_port = panel.port
    control.add_routes(
        [
            web.post("/control/faults", faults),
            web.post("/control/mutate", mutate),
            web.post("/control/power", power),
            web.post("/control/reset", reset),
            web.get("/control/state", info),
        ]
    )

    runners = []
    for application, port in ((app, args.port), (control, args.control_port)):
        runner = web.AppRunner(application)
        await runner.setup()
        await web.TCPSite(runner, "127.0.0.1", port).start()
        runners.append(runner)

    print(
        f"READY api=http://127.0.0.1:{args.port} control=http://127.0.0.1:{args.control_port}"
        f" data={data_dir} panel={panel.host}:{panel.port}",
        flush=True,
    )
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)
    await stop.wait()
    for runner in runners:
        await runner.cleanup()
    await panel.stop()
    if not args.data:
        shutil.rmtree(data_dir, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=8099)
    parser.add_argument("--control-port", type=int, default=8098)
    parser.add_argument("--data", help="data folder (default: a temporary folder)")
    parser.add_argument("--web", default=str(ROOT / "frontend" / "build"))
    parser.add_argument("--unconfigured", action="store_true", help="write empty App options")
    parser.add_argument(
        "--empty", action="store_true", help="seed no snapshot: the first-use state"
    )
    parser.add_argument("--verify-after-write", action="store_true", help="read back after a write")
    parser.add_argument("--busy-attempts", type=int, default=5)
    parser.add_argument("--busy-interval", type=float, default=20.0)
    parser.add_argument("--step-delay", type=float, default=0.03)
    parser.add_argument(
        "--latency", type=float, default=0.0, help="seconds that the panel waits before each reply"
    )
    asyncio.run(serve(parser.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
