import asyncio

from invoice_agent.maintenance.periodic import Periodic


async def test_runs_the_job_repeatedly_and_survives_failures() -> None:
    runs: list[int] = []

    async def job() -> None:
        runs.append(len(runs))
        if len(runs) == 1:
            raise RuntimeError("first run fails")

    periodic = Periodic(job, interval=0.01, name="test-job")
    periodic.start()
    await asyncio.sleep(0.1)
    await periodic.stop()

    assert len(runs) >= 3
    count = len(runs)
    await asyncio.sleep(0.03)
    assert len(runs) == count


async def test_stopping_before_starting_does_nothing() -> None:
    async def job() -> None:
        raise AssertionError("never runs")

    await Periodic(job, interval=1, name="idle").stop()
