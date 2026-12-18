import asyncio
import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from upstash_redis.asyncio import Redis

from neuroctivity.application.ports import RecordedVisit, VisitCounts, VisitOutcome
from neuroctivity.domain.rate_limit import ReviewLimits, question_window
from neuroctivity.domain.review import Language, ReviewStatus, StoredReview
from neuroctivity.domain.visit import VisitLimits
from neuroctivity.infrastructure.redis_store import (
    RedisKeys,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
    RedisReviewStore,
    RedisVisitCounter,
)
from neuroctivity.infrastructure.upstash import BoundedScriptRunner, UpstashEvaluate

URL = os.environ.get("UPSTASH_REDIS_REST_URL", "")
TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not (URL and TOKEN), reason="UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN are not set"
    ),
]


async def remove_keys(prefix: str) -> None:
    async with Redis(url=URL, token=TOKEN, allow_telemetry=False) as redis:
        found = await redis.keys(f"{prefix}:*")
        if found:
            await redis.delete(*found)


def test_the_scripts_behave_the_same_on_real_upstash() -> None:
    prefix = f"it-{uuid4().hex[:12]}"
    keys = RedisKeys(prefix)
    review = StoredReview(
        id=uuid4(),
        rating=5,
        text="Интеграционный тест.",
        lang=Language.RU,
        status=ReviewStatus.PENDING,
        created_at=datetime.now(UTC),
    )
    windows = ReviewLimits(per_hour=1, per_day=5, global_per_day=5).windows()

    async def scenario() -> tuple[list[StoredReview], object, object, bool, bool]:
        evaluate = UpstashEvaluate(URL, TOKEN)
        runner = BoundedScriptRunner(evaluate, timeout_seconds=5)
        try:
            store = RedisReviewStore(runner, keys, 60)
            await store.add_pending(review)
            listed = list((await store.list_approved(10)).reviews)
            limiter = RedisRateLimiter(runner, keys)
            first = await limiter.acquire("client", windows, review.created_at)
            second = await limiter.acquire("client", windows, review.created_at)
            guard = RedisReplayGuard(runner, keys, 60)
            claimed, reclaimed = await guard.claim("token"), await guard.claim("token")
            return listed, first, second, claimed, reclaimed
        finally:
            await evaluate.aclose()
            await remove_keys(prefix)

    listed, first, second, claimed, reclaimed = asyncio.run(scenario())

    assert listed == []
    assert first is None
    assert second is windows[0]
    assert (claimed, reclaimed) == (True, False)


def test_the_visit_scripts_count_and_fold_on_real_upstash() -> None:
    prefix = f"it-{uuid4().hex[:12]}"
    now = datetime.now(UTC)
    limits = VisitLimits(requests_per_hour=4, visitors_per_hour=10)

    def visit(visitor: str, day: str) -> RecordedVisit:
        return RecordedVisit(day=day, visitor=visitor, client="client", now=now, limits=limits)

    async def scenario() -> tuple[list[VisitOutcome], VisitCounts]:
        evaluate = UpstashEvaluate(URL, TOKEN)
        counter = RedisVisitCounter(BoundedScriptRunner(evaluate, timeout_seconds=5), RedisKeys(prefix))
        try:
            outcomes = [
                await counter.record(visit("a", "2026-11-28")),
                await counter.record(visit("a", "2026-11-28")),
                await counter.record(visit("b", "2026-11-29")),
                await counter.record(visit("c", "2026-11-29")),
                await counter.record(visit("d", "2026-11-29")),
            ]
            counts = await counter.counts("2026-11-29")
            return outcomes, counts
        finally:
            await evaluate.aclose()
            await remove_keys(prefix)

    outcomes, counts = asyncio.run(scenario())

    assert outcomes == [
        VisitOutcome.COUNTED,
        VisitOutcome.REPEATED,
        VisitOutcome.COUNTED,
        VisitOutcome.COUNTED,
        VisitOutcome.REQUESTS_EXCEEDED,
    ]
    assert counts == VisitCounts(today=2, total=3)


