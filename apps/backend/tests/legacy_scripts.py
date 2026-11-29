import asyncio

from neuroctivity.application.ports import RecordedVisit
from neuroctivity.domain.rate_limit import window_index
from neuroctivity.domain.visit import VISIT_WINDOW_SECONDS, next_visit_day
from neuroctivity.infrastructure.redis_scripts import Script
from neuroctivity.infrastructure.redis_store import RedisKeys, ScriptRunner

LEGACY_LIST_APPROVED = Script(
    "legacy_list_approved",
    """
local ids = redis.call('ZREVRANGE', KEYS[1], 0, tonumber(ARGV[1]) - 1)
local out = {}
for _, id in ipairs(ids) do
  table.insert(out, id)
  table.insert(out, redis.call('HGETALL', ARGV[2] .. id))
end
return out
""",
)

LEGACY_APPROVE_REVIEW = Script(
    "legacy_approve_review",
    """
local status = redis.call('HGET', KEYS[1], 'status')
if not status then return '' end
if status ~= ARGV[2] then return status end
local created = redis.call('HGET', KEYS[1], 'created_at')
redis.call('HSET', KEYS[1], 'status', ARGV[3], ARGV[4], ARGV[5])
redis.call('ZREM', KEYS[2], ARGV[1])
redis.call('ZADD', KEYS[3], created, ARGV[1])
return status
""",
)

LEGACY_ACQUIRE_WINDOWS = Script(
    "legacy_acquire_windows",
    """
local n = #KEYS
for i = 1, n do
  local count = tonumber(redis.call('GET', KEYS[i]) or '0')
  if count >= tonumber(ARGV[i]) then return i end
end
for i = 1, n do
  redis.call('INCR', KEYS[i])
  if redis.call('TTL', KEYS[i]) < 0 then redis.call('EXPIRE', KEYS[i], ARGV[n + i]) end
end
return 0
""",
)

LEGACY_RECORD_VISIT = Script(
    "legacy_record_visit",
    """
local requests = redis.call('HINCRBY', KEYS[1], 'requests', 1)
if requests == 1 then redis.call('EXPIRE', KEYS[1], ARGV[5]) end
if requests > tonumber(ARGV[3]) then return -1 end
if tonumber(redis.call('HGET', KEYS[1], 'visitors') or '0') >= tonumber(ARGV[4]) then return -2 end
local day = ARGV[1]
local open = redis.call('HGET', KEYS[2], 'day')
if open and open > day and open <= ARGV[7] then day = open end
if open ~= day then
  if open then
    redis.call('HINCRBY', KEYS[2], 'closed', redis.call('PFCOUNT', ARGV[6] .. open))
    redis.call('DEL', ARGV[6] .. open)
  end
  redis.call('HSET', KEYS[2], 'day', day)
end
local added = redis.call('PFADD', ARGV[6] .. day, ARGV[2])
if added == 1 then redis.call('HINCRBY', KEYS[1], 'visitors', 1) end
return added
""",
)


def legacy_window_key(prefix: str, recorded: RecordedVisit) -> str:
    return f"{prefix}:rl:visit:{recorded.client}:{window_index(recorded.now, VISIT_WINDOW_SECONDS)}"


def record_legacy_visit(runner: ScriptRunner, prefix: str, recorded: RecordedVisit) -> object:
    keys = RedisKeys(prefix)
    args = [
        recorded.day,
        recorded.visitor,
        str(recorded.limits.requests_per_hour),
        str(recorded.limits.visitors_per_hour),
        str(VISIT_WINDOW_SECONDS),
        keys.visit_day(),
        next_visit_day(recorded.day),
    ]
    return asyncio.run(
        runner.run(LEGACY_RECORD_VISIT, [legacy_window_key(prefix, recorded), keys.visit_meta()], args)
    )
