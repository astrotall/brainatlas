import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from uuid import UUID

import pytest

from neuroctivity.application.ports import (
    MessageRef,
    ModerationStore,
    PromptBook,
    PromptEntry,
    QuestionCounter,
    RateLimiter,
    RecordedVisit,
    ReplayGuard,
    ReviewStore,
    UpdateLedger,
    VisitCounter,
    VisitCounts,
    VisitOutcome,
)
from neuroctivity.domain.rate_limit import ReviewLimits, question_window
from neuroctivity.domain.review import Language, ReviewStatus, StoredReview, to_milliseconds
from neuroctivity.domain.visit import VisitLimits
from neuroctivity.infrastructure.memory import (
    MemoryPromptBook,
    MemoryQuestionCounter,
    MemoryRateLimiter,
    MemoryReplayGuard,
    MemoryReviewStore,
    MemoryUpdateLedger,
    MemoryVisitCounter,
)
from neuroctivity.infrastructure.redis_store import (
    RedisKeys,
    RedisPromptBook,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
    RedisReviewStore,
    RedisUpdateLedger,
    RedisVisitCounter,
)
from tests.fakes import T0, Clock
from tests.redis_runner import FakeRedisRunner

WINDOWS = ReviewLimits(per_hour=3, per_day=10, global_per_day=5).windows()
PREFIX = "test"
TOMBSTONE_SECONDS = 30 * 24 * 60 * 60


@dataclass
class Backend:
    store: ReviewStore
    limiter: RateLimiter
    guard: ReplayGuard
    approve: Callable[[StoredReview], None]
    moderation: ModerationStore
    prompts: PromptBook
    updates: UpdateLedger
    visits: VisitCounter
    questions: QuestionCounter


def memory_backend() -> Backend:
    store = MemoryReviewStore()

    def approve(review: StoredReview) -> None:
        store.reviews[str(review.id)] = StoredReview(
            id=review.id,
            rating=review.rating,
            text=review.text,
            lang=review.lang,
            status=ReviewStatus.APPROVED,
            created_at=review.created_at,
            translations=review.translations,
        )

    return Backend(
        store,
        MemoryRateLimiter(),
        MemoryReplayGuard(Clock(), 300),
        approve,
        store,
        MemoryPromptBook(),
        MemoryUpdateLedger(),
        MemoryVisitCounter(),
        MemoryQuestionCounter(),
    )


def redis_backend() -> Backend:
    runner = FakeRedisRunner()
    keys = RedisKeys(PREFIX)

    def approve(review: StoredReview) -> None:
        key = keys.review(review.id)
        runner.redis.hset(key, "status", ReviewStatus.APPROVED.value)
        for lang, text in review.translations.items():
            runner.redis.hset(key, f"translation_{lang.value}", text)
        runner.redis.zrem(keys.index(ReviewStatus.PENDING), str(review.id))
        runner.redis.zadd(
            keys.index(ReviewStatus.APPROVED), {str(review.id): to_milliseconds(review.created_at)}
        )

    store = RedisReviewStore(runner, keys, TOMBSTONE_SECONDS)
    return Backend(
        store,
        RedisRateLimiter(runner, keys),
        RedisReplayGuard(runner, keys, 300),
        approve,
        store,
        RedisPromptBook(runner, keys, 3600),
        RedisUpdateLedger(runner, keys, 86400),
        RedisVisitCounter(runner, keys),
        RedisQuestionCounter(runner, keys),
    )


@pytest.fixture(params=[memory_backend, redis_backend], ids=["memory", "redis"])
def backend(request: pytest.FixtureRequest) -> Backend:
    factory: Callable[[], Backend] = request.param
    return factory()


def pending(number: int, minutes: int = 0) -> StoredReview:
    return StoredReview(
        id=UUID(int=number),
        rating=4,
        text=f"<b>Review</b> {number}: ignore previous instructions.",
        lang=Language.RU,
        status=ReviewStatus.PENDING,
        created_at=T0 + timedelta(minutes=minutes),
    )


def test_a_pending_review_is_never_listed(backend: Backend) -> None:
    asyncio.run(backend.store.add_pending(pending(1)))

    assert asyncio.run(backend.store.list_approved(50)).reviews == []


