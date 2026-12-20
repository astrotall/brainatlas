import asyncio
import logging
import random
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

import pytest

from neuroctivity.application.errors import (
    Dependency,
    DependencyUnavailableError,
    HumanCheckFailedError,
    NotificationFailedError,
    RateLimitedError,
    StoreUnreachableError,
)
from neuroctivity.application.ports import QuestionCounter, RateLimiter
from neuroctivity.application.questions import (
    QuestionEffects,
    QuestionGuards,
    ReadQuestionStats,
    SubmitQuestion,
)
from neuroctivity.domain.question import Question
from neuroctivity.domain.rate_limit import question_window, window_index
from neuroctivity.domain.review import ReviewRuleError
from neuroctivity.infrastructure.memory import MemoryQuestionCounter, MemoryRateLimiter
from neuroctivity.infrastructure.redis_store import RedisKeys, RedisQuestionCounter, RedisRateLimiter
from tests.fakes import (
    VALID_TOKEN,
    Clock,
    DownQuestionCounter,
    Harness,
    RecordingSender,
    StubHumanCheck,
    StuckRateLimiter,
)
from tests.logs import logged_text
from tests.redis_runner import FakeRedisRunner

TEXT = "Как справиться с тревогой?"
NAME = "Анна"


def ask(harness: Harness, token: str = VALID_TOKEN, name: str | None = NAME) -> None:
    asyncio.run(harness.ask()(TEXT, name, token))


def slots_taken(harness: Harness) -> int:
    return sum(harness.limiter.counters.values())


