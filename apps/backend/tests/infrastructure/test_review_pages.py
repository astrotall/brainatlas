import asyncio
import random
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import timedelta
from uuid import UUID

import pytest

from neuroctivity.application.errors import DependencyUnavailableError
from neuroctivity.application.ports import ApprovedPage
from neuroctivity.domain.review import (
    REVIEW_PAGE_SIZE,
    Language,
    ReviewPosition,
    ReviewStatus,
    StoredReview,
    position_of,
    to_milliseconds,
)
from neuroctivity.infrastructure.memory import MemoryReviewStore
from neuroctivity.infrastructure.redis_scripts import LIST_APPROVED
from neuroctivity.infrastructure.redis_store import (
    LEGACY_MEMBER_FIELDS,
    TIE_ALLOWANCE,
    MalformedRecordError,
    RedisKeys,
    RedisReviewStore,
    as_score,
    member_position,
    parse_page,
)
from tests.fakes import T0
from tests.redis_runner import FakeRedisRunner

KEYS = RedisKeys("dev")
TRANSLATION = "Good course."
PagedStore = MemoryReviewStore | RedisReviewStore


@dataclass
class Backend:
    store: PagedStore
    runner: FakeRedisRunner | None = None
    approved: set[UUID] = field(default_factory=set)

    def add(self, review: StoredReview) -> None:
        asyncio.run(self.store.add_pending(review))

    def approve(self, review_id: UUID) -> None:
        asyncio.run(self.store.approve(review_id, Language.EN, TRANSLATION))
        self.approved.add(review_id)

    def reject(self, review_id: UUID) -> None:
        asyncio.run(self.store.reject(review_id))

    def page(self, after: ReviewPosition | None = None, limit: int = REVIEW_PAGE_SIZE) -> ApprovedPage:
        return asyncio.run(self.store.list_approved(limit, after))


def memory_backend() -> Backend:
    return Backend(MemoryReviewStore())


def redis_backend() -> Backend:
    runner = FakeRedisRunner()
    return Backend(RedisReviewStore(runner, KEYS, 60), runner)


BACKENDS: list[Callable[[], Backend]] = [memory_backend, redis_backend]


@pytest.fixture(params=BACKENDS, ids=["memory", "redis"])
def backend(request: pytest.FixtureRequest) -> Backend:
    factory: Callable[[], Backend] = request.param
    return factory()


def review(number: int, seconds: float = 0, review_id: UUID | None = None) -> StoredReview:
    return StoredReview(
        id=review_id or UUID(int=number),
        rating=1 + number % 5,
        text=f"Review number {number}.",
        lang=Language.RU,
        status=ReviewStatus.PENDING,
        created_at=T0 + timedelta(seconds=seconds),
    )


def with_approved(backend: Backend, reviews: list[StoredReview]) -> list[StoredReview]:
    for item in reviews:
        backend.add(item)
        backend.approve(item.id)
    return sorted(reviews, key=position_of, reverse=True)


def walk(backend: Backend, limit: int = REVIEW_PAGE_SIZE) -> list[list[UUID]]:
    page = backend.page(limit=limit)
    pages = [[item.id for item in page.reviews]]
    while page.next is not None:
        assert len(page.reviews) == limit
        assert page.next == position_of(page.reviews[-1])
        page = backend.page(page.next, limit)
        pages.append([item.id for item in page.reviews])
    return pages


@pytest.mark.parametrize(
    ("count", "sizes"),
    [(0, [0]), (1, [1]), (6, [6]), (7, [6, 1]), (12, [6, 6]), (13, [6, 6, 1])],
)
def test_a_walk_returns_every_approved_review_once_newest_first_and_ends_on_null(
    backend: Backend, count: int, sizes: list[int]
) -> None:
    expected = with_approved(backend, [review(number, seconds=number) for number in range(1, count + 1)])

    pages = walk(backend)

    assert [len(page) for page in pages] == sizes
    assert [review_id for page in pages for review_id in page] == [item.id for item in expected]


