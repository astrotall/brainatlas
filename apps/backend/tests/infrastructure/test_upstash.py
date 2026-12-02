import asyncio
import json
import logging
from base64 import b64encode
from collections.abc import Callable
from functools import partial
from uuid import UUID

import httpx
import pytest
from upstash_redis.asyncio import Redis
from upstash_redis.errors import UpstashError

from neuroctivity.application.errors import DependencyUnavailableError, StoreUnreachableError
from neuroctivity.infrastructure.redis_scripts import CLAIM_TOKEN
from neuroctivity.infrastructure.redis_store import RedisKeys, RedisReviewStore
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


@pytest.mark.parametrize("error", [ZeroDivisionError, ValueError, AttributeError, AssertionError])
def test_a_programming_error_is_not_disguised_as_an_outage(error: type[Exception]) -> None:
    runner = BoundedScriptRunner(failing(error()), timeout_seconds=1)

    with pytest.raises(error):
        asyncio.run(runner.run(CLAIM_TOKEN, ("k",), ("300",)))


URL = "https://example.invalid"
KEYS = ["k", "ключ"]
ARGS = ["300", "текст 🧠", ""]
NOT_UTF8 = b64encode(b"\xff\xfe").decode()

Respond = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def serve(monkeypatch: pytest.MonkeyPatch) -> Callable[[Respond], None]:
    real_client = httpx.AsyncClient

    def install(respond: Respond) -> None:
        mocked = partial(real_client, transport=httpx.MockTransport(respond))
        monkeypatch.setattr(httpx, "AsyncClient", mocked)

    return install


def answered(body: bytes) -> Respond:
    return lambda _request: httpx.Response(200, content=body)


def encoded(value: str) -> str:
    return b64encode(value.encode()).decode()


def test_sends_the_same_request_and_reads_the_same_answer_as_the_official_client(
    serve: Callable[[Respond], None],
) -> None:
    requests: list[httpx.Request] = []
    body = json.dumps({"result": [1, encoded("отзыв"), None, [encoded("🧠"), ""], "OK"]}).encode()

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=body)

    serve(respond)
    official = Redis(url=URL, token="t", rest_retries=0, allow_telemetry=False, read_your_writes=False)

    async def both() -> tuple[object, object]:
        ours = await UpstashEvaluate(URL, "t")(CLAIM_TOKEN.source, KEYS, ARGS)
        return ours, await official.eval(CLAIM_TOKEN.source, keys=KEYS, args=ARGS)

    ours, theirs = asyncio.run(both())

    assert ours == theirs == [1, "отзыв", None, ["🧠", ""], "OK"]
    [sent, expected] = requests
    assert (sent.method, sent.url, sent.content) == (expected.method, expected.url, expected.content)
    assert dict(sent.headers) == dict(expected.headers)
    assert sent.extensions["timeout"] == expected.extensions["timeout"]


def test_a_token_that_cannot_be_a_header_fails_the_call_and_not_the_start_of_the_app() -> None:
    evaluate = UpstashEvaluate(URL, "tokén")

    with pytest.raises(UnicodeEncodeError):
        asyncio.run(evaluate(CLAIM_TOKEN.source, KEYS, ARGS))


@pytest.mark.parametrize(
    ("body", "cause"),
    [
        (
            json.dumps({"result": [1, 0, encoded("id"), [encoded("text"), NOT_UTF8]]}).encode(),
            "UnicodeDecodeError",
        ),
        (b'{"result":"abc"}', "Error"),
        ('{"result":"é"}'.encode(), "ValueError"),
        (b'{"result":"\xff"}', "UnicodeDecodeError"),
        (b"null", "AttributeError"),
        (b"[]", "AttributeError"),
        (b'"x"', "AttributeError"),
        (b"{}", "KeyError"),
        (b'{"result":{}}', "UpstashError"),
    ],
    ids=[
        "value-not-utf8",
        "not-base64",
        "base64-not-ascii",
        "body-not-utf8",
        "null",
        "list",
        "string",
        "no-result",
        "result-object",
    ],
)
def test_an_undecodable_provider_answer_is_a_store_failure_with_its_operation(
    body: bytes, cause: str, serve: Callable[[Respond], None]
) -> None:
    serve(answered(body))
    runner = BoundedScriptRunner(UpstashEvaluate(URL, "t"), timeout_seconds=1)
    store = RedisReviewStore(runner, RedisKeys("prod"), 60)

    for operation, call in (
        ("list_pending", lambda: store.list_pending(10)),
        ("list_approved", lambda: store.list_approved(6)),
        ("read_hash", lambda: store.lookup(UUID(int=1))),
    ):
        with pytest.raises(DependencyUnavailableError) as raised:
            asyncio.run(call())
        assert type(raised.value) is DependencyUnavailableError
        assert raised.value.log_fields == {"operation": operation, "error": cause}
        assert raised.value.__cause__ is None


@pytest.mark.parametrize(
    ("status", "reply", "expected"),
    [
        (400, f"WRONGTYPE {PROVIDER_MESSAGE}", DependencyUnavailableError),
        (401, PROVIDER_MESSAGE, DependencyUnavailableError),
        (400, "ERR max requests limit exceeded. Limit: 500000", StoreUnreachableError),
    ],
    ids=["wrong-type", "wrong-token", "quota"],
)
def test_an_upstash_error_reply_is_classified_from_the_real_response(
    status: int, reply: str, expected: type[DependencyUnavailableError], serve: Callable[[Respond], None]
) -> None:
    serve(lambda _request: httpx.Response(status, json={"error": reply}))
    runner = BoundedScriptRunner(UpstashEvaluate(URL, "t"), timeout_seconds=1)

    with pytest.raises(DependencyUnavailableError) as raised:
        asyncio.run(runner.run(CLAIM_TOKEN, KEYS, ARGS))

    assert type(raised.value) is expected
    assert raised.value.log_fields == {"operation": "claim_token", "error": "UpstashError"}


def test_a_body_that_is_not_json_counts_as_unreachable(serve: Callable[[Respond], None]) -> None:
    serve(answered(b"<html>502</html>"))
    runner = BoundedScriptRunner(UpstashEvaluate(URL, "t"), timeout_seconds=1)

    with pytest.raises(StoreUnreachableError) as raised:
        asyncio.run(runner.run(CLAIM_TOKEN, KEYS, ARGS))

    assert raised.value.log_fields == {"operation": "claim_token", "error": "JSONDecodeError"}


def test_a_request_that_cannot_be_encoded_is_a_programming_error_not_a_store_failure(
    serve: Callable[[Respond], None],
) -> None:
    serve(answered(b'{"result":1}'))
    runner = BoundedScriptRunner(UpstashEvaluate(URL, "t"), timeout_seconds=1)

    with pytest.raises(UnicodeEncodeError):
        asyncio.run(runner.run(CLAIM_TOKEN, KEYS, [chr(0xD800)]))


@pytest.mark.parametrize("error", [ValueError, AttributeError])
def test_a_programming_error_while_sending_stays_visible(
    error: type[Exception], serve: Callable[[Respond], None]
) -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise error

    serve(broken)
    runner = BoundedScriptRunner(UpstashEvaluate(URL, "t"), timeout_seconds=1)

    with pytest.raises(error):
        asyncio.run(runner.run(CLAIM_TOKEN, KEYS, ARGS))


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
