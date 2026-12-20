import asyncio
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from neuroctivity.application.errors import (
    DependencyUnavailableError,
    HumanCheckFailedError,
    RateLimitedError,
)
from neuroctivity.application.ports import MessageRef, PromptEntry, RecordedVisit
from neuroctivity.application.questions import (
    QuestionEffects,
    QuestionGuards,
    ReadQuestionStats,
    SubmitQuestion,
)
from neuroctivity.application.reviews import ListReviews
from neuroctivity.application.visits import ReadVisitStats
from neuroctivity.config import Settings
from neuroctivity.domain.rate_limit import ReviewLimits, question_window
from neuroctivity.domain.review import (
    REVIEW_PAGE_SIZE,
    Language,
    ReviewPosition,
    ReviewStatus,
    StoredReview,
    position_of,
    to_milliseconds,
)
from neuroctivity.domain.visit import VisitLimits
from neuroctivity.infrastructure.redis_store import (
    TIE_ALLOWANCE,
    RedisKeys,
    RedisPromptBook,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
    RedisReviewStore,
    RedisUpdateLedger,
    RedisVisitCounter,
)
from neuroctivity.main import create_app
from neuroctivity.transport.questions import QUESTION_ENDPOINTS_STATE, QuestionEndpoints
from neuroctivity.transport.review_cursor import ReviewCursors
from neuroctivity.transport.reviews import ReviewEndpoints, ReviewListing, vercel_client_address
from neuroctivity.transport.visits import VisitEndpoints
from tests.fakes import CURSORS, T0, Clock, RecordingSender, StubHumanCheck
from tests.legacy_scripts import (
    LEGACY_ACQUIRE_WINDOWS,
    LEGACY_APPROVE_REVIEW,
    LEGACY_LIST_APPROVED,
    record_legacy_visit,
)
from tests.redis_runner import CountingRedisRunner

KEYS = RedisKeys("dev")
WINDOWS = ReviewLimits(per_hour=3, per_day=10, global_per_day=200).windows()
VISIT_LIMITS = VisitLimits(requests_per_hour=3, visitors_per_hour=2)


def pending(number: int) -> StoredReview:
    return StoredReview(
        id=UUID(int=number),
        rating=5,
        text="Хороший курс.",
        lang=Language.RU,
        status=ReviewStatus.PENDING,
        created_at=T0 + timedelta(minutes=number),
    )


def store_for(runner: CountingRedisRunner) -> RedisReviewStore:
    return RedisReviewStore(runner, KEYS, 60)


def listing_for(runner: CountingRedisRunner) -> ReviewListing:
    return ReviewListing(ListReviews(store_for(runner)), CURSORS)


def with_approved(runner: CountingRedisRunner, count: int) -> None:
    store = store_for(runner)
    for number in range(1, count + 1):
        asyncio.run(store.add_pending(pending(number)))
        asyncio.run(store.approve(UUID(int=number), Language.EN, "Good course."))
    runner.take()


def with_legacy_approved(runner: CountingRedisRunner, count: int) -> None:
    store = store_for(runner)
    for number in range(1, count + 1):
        asyncio.run(store.add_pending(pending(number)))
        keys = [
            KEYS.review(UUID(int=number)),
            KEYS.index(ReviewStatus.PENDING),
            KEYS.index(ReviewStatus.APPROVED),
        ]
        args = [str(UUID(int=number)), "pending", "approved", "translation_en", "Good course."]
        asyncio.run(runner.run(LEGACY_APPROVE_REVIEW, keys, args))
    runner.take()


def list_cost(runner: CountingRedisRunner, limit: int = 50) -> int:
    asyncio.run(store_for(runner).list_approved(limit))
    [(_, cost)] = runner.take()
    return cost


def legacy_list_cost(runner: CountingRedisRunner, limit: int = 50) -> int:
    keys = [KEYS.index(ReviewStatus.APPROVED)]
    asyncio.run(runner.run(LEGACY_LIST_APPROVED, keys, [str(limit), KEYS.review()]))
    [(_, cost)] = runner.take()
    return cost


