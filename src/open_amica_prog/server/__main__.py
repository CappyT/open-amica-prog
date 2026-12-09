import logging

from aiohttp import web

from .app import create_app
from .config import load_settings

SHUTDOWN_TIMEOUT = 5.0  # the Supervisor stops an App after 30 s


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    settings = load_settings()
    web.run_app(
        create_app(settings),
        host="0.0.0.0",
        port=settings.listen_port,
        shutdown_timeout=SHUTDOWN_TIMEOUT,
    )


if __name__ == "__main__":
    main()
