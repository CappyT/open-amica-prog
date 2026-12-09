import dataclasses

import pytest
from server_helpers import CLIENT_OPTIONS, INDEX

from open_amica_prog.server import Settings, create_app


@pytest.fixture
def web_dir(tmp_path):
    build = tmp_path / "build"
    (build / "_app" / "immutable").mkdir(parents=True)
    (build / "index.html").write_text(INDEX)
    (build / "_app" / "immutable" / "app.js").write_text("console.log('app')")
    (tmp_path / "secret.txt").write_text("outside the build")
    return build


@pytest.fixture
def settings(tmp_path, panel, web_dir):
    return Settings(
        host=panel.host,
        port=panel.port,
        technician_code="000000",
        remote_code="111111",
        data_dir=tmp_path / "data",
        web_dir=web_dir,
        busy_attempts=3,
        busy_interval=0.01,
        end_delay=0.0,
        client_options=CLIENT_OPTIONS,
    )


@pytest.fixture
def make_api(aiohttp_client, settings):
    async def factory(**overrides):
        return await aiohttp_client(create_app(dataclasses.replace(settings, **overrides)))

    return factory


@pytest.fixture
async def api(make_api):
    return await make_api()