def events(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [record.getMessage() for record in caplog.records if record.name.startswith("neuroctivity")]


def test_a_contact_travels_to_telegram_with_the_question() -> None:
    harness = Harness()

    asyncio.run(harness.ask()(TEXT, NAME, VALID_TOKEN, " @anna_k "))

    assert harness.sender.sent == [Question(text=TEXT, name=NAME, contact="@anna_k")]
    assert (slots_taken(harness), harness.question_counter.delivered) == (1, 1)


def test_an_invalid_contact_never_reaches_turnstile_the_cap_or_telegram() -> None:
    harness = Harness()

    with pytest.raises(ReviewRuleError):
        asyncio.run(harness.ask()(TEXT, NAME, VALID_TOKEN, "+7 999 123-45-67"))

    assert harness.human_check.tokens == []
    assert (slots_taken(harness), harness.sender.sent, harness.question_counter.delivered) == (0, [], 0)


@pytest.mark.parametrize("name", [NAME, None])
def test_a_question_is_sent_then_counted_and_takes_one_slot(name: str | None) -> None:
    harness = Harness()

    ask(harness, name=name)

    assert harness.sender.sent == [Question(text=TEXT, name=name)]
    assert harness.question_counter.delivered == 1
    assert slots_taken(harness) == 1


def test_the_question_is_counted_only_after_telegram_accepted_it() -> None:
    harness = Harness()
    seen: list[int] = []
    harness.sender.on_send = lambda: seen.append(harness.question_counter.delivered)

    ask(harness)

    assert seen == [0]
    assert harness.question_counter.delivered == 1


@pytest.mark.parametrize(
    ("text", "name"), [("too short", NAME), ("see example.com now", NAME), (TEXT, "x" * 51), (TEXT, "a.com")]
)
def test_an_invalid_question_never_reaches_turnstile_the_cap_or_telegram(text: str, name: str) -> None:
    harness = Harness()

    with pytest.raises(ReviewRuleError):
        asyncio.run(harness.ask()(text, name, VALID_TOKEN))

    assert harness.human_check.tokens == []
    assert (slots_taken(harness), harness.sender.sent, harness.question_counter.delivered) == (0, [], 0)


@pytest.mark.parametrize(
    ("outcome", "error"), [("reject", HumanCheckFailedError), ("unavailable", DependencyUnavailableError)]
)
def test_a_failed_human_check_takes_no_slot_and_sends_nothing(outcome: str, error: type[Exception]) -> None:
    harness = Harness()
    harness.human_check.outcome = outcome

    with pytest.raises(error):
        ask(harness)

    assert (slots_taken(harness), harness.sender.sent, harness.question_counter.delivered) == (0, [], 0)


def test_a_reused_token_takes_no_second_slot_and_sends_nothing_twice() -> None:
    harness = Harness()
    submit = harness.ask()

    asyncio.run(submit(TEXT, NAME, VALID_TOKEN))
    with pytest.raises(HumanCheckFailedError):
        asyncio.run(submit(TEXT, NAME, VALID_TOKEN))

    assert len(harness.sender.sent) == 1
    assert (slots_taken(harness), harness.question_counter.delivered) == (1, 1)


def test_concurrent_posts_with_one_token_send_one_message() -> None:
    harness = Harness()
    submit = harness.ask()

    async def race() -> list[object]:
        attempts = [submit(TEXT, NAME, VALID_TOKEN) for _ in range(5)]
        return await asyncio.gather(*attempts, return_exceptions=True)

    outcomes = asyncio.run(race())

    assert sum(isinstance(outcome, HumanCheckFailedError) for outcome in outcomes) == 4
    assert (len(harness.sender.sent), harness.question_counter.delivered) == (1, 1)


def test_the_token_is_spent_by_a_failed_delivery_so_the_same_request_cannot_send_again() -> None:
    harness = Harness(sender=RecordingSender(failures=1))
    submit = harness.ask()

    with pytest.raises(DependencyUnavailableError):
        asyncio.run(submit(TEXT, NAME, VALID_TOKEN))
    with pytest.raises(HumanCheckFailedError):
        asyncio.run(submit(TEXT, NAME, VALID_TOKEN))

    assert harness.sender.attempts == 1


def test_a_failed_delivery_is_unavailable_uncounted_and_gives_its_slot_back() -> None:
    harness = Harness(sender=RecordingSender(failures=1))

    with pytest.raises(DependencyUnavailableError) as raised:
        ask(harness)

    assert raised.value.dependency is Dependency.TELEGRAM
    assert raised.value.log_fields == {"operation": "send_question"}
    assert harness.sender.attempts == 1
    assert (slots_taken(harness), harness.question_counter.delivered) == (0, 0)


def test_failed_deliveries_never_use_up_the_cap() -> None:
    harness = Harness(question_limit=1, replay=False, sender=RecordingSender(failures=5))
    submit = harness.ask()

    for _ in range(5):
        with pytest.raises(DependencyUnavailableError):
            asyncio.run(submit(TEXT, NAME, VALID_TOKEN))
    asyncio.run(submit(TEXT, NAME, VALID_TOKEN))

    assert (slots_taken(harness), harness.question_counter.delivered) == (1, 1)


def test_the_cap_is_shared_by_everyone_and_returns_with_the_next_hour(
    caplog: pytest.LogCaptureFixture,
) -> None:
    harness = Harness(question_limit=2, replay=False)
    submit = harness.ask()
    harness.clock.advance(timedelta(minutes=20))

    for _ in range(2):
        asyncio.run(submit(TEXT, NAME, VALID_TOKEN))
    with pytest.raises(RateLimitedError) as raised:
        asyncio.run(submit(TEXT, NAME, VALID_TOKEN))

    assert raised.value.retry_after_seconds == 10 * 60
    assert (harness.sender.attempts, harness.question_counter.delivered, slots_taken(harness)) == (2, 2, 2)
    [record] = [record for record in caplog.records if record.getMessage() == "question_rate_limited"]
    assert (record.levelno, record.__dict__["window"]) == (logging.WARNING, "question-hour")

    harness.clock.advance(timedelta(minutes=10))
    asyncio.run(submit(TEXT, NAME, VALID_TOKEN))
    assert harness.question_counter.delivered == 3


def test_concurrent_questions_never_exceed_the_cap() -> None:
    harness = Harness(question_limit=3, replay=False)
    submit = harness.ask()

    async def race() -> list[object]:
        attempts = [submit(TEXT, NAME, VALID_TOKEN) for _ in range(10)]
        return await asyncio.gather(*attempts, return_exceptions=True)

    outcomes = asyncio.run(race())

    assert sum(isinstance(outcome, RateLimitedError) for outcome in outcomes) == 7
    assert (len(harness.sender.sent), harness.question_counter.delivered) == (3, 3)


def test_the_slot_goes_back_to_the_hour_it_was_taken_from() -> None:
    harness = Harness(sender=RecordingSender(failures=1))
    harness.sender.on_send = lambda: harness.clock.advance(timedelta(hours=1))

    with pytest.raises(DependencyUnavailableError):
        ask(harness)

    assert set(harness.limiter.counters.values()) == {0}


def test_questions_and_reviews_never_share_a_slot() -> None:
    harness = Harness(question_limit=1, replay=False)

    ask(harness)
    with pytest.raises(RateLimitedError):
        ask(harness)

    assert all(key.startswith("question-hour:global:") for key in harness.limiter.counters)
    assert {window.name for window in harness.limits.windows()}.isdisjoint({"question-hour"})


@pytest.mark.parametrize(
    "error",
    [StoreUnreachableError("count_question", "ReadTimeout"), DependencyUnavailableError(Dependency.STORE)],
)
def test_a_delivered_question_stays_a_success_when_it_cannot_be_counted(
    error: DependencyUnavailableError, caplog: pytest.LogCaptureFixture
) -> None:
    harness = Harness(question_counter=DownQuestionCounter(error))
    caplog.set_level(logging.DEBUG)

    ask(harness)

    assert harness.sender.sent == [Question(text=TEXT, name=NAME)]
    assert slots_taken(harness) == 1
    assert events(caplog) == ["question_not_counted"]
    assert {name: caplog.records[-1].__dict__[name] for name in error.log_fields} == error.log_fields


def test_a_slot_that_cannot_be_given_back_is_logged_and_the_delivery_still_fails_as_telegram(
    caplog: pytest.LogCaptureFixture,
) -> None:
    harness = Harness(limiter=StuckRateLimiter(), sender=RecordingSender(failures=1))
    caplog.set_level(logging.DEBUG)

    with pytest.raises(DependencyUnavailableError) as raised:
        ask(harness)

    assert raised.value.dependency is Dependency.TELEGRAM
    assert events(caplog) == ["question_slot_not_released"]
    assert caplog.records[-1].__dict__["operation"] == "release_windows"
    assert harness.question_counter.delivered == 0


def test_nothing_the_visitor_wrote_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    error = StoreUnreachableError("count_question", "ReadTimeout")

    ask(Harness())
    ask(Harness(question_counter=DownQuestionCounter(error)))
    for failing in (Harness(sender=RecordingSender(failures=1)), replace(Harness(), question_limit=0)):
        with pytest.raises((DependencyUnavailableError, RateLimitedError)):
            ask(failing)

    logged = logged_text(caplog)
    assert "question_not_counted" in logged
    for value in (TEXT, NAME, VALID_TOKEN):
        assert value not in logged


def test_the_stats_read_the_number_of_delivered_questions() -> None:
    harness = Harness(replay=False)
    stats = ReadQuestionStats(harness.question_counter)

    assert asyncio.run(stats()) == 0
    for _ in range(3):
        ask(harness)
    assert asyncio.run(stats()) == 3


class UnreliableSender:
    def __init__(self, generator: random.Random, clock: Clock) -> None:
        self.generator = generator
        self.clock = clock
        self.delivered: Counter[int] = Counter()

    async def send_question(self, question: Question) -> None:
        del question
        hour = window_index(self.clock(), 3600)
        await asyncio.sleep(0)
        if self.generator.random() < 0.4:
            raise NotificationFailedError
        self.delivered[hour] += 1


def memory_ports() -> tuple[RateLimiter, QuestionCounter]:
    return MemoryRateLimiter(), MemoryQuestionCounter()


def redis_ports() -> tuple[RateLimiter, QuestionCounter]:
    runner, keys = FakeRedisRunner(), RedisKeys("dev")
    return RedisRateLimiter(runner, keys), RedisQuestionCounter(runner, keys)


@pytest.mark.parametrize("ports", [memory_ports, redis_ports])
def test_whatever_fails_in_parallel_the_cap_holds_every_hour_and_the_total_is_what_was_delivered(
    ports: Callable[[], tuple[RateLimiter, QuestionCounter]],
) -> None:
    for seed in range(40):
        generator, clock = random.Random(seed), Clock()
        limiter, counter = ports()
        sender = UnreliableSender(generator, clock)
        guards = QuestionGuards(StubHumanCheck(), None, limiter, question_window(3))
        submit = SubmitQuestion(guards, QuestionEffects(sender, counter, clock))

        async def burst(size: int, submit: SubmitQuestion = submit) -> list[object]:
            attempts = [submit(TEXT, None, VALID_TOKEN) for _ in range(size)]
            return await asyncio.gather(*attempts, return_exceptions=True)

        for _ in range(20):
            for outcome in asyncio.run(burst(generator.randint(1, 5))):
                assert outcome is None or isinstance(
                    outcome, (RateLimitedError, DependencyUnavailableError)
                ), seed
            if generator.random() < 0.2:
                clock.advance(timedelta(hours=1))

        assert max(sender.delivered.values()) == 3, seed
        assert asyncio.run(counter.total()) == sender.delivered.total(), seed
