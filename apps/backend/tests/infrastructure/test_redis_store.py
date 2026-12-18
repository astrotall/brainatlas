import asyncio
import logging
from collections.abc import Callable, Coroutine, Sequence
from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import pytest

from neuroctivity.application.errors import (
    DamagedRecordError,
    Dependency,
    DependencyUnavailableError,
    StoreUnreachableError,
)
from neuroctivity.application.ports import MessageRef, PromptEntry, RecordedVisit, VisitCounts, VisitOutcome
from neuroctivity.config import MAX_VISIT_LIMIT_PER_HOUR
from neuroctivity.domain.rate_limit import ReviewLimits, question_window
from neuroctivity.domain.review import Language, ReviewPosition, ReviewStatus, StoredReview, to_milliseconds
from neuroctivity.domain.visit import VisitLimits
from neuroctivity.infrastructure.redis_scripts import Script
from neuroctivity.infrastructure.redis_store import (
    VISITOR_UNIT,
    RedisKeys,
    RedisPromptBook,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
    RedisReviewStore,
    RedisUpdateLedger,
    RedisVisitCounter,
    as_text,
    parse_listing,
)
from tests.fakes import T0
from tests.legacy_scripts import legacy_window_key, record_legacy_visit
from tests.redis_runner import FakeRedisRunner

KEYS = RedisKeys("prod")
TOMBSTONE_SECONDS = 30 * 24 * 60 * 60
WINDOWS = ReviewLimits(per_hour=3, per_day=10, global_per_day=200).windows()
REVIEW = StoredReview(
    id=UUID(int=1),
    rating=5,
    text="Хороший курс.",
    lang=Language.RU,
    status=ReviewStatus.PENDING,
    created_at=T0,
)
GOOD_FIELDS = [
    "rating",
    "5",
    "text",
    "Хороший курс.",
    "lang",
    "ru",
    "status",
    "approved",
    "created_at",
    "1795862400000",
]


class CannedRunner:
    def __init__(self, answer: object) -> None:
        self.answer = answer
        self.calls: list[tuple[str, list[str], list[str]]] = []

    async def run(self, script: Script, keys: Sequence[str], args: Sequence[str]) -> object:
        self.calls.append((script.name, list(keys), list(args)))
        return self.answer


def test_keys_carry_the_prefix_and_never_the_raw_token() -> None:
    key = KEYS.token("secret-token")

    assert key.startswith("prod:turnstile:")
    assert "secret-token" not in key
    assert KEYS.review(REVIEW.id) == f"prod:review:{REVIEW.id}"
    assert KEYS.index(ReviewStatus.PENDING) == "prod:reviews:pending"


def test_two_prefixes_never_share_a_key() -> None:
    assert RedisKeys("preview").review(REVIEW.id) != KEYS.review(REVIEW.id)


def test_a_new_review_is_written_as_a_hash_and_indexed_as_pending() -> None:
    runner = FakeRedisRunner()

    asyncio.run(RedisReviewStore(runner, KEYS, TOMBSTONE_SECONDS).add_pending(REVIEW))

    stored = runner.redis.hgetall(KEYS.review(REVIEW.id))
    assert {as_text(key): as_text(value) for key, value in stored.items()} == {
        "rating": "5",
        "text": "Хороший курс.",
        "lang": "ru",
        "status": "pending",
        "created_at": "1795861800000",
    }
    assert runner.redis.zscore(KEYS.index(ReviewStatus.PENDING), str(REVIEW.id)) == 1795861800000
    assert runner.redis.zcard(KEYS.index(ReviewStatus.APPROVED)) == 0


def test_an_existing_id_is_never_overwritten() -> None:
    runner = FakeRedisRunner()
    store = RedisReviewStore(runner, KEYS, TOMBSTONE_SECONDS)
    asyncio.run(store.add_pending(REVIEW))

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(store.add_pending(replace(REVIEW, text="Overwritten text.")))

    assert runner.redis.hget(KEYS.review(REVIEW.id), "text") == "Хороший курс.".encode()


def test_every_rate_counter_gets_a_ttl() -> None:
    runner = FakeRedisRunner()

    asyncio.run(RedisRateLimiter(runner, KEYS).acquire("client", WINDOWS, T0))

    ttls = {key.decode(): runner.redis.ttl(key) for key in runner.redis.scan_iter("prod:rl:*")}
    assert len(ttls) == 3
    assert all(0 < ttl <= 86400 for ttl in ttls.values())