def test_a_full_last_page_has_no_next_page_and_one_more_review_opens_one(backend: Backend) -> None:
    with_approved(backend, [review(number, seconds=number) for number in range(1, 13)])
    second = backend.page(backend.page().next)

    assert (len(second.reviews), second.next) == (6, None)

    with_approved(backend, [review(13, seconds=0)])
    second = backend.page(backend.page().next)

    assert second.next == position_of(review(1, seconds=1))
    assert [item.id.int for item in backend.page(second.next).reviews] == [13]


def test_reviews_with_the_same_time_are_ordered_by_id_across_page_boundaries(backend: Backend) -> None:
    tied = [review(number, seconds=5) for number in (9, 10, 11, 15, 16, 160, 161, 2**127, 2**127 + 1)]
    others = [review(number, seconds=number) for number in (1, 2, 30, 40)]
    expected = with_approved(backend, [*tied, *others])

    for limit in (1, 2, 3, 4, REVIEW_PAGE_SIZE):
        assert [review_id for page in walk(backend, limit) for review_id in page] == [
            item.id for item in expected
        ]
    assert [item.id.int for item in expected[2:11]] == [2**127 + 1, 2**127, 161, 160, 16, 15, 11, 10, 9]


def test_more_ties_than_the_allowance_are_still_walked_exactly_once(backend: Backend) -> None:
    tied = [review(number, seconds=1) for number in range(1, TIE_ALLOWANCE * 2 + 5)]
    expected = with_approved(backend, [*tied, review(1000, seconds=0), review(1001, seconds=2)])

    for limit in (1, REVIEW_PAGE_SIZE):
        assert [review_id for page in walk(backend, limit) for review_id in page] == [
            item.id for item in expected
        ]


def test_a_cursor_with_only_shown_ties_left_gives_an_empty_last_page(backend: Backend) -> None:
    with_approved(backend, [review(number, seconds=1) for number in range(1, 4)])

    page = backend.page(ReviewPosition(to_milliseconds(T0) + 1000, UUID(int=1)))

    assert (page.reviews, page.next) == ([], None)


def test_pending_and_rejected_reviews_never_appear_on_any_page(backend: Backend) -> None:
    for number in range(1, 21):
        backend.add(review(number, seconds=number))
    for number in range(1, 21):
        if number % 3 == 0:
            backend.approve(UUID(int=number))
        elif number % 3 == 1:
            backend.reject(UUID(int=number))

    walked = [review_id.int for page in walk(backend) for review_id in page]

    assert walked == [number for number in range(20, 0, -1) if number % 3 == 0]


def test_a_review_approved_between_page_loads_never_shifts_the_next_page(backend: Backend) -> None:
    with_approved(backend, [review(number, seconds=number * 10) for number in range(1, 13)])
    first = backend.page()

    with_approved(backend, [review(100, seconds=1000), review(101, seconds=65)])
    second = backend.page(first.next)

    assert [item.id.int for item in first.reviews] == [12, 11, 10, 9, 8, 7]
    assert [item.id.int for item in second.reviews] == [101, 6, 5, 4, 3, 2]


def test_the_cursor_of_a_removed_review_continues_from_its_position(backend: Backend) -> None:
    with_approved(backend, [review(number, seconds=number) for number in range(1, 13)])
    first = backend.page()
    assert first.next == position_of(review(7, seconds=7))

    if backend.runner is None:
        assert isinstance(backend.store, MemoryReviewStore)
        del backend.store.reviews[str(UUID(int=7))]
    else:
        backend.runner.redis.delete(KEYS.published())
        backend.runner.redis.zrem(KEYS.index(ReviewStatus.APPROVED), str(UUID(int=7)))
        backend.runner.redis.delete(KEYS.review(UUID(int=7)))

    assert [item.id.int for item in backend.page(first.next).reviews] == [6, 5, 4, 3, 2, 1]


