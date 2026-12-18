import asyncio
import json
import logging
from http import HTTPStatus

import httpx
import pytest
from fastapi.testclient import TestClient
from upstash_redis.errors import UpstashError

from neuroctivity.application.ports import HumanCheck
from neuroctivity.application.questions import (
    QuestionEffects,
    QuestionGuards,
    ReadQuestionStats,
    SubmitQuestion,
)
from neuroctivity.application.reviews import ListReviews, SubmissionEffects, SubmissionGuards, SubmitReview
from neuroctivity.application.visits import ReadVisitStats, RecordVisit, VisitPolicy
from neuroctivity.config import Settings
from neuroctivity.domain.rate_limit import question_window
from neuroctivity.infrastructure.redis_scripts import ACQUIRE_WINDOWS, CLAIM_TOKEN, COUNT_QUESTION
from neuroctivity.infrastructure.redis_store import (
    RedisKeys,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
    RedisReviewStore,
    RedisVisitCounter,
)
from neuroctivity.infrastructure.upstash import BoundedScriptRunner
from neuroctivity.main import create_app
from neuroctivity.transport.questions import QUESTION_ENDPOINTS_STATE, QuestionEndpoints
from neuroctivity.transport.reviews import ReviewEndpoints, ReviewListing, vercel_client_address
from neuroctivity.transport.visits import VisitEndpoints
from tests.fakes import (
    CLIENT_SECRET,
    CURSORS,
    GENEROUS,
    VISIT_LIMITS,
    Clock,
    IdFactory,
    RecordingNotifier,
    RecordingSender,
    StubHumanCheck,
)
from tests.logs import logged_text
from tests.transport.openapi import assert_documented, assert_error
from tests.transport.test_visits_contract import BROWSER

PLAN_LIMIT_EXCEEDED = UpstashError("ERR max requests limit exceeded")
SUBMISSION = {
    "rating": 5,
    "text": "A clear and careful course.",
    "lang": "en",
    "turnstileToken": "t",
    "name": "Anna",
}


QUESTION = {"text": "How do I calm down?", "turnstileToken": "t"}


class Upstash:
    def __init__(self, error: Exception | None = None, answer: object = None, delay: float = 0) -> None:
        self.error = error
        self.answer = answer
        self.delay = delay
        self.calls = 0

    async def __call__(self, source: str, keys: list[str], args: list[str]) -> object:
        del source, keys, args
        self.calls += 1
        await asyncio.sleep(self.delay)
        if self.error is not None:
            raise self.error
        return self.answer


def question_endpoints_over(
    runner: BoundedScriptRunner, keys: RedisKeys, guards: SubmissionGuards
) -> QuestionEndpoints:
    counter = RedisQuestionCounter(runner, keys)
    question_guards = QuestionGuards(
        guards.human_check, guards.replay_guard, guards.rate_limiter, question_window(60)
    )
    submit = SubmitQuestion(question_guards, QuestionEffects(RecordingSender(), counter, Clock()))
    return QuestionEndpoints(submit=submit, stats=ReadQuestionStats(counter))


def client_over(
    upstash: Upstash, timeout_seconds: float = 1.0, human_check: HumanCheck | None = None
) -> TestClient:
    runner = BoundedScriptRunner(upstash, timeout_seconds)
    keys = RedisKeys("prod")
    store = RedisReviewStore(runner, keys, 60)
    guards = SubmissionGuards(
        human_check=human_check or StubHumanCheck(),
        replay_guard=RedisReplayGuard(runner, keys, 300),
        rate_limiter=RedisRateLimiter(runner, keys),
        limits=GENEROUS,
        client_secret=CLIENT_SECRET,
    )
    effects = SubmissionEffects(store=store, notifier=RecordingNotifier(), clock=Clock(), new_id=IdFactory())
    reviews = ReviewEndpoints(
        listing=ReviewListing(ListReviews(store), CURSORS),
        submit=SubmitReview(guards, effects),
        read_client_address=vercel_client_address,
    )
    counter = RedisVisitCounter(runner, keys)
    visits = VisitEndpoints(
        record=RecordVisit(counter, VisitPolicy(VISIT_LIMITS, CLIENT_SECRET), Clock()),
        stats=ReadVisitStats(counter, Clock()),
        read_client_address=vercel_client_address,
    )
    app = create_app(Settings(), reviews, visit_endpoints=visits)
    setattr(app.state, QUESTION_ENDPOINTS_STATE, question_endpoints_over(runner, keys, guards))
    return TestClient(app, headers=BROWSER)


