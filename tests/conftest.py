from typing import TypedDict, Unpack

import pytest

from open_amica_prog.protocol import AmicaClient
from open_amica_prog.simulator import PanelSimulator


class ClientOptions(TypedDict, total=False):
    technician_code: str
    remote_code: str
    busy_attempts: int
    busy_interval: float
    timeout: float
    read_attempts: int
    retry_delay: float
    settle_delay: float
    step_delay: float


FAST_CLIENT: ClientOptions = {
    "busy_attempts": 3,
    "busy_interval": 0.01,
    "timeout": 1.0,
    "retry_delay": 0.0,
    "settle_delay": 0.0,
    "step_delay": 0.0,
}


@pytest.fixture
async def panel():
    """A running simulated Amica 64 GSM (fw 6.8, web version 1) on a free loopback port."""
    async with PanelSimulator() as simulator:
        yield simulator


@pytest.fixture
def make_client(panel):
    """Build a client for the `panel` fixture with short timings. Keyword args override."""

    def factory(**overrides: Unpack[ClientOptions]) -> AmicaClient:
        options: ClientOptions = {
            "technician_code": "000000",
            "remote_code": "111111",
            **FAST_CLIENT,
            **overrides,
        }
        return AmicaClient(panel.host, panel.port, **options)

    return factory


@pytest.fixture
def fast_client() -> ClientOptions:
    """Client options with short timings, for code that builds its own AmicaClient."""
    return dict(FAST_CLIENT)
