import asyncio
import json
import logging
from collections.abc import Awaitable, Callable, Sequence

import httpx
from upstash_redis.asyncio import Redis
from upstash_redis.errors import UpstashError

from neuroctivity.application.errors import Dependency, DependencyUnavailableError, StoreUnreachableError
from neuroctivity.infrastructure.redis_scripts import Script

logger = logging.getLogger(__name__)

REDIS_FAILURES = (
    UpstashError,
    httpx.HTTPError,
    TimeoutError,
    OSError,
    json.JSONDecodeError,
    KeyError,
    TypeError,
)
UNREACHABLE_FAILURES = (httpx.HTTPError, TimeoutError, OSError, json.JSONDecodeError)
QUOTA_REPLIES = ("ERR max requests limit exceeded", "ERR max daily request limit exceeded")

Evaluate = Callable[[str, list[str], list[str]], Awaitable[object]]


def is_unreachable(error: Exception) -> bool:
    if isinstance(error, UpstashError):
        return str(error).startswith(QUOTA_REPLIES)
    return isinstance(error, UNREACHABLE_FAILURES)


class UpstashEvaluate:
    def __init__(self, url: str, token: str) -> None:
        self._redis = Redis(
            url=url, token=token, rest_retries=0, allow_telemetry=False, read_your_writes=False
        )

    async def __call__(self, source: str, keys: list[str], args: list[str]) -> object:
        answer: object = await self._redis.eval(source, keys=keys, args=args)
        return answer

    async def aclose(self) -> None:
        await self._redis.close()


class BoundedScriptRunner:
    def __init__(self, evaluate: Evaluate, timeout_seconds: float) -> None:
        self._evaluate = evaluate
        self._timeout_seconds = timeout_seconds

    async def run(self, script: Script, keys: Sequence[str], args: Sequence[str]) -> object:
        try:
            async with asyncio.timeout(self._timeout_seconds):
                return await self._evaluate(script.source, list(keys), list(args))
        except REDIS_FAILURES as error:
            logger.warning("redis_unavailable", extra={"script": script.name, "error": type(error).__name__})
            if is_unreachable(error):
                raise StoreUnreachableError from None
            raise DependencyUnavailableError(Dependency.STORE) from None
