import asyncio
import json
import logging

import httpx
import pytest
from upstash_redis.errors import UpstashError

from neuroctivity.application.errors import DependencyUnavailableError, StoreUnreachableError
from neuroctivity.infrastructure.redis_scripts import CLAIM_TOKEN
from neuroctivity.infrastructure.upstash import BoundedScriptRunner, Evaluate, UpstashEvaluate

PROVIDER_MESSAGE = "WRONGPASS invalid password for prod:review:secret"


def failing(error: Exception) -> Evaluate:
    async def evaluate(source: str, keys: list[str], args: list[str]) -> object:
        del source, keys, args
        raise error

    return evaluate


def answering(answer: object, calls: list[tuple[str, list[str], list[str]]]) -> Evaluate:
    async def evaluate(source: str, keys: list[str], args: list[str]) -> object:
        calls.append((source, keys, args))
        return answer

    return evaluate


def slow() -> Evaluate:
    async def evaluate(source: str, keys: list[str], args: list[str]) -> object:
        del source, keys, args
        await asyncio.sleep(10)
        return 1

    return evaluate


def test_passes_the_script_keys_and_arguments_through() -> None:
    calls: list[tuple[str, list[str], list[str]]] = []
    runner = BoundedScriptRunner(answering(1, calls), timeout_seconds=1)

    assert asyncio.run(runner.run(CLAIM_TOKEN, ("k",), ("300",))) == 1
    assert calls == [(CLAIM_TOKEN.source, ["k"], ["300"])]


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (UpstashError(PROVIDER_MESSAGE), DependencyUnavailableError),
        (UpstashError(f"ERR max requests limit exceeded {PROVIDER_MESSAGE}"), StoreUnreachableError),
        (UpstashError(f"ERR max daily request limit exceeded {PROVIDER_MESSAGE}"), StoreUnreachableError),
        (UpstashError(f"{PROVIDER_MESSAGE} ERR max requests limit exceeded"), DependencyUnavailableError),
        (httpx.ConnectError(PROVIDER_MESSAGE), StoreUnreachableError),
        (httpx.ReadTimeout(PROVIDER_MESSAGE), StoreUnreachableError),
        (OSError(PROVIDER_MESSAGE), StoreUnreachableError),
        (json.JSONDecodeError(PROVIDER_MESSAGE, "doc", 0), StoreUnreachableError),
        (KeyError(PROVIDER_MESSAGE), DependencyUnavailableError),
        (TypeError(PROVIDER_MESSAGE), DependencyUnavailableError),
    ],
)
def test_a_provider_failure_becomes_unavailable_carrying_only_the_script_and_the_error_type(
    error: Exception, expected: type[DependencyUnavailableError], caplog: pytest.LogCaptureFixture
) -> None:
    runner = BoundedScriptRunner(failing(error), timeout_seconds=1)

    with caplog.at_level(logging.DEBUG), pytest.raises(DependencyUnavailableError) as raised:
        asyncio.run(runner.run(CLAIM_TOKEN, ("k",), ("300",)))

    assert type(raised.value) is expected
    assert raised.value.__cause__ is None
    assert raised.value.log_fields == {"operation": CLAIM_TOKEN.name, "error": type(error).__name__}
    assert PROVIDER_MESSAGE not in str(raised.value)
    assert [record for record in caplog.records if record.name.startswith("neuroctivity")] == []


def test_a_hanging_call_is_cut_off_at_the_timeout() -> None:
    runner = BoundedScriptRunner(slow(), timeout_seconds=0.01)

    with pytest.raises(StoreUnreachableError):
        asyncio.run(runner.run(CLAIM_TOKEN, ("k",), ("300",)))


def test_a_programming_error_is_not_disguised_as_an_outage() -> None:
    runner = BoundedScriptRunner(failing(ZeroDivisionError()), timeout_seconds=1)

    with pytest.raises(ZeroDivisionError):
        asyncio.run(runner.run(CLAIM_TOKEN, ("k",), ("300",)))


def test_builds_a_client_without_contacting_upstash() -> None:
    evaluate = UpstashEvaluate("https://example.invalid", "token")

    assert callable(evaluate)


def test_closing_the_client_refuses_later_calls_without_contacting_upstash() -> None:
    evaluate = UpstashEvaluate("https://example.invalid", "token")

    async def call_after_close() -> object:
        await evaluate.aclose()
        return await evaluate(CLAIM_TOKEN.source, ["k"], ["300"])

    with pytest.raises(RuntimeError, match="closed"):
        asyncio.run(call_after_close())