@pytest.mark.parametrize(("approved", "limit"), [(1, 50), (50, 50), (100, 100), (300, 100)])
def test_a_list_revalidation_costs_two_commands_whatever_the_number_of_reviews(
    approved: int, limit: int
) -> None:
    runner = CountingRedisRunner()
    with_approved(runner, approved)

    assert list_cost(runner, limit) == 2


def test_a_list_page_costs_two_commands_and_holds_the_six_newest() -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 300)

    page = asyncio.run(ListReviews(store_for(runner))(Language.EN))

    assert [review.id.int for review in page.reviews] == list(range(300, 294, -1))
    assert runner.take() == [("list_approved", 2)]


def test_every_former_limit_costs_no_command_and_each_of_the_two_keys_costs_two() -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 60)
    endpoints = ReviewEndpoints(
        listing=listing_for(runner), submit=None, read_client_address=vercel_client_address
    )
    client = TestClient(create_app(Settings(), endpoints), follow_redirects=False)

    refused = {
        client.get(f"/api/reviews?lang={lang}&limit={limit}").status_code
        for lang in ("ru", "en")
        for limit in range(102)
    }
    assert refused == {422}
    assert runner.take() == []

    answered = {client.get(f"/api/reviews?lang={lang}").status_code for lang in ("ru", "en")}
    assert answered == {200}
    assert runner.take() == [("list_approved", 2), ("list_approved", 2)]


ENCODED_LIST_PATHS = ["/api/%72eviews", "/api/review%73", "/api/%72%65%76%69%65%77%73", "/api%2Freviews"]
ENCODED_STATS_PATHS = ["/api/stat%73", "/api/%73%74%61%74%73", "/api%2Fstats"]


def test_every_percent_encoded_path_costs_no_command_and_the_three_keys_cost_two_two_and_three() -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 60)
    reviews = ReviewEndpoints(
        listing=listing_for(runner), submit=None, read_client_address=vercel_client_address
    )
    counter = RedisVisitCounter(runner, KEYS)
    asyncio.run(counter.record(COST_SEQUENCE[0]))
    runner.take()
    visits = VisitEndpoints(
        record=None, stats=ReadVisitStats(counter, lambda: T0), read_client_address=vercel_client_address
    )
    client = TestClient(create_app(Settings(), reviews, visit_endpoints=visits), follow_redirects=False)

    redirected = {
        client.request(method, url).status_code
        for method in ("GET", "HEAD")
        for url in [
            *(f"{path}?lang={lang}" for path in ENCODED_LIST_PATHS for lang in ("ru", "en")),
            *ENCODED_STATS_PATHS,
        ]
    }
    assert redirected == {308}
    assert runner.take() == []

    canonical = [
        client.get(url).status_code for url in ("/api/reviews?lang=ru", "/api/reviews?lang=en", "/api/stats")
    ]
    assert canonical == [200, 200, 200]
    assert [cost for _, cost in runner.take()] == [2, 2, 3]


def cached_endpoints_client(runner: CountingRedisRunner) -> TestClient:
    with_approved(runner, 60)
    reviews = ReviewEndpoints(
        listing=listing_for(runner), submit=None, read_client_address=vercel_client_address
    )
    counter = RedisVisitCounter(runner, KEYS)
    asyncio.run(counter.record(COST_SEQUENCE[0]))
    runner.take()
    visits = VisitEndpoints(
        record=None, stats=ReadVisitStats(counter, lambda: T0), read_client_address=vercel_client_address
    )
    return TestClient(create_app(Settings(), reviews, visit_endpoints=visits), follow_redirects=False)


CANONICAL_URLS = ["/api/reviews?lang=ru", "/api/reviews?lang=en", "/api/stats"]


def test_a_head_on_a_canonical_url_costs_no_command_and_the_get_still_costs_two_two_and_three() -> None:
    runner = CountingRedisRunner()
    client = cached_endpoints_client(runner)

    for _ in range(3):
        assert [client.head(url).status_code for url in CANONICAL_URLS] == [200, 200, 200]
    assert runner.take() == []

    assert [client.get(url).status_code for url in CANONICAL_URLS] == [200, 200, 200]
    assert [cost for _, cost in runner.take()] == [2, 2, 3]


