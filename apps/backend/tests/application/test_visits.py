import asyncio
import logging
from datetime import UTC, datetime, timedelta, timezone

import pytest

from neuroctivity.application.errors import (
    Dependency,
    DependencyUnavailableError,
    RateLimitedError,
    StoreUnreachableError,
)
from neuroctivity.application.ports import RecordedVisit, VisitCounts, VisitOutcome
from neuroctivity.application.visits import ReadVisitStats
from neuroctivity.domain.client import InvalidClientAddressError
from neuroctivity.domain.visit import SkipReason, VisitLimits, VisitRequest, daily_salt, visitor_hash
from neuroctivity.infrastructure.memory import MemoryVisitCounter
from tests.fakes import BROWSER_AGENT, CLIENT_ADDRESS, CLIENT_SECRET, Clock, Harness
from tests.logs import logged_text


def browser(address: str = CLIENT_ADDRESS, agent: str | None = BROWSER_AGENT) -> VisitRequest:
    return VisitRequest(client_address=address, user_agent=agent, fetch_site="same-origin")


def record(harness: Harness, request: VisitRequest | None = None) -> VisitOutcome | SkipReason:
    return asyncio.run(harness.record_visit()(request or browser()))


def stats(harness: Harness) -> VisitCounts:
    return asyncio.run(ReadVisitStats(harness.visit_counter, harness.clock)())


def test_a_visit_is_counted_and_read_back() -> None:
    harness = Harness()

    assert record(harness) is VisitOutcome.COUNTED
    assert stats(harness) == VisitCounts(today=1, total=1)


def test_the_same_browser_on_the_same_address_is_one_visitor_however_often_it_loads() -> None:
    harness = Harness()

    outcomes = [record(harness) for _ in range(20)]

    assert outcomes == [VisitOutcome.COUNTED] + [VisitOutcome.REPEATED] * 19
    assert stats(harness) == VisitCounts(today=1, total=1)


def test_another_browser_or_another_network_is_another_visitor() -> None:
    harness = Harness()
    record(harness, browser(address="2001:db8:1:2::1"))

    same_network = record(harness, browser(address="2001:db8:1:2::abcd"))
    other_network = record(harness, browser(address="2001:db8:1:3::1"))
    other_browser = record(harness, browser(address="2001:db8:1:2::1", agent=BROWSER_AGENT + " Edg/131.0"))

    assert (same_network, other_network, other_browser) == (
        VisitOutcome.REPEATED,
        VisitOutcome.COUNTED,
        VisitOutcome.COUNTED,
    )


def test_a_returning_visitor_counts_again_on_the_next_utc_day() -> None:
    harness = Harness(clock=Clock(datetime(2026, 11, 28, 23, 59, 59, 999_999, tzinfo=UTC)))
    record(harness)
    harness.clock.advance(timedelta(microseconds=1))

    assert record(harness) is VisitOutcome.COUNTED
    assert stats(harness) == VisitCounts(today=1, total=2)


class RecordingCounter(MemoryVisitCounter):
    def __init__(self) -> None:
        super().__init__()
        self.visits: list[RecordedVisit] = []

    async def record(self, visit: RecordedVisit) -> VisitOutcome:
        self.visits.append(visit)
        return await super().record(visit)


def test_the_visitor_hash_is_keyed_by_the_daily_salt_so_two_days_never_link() -> None:
    counter = RecordingCounter()
    harness = Harness(visit_counter=counter)
    record(harness)
    harness.clock.advance(timedelta(days=1))
    record(harness)

    first, second = counter.visits

    assert first.visitor == visitor_hash(
        CLIENT_ADDRESS, BROWSER_AGENT, daily_salt(CLIENT_SECRET, "2026-11-28")
    )
    assert second.visitor == visitor_hash(
        CLIENT_ADDRESS, BROWSER_AGENT, daily_salt(CLIENT_SECRET, "2026-11-29")
    )
    assert first.visitor != second.visitor
    assert first.client == second.client


def test_a_folded_day_is_dropped_from_memory() -> None:
    harness = Harness()
    record(harness)
    harness.clock.advance(timedelta(days=1))

    record(harness)

    assert list(harness.visit_counter.days) == ["2026-11-29"]


def test_the_day_follows_utc_even_when_the_clock_reports_another_zone() -> None:
    moscow = timezone(timedelta(hours=3))
    harness = Harness(clock=Clock(datetime(2026, 11, 29, 2, 30, tzinfo=moscow)))
    record(harness)
    harness.clock.advance(timedelta(minutes=29))
    still_the_28th = record(harness)
    harness.clock.advance(timedelta(minutes=1))

    assert (still_the_28th, record(harness)) == (VisitOutcome.REPEATED, VisitOutcome.COUNTED)


