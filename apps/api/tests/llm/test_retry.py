import pytest

from invoice_agent.llm.retry import with_retry


class Flaky:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.calls = 0

    async def __call__(self) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            raise ConnectionError(f"failure {self.calls}")
        return "ok"


class RecordedSleep:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.delays.append(seconds)


def always(_: Exception) -> bool:
    return True


def never(_: Exception) -> bool:
    return False


async def test_returns_as_soon_as_a_call_succeeds() -> None:
    call, sleep = Flaky(failures=2), RecordedSleep()

    assert await with_retry(call, is_retryable=always, sleep=sleep) == "ok"
    assert call.calls == 3


async def test_waits_longer_after_each_failure() -> None:
    sleep = RecordedSleep()

    await with_retry(Flaky(failures=2), is_retryable=always, base_delay=1.0, sleep=sleep)

    first, second = sleep.delays
    assert 1.0 <= first <= 2.0
    assert 2.0 <= second <= 3.0


async def test_gives_up_after_the_last_attempt() -> None:
    call = Flaky(failures=5)

    with pytest.raises(ConnectionError, match="failure 3"):
        await with_retry(call, is_retryable=always, attempts=3, sleep=RecordedSleep())


async def test_does_not_retry_errors_that_will_not_go_away() -> None:
    call = Flaky(failures=1)

    with pytest.raises(ConnectionError):
        await with_retry(call, is_retryable=never, sleep=RecordedSleep())
    assert call.calls == 1