def test_a_head_on_an_invalid_or_non_canonical_url_costs_no_command() -> None:
    runner = CountingRedisRunner()
    client = cached_endpoints_client(runner)
    invalid = [
        *(f"/api/reviews?lang={lang}&limit={limit}" for lang in ("ru", "en") for limit in range(102)),
        "/api/reviews",
        "/api/reviews?lang=de",
        "/api/reviews?lang=ru&lang=ru",
        "/api/stats?x=1",
    ]
    non_canonical = [
        "/api/reviews?lang=r%75",
        "/api/reviews?lang=ru&",
        "/api/stats?&",
        "/api/%72eviews?lang=en",
    ]

    assert {client.head(url).status_code for url in invalid} == {422}
    assert {client.head(url).status_code for url in non_canonical} == {308}
    assert runner.take() == []


@pytest.mark.parametrize(("approved", "before"), [(1, 3), (20, 22), (50, 52)])
def test_the_legacy_list_cost_two_plus_one_per_review(approved: int, before: int) -> None:
    runner = CountingRedisRunner()
    with_legacy_approved(runner, approved)

    assert legacy_list_cost(runner) == before


def test_a_list_without_any_approved_review_costs_three() -> None:
    runner = CountingRedisRunner()

    assert list_cost(runner) == 3
    assert list_cost(runner) == 3


@pytest.mark.parametrize(("legacy", "migration"), [(1, 6), (50, 55), (128, 133), (129, 135), (300, 307)])
def test_the_one_off_migration_costs_n_plus_four_plus_one_per_batch_then_two(
    legacy: int, migration: int
) -> None:
    runner = CountingRedisRunner()
    with_legacy_approved(runner, legacy)

    assert list_cost(runner) == migration
    assert list_cost(runner) == 2


def approve_cost(runner: CountingRedisRunner, number: int) -> int:
    store = store_for(runner)
    asyncio.run(store.add_pending(pending(number)))
    runner.take()
    asyncio.run(store.approve(UUID(int=number), Language.EN, "Good course."))
    [(_, cost)] = runner.take()
    return cost


def test_an_approve_costs_eight() -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 3)

    assert approve_cost(runner, 9) == 8


def test_an_approve_that_heals_the_projection_pays_for_the_rebuild_once() -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 2)
    with_legacy_approved_extra(runner, 3)

    assert approve_cost(runner, 9) == 8 + 1 + 1 + 4 + 1
    assert approve_cost(runner, 10) == 8


def with_legacy_approved_extra(runner: CountingRedisRunner, number: int) -> None:
    asyncio.run(store_for(runner).add_pending(pending(number)))
    keys = [
        KEYS.review(UUID(int=number)),
        KEYS.index(ReviewStatus.PENDING),
        KEYS.index(ReviewStatus.APPROVED),
    ]
    args = [str(UUID(int=number)), "pending", "approved", "translation_en", "Late."]
    asyncio.run(runner.run(LEGACY_APPROVE_REVIEW, keys, args))
    runner.take()


@pytest.mark.parametrize("decision", ["approve", "reject"])
def test_a_decision_on_a_settled_or_missing_review_costs_two(decision: str) -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 1)
    store = store_for(runner)

    for review_id in (UUID(int=1), UUID(int=99)):
        if decision == "approve":
            asyncio.run(store.approve(review_id, Language.EN, "Again."))
        else:
            asyncio.run(store.reject(review_id))

    assert [cost for _, cost in runner.take()] == [2, 2]


def test_the_moderation_reads_and_writes_cost_what_the_budget_says() -> None:
    runner = CountingRedisRunner()
    store = store_for(runner)
    for number in range(1, 4):
        asyncio.run(store.add_pending(pending(number)))
    runner.take()

    asyncio.run(store.lookup(UUID(int=1)))
    asyncio.run(store.reject(UUID(int=1)))
    asyncio.run(store.list_pending(10))
    prompt = MessageRef(chat_id=1, message_id=2)
    asyncio.run(RedisPromptBook(runner, KEYS, 60).remember(prompt, PromptEntry(UUID(int=2), prompt)))
    asyncio.run(RedisPromptBook(runner, KEYS, 60).find(prompt))
    asyncio.run(RedisUpdateLedger(runner, KEYS, 60).claim(7))

    assert runner.take() == [
        ("read_hash", 2),
        ("reject_review", 11),
        ("list_pending", 5),
        ("remember_prompt", 3),
        ("read_hash", 2),
        ("claim_token", 2),
    ]