def test_only_the_first_increment_of_a_window_sets_its_ttl() -> None:
    runner = FakeRedisRunner()
    limiter = RedisRateLimiter(runner, KEYS)
    hour_key = KEYS.window(WINDOWS[0], "client", T0)
    asyncio.run(limiter.acquire("client", WINDOWS, T0))
    runner.redis.expire(hour_key, 7200)

    asyncio.run(limiter.acquire("client", WINDOWS, T0))

    assert runner.redis.get(hour_key) == b"2"
    assert 3600 < runner.redis.ttl(hour_key) <= 7200


def test_a_release_keeps_the_ttl_of_a_live_window_and_leaves_no_key_behind_for_an_expired_one() -> None:
    runner = FakeRedisRunner()
    limiter = RedisRateLimiter(runner, KEYS)
    windows = (question_window(60),)
    key = KEYS.window(windows[0], "global", T0)
    for _ in range(2):
        asyncio.run(limiter.acquire("global", windows, T0))

    asyncio.run(limiter.release("global", windows, T0))
    assert key == f"prod:rl:question-hour:global:{int(T0.timestamp()) // 3600}"
    assert runner.redis.get(key) == b"1"
    assert 0 < runner.redis.ttl(key) <= 3600

    runner.redis.delete(key)
    asyncio.run(limiter.release("global", windows, T0))
    assert runner.redis.exists(key) == 0


def test_the_question_total_has_one_permanent_key_per_environment() -> None:
    runner = FakeRedisRunner()
    production = RedisQuestionCounter(runner, RedisKeys("prod"))
    preview = RedisQuestionCounter(runner, RedisKeys("preview"))

    for counter in (production, production, preview):
        asyncio.run(counter.add())

    assert [asyncio.run(counter.total()) for counter in (production, preview)] == [2, 1]
    assert sorted(runner.redis.scan_iter("*")) == [b"preview:questions:total", b"prod:questions:total"]
    assert runner.redis.ttl("prod:questions:total") == -1


@pytest.mark.parametrize("stored", ["", "many", "-1", "1.5", b"\xff"])
def test_a_damaged_question_total_fails_closed(stored: str | bytes) -> None:
    runner = FakeRedisRunner()
    runner.redis.set(KEYS.question_total(), stored)

    with pytest.raises(DependencyUnavailableError) as raised:
        asyncio.run(RedisQuestionCounter(runner, KEYS).total())

    assert raised.value.log_fields == {"operation": "read_question_count", "error": "MalformedRecordError"}


@pytest.mark.parametrize("answer", [7, "7", b"7"])
def test_a_question_total_is_read_from_any_integer_form(answer: object) -> None:
    assert asyncio.run(RedisQuestionCounter(CannedRunner(answer), KEYS).total()) == 7


def test_a_claimed_token_expires_after_its_lifetime() -> None:
    runner = FakeRedisRunner()

    asyncio.run(RedisReplayGuard(runner, KEYS, 300).claim("token"))

    assert 0 < runner.redis.ttl(KEYS.token("token")) <= 300


@pytest.mark.parametrize("answer", [None, "1", 2, -1, [0], True, b"0"])
def test_an_unexpected_claim_answer_fails_closed(answer: object) -> None:
    guard = RedisReplayGuard(CannedRunner(answer), KEYS, 300)

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(guard.claim("token"))


@pytest.mark.parametrize("answer", [None, "x", 4, -1, [1], 1.5])
def test_an_unexpected_limiter_answer_fails_closed(answer: object) -> None:
    limiter = RedisRateLimiter(CannedRunner(answer), KEYS)

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(limiter.acquire("client", WINDOWS, T0))


@pytest.mark.parametrize(("answer", "window"), [("2", 1), (b"3", 2)])
def test_a_string_limiter_answer_is_read_as_the_window_number(answer: object, window: int) -> None:
    exceeded = asyncio.run(RedisRateLimiter(CannedRunner(answer), KEYS).acquire("client", WINDOWS, T0))

    assert exceeded is WINDOWS[window]


@pytest.mark.parametrize("answer", [None, "x", 1, {"a": 1}])
def test_a_listing_that_is_not_a_list_fails_closed(answer: object) -> None:
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(store.list_approved(10))


def with_field(name: str, value: str) -> list[str]:
    fields = dict(zip(GOOD_FIELDS[::2], GOOD_FIELDS[1::2], strict=True))
    fields[name] = value
    return [item for pair in fields.items() for item in pair]


def without_field(name: str) -> list[str]:
    fields = dict(zip(GOOD_FIELDS[::2], GOOD_FIELDS[1::2], strict=True))
    del fields[name]
    return [item for pair in fields.items() for item in pair]


