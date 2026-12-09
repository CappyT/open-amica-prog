"""A task cancel as the write ends opens no read-back session. Simulator only (loopback)."""

import asyncio
from datetime import UTC, datetime

from open_amica_prog.image import ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE
from open_amica_prog.protocol import AmicaClient
from open_amica_prog.simulator import PanelSimulator
from open_amica_prog.snapshots import SnapshotStore
from open_amica_prog.write import write_image


def _image(data: bytes) -> ProgrammingImage:
    return ProgrammingImage(
        data=data,
        read_at=datetime.now(UTC),
        duration_s=0.0,
        firmware="6.8",
        hardware="1.0",
        web_version=1,
        sections=(),
        ranges=((0, IMAGE_SIZE),),
    )


async def _run(tmp_path, *, verify: bool):
    async with PanelSimulator() as panel:
        assert panel.host == "127.0.0.1"
        base = bytes(panel.image[:IMAGE_SIZE])
        store = SnapshotStore(tmp_path / "snapshots")
        base_id = store.add(_image(base)).id
        target = bytearray(base)
        target[7200] ^= 0xFF
        holder: list[asyncio.Task] = []
        opened: list[int] = []

        class Session:
            def __init__(self) -> None:
                self.c = AmicaClient(
                    panel.host,
                    panel.port,
                    "000000",
                    "111111",
                    timeout=1.0,
                    settle_delay=0,
                    step_delay=0,
                )

            async def __aenter__(self):
                opened.append(1)
                await self.c.__aenter__()
                return self

            async def __aexit__(self, *exc):
                await self.c.__aexit__(*exc)

            def __getattr__(self, name):
                return getattr(self.c, name)

            async def end_programming(self):
                await self.c.end_programming()
                # The outer task is cancelled in the step where the write task finishes.
                holder[0].cancel()

        holder.append(
            asyncio.create_task(
                write_image(
                    bytes(target),
                    base_id=base_id,
                    base=base,
                    store=store,
                    client_factory=Session,
                    verify=verify,
                    end_delay=0.0,
                )
            )
        )
        (result,) = await asyncio.gather(holder[0], return_exceptions=True)
        return result, len(opened)


async def test_task_cancel_as_the_write_ends_opens_no_third_session(tmp_path):
    result, sessions = await _run(tmp_path, verify=True)
    assert result.cancelled
    assert sessions == 2