def acquire_costs(runner: CountingRedisRunner, clients: list[str]) -> list[int]:
    limiter = RedisRateLimiter(runner, KEYS)
    for client in clients:
        asyncio.run(limiter.acquire(client, WINDOWS, T0))
    return [cost for _, cost in runner.take()]


def test_acquire_costs_five_plus_one_per_window_it_opens() -> None:
    runner = CountingRedisRunner()

    assert acquire_costs(runner, ["a", "a", "b"]) == [8, 5, 7]


def test_a_refused_acquire_costs_two() -> None:
    runner = CountingRedisRunner()
    acquire_costs(runner, ["a", "a", "a"])

    assert acquire_costs(runner, ["a"]) == [2]


def test_the_legacy_acquire_cost_ten_to_thirteen() -> None:
    runner = CountingRedisRunner()
    costs: list[int] = []
    for client in ("a", "a", "b"):
        keys = [KEYS.window(window, client, T0) for window in WINDOWS]
        args = [str(window.limit) for window in WINDOWS] + [str(window.seconds) for window in WINDOWS]
        asyncio.run(runner.run(LEGACY_ACQUIRE_WINDOWS, keys, args))
        costs.extend(cost for _, cost in runner.take())

    assert costs == [13, 10, 12]


NAME = "Анна Мария"


def named(number: int) -> StoredReview:
    return replace(pending(number), name=NAME)


def test_a_name_costs_no_command_on_submit_approve_list_or_rebuild() -> None:
    runner = CountingRedisRunner()
    store = store_for(runner)
    for number in (1, 2):
        asyncio.run(store.add_pending(named(number)))
    asyncio.run(store.add_pending(pending(3)))
    assert [cost for _, cost in runner.take()] == [4, 4, 4]

    for number in (1, 2, 3):
        asyncio.run(store.approve(UUID(int=number), Language.EN, "Good course."))
    assert [cost for _, cost in runner.take()] == [8, 8, 8]

    assert list_cost(runner) == 2
    runner.redis.delete(KEYS.published())
    assert list_cost(runner) == 3 + 4 + 1
    assert [review.name for review in asyncio.run(store.list_approved(50)).reviews] == [None, NAME, NAME]


def test_a_reject_of_a_named_review_costs_eleven() -> None:
    runner = CountingRedisRunner()
    store = store_for(runner)
    asyncio.run(store.add_pending(named(1)))
    runner.take()

    asyncio.run(store.reject(UUID(int=1)))

    assert runner.take() == [("reject_review", 11)]


def test_a_typical_submit_costs_thirteen() -> None:
    runner = CountingRedisRunner()
    acquire_costs(runner, ["someone-else"])
    store = store_for(runner)

    asyncio.run(RedisReplayGuard(runner, KEYS, 300).claim("token"))
    asyncio.run(RedisRateLimiter(runner, KEYS).acquire("client", WINDOWS, T0))
    asyncio.run(store.add_pending(pending(1)))

    assert runner.take() == [("claim_token", 2), ("acquire_windows", 7), ("create_review", 4)]


def visit(
    visitor: str, day: str, client: str = "client", limits: VisitLimits = VISIT_LIMITS
) -> RecordedVisit:
    return RecordedVisit(day=day, visitor=visitor, client=client, now=T0, limits=limits)


def legacy_record(runner: CountingRedisRunner, recorded: RecordedVisit) -> None:
    record_legacy_visit(runner, "dev", recorded)