@pytest.mark.parametrize(
    "record",
    [
        ["not-a-uuid", GOOD_FIELDS],
        [str(UUID(int=2)), []],
        [str(UUID(int=2)), GOOD_FIELDS[:-1]],
        [str(UUID(int=2)), with_field("rating", "6")],
        [str(UUID(int=2)), with_field("rating", "five")],
        [str(UUID(int=2)), with_field("rating", chr(0x0665))],
        [str(UUID(int=2)), with_field("lang", "de")],
        [str(UUID(int=2)), with_field("status", "published")],
        [str(UUID(int=2)), with_field("text", "")],
        [str(UUID(int=2)), with_field("text", "x" * 1001)],
        [str(UUID(int=2)), with_field("created_at", "yesterday")],
        [str(UUID(int=2)), with_field("translation_en", "x" * 1001)],
        [str(UUID(int=2)), without_field("text")],
        [str(UUID(int=2)), [1, 2]],
        [str(UUID(int=2)), "flat"],
    ],
)
def test_skips_a_malformed_record_and_keeps_the_good_ones(record: list[object]) -> None:
    listed = parse_listing([str(UUID(int=1)), GOOD_FIELDS, *record])

    assert [review.id.int for review in listed] == [1]


def test_reads_bytes_from_a_redis_client_and_strings_from_the_rest_api() -> None:
    as_bytes = parse_listing([str(UUID(int=1)).encode(), [field.encode() for field in GOOD_FIELDS]])
    as_text = parse_listing([str(UUID(int=1)), GOOD_FIELDS])

    assert as_bytes == as_text


def test_an_empty_translation_slot_is_no_translation() -> None:
    [review] = parse_listing([str(UUID(int=1)), [*GOOD_FIELDS, "translation_en", ""]])

    assert review.translations == {}


@pytest.mark.parametrize("answer", [0, None, True, "1", [1]])
def test_a_create_that_is_not_confirmed_fails_closed(answer: object) -> None:
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(store.add_pending(REVIEW))


PROMPT = MessageRef(chat_id=4242, message_id=77)
ENTRY = PromptEntry(review_id=REVIEW.id, card=MessageRef(chat_id=4242, message_id=70))


def stored(runner: FakeRedisRunner) -> RedisReviewStore:
    store = RedisReviewStore(runner, KEYS, TOMBSTONE_SECONDS)
    asyncio.run(store.add_pending(replace(REVIEW, translations={})))
    return store


def test_a_rejected_review_keeps_only_its_status_and_time_and_expires() -> None:
    runner = FakeRedisRunner()
    store = stored(runner)

    asyncio.run(store.reject(REVIEW.id))

    key = KEYS.review(REVIEW.id)
    assert set(runner.redis.hgetall(key)) == {b"status", b"created_at"}
    assert runner.redis.hget(key, "status") == b"rejected"
    assert 0 < runner.redis.ttl(key) <= TOMBSTONE_SECONDS
    assert runner.redis.zcard(KEYS.index(ReviewStatus.PENDING)) == 0
    assert runner.redis.zcard(KEYS.index(ReviewStatus.APPROVED)) == 0


def test_an_approved_review_moves_to_the_approved_index_at_its_creation_time_and_never_expires() -> None:
    runner = FakeRedisRunner()
    store = stored(runner)

    asyncio.run(store.approve(REVIEW.id, Language.EN, "Good course."))

    key = KEYS.review(REVIEW.id)
    assert runner.redis.hget(key, "translation_en") == b"Good course."
    assert runner.redis.hget(key, "translation_ru") is None
    assert runner.redis.ttl(key) == -1
    assert runner.redis.zscore(KEYS.index(ReviewStatus.APPROVED), str(REVIEW.id)) == to_milliseconds(T0)
    assert runner.redis.zscore(KEYS.index(ReviewStatus.PENDING), str(REVIEW.id)) is None


def test_prompts_and_update_claims_carry_the_prefix_and_expire() -> None:
    runner = FakeRedisRunner()
    asyncio.run(RedisPromptBook(runner, KEYS, 3600).remember(PROMPT, ENTRY))
    asyncio.run(RedisUpdateLedger(runner, KEYS, 86400).claim(5))

    assert KEYS.prompt(PROMPT) == "prod:tg:prompt:4242:77"
    assert KEYS.update(5) == "prod:tg:update:5"
    assert 0 < runner.redis.ttl(KEYS.prompt(PROMPT)) <= 3600
    assert 0 < runner.redis.ttl(KEYS.update(5)) <= 86400


