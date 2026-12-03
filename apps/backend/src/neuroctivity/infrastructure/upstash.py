import asyncio
import json
from collections.abc import Awaitable, Callable, Sequence

import httpx
from upstash_redis.errors import UpstashError
from upstash_redis.http import format_response, make_headers

from neuroctivity.application.errors import Dependency, DependencyUnavailableError, StoreUnreachableError
from neuroctivity.infrastructure.redis_scripts import Script


class UndecodableAnswerError(Exception):
    def __init__(self, cause: str) -> None:
        super().__init__(cause)
        self.cause = cause


REDIS_FAILURES = (
    UpstashError,
    UndecodableAnswerError,
    httpx.HTTPError,
    TimeoutError,
    OSError,
    json.JSONDecodeError,
    KeyError,
    TypeError,
)
UNREACHABLE_FAILURES = (httpx.HTTPError, TimeoutError, OSError, json.JSONDecodeError)
UNDECODABLE_FAILURES = (ValueError, AttributeError)
QUOTA_REPLIES = ("ERR max requests limit exceeded", "ERR max daily request limit exceeded")

Evaluate = Callable[[str, list[str], list[str]], Awaitable[object]]


def is_unreachable(error: Exception) -> bool:
    if isinstance(error, UpstashError):
        return str(error).startswith(QUOTA_REPLIES)
    return isinstance(error, UNREACHABLE_FAILURES)


def failure_cause(error: Exception) -> str:
    return error.cause if isinstance(error, UndecodableAnswerError) else type(error).__name__


def decoded_answer(response: httpx.Response) -> object:
    try:
        answer: object = format_response(response.json(), "base64")
    except json.JSONDecodeError:
        raise
    except UNDECODABLE_FAILURES as error:
        raise UndecodableAnswerError(type(error).__name__) from None
    return answer


class UpstashEvaluate:
    def __init__(self, url: str, token: str) -> None:
        self._url = url
        self._headers = make_headers(token, "base64", allow_telemetry=False)
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(None))

    async def __call__(self, source: str, keys: list[str], args: list[str]) -> object:
        command = ["EVAL", source, len(keys), *keys, *args]
        response = await self._client.post(self._url, headers=self._headers, json=command)
        return decoded_answer(response)

    async def aclose(self) -> None:
        await self._client.aclose()


class BoundedScriptRunner:
    def __init__(self, evaluate: Evaluate, timeout_seconds: float) -> None:
        self._evaluate = evaluate
        self._timeout_seconds = timeout_seconds

    async def run(self, script: Script, keys: Sequence[str], args: Sequence[str]) -> object:
        try:
            async with asyncio.timeout(self._timeout_seconds):
                return await self._evaluate(script.source, list(keys), list(args))
        except REDIS_FAILURES as error:
            cause = failure_cause(error)
            if is_unreachable(error):
                raise StoreUnreachableError(script.name, cause) from None
            raise DependencyUnavailableError(Dependency.STORE, script.name, cause) from None