COST_SEQUENCE = [
    visit("a", "2026-11-28"),
    visit("a", "2026-11-28"),
    visit("b", "2026-11-28"),
    visit("c", "2026-11-28"),
    visit("d", "2026-11-29", client="other"),
    visit("e", "2026-11-29", client="other"),
    visit("f", "2026-11-29", client="other"),
]


def test_the_packed_window_costs_one_command_less_on_every_path_past_the_request_cap() -> None:
    runner = CountingRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)

    for recorded in COST_SEQUENCE:
        asyncio.run(counter.record(recorded))
    asyncio.run(counter.counts("2026-11-29"))

    assert [cost for _, cost in runner.take()] == [7, 4, 5, 2, 6 + 4, 5, 2, 3]


def test_the_legacy_visit_counter_cost_one_more() -> None:
    runner = CountingRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)

    for recorded in COST_SEQUENCE:
        legacy_record(runner, recorded)
    asyncio.run(counter.counts("2026-11-29"))

    assert [cost for _, cost in runner.take()] == [8, 5, 6, 2, 7 + 4, 6, 3, 3]


def test_a_repeat_on_the_first_request_of_the_hour_costs_five_and_was_six() -> None:
    runner = CountingRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)
    asyncio.run(counter.record(visit("a", "2026-11-28")))
    runner.take()

    asyncio.run(counter.record(visit("a", "2026-11-28", client="new")))
    legacy_record(runner, visit("a", "2026-11-28", client="legacy"))

    assert [cost for _, cost in runner.take()] == [5, 6]


def busiest_hour_cost(record: Callable[[RecordedVisit], None], runner: CountingRedisRunner) -> list[int]:
    limits = VisitLimits(requests_per_hour=900, visitors_per_hour=120)
    record(visit("opener", "2026-11-28", client="opener"))
    runner.take()
    repeats_first = ["v0"] * 781 + [f"v{number}" for number in range(1, 120)]
    for visitor in repeats_first:
        record(visit(visitor, "2026-11-28", limits=limits))
    record(visit("late", "2026-11-28", limits=limits))
    costs = [cost for _, cost in runner.take()]
    return [sum(costs[:-1]), costs[-1]]


def test_one_address_spends_at_most_3721_commands_an_hour_within_the_default_caps() -> None:
    runner = CountingRedisRunner()
    counter = RedisVisitCounter(runner, KEYS)

    def record(recorded: RecordedVisit) -> None:
        asyncio.run(counter.record(recorded))

    assert busiest_hour_cost(record, runner) == [6 + 119 * 5 + 780 * 4, 2]


def test_one_address_could_spend_4621_commands_an_hour_with_the_legacy_script() -> None:
    runner = CountingRedisRunner()

    def record(recorded: RecordedVisit) -> None:
        legacy_record(runner, recorded)

    assert busiest_hour_cost(record, runner) == [7 + 119 * 6 + 780 * 5, 2]


@pytest.mark.parametrize(
    ("pending_count", "orphans", "cost"), [(0, 0, 3), (3, 0, 6), (10, 0, 13), (3, 1, 7), (3, 3, 9)]
)
def test_pending_costs_three_plus_one_per_card_and_one_more_per_orphan_removed(
    pending_count: int, orphans: int, cost: int
) -> None:
    runner = CountingRedisRunner()
    store = store_for(runner)
    for number in range(1, pending_count + 1):
        asyncio.run(store.add_pending(pending(number)))
    for number in range(1, orphans + 1):
        runner.redis.delete(KEYS.review(UUID(int=number)))
    runner.take()

    page = asyncio.run(store.list_pending(10))
    again = asyncio.run(store.list_pending(10))

    assert page.total == again.total == pending_count - orphans
    assert runner.take() == [("list_pending", cost), ("list_pending", cost - 2 * orphans)]


def cursor_cost(runner: CountingRedisRunner, after: ReviewPosition) -> int:
    asyncio.run(store_for(runner).list_approved(REVIEW_PAGE_SIZE, after))
    [(name, cost)] = runner.take()
    assert name == "list_approved_after"
    return cost


def position_of_number(number: int) -> ReviewPosition:
    return position_of(pending(number))