@pytest.mark.parametrize("answer", ["archived", 1, None, b"\xff", [b"pending"]])
def test_an_unexpected_transition_answer_fails_closed(answer: object) -> None:
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(store.approve(REVIEW.id, Language.EN, "Text."))
    with pytest.raises(DependencyUnavailableError):
        asyncio.run(store.reject(REVIEW.id))


@pytest.mark.parametrize("answer", ["", b""])
def test_an_empty_transition_answer_means_the_review_does_not_exist(answer: object) -> None:
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    assert asyncio.run(store.reject(REVIEW.id)) is None


@pytest.mark.parametrize(
    ("answer", "cause"),
    [
        ("not a list", "MalformedRecordError"),
        (["status"], "MalformedRecordError"),
        (["status", "archived"], "ValueError"),
        (["rating", "5"], "KeyError"),
        (["status", "pending", "rating", "5"], "MalformedRecordError"),
        ([*GOOD_FIELDS[:-4], "status", "pending", "created_at", "soon"], "MalformedRecordError"),
        ([1, 2], "MalformedRecordError"),
        ([b"status", b"\xff"], "MalformedRecordError"),
    ],
)
def test_a_lookup_of_a_damaged_record_fails_closed_and_leaves_the_log_line_to_the_handler(
    answer: object, cause: str, caplog: pytest.LogCaptureFixture
) -> None:
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    with caplog.at_level(logging.DEBUG), pytest.raises(DependencyUnavailableError) as raised:
        asyncio.run(store.lookup(REVIEW.id))

    assert raised.value.dependency is Dependency.STORE
    assert not isinstance(raised.value, StoreUnreachableError)
    assert raised.value.log_fields == {
        "operation": "read_hash",
        "error": cause,
        "reason": "review_record_malformed",
        "review_id": str(REVIEW.id),
    }
    assert [record for record in caplog.records if record.name.startswith("neuroctivity")] == []


@pytest.mark.parametrize(
    "answer",
    [
        "x",
        [],
        [0],
        [-1, 0],
        [0, -1],
        [-1, 1],
        ["many", 0],
        [0, "many"],
        [None, 0],
        [0, None],
        [True, 0],
        [0, True],
        [b"\xff", 0],
    ],
)
def test_an_unexpected_pending_listing_fails_closed(answer: object, caplog: pytest.LogCaptureFixture) -> None:
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    with caplog.at_level(logging.DEBUG), pytest.raises(DependencyUnavailableError):
        asyncio.run(store.list_pending(10))

    assert [record for record in caplog.records if record.name.startswith("neuroctivity")] == []


@pytest.mark.parametrize("removed", [1, "1", b"1"])
def test_a_removed_count_in_any_integer_form_is_logged_as_a_number(
    removed: object, caplog: pytest.LogCaptureFixture
) -> None:
    store = RedisReviewStore(CannedRunner([0, removed]), KEYS, TOMBSTONE_SECONDS)

    with caplog.at_level(logging.DEBUG):
        asyncio.run(store.list_pending(10))

    assert orphan_lines(caplog) == [("pending_orphan_removed", logging.WARNING, 1)]


def test_a_pending_listing_skips_records_that_are_not_pending_or_are_damaged() -> None:
    pending_fields = [field if field != "approved" else "pending" for field in GOOD_FIELDS]
    answer = [3, 0, str(UUID(int=1)), pending_fields, str(UUID(int=2)), GOOD_FIELDS, "bad-id", pending_fields]
    store = RedisReviewStore(CannedRunner(answer), KEYS, TOMBSTONE_SECONDS)

    page = asyncio.run(store.list_pending(10))

    assert [review.id for review in page.reviews] == [UUID(int=1)]
    assert page.total == 3


@pytest.mark.parametrize(
    "answer",
    [
        "x",
        ["review", "not-a-uuid", "card_chat", "1", "card_message", "2"],
        ["review", str(UUID(int=1)), "card_chat", "one", "card_message", "2"],
        ["review", str(UUID(int=1))],
    ],
)
def test_a_damaged_prompt_fails_closed(answer: object) -> None:
    with pytest.raises(DependencyUnavailableError):
        asyncio.run(RedisPromptBook(CannedRunner(answer), KEYS, 3600).find(PROMPT))


@pytest.mark.parametrize("answer", [0, "1", None, True])
def test_a_prompt_write_that_is_not_confirmed_fails_closed(answer: object) -> None:
    with pytest.raises(DependencyUnavailableError):
        asyncio.run(RedisPromptBook(CannedRunner(answer), KEYS, 3600).remember(PROMPT, ENTRY))


