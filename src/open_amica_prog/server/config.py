"""Server settings: environment for the paths and the port, the App options for the panel."""

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from open_amica_prog.write import END_DELAY

# Home Assistant ingress gateway. The loopback addresses serve the health check and local use.
DEFAULT_PEERS = ("172.30.32.2", "127.0.0.1", "::1")
LISTEN_PORT = 8099
PANEL_PORT = 5000


@dataclass(frozen=True, slots=True)
class Settings:
    """`client_options` go to AmicaClient. The busy policy (DIRECTION decision 5) lives here
    because the server runs the busy attempts itself, to report each attempt."""

    host: str = ""
    port: int = PANEL_PORT
    technician_code: str = field(default="", repr=False)
    remote_code: str = field(default="", repr=False)
    data_dir: Path = Path("/data")
    web_dir: Path = Path("/app/web")
    listen_port: int = LISTEN_PORT
    allowed_peers: tuple[str, ...] = DEFAULT_PEERS
    busy_attempts: int = 5
    busy_interval: float = 20.0
    verify_after_write: bool = False
    end_delay: float = END_DELAY
    client_options: Mapping[str, Any] = field(default_factory=dict)

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"

    @property
    def configured(self) -> bool:
        return bool(self.host and self.technician_code and self.remote_code)


def _text(options: Mapping[str, Any], key: str) -> str:
    value = options.get(key, "")
    return "" if value is None else str(value).strip()


def load_settings(environ: Mapping[str, str] = os.environ) -> Settings:
    """Read the App options (OAP_OPTIONS, default /data/options.json). A missing file gives an
    unconfigured server: the page still opens and shows the missing settings."""
    options_path = Path(environ.get("OAP_OPTIONS", "/data/options.json"))
    options: Mapping[str, Any] = {}
    if options_path.is_file():
        options = json.loads(options_path.read_text(encoding="utf-8"))
    return Settings(
        host=_text(options, "host"),
        port=int(options.get("port") or PANEL_PORT),
        technician_code=_text(options, "technician_code"),
        remote_code=_text(options, "remote_code"),
        data_dir=Path(environ.get("OAP_DATA", "/data")),
        web_dir=Path(environ.get("OAP_WEB", "/app/web")),
        listen_port=int(environ.get("OAP_PORT", LISTEN_PORT)),
        verify_after_write=options.get("verify_after_write") is True,
    )