@pytest.mark.parametrize(("approved", "number"), [(7, 2), (13, 8), (13, 2), (300, 295), (300, 7)])
def test_a_cursor_page_costs_two_commands_like_the_first_page(approved: int, number: int) -> None:
    runner = CountingRedisRunner()
    with_approved(runner, approved)

    assert cursor_cost(runner, position_of_number(number)) == 2
    assert list_cost(runner, REVIEW_PAGE_SIZE) == 2


def test_a_cursor_page_after_ties_within_the_allowance_still_costs_two() -> None:
    runner = CountingRedisRunner()
    store = store_for(runner)
    for number in range(1, TIE_ALLOWANCE + 10):
        asyncio.run(store.add_pending(replace(pending(number), created_at=T0)))
        asyncio.run(store.approve(UUID(int=number), Language.EN, "Good course."))
    runner.take()

    assert cursor_cost(runner, ReviewPosition(to_milliseconds(T0), UUID(int=TIE_ALLOWANCE + 9))) == 2
    assert cursor_cost(runner, ReviewPosition(to_milliseconds(T0), UUID(int=10))) == 2


def test_more_shown_ties_than_the_allowance_cost_four() -> None:
    runner = CountingRedisRunner()
    store = store_for(runner)
    for number in range(1, TIE_ALLOWANCE + 10):
        asyncio.run(store.add_pending(replace(pending(number), created_at=T0)))
        asyncio.run(store.approve(UUID(int=number), Language.EN, "Good course."))
    runner.take()

    assert cursor_cost(runner, ReviewPosition(to_milliseconds(T0), UUID(int=3))) == 4


def test_a_cursor_with_nothing_after_it_costs_two_or_three_when_its_own_review_is_gone() -> None:
    runner = CountingRedisRunner()
    with_approved(runner, 7)

    assert cursor_cost(runner, position_of_number(1)) == 2
    assert cursor_cost(runner, ReviewPosition(position_of_number(1).created_ms - 1, UUID(int=1))) == 3


@pytest.mark.parametrize(("approved", "rebuild"), [(7, 7 + 5 + 1), (128, 128 + 5 + 1), (129, 129 + 5 + 2)])
def test_a_cursor_read_after_the_rollback_delete_rebuilds_once_then_costs_two(
    approved: int, rebuild: int
) -> None:
    runner = CountingRedisRunner()
    with_approved(runner, approved)
    runner.redis.delete(KEYS.published())

    assert cursor_cost(runner, position_of_number(approved - 5)) == rebuild
    assert cursor_cost(runner, position_of_number(approved - 5)) == 2


def test_a_cursor_read_on_an_empty_store_costs_four() -> None:
    runner = CountingRedisRunner()

    assert cursor_cost(runner, position_of_number(1)) == 4


def pages_client(runner: CountingRedisRunner) -> TestClient:
    with_approved(runner, 13)
    endpoints = ReviewEndpoints(
        listing=listing_for(runner), submit=None, read_client_address=vercel_client_address
    )
    return TestClient(create_app(Settings(), endpoints), follow_redirects=False)


def test_a_forged_cursor_and_a_head_on_any_page_cost_no_command() -> None:
    runner = CountingRedisRunner()
    client = pages_client(runner)
    valid = CURSORS.encode(position_of_number(8))
    forged = [
        *(valid[:index] + ("A" if valid[index] != "A" else "B") + valid[index + 1 :] for index in range(52)),
        *(ReviewCursors(bytes([value]) * 32).encode(position_of_number(8)) for value in range(128, 228)),
    ]

    for method in ("GET", "HEAD"):
        assert {
            client.request(method, f"/api/reviews?cursor={cursor}&lang=ru").status_code for cursor in forged
        } == {422}
    assert {client.head(f"/api/reviews?cursor={valid}&lang={lang}").status_code for lang in ("ru", "en")} == {
        200
    }
    assert client.head(f"/api/reviews?lang=ru&cursor={valid}").status_code == 308
    assert runner.take() == []

    assert client.get(f"/api/reviews?cursor={valid}&lang=en").status_code == 200
    assert runner.take() == [("list_approved_after", 2)]


QUESTION = "Как справиться с тревогой?"