@pytest.mark.parametrize("answer", [2, "1", None])
def test_an_unexpected_update_claim_fails_closed(answer: object) -> None:
    with pytest.raises(DependencyUnavailableError):
        asyncio.run(RedisUpdateLedger(CannedRunner(answer), KEYS, 60).claim(1))


VISIT_LIMITS = VisitLimits(requests_per_hour=2, visitors_per_hour=10)


def record(counter: RedisVisitCounter, visitor: str, day: str = "2026-11-28") -> VisitOutcome:
    visit = RecordedVisit(day=day, visitor=visitor, client="client", now=T0, limits=VISIT_LIMITS)
    return asyncio.run(counter.record(visit))


def test_visit_keys_carry_the_prefix_the_client_and_the_hour() -> None:
    assert KEYS.visit_meta() == "prod:visits:meta"
    assert KEYS.visit_day("2026-11-28") == "prod:visits:day:2026-11-28"
    assert KEYS.visit_limit("client", T0) == f"prod:rl:visit-hour:client:{int(T0.timestamp()) // 3600}"


def test_the_address_window_expires_with_its_hour_and_the_open_day_never_expires() -> None:
    runner = FakeRedisRunner()

    record(RedisVisitCounter(runner, KEYS), "a")

    assert 0 < runner.redis.ttl(KEYS.visit_limit("client", T0)) <= 3600
    assert runner.redis.ttl(KEYS.visit_day("2026-11-28")) == -1
    assert runner.redis.ttl(KEYS.visit_meta()) == -1


def test_a_folded_day_is_deleted_at_once() -> None:
    runner = FakeRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)
    record(counter, "a", "2026-11-28")

    record(counter, "b", "2026-11-29")

    assert runner.redis.exists(KEYS.visit_day("2026-11-28")) == 0
    assert runner.redis.hget(KEYS.visit_meta(), "closed") == b"1"
    assert runner.redis.hget(KEYS.visit_meta(), "day") == b"2026-11-29"


def test_a_request_over_the_cap_touches_nothing_but_its_own_counter() -> None:
    runner = FakeRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)
    record(counter, "a", "2026-11-28")
    record(counter, "b", "2026-11-28")
    before = {key: runner.redis.dump(key) for key in runner.redis.scan_iter("prod:visits:*")}

    assert record(counter, "c", "2026-11-29") is VisitOutcome.REQUESTS_EXCEEDED

    after = {key: runner.redis.dump(key) for key in runner.redis.scan_iter("prod:visits:*")}
    assert after == before


def window_value(runner: FakeRedisRunner) -> int:
    return int(runner.redis.get(KEYS.visit_limit("client", T0)) or 0)


def test_the_address_window_is_one_integer_of_visitors_and_requests_with_its_ttl_set_once() -> None:
    runner = FakeRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)
    record(counter, "a")
    runner.redis.expire(KEYS.visit_limit("client", T0), 100)

    record(counter, "a")

    assert runner.redis.type(KEYS.visit_limit("client", T0)) == b"string"
    assert window_value(runner) == VISITOR_UNIT + 2
    assert 0 < runner.redis.ttl(KEYS.visit_limit("client", T0)) <= 100


def test_a_refused_request_adds_a_request_and_never_a_visitor() -> None:
    runner = FakeRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)
    record(counter, "a")
    record(counter, "b")

    assert record(counter, "c") is VisitOutcome.REQUESTS_EXCEEDED
    assert window_value(runner) == 2 * VISITOR_UNIT + 3


def test_the_packed_counter_has_headroom_for_the_largest_configurable_caps() -> None:
    assert MAX_VISIT_LIMIT_PER_HOUR < VISITOR_UNIT
    assert (MAX_VISIT_LIMIT_PER_HOUR + 1) * VISITOR_UNIT < 2**53


def at_the_maxima(runner: FakeRedisRunner, visitors: int, requests: int, visitor: str) -> VisitOutcome:
    runner.redis.set(KEYS.visit_limit("client", T0), visitors * VISITOR_UNIT + requests, ex=3600)
    limits = VisitLimits(
        requests_per_hour=MAX_VISIT_LIMIT_PER_HOUR, visitors_per_hour=MAX_VISIT_LIMIT_PER_HOUR
    )
    visit = RecordedVisit(day="2026-11-28", visitor=visitor, client="client", now=T0, limits=limits)
    return asyncio.run(RedisVisitCounter(runner, KEYS).record(visit))


