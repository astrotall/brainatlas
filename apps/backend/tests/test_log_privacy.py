import asyncio
import json
from http import HTTPStatus
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from upstash_redis.errors import UpstashError

from neuroctivity.application.moderation import Decision, decision_token
from neuroctivity.domain.review import ReviewStatus
from neuroctivity.infrastructure.logs import LOGGED_FIELDS, configure_logging
from neuroctivity.infrastructure.redis_store import RedisKeys, RedisReviewStore, parse_published
from tests.fakes import BROWSER_AGENT, CLIENT_ADDRESS, CLIENT_SECRET, VALID_TOKEN
from tests.infrastructure.test_published_reviews import with_value
from tests.redis_runner import FakeRedisRunner
from tests.transport.test_errors import PRIVATE_TEXT, failing_app
from tests.transport.test_plan_limit import Upstash, client_over
from tests.transport.test_telegram_webhook import (
    REVIEW_TEXT,
    SECRET,
    Site,
    message_update,
    submitted_review_id,
    tap_update,
)

QUOTA_REPLY = "ERR max requests limit exceeded. Limit: 500000, Usage: 500000"
TRANSLATION = "A great course about neurons, thank you."
ENVELOPE_FIELDS = {"level", "logger", "event", "exception", "traceback"}


def written(capsys: pytest.CaptureFixture[str]) -> str:
    captured = capsys.readouterr()
    return captured.out + captured.err


def events(output: str) -> list[str]:
    lines = [json.loads(line) for line in output.splitlines() if line.startswith('{"level"')]
    for line in lines:
        assert set(line) <= ENVELOPE_FIELDS | set(LOGGED_FIELDS), line
    return [str(line["event"]) for line in lines]


def assert_private(output: str, *values: str) -> None:
    for value in (CLIENT_ADDRESS, BROWSER_AGENT, CLIENT_SECRET.decode(), *values):
        assert value not in output
        assert json.dumps(value)[1:-1] not in output


@pytest.mark.parametrize(
    "error",
    [UpstashError(QUOTA_REPLY), httpx.ConnectError(QUOTA_REPLY), httpx.ReadTimeout(QUOTA_REPLY)],
)
def test_a_failed_visit_writes_one_line_with_its_cause_and_nothing_private(
    capsys: pytest.CaptureFixture[str], error: Exception
) -> None:
    client = client_over(Upstash(error=error))
    written(capsys)

    response = client.post("/api/visit")

    output = written(capsys)
    assert response.status_code == HTTPStatus.NO_CONTENT
    assert events(output) == ["visit_not_recorded"]
    line = json.loads(output.strip())
    assert (line["operation"], line["error"]) == ("record_visit", type(error).__name__)
    assert_private(output, QUOTA_REPLY, "max requests")


def test_any_other_redis_failure_writes_one_service_unavailable_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = client_over(Upstash(error=UpstashError(f"WRONGTYPE {REVIEW_TEXT}")))
    written(capsys)

    response = client.get("/api/stats")

    output = written(capsys)
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert events(output) == ["service_unavailable"]
    line = json.loads(output.strip())
    assert (line["dependency"], line["operation"], line["error"]) == (
        "store",
        "read_visit_stats",
        "UpstashError",
    )
    assert_private(output, REVIEW_TEXT, "WRONGTYPE")


def test_a_failed_submit_writes_one_line_and_never_the_review_or_the_token(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = client_over(Upstash(error=httpx.ConnectError("down")))
    written(capsys)
    body = {"rating": 5, "text": REVIEW_TEXT, "lang": "ru", "turnstileToken": VALID_TOKEN}

    response = client.post("/api/reviews", json=body)

    output = written(capsys)
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert events(output) == ["service_unavailable"]
    assert_private(output, REVIEW_TEXT, VALID_TOKEN)


def test_a_damaged_record_is_logged_without_the_text_stored_in_it(capsys: pytest.CaptureFixture[str]) -> None:
    secret = f"{REVIEW_TEXT} {CLIENT_ADDRESS}"
    runner = FakeRedisRunner()
    keys = RedisKeys("dev")
    runner.redis.hset(
        keys.review(UUID(int=1)),
        mapping={"rating": secret, "text": secret, "lang": "ru", "status": "pending", "created_at": "1"},
    )
    runner.redis.zadd(keys.index(ReviewStatus.PENDING), {str(UUID(int=1)): 1})
    configure_logging("debug")

    page = asyncio.run(RedisReviewStore(runner, keys, 60).list_pending(10))
    assert parse_published([with_value(3, secret), with_value(5, secret)]) == []

    output = written(capsys)
    assert page.reviews == []
    assert set(events(output)) == {"review_record_skipped"}
    assert_private(output, secret, REVIEW_TEXT)


def test_an_unhandled_error_writes_its_type_and_frames_never_its_message(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = TestClient(failing_app(), raise_server_exceptions=False)
    written(capsys)

    response = client.get("/api/explode")

    output = written(capsys)
    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert events(output) == ["unhandled_error"]
    line = json.loads(output.strip())
    assert line["error"] == "RuntimeError"
    assert "explode" in line["traceback"]
    assert_private(output, PRIVATE_TEXT)


def test_moderation_writes_ids_and_events_never_the_text_the_translation_or_the_secret(
    capsys: pytest.CaptureFixture[str],
) -> None:
    site = Site()
    review_id = submitted_review_id(site)
    site.send(tap_update(1, decision_token(Decision.APPROVE, UUID(review_id))))
    [prompt] = site.moderation.prompts.prompts
    written(capsys)

    site.send(message_update(2, TRANSLATION, reply_to=prompt.message_id))
    site.send(message_update(2, TRANSLATION, reply_to=prompt.message_id))
    site.send(message_update(3, f"/start {REVIEW_TEXT}"))

    output = written(capsys)
    assert events(output) == ["review_approved", "telegram_update_ignored"]
    assert review_id in output
    assert_private(output, REVIEW_TEXT, TRANSLATION, SECRET)