@pytest.mark.parametrize(
    "error",
    [
        PLAN_LIMIT_EXCEEDED,
        UpstashError("ERR max requests limit exceeded. Limit: 500000, Usage: 500000"),
        UpstashError("ERR max daily request limit exceeded"),
        httpx.ConnectError("unreachable"),
        httpx.ReadTimeout("slow"),
        OSError("reset"),
        json.JSONDecodeError("bad", "doc", 0),
    ],
)
def test_a_redis_failure_on_a_visit_is_204_not_counted_logged_and_never_retried(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    upstash = Upstash(error=error)
    caplog.set_level(logging.DEBUG)

    response = client_over(upstash).post("/api/visit")

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert response.content == b""
    assert response.headers["cache-control"] == "no-store"
    assert_documented(response, "/api/visit", "post")
    assert upstash.calls == 1
    records = [record for record in caplog.records if record.name.startswith("neuroctivity")]
    assert [record.message for record in records] == ["visit_not_recorded"]
    assert vars(records[0])["operation"] == "record_visit"
    assert vars(records[0])["error"] == type(error).__name__
    assert "max requests" not in logged_text(caplog)


def test_a_redis_timeout_on_a_visit_is_204_after_one_attempt() -> None:
    upstash = Upstash(answer=1, delay=1)

    response = client_over(upstash, timeout_seconds=0.01).post("/api/visit")

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert upstash.calls == 1


@pytest.mark.parametrize("answer", ["nonsense", 7, None])
def test_a_redis_answer_of_the_wrong_shape_on_a_visit_is_still_503(answer: object) -> None:
    response = client_over(Upstash(answer=answer)).post("/api/visit")

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")


@pytest.mark.parametrize(
    "error",
    [
        UpstashError("WRONGTYPE Operation against a key holding the wrong kind of value"),
        UpstashError("ERR user_script:3: Script attempted to access nonexistent global variable"),
        UpstashError("WRONGPASS invalid or missing auth token"),
        UpstashError("NOSCRIPT No matching script"),
        UpstashError("Error decoding data for result type <class 'int'>"),
        UpstashError("max requests limit exceeded"),
        KeyError("result"),
        TypeError("string indices must be integers"),
    ],
)
def test_a_redis_error_that_is_not_an_outage_on_a_visit_is_still_503(error: Exception) -> None:
    upstash = Upstash(error=error)

    response = client_over(upstash).post("/api/visit")

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert upstash.calls == 1


def test_a_programming_error_under_a_visit_is_still_500() -> None:
    response = client_over(Upstash(error=ZeroDivisionError())).post("/api/visit")

    assert_error(response, HTTPStatus.INTERNAL_SERVER_ERROR, "internal")


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("get", "/api/stats", None),
        ("get", "/api/reviews?lang=ru", None),
        ("post", "/api/reviews", SUBMISSION),
        ("get", "/api/questions/stats", None),
        ("post", "/api/questions", QUESTION),
    ],
)
def test_at_the_plan_limit_every_other_redis_endpoint_fails_closed_and_is_never_cached(
    method: str, url: str, body: dict[str, object] | None
) -> None:
    response = client_over(Upstash(error=PLAN_LIMIT_EXCEEDED)).request(method, url, json=body)

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")


def test_at_the_plan_limit_health_still_answers() -> None:
    upstash = Upstash(error=PLAN_LIMIT_EXCEEDED)

    assert client_over(upstash).get("/api/health").status_code == HTTPStatus.OK
    assert upstash.calls == 0


class UncountableUpstash(Upstash):
    def __init__(self, error: Exception) -> None:
        super().__init__(error)
        self.sources: list[str] = []

    async def __call__(self, source: str, keys: list[str], args: list[str]) -> object:
        self.sources.append(source)
        if source == COUNT_QUESTION.source:
            return await super().__call__(source, keys, args)
        return {CLAIM_TOKEN.source: 1, ACQUIRE_WINDOWS.source: 0}[source]


@pytest.mark.parametrize(
    "error",
    [
        PLAN_LIMIT_EXCEEDED,
        httpx.ReadTimeout("slow"),
        UpstashError("ERR value is not an integer or out of range"),
        UpstashError("WRONGTYPE Operation against a key holding the wrong kind of value"),
    ],
)
def test_a_delivered_question_is_202_whatever_redis_answers_to_the_increment_and_it_is_not_retried(
    error: Exception, caplog: pytest.LogCaptureFixture
) -> None:
    upstash = UncountableUpstash(error)

    response = client_over(upstash).post("/api/questions", json=QUESTION)

    assert response.status_code == HTTPStatus.ACCEPTED
    assert upstash.sources == [CLAIM_TOKEN.source, ACQUIRE_WINDOWS.source, COUNT_QUESTION.source]
    [record] = [record for record in caplog.records if record.getMessage() == "question_not_counted"]
    assert record.__dict__["operation"] == "count_question"
