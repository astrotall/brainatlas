import asyncio
import json
import logging
from collections.abc import Callable
from http import HTTPStatus
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from upstash_redis.errors import UpstashError

from neuroctivity.application.errors import StoreUnreachableError
from neuroctivity.application.moderation import Decision, decision_token
from neuroctivity.application.ports import MessageRef, PromptEntry
from neuroctivity.application.questions import QuestionEffects, QuestionGuards, SubmitQuestion
from neuroctivity.config import Settings
from neuroctivity.domain.rate_limit import question_window
from neuroctivity.domain.review import ReviewStatus
from neuroctivity.infrastructure.logs import LOGGED_FIELDS, configure_logging
from neuroctivity.infrastructure.redis_store import RedisKeys, RedisReviewStore, parse_published
from neuroctivity.infrastructure.telegram import TelegramBotApi, TelegramModeratorChat
from neuroctivity.infrastructure.turnstile import TurnstileVerifier
from neuroctivity.main import create_app
from neuroctivity.transport.questions import QuestionEndpoints
from neuroctivity.transport.telegram import TelegramEndpoints
from tests.fakes import (
    BROWSER_AGENT,
    CARD,
    CLIENT_ADDRESS,
    CLIENT_SECRET,
    MODERATOR_ID,
    VALID_TOKEN,
    DownQuestionCounter,
    Harness,
    ModerationHarness,
    RecordingSender,
    StubHumanCheck,
)
from tests.infrastructure.test_published_reviews import with_value
from tests.logs import logged_text
from tests.redis_runner import FakeRedisRunner
from tests.transport.test_errors import PRIVATE_TEXT, failing_app
from tests.transport.test_plan_limit import Upstash, client_over
from tests.transport.test_telegram_webhook import (
    HEADERS,
    REVIEW_TEXT,
    SECRET,
    SUBMISSION,
    WEBHOOK,
    Site,
    message_update,
    submitted_review_id,
    tap_update,
)

QUOTA_REPLY = "ERR max requests limit exceeded. Limit: 500000, Usage: 500000"
TRANSLATION = "A great course about neurons, thank you."
ENVELOPE_FIELDS = {"level", "logger", "event", "exception", "traceback"}
TURNSTILE_SECRET = "turnstile-server-secret"
PROVIDER_BODY = "provider said something private"
PROMPT_ID = 77


def written(capsys: pytest.CaptureFixture[str]) -> str:
    captured = capsys.readouterr()
    return captured.out + captured.err


def events(output: str) -> list[str]:
    lines = [json.loads(line) for line in output.splitlines() if line.startswith('{"level"')]
    for line in lines:
        assert set(line) <= ENVELOPE_FIELDS | set(LOGGED_FIELDS), line
    return [str(line["event"]) for line in lines]


def only_line(output: str) -> dict[str, object]:
    [line] = [json.loads(line) for line in output.splitlines()]
    assert set(line) <= ENVELOPE_FIELDS | set(LOGGED_FIELDS), line
    fields: dict[str, object] = {name: value for name, value in line.items() if name != "logger"}
    return fields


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


@pytest.mark.parametrize(
    ("path", "operation", "answer"),
    [
        ("/api/reviews?lang=ru", "list_approved", [REVIEW_TEXT]),
        ("/api/reviews?lang=ru", "list_approved", [1, REVIEW_TEXT, REVIEW_TEXT]),
        ("/api/stats", "read_visit_stats", [REVIEW_TEXT, 1]),
    ],
)
def test_a_wrong_shaped_redis_answer_writes_one_line_with_its_cause_and_nothing_stored(
    capsys: pytest.CaptureFixture[str], path: str, operation: str, answer: list[object]
) -> None:
    client = client_over(Upstash(answer=answer))
    configure_logging("warning")
    written(capsys)

    response = client.get(path)

    output = written(capsys)
    service_lines = [line for line in output.splitlines() if "review_record_skipped" not in line]
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert only_line("\n".join(service_lines)) == {
        "level": "warning",
        "event": "service_unavailable",
        "dependency": "store",
        "operation": operation,
        "error": "MalformedRecordError",
    }
    assert_private(output, REVIEW_TEXT, REVIEW_TEXT[:16])