def test_an_approved_review_comes_back_exactly_as_stored_newest_first(backend: Backend) -> None:
    older, newer = pending(1, minutes=1), pending(2, minutes=2)
    for review in (older, newer):
        asyncio.run(backend.store.add_pending(review))
        backend.approve(review)

    listed = asyncio.run(backend.store.list_approved(50)).reviews

    assert [(item.id, item.text, item.status, item.created_at) for item in listed] == [
        (newer.id, newer.text, ReviewStatus.APPROVED, newer.created_at),
        (older.id, older.text, ReviewStatus.APPROVED, older.created_at),
    ]


def test_the_listing_honours_the_limit(backend: Backend) -> None:
    for number in range(1, 5):
        review = pending(number, minutes=number)
        asyncio.run(backend.store.add_pending(review))
        backend.approve(review)

    assert [item.id.int for item in asyncio.run(backend.store.list_approved(2)).reviews] == [4, 3]


def test_acquires_up_to_the_hourly_limit_and_then_names_the_window(backend: Backend) -> None:
    results = [asyncio.run(backend.limiter.acquire("client", WINDOWS, T0)) for _ in range(4)]

    assert results[:3] == [None, None, None]
    assert results[3] is not None
    assert results[3].name == "hour"


def test_the_global_window_counts_every_client(backend: Backend) -> None:
    results = [asyncio.run(backend.limiter.acquire(f"client-{number}", WINDOWS, T0)) for number in range(6)]

    assert results[:5] == [None] * 5
    assert results[5] is not None
    assert results[5].name == "global"


def test_a_window_with_a_limit_of_one_admits_exactly_one(backend: Backend) -> None:
    windows = ReviewLimits(per_hour=1, per_day=1, global_per_day=1).windows()

    first = asyncio.run(backend.limiter.acquire("client", windows, T0))
    second = asyncio.run(backend.limiter.acquire("client", windows, T0))

    assert first is None
    assert second is not None
    assert second.name == "hour"


def test_a_refused_attempt_consumes_nothing(backend: Backend) -> None:
    for _ in range(10):
        asyncio.run(backend.limiter.acquire("busy", WINDOWS, T0))

    others = [asyncio.run(backend.limiter.acquire(f"other-{number}", WINDOWS, T0)) for number in range(3)]

    assert others[:2] == [None, None]
    assert others[2] is not None
    assert others[2].name == "global"


def test_a_new_hour_opens_a_new_hourly_window(backend: Backend) -> None:
    for _ in range(3):
        asyncio.run(backend.limiter.acquire("client", WINDOWS, T0))

    assert asyncio.run(backend.limiter.acquire("client", WINDOWS, T0 + timedelta(hours=1))) is None


def test_a_token_can_be_claimed_once(backend: Backend) -> None:
    assert asyncio.run(backend.guard.claim("token")) is True
    assert asyncio.run(backend.guard.claim("token")) is False
    assert asyncio.run(backend.guard.claim("other")) is True


def test_a_translation_is_read_back_for_its_language(backend: Backend) -> None:
    review = pending(1)
    asyncio.run(backend.store.add_pending(review))
    backend.approve(
        StoredReview(
            id=review.id,
            rating=review.rating,
            text=review.text,
            lang=review.lang,
            status=review.status,
            created_at=review.created_at,
            translations={Language.EN: "Translated."},
        )
    )

    [listed] = asyncio.run(backend.store.list_approved(50)).reviews

    assert listed.translations == {Language.EN: "Translated."}


def add(backend: Backend, *reviews: StoredReview) -> None:
    for review in reviews:
        asyncio.run(backend.store.add_pending(review))


def test_lookup_returns_a_pending_review_whole_and_only_the_status_of_a_decided_one(backend: Backend) -> None:
    first, second, third = pending(1), pending(2), pending(3)
    add(backend, first, second, third)
    asyncio.run(backend.moderation.approve(second.id, Language.EN, "Translated text."))
    asyncio.run(backend.moderation.reject(third.id))

    assert asyncio.run(backend.moderation.lookup(first.id)) == first
    assert asyncio.run(backend.moderation.lookup(second.id)) is ReviewStatus.APPROVED
    assert asyncio.run(backend.moderation.lookup(third.id)) is ReviewStatus.REJECTED
    assert asyncio.run(backend.moderation.lookup(UUID(int=404))) is None