def test_the_published_projection_builds_reads_and_heals_on_real_upstash() -> None:
    prefix = f"dev:it-{uuid4().hex[:12]}"
    keys = RedisKeys(prefix)
    created = datetime.now(UTC).replace(microsecond=0)
    texts = ["Отличный курс про мозг.", "🧠 a|b:c 12:x|\nвторая строка"]
    reviews = [
        StoredReview(
            id=uuid4(),
            rating=4 + number,
            text=text,
            lang=Language.RU,
            status=ReviewStatus.PENDING,
            created_at=created + timedelta(seconds=number),
        )
        for number, text in enumerate(texts)
    ]

    async def scenario() -> tuple[list[StoredReview], list[StoredReview], bool]:
        evaluate = UpstashEvaluate(URL, TOKEN)
        try:
            store = RedisReviewStore(BoundedScriptRunner(evaluate, timeout_seconds=5), keys, 60)
            for review in reviews:
                await store.add_pending(review)
                await store.approve(review.id, Language.EN, f"Translation | {review.rating}:")
            first = list((await store.list_approved(10)).reviews)
            async with Redis(url=URL, token=TOKEN, allow_telemetry=False) as redis:
                await redis.delete(keys.published())
            rebuilt = list((await store.list_approved(10)).reviews)
            async with Redis(url=URL, token=TOKEN, allow_telemetry=False) as redis:
                exists = await redis.exists(keys.published()) == 1
            return first, rebuilt, exists
        finally:
            await evaluate.aclose()
            await remove_keys(prefix)

    first, rebuilt, exists = asyncio.run(scenario())

    expected = [
        replace(
            review,
            status=ReviewStatus.APPROVED,
            translations={Language.EN: f"Translation | {review.rating}:"},
        )
        for review in reversed(reviews)
    ]
    assert first == expected
    assert rebuilt == first
    assert exists


def test_a_cursor_walk_over_tied_reviews_returns_each_once_on_real_upstash() -> None:
    prefix = f"dev:it-{uuid4().hex[:12]}"
    keys = RedisKeys(prefix)
    created = datetime.now(UTC).replace(microsecond=0)
    reviews = [
        StoredReview(
            id=uuid4(),
            rating=5,
            text="Отличный курс про мозг.",
            lang=Language.RU,
            status=ReviewStatus.PENDING,
            created_at=created + timedelta(seconds=number // 2),
        )
        for number in range(5)
    ]

    async def scenario() -> list[UUID]:
        evaluate = UpstashEvaluate(URL, TOKEN)
        try:
            store = RedisReviewStore(BoundedScriptRunner(evaluate, timeout_seconds=5), keys, 60)
            for review in reviews:
                await store.add_pending(review)
                await store.approve(review.id, Language.EN, "Translation.")
            walked: list[UUID] = []
            page = await store.list_approved(2)
            walked.extend(review.id for review in page.reviews)
            while page.next is not None:
                page = await store.list_approved(2, page.next)
                walked.extend(review.id for review in page.reviews)
            return walked
        finally:
            await evaluate.aclose()
            await remove_keys(prefix)

    walked = asyncio.run(scenario())

    newest_first = sorted(reviews, key=lambda review: (review.created_at, str(review.id)), reverse=True)
    assert walked == [review.id for review in newest_first]


def test_the_question_total_and_a_released_slot_on_real_upstash() -> None:
    prefix = f"dev:it-{uuid4().hex[:12]}"
    now = datetime.now(UTC)
    windows = (question_window(1),)

    async def scenario() -> tuple[list[int], list[bool]]:
        evaluate = UpstashEvaluate(URL, TOKEN)
        runner = BoundedScriptRunner(evaluate, timeout_seconds=5)
        counter = RedisQuestionCounter(runner, RedisKeys(prefix))
        limiter = RedisRateLimiter(runner, RedisKeys(prefix))
        try:
            totals = [await counter.total()]
            await counter.add()
            totals.append(await counter.total())
            taken = [await limiter.acquire("global", windows, now) is None for _ in range(2)]
            await limiter.release("global", windows, now)
            taken.append(await limiter.acquire("global", windows, now) is None)
            return totals, taken
        finally:
            await evaluate.aclose()
            await remove_keys(prefix)

    totals, taken = asyncio.run(scenario())

    assert totals == [0, 1]
    assert taken == [True, False, True]