def test_a_cursor_after_the_oldest_review_gives_an_empty_page(backend: Backend) -> None:
    with_approved(backend, [review(number, seconds=number) for number in range(1, 4)])

    page = backend.page(position_of(review(1, seconds=1)))

    assert (page.reviews, page.next) == ([], None)


def test_a_cursor_on_an_empty_store_gives_an_empty_page(backend: Backend) -> None:
    page = backend.page(position_of(review(1)))

    assert (page.reviews, page.next) == ([], None)


def test_walking_a_store_of_fifty_gives_exactly_the_former_list_of_fifty(backend: Backend) -> None:
    with_approved(backend, [review(number, seconds=number % 17) for number in range(1, 51)])

    walked = [review_id for page in walk(backend) for review_id in page]

    assert walked == [item.id for item in backend.page(limit=50).reviews]
    assert len(walked) == 50


def test_a_deleted_projection_is_rebuilt_by_a_cursor_read_with_the_same_pages() -> None:
    backend = redis_backend()
    assert backend.runner is not None
    with_approved(backend, [review(number, seconds=number % 4) for number in range(1, 20)])
    before = walk(backend)
    second_cursor = backend.page().next

    backend.runner.redis.delete(KEYS.published())
    rebuilt = backend.page(second_cursor)

    assert [item.id for item in rebuilt.reviews] == before[1]
    assert walk(backend) == before


def test_legacy_members_without_a_name_and_named_members_page_together() -> None:
    backend = redis_backend()
    assert backend.runner is not None
    with_approved(backend, [review(number, seconds=number) for number in range(1, 8)])
    backend.runner.redis.delete(KEYS.published())
    keys = [KEYS.published(), KEYS.index(ReviewStatus.APPROVED)]
    asyncio.run(backend.runner.run(LIST_APPROVED, keys, ["1", KEYS.review(), *LEGACY_MEMBER_FIELDS]))
    for number in range(8, 14):
        backend.add(replace(review(number, seconds=number), name=f"Автор {number}"))
        backend.approve(UUID(int=number))

    page_one, page_two, page_three = (backend.page(), *pages_after(backend, 2))

    assert [(item.id.int, item.name) for item in page_one.reviews] == [
        (number, f"Автор {number}") for number in range(13, 7, -1)
    ]
    assert [(item.id.int, item.name) for item in page_two.reviews] == [
        (number, None) for number in range(7, 1, -1)
    ]
    assert [(item.id.int, item.name) for item in page_three.reviews] == [(1, None)]


def pages_after(backend: Backend, count: int) -> list[ApprovedPage]:
    pages = [backend.page()]
    for _ in range(count):
        pages.append(backend.page(pages[-1].next))
    return pages[1:]


def damaged_member(review_id: str) -> str:
    return f"{len(review_id)}:{review_id}|8:approved|broken"


def test_a_damaged_review_at_the_end_of_a_page_still_moves_the_walk_forward() -> None:
    backend = redis_backend()
    assert backend.runner is not None
    with_approved(backend, [review(number, seconds=number) for number in range(1, 13)])
    damaged_id = UUID(int=500)
    score = to_milliseconds(T0) + 7500
    backend.runner.redis.zadd(KEYS.published(), {damaged_member(str(damaged_id)): score})

    first = backend.page()

    assert [item.id.int for item in first.reviews] == [12, 11, 10, 9, 8]
    assert first.next == ReviewPosition(score, damaged_id)
    assert [item.id.int for item in backend.page(first.next).reviews] == [7, 6, 5, 4, 3, 2]