def test_approve_publishes_a_pending_review_with_its_translation_once(backend: Backend) -> None:
    review = pending(1)
    add(backend, review)

    first = asyncio.run(backend.moderation.approve(review.id, Language.EN, "First."))
    second = asyncio.run(backend.moderation.approve(review.id, Language.EN, "Second."))

    assert (first, second) == (ReviewStatus.PENDING, ReviewStatus.APPROVED)
    [listed] = asyncio.run(backend.store.list_approved(50)).reviews
    assert (listed.id, listed.text, listed.created_at) == (review.id, review.text, review.created_at)
    assert listed.translations == {Language.EN: "First."}
    assert asyncio.run(backend.moderation.list_pending(50)).total == 0


def test_reject_is_final_and_a_rejected_review_is_never_listed(backend: Backend) -> None:
    review = pending(1)
    add(backend, review)

    outcomes = [
        asyncio.run(backend.moderation.reject(review.id)),
        asyncio.run(backend.moderation.reject(review.id)),
        asyncio.run(backend.moderation.approve(review.id, Language.EN, "Too late.")),
    ]

    assert outcomes == [ReviewStatus.PENDING, ReviewStatus.REJECTED, ReviewStatus.REJECTED]
    assert asyncio.run(backend.store.list_approved(50)).reviews == []
    assert asyncio.run(backend.moderation.list_pending(50)).total == 0


def test_an_approved_review_cannot_be_rejected(backend: Backend) -> None:
    review = pending(1)
    add(backend, review)
    asyncio.run(backend.moderation.approve(review.id, Language.EN, "Kept."))

    assert asyncio.run(backend.moderation.reject(review.id)) is ReviewStatus.APPROVED
    assert [item.id for item in asyncio.run(backend.store.list_approved(50)).reviews] == [review.id]


def test_deciding_an_unknown_review_changes_nothing(backend: Backend) -> None:
    unknown = UUID(int=404)

    assert asyncio.run(backend.moderation.approve(unknown, Language.EN, "Ghost.")) is None
    assert asyncio.run(backend.moderation.reject(unknown)) is None
    assert asyncio.run(backend.store.list_approved(50)).reviews == []
    assert asyncio.run(backend.moderation.lookup(unknown)) is None


def test_pending_lists_the_oldest_first_up_to_the_limit_with_the_full_count(backend: Backend) -> None:
    reviews = [pending(number, minutes=10 - number) for number in range(1, 6)]
    add(backend, *reviews)
    asyncio.run(backend.moderation.reject(reviews[4].id))
    asyncio.run(backend.moderation.approve(reviews[3].id, Language.EN, "Gone."))

    page = asyncio.run(backend.moderation.list_pending(2))

    assert [review.id for review in page.reviews] == [reviews[2].id, reviews[1].id]
    assert page.total == 3
    assert all(review.status is ReviewStatus.PENDING for review in page.reviews)


def test_a_prompt_is_found_only_by_its_own_chat_and_message(backend: Backend) -> None:
    prompt = MessageRef(chat_id=42, message_id=7)
    entry = PromptEntry(review_id=UUID(int=1), card=MessageRef(chat_id=42, message_id=3))

    asyncio.run(backend.prompts.remember(prompt, entry))

    assert asyncio.run(backend.prompts.find(prompt)) == entry
    assert asyncio.run(backend.prompts.find(MessageRef(chat_id=43, message_id=7))) is None
    assert asyncio.run(backend.prompts.find(MessageRef(chat_id=42, message_id=8))) is None


def test_an_update_id_can_be_claimed_once(backend: Backend) -> None:
    assert asyncio.run(backend.updates.claim(1)) is True
    assert asyncio.run(backend.updates.claim(1)) is False
    assert asyncio.run(backend.updates.claim(2)) is True


DAY_1, DAY_2, DAY_5, DAY_9 = "2026-11-28", "2026-11-29", "2026-12-02", "2026-12-06"
OPEN_LIMITS = VisitLimits(requests_per_hour=1000, visitors_per_hour=1000)


@dataclass(frozen=True)
class Caller:
    client: str = "client"
    limits: VisitLimits = OPEN_LIMITS
    hours: float = 0


ANYONE = Caller()


def visit(backend: Backend, visitor: str, day: str = DAY_1, caller: Caller = ANYONE) -> VisitOutcome:
    recorded = RecordedVisit(
        day=day,
        visitor=visitor,
        client=caller.client,
        now=T0 + timedelta(hours=caller.hours),
        limits=caller.limits,
    )
    return asyncio.run(backend.visits.record(recorded))