def ask_with(
    runner: CountingRedisRunner, sender: RecordingSender, limit: int = 60, outcome: str = "pass"
) -> SubmitQuestion:
    guards = QuestionGuards(
        human_check=StubHumanCheck(outcome=outcome),
        replay_guard=RedisReplayGuard(runner, KEYS, 300),
        rate_limiter=RedisRateLimiter(runner, KEYS),
        window=question_window(limit),
    )
    return SubmitQuestion(guards, QuestionEffects(sender, RedisQuestionCounter(runner, KEYS), Clock()))


@pytest.mark.parametrize("contact", [None, "@anna_k"])
def test_a_delivered_question_costs_seven_and_one_more_for_the_first_of_the_hour(
    contact: str | None,
) -> None:
    runner = CountingRedisRunner()
    submit = ask_with(runner, RecordingSender())

    asyncio.run(submit(QUESTION, None, "one", contact))
    assert runner.take() == [("claim_token", 2), ("acquire_windows", 4), ("count_question", 2)]

    asyncio.run(submit(QUESTION, "Анна", "two", contact))
    assert runner.take() == [("claim_token", 2), ("acquire_windows", 3), ("count_question", 2)]


@pytest.mark.parametrize("contact", [None, "@anna_k"])
def test_a_failed_delivery_costs_seven_and_is_never_counted(contact: str | None) -> None:
    runner = CountingRedisRunner()
    sender = RecordingSender()
    submit = ask_with(runner, sender)
    asyncio.run(submit(QUESTION, None, "one"))
    runner.take()
    sender.failures = 2

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(submit(QUESTION, None, "two", contact))

    assert runner.take() == [("claim_token", 2), ("acquire_windows", 3), ("release_windows", 2)]
    assert runner.redis.get(KEYS.question_total()) == b"1"


def test_releasing_an_expired_window_costs_one_more() -> None:
    runner = CountingRedisRunner()

    asyncio.run(RedisRateLimiter(runner, KEYS).release("global", (question_window(60),), T0))

    assert runner.take() == [("release_windows", 3)]


def test_a_question_over_the_cap_costs_four_and_a_reused_token_two() -> None:
    runner = CountingRedisRunner()
    submit = ask_with(runner, RecordingSender(), limit=1)
    asyncio.run(submit(QUESTION, None, "one"))
    runner.take()

    with pytest.raises(RateLimitedError):
        asyncio.run(submit(QUESTION, None, "two"))
    assert runner.take() == [("claim_token", 2), ("acquire_windows", 2)]

    with pytest.raises(HumanCheckFailedError):
        asyncio.run(submit(QUESTION, None, "one"))
    assert runner.take() == [("claim_token", 2)]


def test_a_question_that_fails_the_human_check_costs_nothing() -> None:
    runner = CountingRedisRunner()

    with pytest.raises(HumanCheckFailedError):
        asyncio.run(ask_with(runner, RecordingSender(), outcome="reject")(QUESTION, None, "one"))

    assert runner.take() == []


def test_the_question_stats_cost_two_for_a_get_and_nothing_for_a_head_a_bad_or_an_encoded_url() -> None:
    runner = CountingRedisRunner()
    app = create_app(Settings(), ReviewEndpoints(None, None, vercel_client_address))
    stats = ReadQuestionStats(RedisQuestionCounter(runner, KEYS))
    setattr(app.state, QUESTION_ENDPOINTS_STATE, QuestionEndpoints(submit=None, stats=stats))
    client = TestClient(app, follow_redirects=False)

    assert client.head("/api/questions/stats").status_code == 200
    for method in ("GET", "HEAD"):
        for url, status in (
            ("/api/questions/stats?x=1", 422),
            ("/api/questions/stats?&", 308),
            ("/api/questions/stat%73", 308),
            ("/api/questions%2Fstats", 308),
        ):
            assert client.request(method, url).status_code == status, url
    assert runner.take() == []

    for _ in range(2):
        assert client.get("/api/questions/stats").json() == {"total": 0}
    assert runner.take() == [("read_question_count", 2), ("read_question_count", 2)]
