from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Script:
    name: str
    source: str


CREATE_REVIEW = Script(
    "create_review",
    """
if redis.call('EXISTS', KEYS[1]) == 1 then return 0 end
local fields = {'rating', ARGV[1], 'text', ARGV[2], 'lang', ARGV[3], 'status', ARGV[4], 'created_at', ARGV[5]}
if ARGV[7] ~= '' then
  fields[#fields + 1] = 'name'
  fields[#fields + 1] = ARGV[7]
end
redis.call('HSET', KEYS[1], unpack(fields))
redis.call('ZADD', KEYS[2], ARGV[5], ARGV[6])
return 1
""",
)

PUBLISHED_MEMBER = """
local function published_member(id, values)
  local parts = {#id .. ':' .. id}
  for i = 1, #values do
    local value = values[i] or ''
    parts[i + 1] = #value .. ':' .. value
  end
  return table.concat(parts, '|')
end

local function rebuild_published(published, approved, prefix, names)
  local ids = redis.call('ZRANGE', approved, 0, -1, 'WITHSCORES')
  local batch = {}
  for i = 1, #ids, 2 do
    batch[#batch + 1] = ids[i + 1]
    batch[#batch + 1] = published_member(ids[i], redis.call('HMGET', prefix .. ids[i], unpack(names)))
    if #batch >= 256 then
      redis.call('ZADD', published, unpack(batch))
      batch = {}
    end
  end
  if #batch > 0 then redis.call('ZADD', published, unpack(batch)) end
  return #ids
end
"""

PUBLISHED_PAGE = """
local function page_of(rows, first, size)
  local out = {0}
  local last = math.min(#rows, first + 2 * size - 1)
  for i = first, last do out[#out + 1] = rows[i] end
  if #rows > last then out[1] = 1 end
  return out
end
"""

LIST_APPROVED = Script(
    "list_approved",
    PUBLISHED_MEMBER
    + PUBLISHED_PAGE
    + """
local size = tonumber(ARGV[1])
local rows = redis.call('ZREVRANGE', KEYS[1], 0, size, 'WITHSCORES')
if #rows == 0 and rebuild_published(KEYS[1], KEYS[2], ARGV[2], {unpack(ARGV, 3)}) > 0 then
  rows = redis.call('ZREVRANGE', KEYS[1], 0, size, 'WITHSCORES')
end
return page_of(rows, 1, size)
""",
)

LIST_APPROVED_AFTER = Script(
    "list_approved_after",
    PUBLISHED_MEMBER
    + PUBLISHED_PAGE
    + """
local size = tonumber(ARGV[1])
local score = ARGV[2]
local position = ARGV[3]
local window = size + 1 + tonumber(ARGV[4])

local function shown(member)
  for i = 1, #position do
    local stored, wanted = string.byte(member, i) or -1, string.byte(position, i)
    if stored ~= wanted then return stored > wanted end
  end
  return true
end

local function read_after()
  local rows = redis.call('ZREVRANGEBYSCORE', KEYS[1], score, '-inf', 'WITHSCORES', 'LIMIT', 0, window)
  local skip = 0
  while 2 * skip < #rows and tonumber(rows[2 * skip + 2]) == tonumber(score) and shown(rows[2 * skip + 1]) do
    skip = skip + 1
  end
  if #rows < 2 * window or #rows - 2 * skip >= 2 * (size + 1) then return rows, skip end
  local ties = redis.call('ZREVRANGEBYSCORE', KEYS[1], score, score)
  skip = 0
  for i = 1, #ties do
    if shown(ties[i]) then skip = skip + 1 end
  end
  return redis.call('ZREVRANGEBYSCORE', KEYS[1], score, '-inf', 'WITHSCORES', 'LIMIT', skip, size + 1), 0
end

local rows, skip = read_after()
if #rows == 0 and redis.call('EXISTS', KEYS[1]) == 0
  and rebuild_published(KEYS[1], KEYS[2], ARGV[5], {unpack(ARGV, 6)}) > 0 then
  rows, skip = read_after()
end
return page_of(rows, 2 * skip + 1, size)
""",
)

ACQUIRE_WINDOWS = Script(
    "acquire_windows",
    """
local n = #KEYS
local counts = redis.call('MGET', unpack(KEYS))
for i = 1, n do
  if tonumber(counts[i] or '0') >= tonumber(ARGV[i]) then return i end
end
for i = 1, n do
  if redis.call('INCR', KEYS[i]) == 1 then redis.call('EXPIRE', KEYS[i], ARGV[n + i]) end
end
return 0
""",
)