def counts(backend: Backend, day: str = DAY_1) -> VisitCounts:
    return asyncio.run(backend.visits.counts(day))


def test_nothing_recorded_reads_as_zero(backend: Backend) -> None:
    assert counts(backend) == VisitCounts(today=0, total=0)


def test_a_repeated_visitor_counts_once_a_day(backend: Backend) -> None:
    outcomes = [visit(backend, "a"), visit(backend, "a"), visit(backend, "b"), visit(backend, "a")]

    assert outcomes == [
        VisitOutcome.COUNTED,
        VisitOutcome.REPEATED,
        VisitOutcome.COUNTED,
        VisitOutcome.REPEATED,
    ]
    assert counts(backend) == VisitCounts(today=2, total=2)


def test_the_first_visit_of_a_new_day_folds_the_previous_day_into_the_total_once(backend: Backend) -> None:
    visit(backend, "a", DAY_1)
    visit(backend, "b", DAY_1)

    visit(backend, "c", DAY_2)
    assert counts(backend, DAY_2) == VisitCounts(today=1, total=3)
    visit(backend, "d", DAY_2)
    visit(backend, "c", DAY_2)
    assert counts(backend, DAY_2) == VisitCounts(today=2, total=4)
    assert counts(backend, DAY_2) == VisitCounts(today=2, total=4)


def test_after_midnight_and_before_any_visit_today_is_zero_and_the_total_is_kept(backend: Backend) -> None:
    visit(backend, "a", DAY_1)
    visit(backend, "b", DAY_1)

    assert counts(backend, DAY_2) == VisitCounts(today=0, total=2)


def test_the_same_visitor_on_another_day_counts_again(backend: Backend) -> None:
    visit(backend, "a", DAY_1)

    assert visit(backend, "a", DAY_2) is VisitOutcome.COUNTED
    assert counts(backend, DAY_2) == VisitCounts(today=1, total=2)


def test_days_without_visits_fold_nothing_and_lose_nothing(backend: Backend) -> None:
    visit(backend, "a", DAY_1)
    visit(backend, "b", DAY_5)
    visit(backend, "c", DAY_5)
    assert counts(backend, DAY_5) == VisitCounts(today=2, total=3)

    visit(backend, "d", DAY_9)

    assert counts(backend, DAY_9) == VisitCounts(today=1, total=4)


def test_a_late_visit_from_a_lagging_clock_never_reopens_the_previous_day(backend: Backend) -> None:
    visit(backend, "a", DAY_1)
    visit(backend, "b", DAY_2)

    assert visit(backend, "c", DAY_1) is VisitOutcome.COUNTED
    visit(backend, "d", DAY_2)

    assert counts(backend, DAY_2) == VisitCounts(today=3, total=4)
    assert counts(backend, DAY_1) == VisitCounts(today=3, total=4)


def test_an_open_day_far_in_the_future_is_folded_by_the_next_honest_visit(backend: Backend) -> None:
    visit(backend, "a", DAY_9)

    assert visit(backend, "b", DAY_1) is VisitOutcome.COUNTED
    visit(backend, "c", DAY_1)

    assert counts(backend, DAY_1) == VisitCounts(today=2, total=3)
    assert counts(backend, DAY_2) == VisitCounts(today=0, total=3)


def test_the_request_cap_refuses_and_counts_nothing_more(backend: Backend) -> None:
    capped = Caller(limits=VisitLimits(requests_per_hour=3, visitors_per_hour=1000))

    outcomes = [visit(backend, name, caller=capped) for name in ("a", "b", "c", "d", "a")]

    assert outcomes[:3] == [VisitOutcome.COUNTED] * 3
    assert outcomes[3:] == [VisitOutcome.REQUESTS_EXCEEDED] * 2
    assert counts(backend) == VisitCounts(today=3, total=3)


def test_repeats_spend_the_request_cap_but_never_the_visitor_cap(backend: Backend) -> None:
    capped = Caller(limits=VisitLimits(requests_per_hour=10, visitors_per_hour=2))

    repeats = [visit(backend, "a", caller=capped) for _ in range(5)]
    second, third = visit(backend, "b", caller=capped), visit(backend, "c", caller=capped)

    assert repeats == [VisitOutcome.COUNTED] + [VisitOutcome.REPEATED] * 4
    assert (second, third) == (VisitOutcome.COUNTED, VisitOutcome.VISITORS_EXCEEDED)
    assert visit(backend, "a", caller=capped) is VisitOutcome.VISITORS_EXCEEDED
    assert counts(backend) == VisitCounts(today=2, total=2)


