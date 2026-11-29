from collections.abc import Sequence

import fakeredis

from neuroctivity.infrastructure.redis_scripts import Script


class FakeRedisRunner:
    def __init__(self, redis: fakeredis.FakeRedis | None = None) -> None:
        self.redis = redis or fakeredis.FakeRedis()

    async def run(self, script: Script, keys: Sequence[str], args: Sequence[str]) -> object:
        answer: object = self.redis.eval(script.source, len(keys), *keys, *args)
        return answer


COUNTED_SCRIPT = """
local calls = 0
local call = redis.call
redis.call = function(...)
  calls = calls + 1
  return call(...)
end
local result = (function()
{source}
end)()
redis.call = call
return {{calls, result}}
"""


class CountingRedisRunner(FakeRedisRunner):
    def __init__(self, redis: fakeredis.FakeRedis | None = None) -> None:
        super().__init__(redis)
        self.billed: list[tuple[str, int]] = []

    async def run(self, script: Script, keys: Sequence[str], args: Sequence[str]) -> object:
        counted = COUNTED_SCRIPT.format(source=script.source)
        calls, result = self.redis.eval(counted, len(keys), *keys, *args)
        self.billed.append((script.name, 1 + int(calls)))
        answer: object = result
        return answer

    def take(self) -> list[tuple[str, int]]:
        billed, self.billed = self.billed, []
        return billed