def test_a_failed_submit_writes_one_line_and_never_the_review_or_the_token(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = client_over(Upstash(error=httpx.ConnectError("down")))
    written(capsys)
    body = {"rating": 5, "text": REVIEW_TEXT, "lang": "ru", "turnstileToken": VALID_TOKEN, "name": "Анна"}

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


def timing_out(_request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout(PROVIDER_BODY)


def refusing(_request: httpx.Request) -> httpx.Response:
    return httpx.Response(HTTPStatus.INTERNAL_SERVER_ERROR, text=PROVIDER_BODY)


def misconfigured(_request: httpx.Request) -> httpx.Response:
    body = {"success": False, "error-codes": ["invalid-input-secret"], "messages": [PROVIDER_BODY]}
    return httpx.Response(HTTPStatus.OK, json=body)


def garbled(_request: httpx.Request) -> httpx.Response:
    return httpx.Response(HTTPStatus.OK, text=PROVIDER_BODY)


@pytest.mark.parametrize(
    ("provider", "fields"),
    [
        (timing_out, {"reason": "transport_error", "error": "ReadTimeout"}),
        (refusing, {"reason": "http_status", "detail": "500"}),
        (misconfigured, {"reason": "provider_error", "detail": "invalid-input-secret"}),
        (garbled, {"reason": "malformed_answer", "error": "ValidationError"}),
    ],
)
def test_a_turnstile_outage_writes_one_line_with_its_cause_and_nothing_private(
    capsys: pytest.CaptureFixture[str],
    provider: Callable[[httpx.Request], httpx.Response],
    fields: dict[str, str],
) -> None:
    http = httpx.AsyncClient(transport=httpx.MockTransport(provider))
    upstash = Upstash(answer=1)
    client = client_over(upstash, human_check=TurnstileVerifier(http, TURNSTILE_SECRET, ()))
    written(capsys)
    body = {"rating": 5, "text": REVIEW_TEXT, "lang": "ru", "turnstileToken": VALID_TOKEN, "name": "Анна"}

    response = client.post("/api/reviews", json=body)

    output = written(capsys)
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert upstash.calls == 0
    assert only_line(output) == {
        "level": "warning",
        "event": "service_unavailable",
        "dependency": "human_check",
        "operation": "siteverify",
        **fields,
    }
    assert_private(output, REVIEW_TEXT, VALID_TOKEN, TURNSTILE_SECRET, PROVIDER_BODY)


def webhook_over(runner: FakeRedisRunner) -> tuple[TestClient, ModerationHarness]:
    store = RedisReviewStore(runner, RedisKeys("dev"), 60)
    moderation = ModerationHarness(store_port=store)
    telegram = TelegramEndpoints(moderate=moderation.moderate(), secret=SECRET.encode())
    return TestClient(create_app(Settings(), Harness().endpoints(), telegram)), moderation


def pending_hash(runner: FakeRedisRunner, number: int, rating: str) -> None:
    keys = RedisKeys("dev")
    runner.redis.hset(
        keys.review(UUID(int=number)),
        mapping={"rating": rating, "text": REVIEW_TEXT, "lang": "ru", "status": "pending", "created_at": "1"},
    )
    runner.redis.zadd(keys.index(ReviewStatus.PENDING), {str(UUID(int=number)): number})


@pytest.mark.parametrize(
    "update",
    [
        tap_update(1, decision_token(Decision.APPROVE, UUID(int=1))),
        message_update(1, TRANSLATION, reply_to=PROMPT_ID),
    ],
    ids=["approve-tap", "translation-reply"],
)
def test_a_damaged_record_on_lookup_writes_one_line_with_its_id_and_nothing_stored_in_it(
    capsys: pytest.CaptureFixture[str], update: dict[str, object]
) -> None:
    secret = f"{REVIEW_TEXT} {CLIENT_ADDRESS}"
    runner = FakeRedisRunner()
    pending_hash(runner, 1, secret)
    client, moderation = webhook_over(runner)
    prompt = MessageRef(chat_id=MODERATOR_ID, message_id=PROMPT_ID)
    asyncio.run(moderation.prompts.remember(prompt, PromptEntry(review_id=UUID(int=1), card=CARD)))
    written(capsys)

    response = client.post(WEBHOOK, json=update, headers=HEADERS)

    output = written(capsys)
    assert response.status_code == HTTPStatus.OK
    assert only_line(output) == {
        "level": "warning",
        "event": "moderation_store_unavailable",
        "update_id": 1,
        "operation": "read_hash",
        "error": "MalformedRecordError",
        "reason": "review_record_malformed",
        "review_id": str(UUID(int=1)),
    }
    assert_private(output, secret, REVIEW_TEXT, TRANSLATION, SECRET)


def test_removed_orphans_are_one_line_with_a_count_and_no_review_text(
    capsys: pytest.CaptureFixture[str],
) -> None:
    runner = FakeRedisRunner()
    for number in (1, 2, 3):
        pending_hash(runner, number, "5")
    for number in (1, 3):
        runner.redis.delete(RedisKeys("dev").review(UUID(int=number)))
    client, moderation = webhook_over(runner)
    configure_logging("warning")
    written(capsys)

    client.post(WEBHOOK, json=message_update(1, "/pending"), headers=HEADERS)
    first = written(capsys)
    client.post(WEBHOOK, json=message_update(2, "/pending"), headers=HEADERS)
    second = written(capsys)

    assert only_line(first) == {"level": "warning", "event": "pending_orphan_removed", "count": 2}
    assert second == ""
    assert moderation.chat.named("send_card") == [UUID(int=2), UUID(int=2)]
    assert_private(first, REVIEW_TEXT, SECRET, str(UUID(int=1)))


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


AUTHOR_NAME = "Секретная Анна Private"


def test_a_failed_named_submit_never_logs_the_name(capsys: pytest.CaptureFixture[str]) -> None:
    client = client_over(Upstash(error=httpx.ConnectError("down")))
    written(capsys)
    body = {
        "rating": 5,
        "text": REVIEW_TEXT,
        "lang": "ru",
        "turnstileToken": VALID_TOKEN,
        "name": AUTHOR_NAME,
    }

    response = client.post("/api/reviews", json=body)

    output = written(capsys)
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert events(output) == ["service_unavailable"]
    assert_private(output, AUTHOR_NAME, "Секрет", "Private")


def test_a_damaged_name_is_logged_without_the_name(capsys: pytest.CaptureFixture[str]) -> None:
    secret = f"{AUTHOR_NAME} {'x' * 50}"
    runner = FakeRedisRunner()
    keys = RedisKeys("dev")
    runner.redis.hset(
        keys.review(UUID(int=1)),
        mapping={
            "rating": "5",
            "text": REVIEW_TEXT,
            "lang": "ru",
            "status": "pending",
            "created_at": "1",
            "name": secret,
        },
    )
    runner.redis.zadd(keys.index(ReviewStatus.PENDING), {str(UUID(int=1)): 1})
    configure_logging("debug")

    page = asyncio.run(RedisReviewStore(runner, keys, 60).list_pending(10))
    assert parse_published([with_value(8, secret)]) == []

    output = written(capsys)
    assert page.reviews == []
    assert set(events(output)) == {"review_record_skipped"}
    assert_private(output, secret, AUTHOR_NAME, "Секрет")


def test_a_named_review_through_moderation_never_logs_the_name(capsys: pytest.CaptureFixture[str]) -> None:
    site = Site()
    configure_logging("debug")
    written(capsys)

    response = site.client.post("/api/reviews", json={**SUBMISSION, "name": AUTHOR_NAME})
    [review_id] = site.reviews.store.reviews
    site.send(tap_update(1, decision_token(Decision.APPROVE, UUID(review_id))))
    [prompt] = site.moderation.prompts.prompts
    site.send(message_update(2, TRANSLATION, reply_to=prompt.message_id))
    site.send(message_update(3, "/pending"))
    listed = site.client.get("/api/reviews?lang=en").json()["items"]

    output = written(capsys)
    assert response.status_code == HTTPStatus.ACCEPTED
    assert [item["name"] for item in listed] == [AUTHOR_NAME]
    assert "review_approved" in events(output)
    assert_private(output, AUTHOR_NAME, "Секрет", "Private")


QUESTION = {"text": "Как справиться с тревогой?", "turnstileToken": VALID_TOKEN, "name": "Анна"}
UNCOUNTED = StoreUnreachableError("count_question", "ReadTimeout")


@pytest.mark.parametrize(
    ("harness", "status", "line"),
    [
        (
            Harness(sender=RecordingSender(failures=1)),
            HTTPStatus.SERVICE_UNAVAILABLE,
            {"event": "service_unavailable", "dependency": "telegram", "operation": "send_question"},
        ),
        (
            Harness(question_counter=DownQuestionCounter(UNCOUNTED)),
            HTTPStatus.ACCEPTED,
            {"event": "question_not_counted", "operation": "count_question", "error": "ReadTimeout"},
        ),
        (
            Harness(question_limit=0),
            HTTPStatus.TOO_MANY_REQUESTS,
            {"event": "question_rate_limited", "window": "question-hour"},
        ),
    ],
    ids=["telegram-down", "not-counted", "over-the-cap"],
)
def test_a_troubled_question_writes_one_line_and_never_the_text_the_name_or_the_token(
    capsys: pytest.CaptureFixture[str], harness: Harness, status: HTTPStatus, line: dict[str, str]
) -> None:
    client = TestClient(harness.app(), headers={"x-vercel-forwarded-for": CLIENT_ADDRESS})
    configure_logging("warning")
    written(capsys)

    response = client.post("/api/questions", json=QUESTION)

    output = written(capsys)
    assert response.status_code == status
    assert only_line(output) == {"level": "warning", **line}
    assert_private(output, *QUESTION.values())


CONTACT_MARKER = "zvezdochet"
CONTACTS = ["@Zvezdochet_77", "zvezdochet+tag@mail.ru"]


CONTACT_SCENARIOS: dict[str, tuple[Callable[[], Harness], dict[str, object], HTTPStatus]] = {
    "delivered": (Harness, {}, HTTPStatus.ACCEPTED),
    "not-counted": (
        lambda: Harness(question_counter=DownQuestionCounter(UNCOUNTED)),
        {},
        HTTPStatus.ACCEPTED,
    ),
    "telegram-down": (
        lambda: Harness(sender=RecordingSender(failures=1)),
        {},
        HTTPStatus.SERVICE_UNAVAILABLE,
    ),
    "turnstile-down": (
        lambda: Harness(human_check=StubHumanCheck(outcome="unavailable")),
        {},
        HTTPStatus.SERVICE_UNAVAILABLE,
    ),
    "refused-token": (
        lambda: Harness(human_check=StubHumanCheck(outcome="reject")),
        {},
        HTTPStatus.FORBIDDEN,
    ),
    "over-the-cap": (lambda: Harness(question_limit=0), {}, HTTPStatus.TOO_MANY_REQUESTS),
    "bad-text": (Harness, {"text": "short"}, HTTPStatus.UNPROCESSABLE_ENTITY),
    "path": (Harness, {"contact": "{contact}/path"}, HTTPStatus.UNPROCESSABLE_ENTITY),
    "phrase": (Harness, {"contact": "{contact} phone"}, HTTPStatus.UNPROCESSABLE_ENTITY),
    "too-long": (Harness, {"contact": "{contact}" * 20}, HTTPStatus.UNPROCESSABLE_ENTITY),
    "list": (Harness, {"contact": ["{contact}"]}, HTTPStatus.UNPROCESSABLE_ENTITY),
    "object": (Harness, {"contact": {"{contact}": 1}}, HTTPStatus.UNPROCESSABLE_ENTITY),
}


@pytest.mark.parametrize("contact", CONTACTS)
@pytest.mark.parametrize("scenario", CONTACT_SCENARIOS)
def test_a_contact_is_in_no_log_record_and_in_no_answer(
    capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture, contact: str, scenario: str
) -> None:
    make_harness, changes, status = CONTACT_SCENARIOS[scenario]
    client = TestClient(make_harness().app())
    configure_logging("debug")
    caplog.set_level(logging.DEBUG)
    written(capsys)
    body = json.dumps({**QUESTION, "contact": contact, **changes}).replace("{contact}", contact)

    response = client.post("/api/questions", content=body, headers={"Content-Type": "application/json"})

    assert response.status_code == status
    recorded = f"{written(capsys)}\n{logged_text(caplog)}\n{response.text}".lower()
    assert contact.lower() not in recorded
    assert CONTACT_MARKER not in recorded


@pytest.mark.parametrize("contact", CONTACTS)
@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ConnectError, None])
def test_a_contact_telegram_echoes_or_times_out_on_is_never_logged(
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    contact: str,
    failure: type[httpx.TransportError] | None,
) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        sent = str(json.loads(request.content)["text"])
        assert contact in sent
        if failure is not None:
            raise failure(sent)
        return httpx.Response(400, json={"ok": False, "error_code": 400, "description": sent})

    configure_logging("debug")
    caplog.set_level(logging.DEBUG)
    http = httpx.AsyncClient(transport=httpx.MockTransport(answer))
    chat = TelegramModeratorChat(TelegramBotApi(http, "1:x"), -100)
    harness = Harness()
    effects = QuestionEffects(chat, harness.question_counter, harness.clock)
    guards = QuestionGuards(harness.human_check, None, harness.limiter, question_window(60))
    endpoints = QuestionEndpoints(SubmitQuestion(guards, effects), None)
    client = TestClient(harness.app(endpoints))

    response = client.post("/api/questions", json={**QUESTION, "contact": contact})

    recorded = f"{written(capsys)}\n{logged_text(caplog)}\n{response.text}".lower()
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert "telegram_call_failed" in recorded
    assert CONTACT_MARKER not in recorded