def test_the_packed_counter_is_exact_at_the_largest_configurable_caps() -> None:
    runner = FakeRedisRunner()
    top = MAX_VISIT_LIMIT_PER_HOUR

    assert at_the_maxima(runner, top - 1, top - 1, "a") is VisitOutcome.COUNTED
    assert window_value(runner) == top * VISITOR_UNIT + top
    assert at_the_maxima(runner, top, top - 1, "b") is VisitOutcome.VISITORS_EXCEEDED
    assert at_the_maxima(runner, top - 1, top, "c") is VisitOutcome.REQUESTS_EXCEEDED
    assert window_value(runner) == (top - 1) * VISITOR_UNIT + top + 1


def test_a_flood_of_two_billion_requests_in_an_hour_never_turns_into_a_visitor() -> None:
    runner = FakeRedisRunner()

    assert at_the_maxima(runner, 0, 2**31, "a") is VisitOutcome.REQUESTS_EXCEEDED
    assert window_value(runner) == 2**31 + 1


def test_a_legacy_hash_window_and_the_packed_window_never_collide_and_share_the_day() -> None:
    runner = FakeRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)
    legacy = RecordedVisit(day="2026-11-28", visitor="a", client="client", now=T0, limits=VISIT_LIMITS)
    record_legacy_visit(runner, "prod", legacy)

    assert record(counter, "a") is VisitOutcome.REPEATED
    assert record(counter, "b") is VisitOutcome.COUNTED

    assert runner.redis.hgetall(legacy_window_key("prod", legacy)) == {b"requests": b"1", b"visitors": b"1"}
    assert window_value(runner) == VISITOR_UNIT + 2
    assert asyncio.run(counter.counts("2026-11-28")) == VisitCounts(today=2, total=2)


@pytest.mark.parametrize("answer", [2, -3, "x", True, None, [1]])
def test_an_unexpected_record_answer_is_unavailable(answer: object) -> None:
    with pytest.raises(DependencyUnavailableError):
        record(RedisVisitCounter(CannedRunner(answer), KEYS), "a")


@pytest.mark.parametrize("answer", [b"1", "0", -1, -2])
def test_every_documented_record_answer_is_understood(answer: object) -> None:
    assert record(RedisVisitCounter(CannedRunner(answer), KEYS), "a") in set(VisitOutcome)


@pytest.mark.parametrize("answer", [None, 3, "3", [1], [1, 2, 3], [3, 2], [-1, 0], ["a", "b"], [True, 1]])
def test_an_unexpected_stats_answer_is_unavailable(answer: object) -> None:
    with pytest.raises(DependencyUnavailableError):
        asyncio.run(RedisVisitCounter(CannedRunner(answer), KEYS).counts("2026-11-28"))


def test_stats_read_the_open_day_and_the_closed_sum() -> None:
    runner = CannedRunner([b"2", b"7"])

    assert asyncio.run(RedisVisitCounter(runner, KEYS).counts("2026-11-28")) == VisitCounts(today=2, total=7)
    assert runner.calls == [("read_visit_stats", ["prod:visits:meta"], ["2026-11-28", "prod:visits:day:"])]


def pending_number(number: int) -> StoredReview:
    return replace(REVIEW, id=UUID(int=number), created_at=T0 + timedelta(minutes=number))


def store_with_pending(count: int) -> tuple[FakeRedisRunner, RedisReviewStore]:
    runner = FakeRedisRunner()
    store = RedisReviewStore(runner, KEYS, TOMBSTONE_SECONDS)
    for number in range(1, count + 1):
        asyncio.run(store.add_pending(pending_number(number)))
    return runner, store


def pending_index(runner: FakeRedisRunner) -> list[str]:
    return [as_text(member) for member in runner.redis.zrange(KEYS.index(ReviewStatus.PENDING), 0, -1)]


def orphan_lines(caplog: pytest.LogCaptureFixture) -> list[tuple[str, int, object]]:
    return [
        (record.message, record.levelno, vars(record).get("count"))
        for record in caplog.records
        if record.name.startswith("neuroctivity")
    ]


@pytest.mark.parametrize("orphans", [[1], [2], [3], [1, 3], [1, 2, 3]])
def test_an_orphan_pending_id_is_removed_and_no_longer_counted(
    orphans: list[int], caplog: pytest.LogCaptureFixture
) -> None:
    runner, store = store_with_pending(3)
    for number in orphans:
        runner.redis.delete(KEYS.review(UUID(int=number)))

    with caplog.at_level(logging.DEBUG):
        page = asyncio.run(store.list_pending(10))

    assert orphan_lines(caplog) == [("pending_orphan_removed", logging.WARNING, len(orphans))]

    kept = [UUID(int=number) for number in (1, 2, 3) if number not in orphans]
    assert [review.id for review in page.reviews] == kept
    assert page.total == len(kept)
    assert pending_index(runner) == [str(review_id) for review_id in kept]
    caplog.clear()
    with caplog.at_level(logging.DEBUG):
        assert asyncio.run(store.list_pending(10)) == page
    assert orphan_lines(caplog) == []


