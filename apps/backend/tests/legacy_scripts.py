from neuroctivity.infrastructure.redis_scripts import Script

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
