import os
import subprocess
import sys
import textwrap

import pytest

_SCRIPT = textwrap.dedent(
    """
    import asyncio, sys
    from datetime import UTC, datetime
    from open_amica_prog.image import ProgrammingImage
    from open_amica_prog.image.segments import IMAGE_SIZE
    from open_amica_prog.protocol import AmicaClient
    from open_amica_prog.simulator import PanelSimulator
    from open_amica_prog.snapshots import SnapshotStore
    from open_amica_prog.write import Step, write_image

    async def main(directory):
        async with PanelSimulator() as panel:
            base = bytes(panel.image[:IMAGE_SIZE])
            store = SnapshotStore(directory)
            image = ProgrammingImage(
                data=base, read_at=datetime.now(UTC), duration_s=0.0, firmware="6.8",
                hardware="1.0", web_version=1, sections=(), ranges=((0, IMAGE_SIZE),))
            base_id = store.add(image).id
            data = bytearray(base)
            data[7200] ^= 0xFF
            loop = asyncio.get_running_loop()
            holder = []

            def cancel_like_aiohttp_shutdown():
                # aiohttp run_app ends with _cancel_tasks(asyncio.all_tasks(loop)).
                for t in asyncio.all_tasks():
                    name = getattr(t.get_coro(), "__qualname__", "")
                    if t is holder[0] or name == "_Run._write":
                        t.cancel()

            def progress(event):
                if event.step is Step.WRITE and event.done == 2:
                    loop.call_soon(cancel_like_aiohttp_shutdown)

            def factory():
                return AmicaClient(panel.host, panel.port, "000000", "111111", timeout=1.0,
                                   settle_delay=0, step_delay=0)

            holder.append(asyncio.create_task(write_image(
                bytes(data), base_id=base_id, base=base, store=store, client_factory=factory,
                progress=progress)))
            (result,) = await asyncio.gather(holder[0], return_exceptions=True)
            print("returned", getattr(result, "state", result), getattr(result, "cancelled", None))

    asyncio.run(main(sys.argv[1]))
    """
)


def test_cancelling_every_task_at_shutdown_does_not_hang_and_reports_the_write(tmp_path):
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    try:
        done = subprocess.run(
            [sys.executable, "-c", _SCRIPT, str(tmp_path / "snapshots")],
            capture_output=True,
            text=True,
            timeout=15,
            env=env,
        )
    except subprocess.TimeoutExpired:
        pytest.fail("the event loop hung after the inner write task was cancelled")
    assert done.returncode == 0, done.stderr
    assert "returned write_interrupted True" in done.stdout