def test_only_the_page_that_was_read_is_cleaned_and_the_rest_is_counted_until_read(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, store = store_with_pending(4)
    for number in (1, 4):
        runner.redis.delete(KEYS.review(UUID(int=number)))

    with caplog.at_level(logging.DEBUG):
        first = asyncio.run(store.list_pending(2))
        second = asyncio.run(store.list_pending(10))

    assert orphan_lines(caplog) == [("pending_orphan_removed", logging.WARNING, 1)] * 2
    assert ([review.id for review in first.reviews], first.total) == ([UUID(int=2)], 3)
    assert ([review.id for review in second.reviews], second.total) == ([UUID(int=2), UUID(int=3)], 2)
    assert pending_index(runner) == [str(UUID(int=2)), str(UUID(int=3))]


def test_a_damaged_or_decided_record_in_the_pending_index_is_kept_not_removed(
    caplog: pytest.LogCaptureFixture,
) -> None:
    runner, store = store_with_pending(3)
    runner.redis.hset(KEYS.review(UUID(int=1)), "rating", "seven")
    runner.redis.hset(KEYS.review(UUID(int=2)), "status", "rejected")

    with caplog.at_level(logging.DEBUG):
        page = asyncio.run(store.list_pending(10))

    assert [message for message, _, _ in orphan_lines(caplog)] == ["review_record_skipped"]
    assert [review.id for review in page.reviews] == [UUID(int=3)]
    assert page.total == 3
    assert len(pending_index(runner)) == 3
    assert runner.redis.hget(KEYS.review(UUID(int=1)), "text") is not None


def test_the_orphan_cleanup_touches_nothing_but_the_pending_index() -> None:
    runner, store = store_with_pending(2)
    runner.redis.delete(KEYS.review(UUID(int=1)))
    before = {key: runner.redis.dump(key) for key in runner.redis.keys("*") if b"pending" not in key}

    asyncio.run(store.list_pending(10))

    assert {key: runner.redis.dump(key) for key in runner.redis.keys("*") if b"pending" not in key} == before


LAST_MOMENT_MS = 253_402_300_799_999


def store_with_one_changed(
    field: str | bytes, value: str | bytes
) -> tuple[FakeRedisRunner, RedisReviewStore]:
    runner, store = store_with_pending(2)
    runner.redis.hset(KEYS.review(UUID(int=1)), field, value)
    return runner, store


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("created_at", "-1"),
        ("created_at", str(LAST_MOMENT_MS + 1)),
        ("created_at", str(2**48)),
        ("created_at", "1" + "0" * 20),
        ("created_at", "1" + "0" * 22),
        ("created_at", "-1" + "0" * 22),
        ("created_at", "9" * 400),
        ("created_at", "9" * 5000),
        ("text", b"\xff"),
        ("created_at", b"\xff"),
        ("status", b"\xff"),
        (b"\xff", "1"),
    ],
)
def test_an_unreadable_stored_value_is_a_damaged_record_and_the_good_ones_stay(
    field: str | bytes, value: str | bytes, caplog: pytest.LogCaptureFixture
) -> None:
    _, store = store_with_one_changed(field, value)

    with caplog.at_level(logging.DEBUG):
        page = asyncio.run(store.list_pending(10))
    with pytest.raises(DamagedRecordError) as raised:
        asyncio.run(store.lookup(UUID(int=1)))

    assert [review.id for review in page.reviews] == [UUID(int=2)]
    assert page.total == 2
    assert [message for message, _, _ in orphan_lines(caplog)] == ["review_record_skipped"]
    assert raised.value.log_fields == {
        "operation": "read_hash",
        "error": "MalformedRecordError",
        "reason": "review_record_malformed",
        "review_id": str(UUID(int=1)),
    }


@pytest.mark.parametrize("milliseconds", [0, LAST_MOMENT_MS])
def test_a_created_at_at_the_edge_of_the_range_is_read(milliseconds: int) -> None:
    _, store = store_with_one_changed("created_at", str(milliseconds))

    found = asyncio.run(store.lookup(UUID(int=1)))

    assert isinstance(found, StoredReview)
    assert to_milliseconds(found.created_at) == milliseconds