@pytest.mark.parametrize(
    ("request_", "reason"),
    [
        (VisitRequest(CLIENT_ADDRESS, None, "same-origin"), SkipReason.NO_USER_AGENT),
        (VisitRequest(CLIENT_ADDRESS, "  ", None), SkipReason.NO_USER_AGENT),
        (VisitRequest(CLIENT_ADDRESS, "Googlebot/2.1", None), SkipReason.BOT),
        (VisitRequest(CLIENT_ADDRESS, BROWSER_AGENT, "cross-site"), SkipReason.CROSS_SITE),
        (VisitRequest("not-an-ip", None, None), SkipReason.NO_USER_AGENT),
    ],
)
def test_a_skipped_visit_never_reaches_the_counter(
    request_: VisitRequest, reason: SkipReason, caplog: pytest.LogCaptureFixture
) -> None:
    harness = Harness()
    caplog.set_level(logging.INFO)

    assert record(harness, request_) is reason
    assert harness.visit_counter.windows == {}
    assert harness.visit_counter.days == {}
    assert [r.__dict__.get("reason") for r in caplog.records if r.getMessage() == "visit_skipped"] == [reason]


def test_an_address_that_is_not_an_ip_fails_before_the_counter() -> None:
    harness = Harness()

    with pytest.raises(InvalidClientAddressError):
        record(harness, browser(address="not-an-ip"))

    assert harness.visit_counter.windows == {}


def test_the_request_cap_is_429_until_the_hour_ends(caplog: pytest.LogCaptureFixture) -> None:
    harness = Harness(visit_limits=VisitLimits(requests_per_hour=2, visitors_per_hour=100))
    caplog.set_level(logging.INFO)
    record(harness)
    record(harness)

    with pytest.raises(RateLimitedError) as refused:
        record(harness)

    assert refused.value.retry_after_seconds == 30 * 60
    assert [r.__dict__.get("limit") for r in caplog.records if r.getMessage() == "visit_rate_limited"] == [
        "requests_exceeded"
    ]
    harness.clock.advance(timedelta(minutes=30))
    assert record(harness) is VisitOutcome.REPEATED


def test_the_visitor_cap_is_429_and_counts_no_one_past_it() -> None:
    harness = Harness(visit_limits=VisitLimits(requests_per_hour=100, visitors_per_hour=1))
    record(harness)

    with pytest.raises(RateLimitedError):
        record(harness, browser(agent=BROWSER_AGENT + " Firefox"))

    assert stats(harness) == VisitCounts(today=1, total=1)


def test_a_class_of_thirty_pupils_loading_twenty_pages_each_is_never_limited() -> None:
    harness = Harness()
    pupils = [browser(agent=f"{BROWSER_AGENT} pupil-{number}") for number in range(30)]

    outcomes = [record(harness, pupil) for _ in range(20) for pupil in pupils]

    assert outcomes.count(VisitOutcome.COUNTED) == 30
    assert outcomes.count(VisitOutcome.REPEATED) == 570
    assert stats(harness) == VisitCounts(today=30, total=30)


class DownCounter(MemoryVisitCounter):
    async def record(self, visit: RecordedVisit) -> VisitOutcome:
        del visit
        raise DependencyUnavailableError(Dependency.STORE)

    async def counts(self, day: str) -> VisitCounts:
        del day
        raise DependencyUnavailableError(Dependency.STORE)


def test_a_store_answer_of_the_wrong_shape_reaches_the_caller_for_both_use_cases() -> None:
    harness = Harness(visit_counter=DownCounter())

    with pytest.raises(DependencyUnavailableError):
        record(harness)
    with pytest.raises(DependencyUnavailableError):
        stats(harness)


class UnreachableCounter(MemoryVisitCounter):
    def __init__(self) -> None:
        super().__init__()
        self.attempts = 0

    async def record(self, visit: RecordedVisit) -> VisitOutcome:
        del visit
        self.attempts += 1
        raise StoreUnreachableError

    async def counts(self, day: str) -> VisitCounts:
        del day
        raise StoreUnreachableError


def test_an_unreachable_store_leaves_the_visit_uncounted_once_and_logs_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    counter = UnreachableCounter()
    harness = Harness(visit_counter=counter)
    caplog.set_level(logging.DEBUG)

    assert record(harness) is VisitOutcome.NOT_RECORDED
    assert counter.attempts == 1
    assert [entry.message for entry in caplog.records if entry.name.startswith("neuroctivity")] == [
        "visit_not_recorded"
    ]
    assert CLIENT_ADDRESS not in logged_text(caplog)


def test_an_unreachable_store_still_fails_the_stats_closed() -> None:
    with pytest.raises(StoreUnreachableError):
        stats(Harness(visit_counter=UnreachableCounter()))


class BrokenCounter(MemoryVisitCounter):
    async def record(self, visit: RecordedVisit) -> VisitOutcome:
        del visit
        raise RuntimeError


def test_any_other_counter_error_is_not_swallowed() -> None:
    with pytest.raises(RuntimeError):
        record(Harness(visit_counter=BrokenCounter()))


def test_nothing_identifying_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    harness = Harness(visit_limits=VisitLimits(requests_per_hour=1, visitors_per_hour=1))
    caplog.set_level(logging.DEBUG)
    record(harness)
    with pytest.raises(RateLimitedError):
        record(harness)
    record(harness, browser(agent="Googlebot/2.1"))

    logged = logged_text(caplog)
    stored = str(harness.visit_counter.days) + str(harness.visit_counter.windows)
    for secret in (CLIENT_ADDRESS, "Mozilla", "Googlebot", "v4:"):
        assert secret not in logged
        assert secret not in stored
    for visitor in next(iter(harness.visit_counter.days.values())):
        assert visitor not in logged