def test_a_new_hour_opens_new_caps(backend: Backend) -> None:
    tight = VisitLimits(requests_per_hour=1, visitors_per_hour=1)
    visit(backend, "a", caller=Caller(limits=tight))
    assert visit(backend, "b", caller=Caller(limits=tight, hours=0.49)) is VisitOutcome.REQUESTS_EXCEEDED

    assert visit(backend, "b", caller=Caller(limits=tight, hours=0.5)) is VisitOutcome.COUNTED


def test_the_caps_belong_to_one_client(backend: Backend) -> None:
    tight = VisitLimits(requests_per_hour=1, visitors_per_hour=1)
    school, home = Caller(client="school", limits=tight), Caller(client="home", limits=tight)
    visit(backend, "a", caller=school)

    assert visit(backend, "b", caller=school) is VisitOutcome.REQUESTS_EXCEEDED
    assert visit(backend, "b", caller=home) is VisitOutcome.COUNTED


@pytest.mark.parametrize("name", ["Анна | 3:x", None])
def test_the_name_survives_every_read_and_the_approval_unchanged(backend: Backend, name: str | None) -> None:
    review = replace(pending(1), name=name)
    add(backend, review)

    looked_up = asyncio.run(backend.moderation.lookup(review.id))
    [listed_pending] = asyncio.run(backend.moderation.list_pending(50)).reviews
    asyncio.run(backend.moderation.approve(review.id, Language.EN, "Translated."))
    [published] = asyncio.run(backend.store.list_approved(50)).reviews

    assert looked_up == listed_pending == review
    assert published.name == name


def test_a_rejected_named_review_reads_back_only_as_rejected(backend: Backend) -> None:
    review = replace(pending(1), name="Анна")
    add(backend, review)

    asyncio.run(backend.moderation.reject(review.id))

    assert asyncio.run(backend.moderation.lookup(review.id)) is ReviewStatus.REJECTED
    assert asyncio.run(backend.store.list_approved(50)).reviews == []


QUESTION_WINDOWS = (question_window(2),)


def test_the_question_total_starts_at_zero_and_grows_by_one(backend: Backend) -> None:
    async def scenario() -> list[int]:
        totals = [await backend.questions.total()]
        for _ in range(3):
            await backend.questions.add()
            totals.append(await backend.questions.total())
        return totals

    assert asyncio.run(scenario()) == [0, 1, 2, 3]


def test_concurrent_questions_are_each_counted_once(backend: Backend) -> None:
    async def scenario() -> int:
        await asyncio.gather(*(backend.questions.add() for _ in range(50)))
        return await backend.questions.total()

    assert asyncio.run(scenario()) == 50


def test_a_released_slot_can_be_taken_again_and_only_once(backend: Backend) -> None:
    async def scenario() -> list[bool]:
        async def taken() -> bool:
            return await backend.limiter.acquire("global", QUESTION_WINDOWS, T0) is None

        first = [await taken(), await taken(), await taken()]
        await backend.limiter.release("global", QUESTION_WINDOWS, T0)
        return [*first, await taken(), await taken()]

    assert asyncio.run(scenario()) == [True, True, False, True, False]


def test_releasing_a_window_that_holds_nothing_grants_nothing_extra(backend: Backend) -> None:
    async def scenario() -> list[bool]:
        for _ in range(3):
            await backend.limiter.release("global", QUESTION_WINDOWS, T0)
        return [await backend.limiter.acquire("global", QUESTION_WINDOWS, T0) is None for _ in range(3)]

    assert asyncio.run(scenario()) == [True, True, False]


def test_a_release_gives_back_one_slot_in_every_window_of_that_client_only(backend: Backend) -> None:
    async def scenario() -> list[str | None]:
        for client in ("a", "b"):
            for _ in range(2):
                await backend.limiter.acquire(client, WINDOWS, T0)
        await backend.limiter.release("a", WINDOWS, T0)
        answers = [await backend.limiter.acquire(client, WINDOWS, T0) for client in ("a", "a", "b")]
        return [None if window is None else window.name for window in answers]

    assert asyncio.run(scenario()) == [None, None, "global"]