RELEASE_WINDOWS = Script(
    "release_windows",
    """
for i = 1, #KEYS do
  if redis.call('DECR', KEYS[i]) < 0 then redis.call('DEL', KEYS[i]) end
end
return 1
""",
)

COUNT_QUESTION = Script(
    "count_question",
    """
return redis.call('INCR', KEYS[1])
""",
)

READ_QUESTION_COUNT = Script(
    "read_question_count",
    """
return redis.call('GET', KEYS[1]) or '0'
""",
)

CLAIM_TOKEN = Script(
    "claim_token",
    """
if redis.call('SET', KEYS[1], '1', 'NX', 'EX', ARGV[1]) then return 1 end
return 0
""",
)

READ_HASH = Script(
    "read_hash",
    """
return redis.call('HGETALL', KEYS[1])
""",
)

APPROVE_REVIEW = Script(
    "approve_review",
    PUBLISHED_MEMBER
    + """
local names = {unpack(ARGV, 7)}
local values = redis.call('HMGET', KEYS[1], unpack(names))
local status = values[1]
if not status then return '' end
if status ~= ARGV[2] then return status end
redis.call('HSET', KEYS[1], 'status', ARGV[3], ARGV[4], ARGV[5])
values[1] = ARGV[3]
for i = 1, #names do
  if names[i] == ARGV[4] then values[i] = ARGV[5] end
end
redis.call('ZREM', KEYS[2], ARGV[1])
redis.call('ZADD', KEYS[3], values[2], ARGV[1])
redis.call('ZADD', KEYS[4], values[2], published_member(ARGV[1], values))
if redis.call('ZCARD', KEYS[3]) ~= redis.call('ZCARD', KEYS[4]) then
  redis.call('DEL', KEYS[4])
  rebuild_published(KEYS[4], KEYS[3], ARGV[6], names)
end
return status
""",
)

REJECT_REVIEW = Script(
    "reject_review",
    """
local status = redis.call('HGET', KEYS[1], 'status')
if not status then return '' end
if status ~= ARGV[2] then return status end
for i = 5, #ARGV do redis.call('HDEL', KEYS[1], ARGV[i]) end
redis.call('HSET', KEYS[1], 'status', ARGV[3])
redis.call('EXPIRE', KEYS[1], ARGV[4])
redis.call('ZREM', KEYS[2], ARGV[1])
return status
""",
)

LIST_PENDING = Script(
    "list_pending",
    """
local ids = redis.call('ZRANGE', KEYS[1], 0, tonumber(ARGV[1]) - 1)
local out = {redis.call('ZCARD', KEYS[1]), 0}
for _, id in ipairs(ids) do
  local fields = redis.call('HGETALL', ARGV[2] .. id)
  if #fields == 0 then
    redis.call('ZREM', KEYS[1], id)
    out[1] = out[1] - 1
    out[2] = out[2] + 1
  else
    table.insert(out, id)
    table.insert(out, fields)
  end
end
return out
""",
)

RECORD_VISIT = Script(
    "record_visit",
    """
local window = redis.call('INCR', KEYS[1])
if window == 1 then redis.call('EXPIRE', KEYS[1], ARGV[5]) end
local visitor_unit = tonumber(ARGV[8])
if window % visitor_unit > tonumber(ARGV[3]) then return -1 end
if math.floor(window / visitor_unit) >= tonumber(ARGV[4]) then return -2 end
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
if added == 1 then redis.call('INCRBY', KEYS[1], ARGV[8]) end
return added
""",
)

READ_VISIT_STATS = Script(
    "read_visit_stats",
    """
local meta = redis.call('HMGET', KEYS[1], 'day', 'closed')
local open = meta[1]
if not open then return {0, 0} end
local count = redis.call('PFCOUNT', ARGV[2] .. open)
local today = 0
if open >= ARGV[1] then today = count end
return {today, tonumber(meta[2] or '0') + count}
""",
)

REMEMBER_PROMPT = Script(
    "remember_prompt",
    """
redis.call('HSET', KEYS[1], 'review', ARGV[1], 'card_chat', ARGV[2], 'card_message', ARGV[3])
redis.call('EXPIRE', KEYS[1], ARGV[4])
return 1
""",
)