VISIT = RecordedVisit(day="2026-11-28", visitor="a", client="client", now=T0, limits=VISIT_LIMITS)
Call = Callable[[CannedRunner], Coroutine[object, object, object]]


def review_store(runner: CannedRunner) -> RedisReviewStore:
    return RedisReviewStore(runner, KEYS, TOMBSTONE_SECONDS)


WRONG_ANSWERS: list[tuple[str, Call, object, str]] = [
    ("create_review", lambda r: review_store(r).add_pending(REVIEW), 0, "MalformedRecordError"),
    ("list_approved", lambda r: review_store(r).list_approved(6), "x", "MalformedRecordError"),
    ("list_approved", lambda r: review_store(r).list_approved(6), [], "ValueError"),
    (
        "list_approved_after",
        lambda r: review_store(r).list_approved(6, ReviewPosition(1, REVIEW.id)),
        [1],
        "MalformedRecordError",
    ),
    (
        "approve_review",
        lambda r: review_store(r).approve(REVIEW.id, Language.EN, "T"),
        "archived",
        "ValueError",
    ),
    ("reject_review", lambda r: review_store(r).reject(REVIEW.id), None, "MalformedRecordError"),
    ("list_pending", lambda r: review_store(r).list_pending(10), [0], "ValueError"),
    ("list_pending", lambda r: review_store(r).list_pending(10), [-1, 0], "MalformedRecordError"),
    (
        "acquire_windows",
        lambda r: RedisRateLimiter(r, KEYS).acquire("c", WINDOWS, T0),
        4,
        "MalformedRecordError",
    ),
    ("acquire_windows", lambda r: RedisRateLimiter(r, KEYS).acquire("c", WINDOWS, T0), "--1", "ValueError"),
    ("claim_token", lambda r: RedisReplayGuard(r, KEYS, 300).claim("token"), True, "MalformedRecordError"),
    ("claim_token", lambda r: RedisUpdateLedger(r, KEYS, 300).claim(1), 2, "MalformedRecordError"),
    (
        "remember_prompt",
        lambda r: RedisPromptBook(r, KEYS, 60).remember(PROMPT, ENTRY),
        0,
        "MalformedRecordError",
    ),
    ("read_hash", lambda r: RedisPromptBook(r, KEYS, 60).find(PROMPT), ["review", "x"], "KeyError"),
    ("record_visit", lambda r: RedisVisitCounter(r, KEYS).record(VISIT), 2, "KeyError"),
    ("record_visit", lambda r: RedisVisitCounter(r, KEYS).record(VISIT), "--5", "ValueError"),
    ("record_visit", lambda r: RedisVisitCounter(r, KEYS).record(VISIT), b"\xff", "MalformedRecordError"),
    (
        "read_visit_stats",
        lambda r: RedisVisitCounter(r, KEYS).counts("2026-11-28"),
        [3, 2],
        "MalformedRecordError",
    ),
    ("read_visit_stats", lambda r: RedisVisitCounter(r, KEYS).counts("2026-11-28"), [1], "ValueError"),
    (
        "release_windows",
        lambda r: RedisRateLimiter(r, KEYS).release("c", WINDOWS, T0),
        None,
        "MalformedRecordError",
    ),
    ("count_question", lambda r: RedisQuestionCounter(r, KEYS).add(), None, "MalformedRecordError"),
    ("count_question", lambda r: RedisQuestionCounter(r, KEYS).add(), -1, "MalformedRecordError"),
    ("read_question_count", lambda r: RedisQuestionCounter(r, KEYS).total(), None, "MalformedRecordError"),
    ("read_question_count", lambda r: RedisQuestionCounter(r, KEYS).total(), "--1", "ValueError"),
    ("read_question_count", lambda r: RedisQuestionCounter(r, KEYS).total(), True, "MalformedRecordError"),
]


@pytest.mark.parametrize("case", WRONG_ANSWERS)
def test_a_wrong_shaped_answer_names_its_operation_and_error_and_logs_nothing_itself(
    case: tuple[str, Call, object, str], caplog: pytest.LogCaptureFixture
) -> None:
    operation, call, answer, cause = case
    runner = CannedRunner(answer)

    with caplog.at_level(logging.DEBUG), pytest.raises(DependencyUnavailableError) as raised:
        asyncio.run(call(runner))

    assert [name for name, _, _ in runner.calls] == [operation]
    assert type(raised.value) is DependencyUnavailableError
    assert raised.value.dependency is Dependency.STORE
    assert raised.value.log_fields == {"operation": operation, "error": cause}
    assert [record for record in caplog.records if record.name.startswith("neuroctivity")] == []