def test_a_page_end_without_a_readable_id_is_a_store_failure() -> None:
    backend = redis_backend()
    assert backend.runner is not None
    with_approved(backend, [review(number, seconds=number) for number in range(1, 8)])
    backend.runner.redis.zadd(KEYS.published(), {"garbage": to_milliseconds(T0) + 2500})

    with pytest.raises(DependencyUnavailableError):
        backend.page()


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param([1], id="more-without-rows"),
        pytest.param([0, b"member"], id="odd-rows"),
        pytest.param("not-a-list", id="not-a-list"),
    ],
)
def test_a_malformed_page_answer_is_rejected(answer: object) -> None:
    with pytest.raises(MalformedRecordError):
        parse_page(answer)


@pytest.mark.parametrize(
    ("score", "expected"),
    [(b"1764325800000", 1_764_325_800_000), ("1.7643258e+12", 1_764_325_800_000), (b"0", 0)],
)
def test_a_score_in_any_redis_number_format_is_read_as_whole_milliseconds(
    score: object, expected: int
) -> None:
    assert as_score(score) == expected


@pytest.mark.parametrize("score", [b"1.5", b"nan", b"inf", b"", b"x", 7])
def test_a_score_that_is_not_whole_milliseconds_is_damaged(score: object) -> None:
    with pytest.raises(MalformedRecordError):
        as_score(score)


@pytest.mark.parametrize(
    ("member", "score"),
    [
        pytest.param(b"36:not-a-uuid-not-a-uuid-not-a-uuid-xx|x", b"1", id="bad-uuid"),
        pytest.param(b"x:00000000-0000-0000-0000-000000000001", b"1", id="bad-length"),
        pytest.param(b"no-separator", b"1", id="no-separator"),
        pytest.param(b"36:00000000-0000-0000-0000-000000000001", b"-1", id="negative-score"),
        pytest.param(b"36:00000000-0000-0000-0000-000000000001", str(2**48).encode(), id="score-too-large"),
    ],
)
def test_a_member_position_that_cannot_be_a_cursor_is_damaged(member: bytes, score: bytes) -> None:
    with pytest.raises(MalformedRecordError):
        member_position(member, score)


def test_the_largest_position_is_read_back() -> None:
    position = member_position(b"36:00000000-0000-0000-0000-000000000001|", str(2**48 - 1).encode())

    assert position == ReviewPosition(2**48 - 1, UUID(int=1))


@pytest.mark.parametrize("seed", range(40))
def test_random_walks_with_moderation_in_between_match_on_both_backends(seed: int) -> None:
    generator = random.Random(seed)
    backends = [memory_backend(), redis_backend()]
    reviews = [
        review(
            number,
            seconds=generator.randrange(6) + generator.randrange(3) / 1000,
            review_id=UUID(int=generator.getrandbits(128)),
        )
        for number in range(generator.randrange(40))
    ]
    pending = [item.id for item in reviews]
    for item in reviews:
        for backend in backends:
            backend.add(item)

    def moderate(rounds: int) -> None:
        for _ in range(rounds):
            if not pending:
                return
            chosen = pending.pop(generator.randrange(len(pending)))
            approve = generator.random() < 0.7
            for backend in backends:
                if approve:
                    backend.approve(chosen)
                else:
                    backend.reject(chosen)

    moderate(generator.randrange(len(reviews) + 1))
    approved_at_start = set(backends[0].approved)
    seen: list[ReviewPosition] = []
    after: ReviewPosition | None = None
    while True:
        memory_page, redis_page = (backend.page(after) for backend in backends)
        assert [item.id for item in memory_page.reviews] == [item.id for item in redis_page.reviews]
        assert memory_page.next == redis_page.next
        assert len(memory_page.reviews) <= REVIEW_PAGE_SIZE
        assert {item.id for item in memory_page.reviews} <= backends[0].approved
        seen.extend(position_of(item) for item in memory_page.reviews)
        if memory_page.next is None:
            break
        after = memory_page.next
        moderate(generator.randrange(3))

    assert seen == sorted(seen, reverse=True)
    assert len({position.id for position in seen}) == len(seen)
    assert approved_at_start <= {position.id for position in seen}
