"""Read-only command line: identify the panel and read the programming into an image file."""

import argparse
import asyncio
import contextlib
import logging
import os
import sys
from collections.abc import Generator, Sequence
from pathlib import Path

from open_amica_prog.image import SECTIONS, ReadError, UnsupportedVersionError, read_image
from open_amica_prog.protocol import AmicaClient, AmicaError

# Codes come from the environment, so that they stay out of the shell history and the process list.
TECHNICIAN_CODE_ENV = "AMICA_TECHNICIAN_CODE"
REMOTE_CODE_ENV = "AMICA_REMOTE_CODE"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="open-amica-prog")
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument(
        "--trace",
        action="store_true",
        help="log byte 0 and the size of every raw reply on stderr (never the payload)",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("identify", help="print model, firmware, hardware and web version")
    read = commands.add_parser("read", help="read the programming into an image file")
    read.add_argument("--out", type=Path, required=True)
    read.add_argument(
        "--section",
        action="append",
        choices=[s.key for s in SECTIONS],
        help="read only this section (repeat for more); default: all 12",
    )
    read.add_argument(
        "--header",
        action="store_true",
        help="send the programming header (80 05 or 80 07) before the reads, as the vendor does",
    )
    return parser


@contextlib.contextmanager
def _trace(enabled: bool) -> Generator[None]:
    if not enabled:
        yield
        return
    logger = logging.getLogger("open_amica_prog.protocol")
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))
    previous = logger.level
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        logger.setLevel(previous)


async def run(argv: Sequence[str], **client_options) -> int:
    args = _parser().parse_args(argv)
    technician_code = os.environ.get(TECHNICIAN_CODE_ENV)
    remote_code = os.environ.get(REMOTE_CODE_ENV)
    if not technician_code or not remote_code:
        print(f"set {TECHNICIAN_CODE_ENV} and {REMOTE_CODE_ENV}", file=sys.stderr)
        return 2
    try:
        client = AmicaClient(args.host, args.port, technician_code, remote_code, **client_options)
    except ValueError as err:
        print(f"{err}", file=sys.stderr)
        return 2
    try:
        with _trace(args.trace):
            return await _run_command(client, args)
    except (AmicaError, UnsupportedVersionError, ReadError) as err:
        print(f"{type(err).__name__}: {err}", file=sys.stderr)
        return 1


async def _run_command(client: AmicaClient, args: argparse.Namespace) -> int:
    async with client as session:
        if args.command == "identify":
            info = await session.identify()
            print(
                f"model={info.model} firmware={info.firmware} hardware={info.hardware} "
                f"web_version={info.web_version} device_type={info.device_type}"
            )
            return 0
        image = await read_image(session, args.section, send_header=args.header)
    image.save(args.out)
    print(
        f"read {len(image.data)} bytes in {image.duration_s:.1f} s, "
        f"sha256={image.sha256}, saved to {args.out}"
    )
    return 0


def main() -> None:
    sys.exit(asyncio.run(run(sys.argv[1:])))
