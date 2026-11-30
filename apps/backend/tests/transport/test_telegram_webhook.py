import json
import logging
from dataclasses import dataclass, field
from http import HTTPStatus
from uuid import UUID

import httpx
import httpx2
import pytest
from fastapi.testclient import TestClient

from neuroctivity.application.moderation import Decision, decision_token
from neuroctivity.config import Settings
from neuroctivity.domain.review import ReviewStatus
from neuroctivity.infrastructure.telegram import TelegramBotApi, TelegramModeratorChat
from neuroctivity.main import create_app
from neuroctivity.transport.telegram import TelegramEndpoints
from tests.fakes import CLIENT_ADDRESS, MODERATOR_ID, VALID_TOKEN, Harness, ModerationHarness
from tests.logs import logged_text
from tests.transport.openapi import assert_error, node

WEBHOOK = "/api/telegram/webhook"
SECRET = "w" * 40
HEADERS = {"X-Telegram-Bot-Api-Secret-Token": SECRET, "content-type": "application/json"}
CARD_MESSAGE_ID = 500
REVIEW_TEXT = "Отличный курс про нейроны."
SUBMISSION = {"rating": 5, "text": REVIEW_TEXT, "lang": "ru", "turnstileToken": VALID_TOKEN, "name": "Анна"}


@dataclass
class Site:
    reviews: Harness = field(default_factory=Harness)
    moderation: ModerationHarness = field(init=False)
    client: TestClient = field(init=False)

    def __post_init__(self) -> None:
        self.moderation = ModerationHarness(store=self.reviews.store)
        telegram = TelegramEndpoints(moderate=self.moderation.moderate(), secret=SECRET.encode())
        app = create_app(Settings(), self.reviews.endpoints(), telegram)
        self.client = TestClient(app, headers={"x-vercel-forwarded-for": CLIENT_ADDRESS})

    def send(self, update: object, headers: dict[str, str] | None = None) -> httpx2.Response:
        body = json.dumps(update).encode()
        return self.client.post(WEBHOOK, content=body, headers=HEADERS if headers is None else headers)


def tap_update(update_id: int, data: str, user_id: int = MODERATOR_ID) -> dict[str, object]:
    return {
        "update_id": update_id,
        "callback_query": {
            "id": f"cb-{update_id}",
            "from": {"id": user_id, "is_bot": False, "first_name": "M"},
            "message": {
                "message_id": CARD_MESSAGE_ID,
                "date": 0,
                "chat": {"id": MODERATOR_ID, "type": "private"},
            },
            "chat_instance": "x",
            "data": data,
        },
    }


def message_update(update_id: int, text: str | None, reply_to: int | None = None) -> dict[str, object]:
    message: dict[str, object] = {
        "message_id": 900 + update_id,
        "date": 0,
        "chat": {"id": MODERATOR_ID, "type": "private"},
        "from": {"id": MODERATOR_ID, "is_bot": False, "first_name": "M"},
    }
    if text is not None:
        message["text"] = text
    if reply_to is not None:
        message["reply_to_message"] = {"message_id": reply_to, "date": 0, "chat": {"id": MODERATOR_ID}}
    return {"update_id": update_id, "message": message}


def submitted_review_id(site: Site) -> str:
    response = site.client.post("/api/reviews", json=SUBMISSION)
    assert response.status_code == HTTPStatus.ACCEPTED
    [review_id] = site.reviews.store.reviews
    return review_id


def listed(site: Site, lang: str) -> list[dict[str, object]]:
    response = site.client.get(f"/api/reviews?lang={lang}")
    assert response.status_code == HTTPStatus.OK
    items: list[dict[str, object]] = response.json()["items"]
    return items


def test_an_approved_review_is_listed_in_both_languages_after_the_moderator_translates_it() -> None:
    site = Site()
    review_id = submitted_review_id(site)
    approve = site.send(tap_update(1, decision_token(Decision.APPROVE, UUID(review_id))))
    assert listed(site, "ru") == []
    reply = site.send(
        message_update(2, "  A great course about neurons. ", reply_to=site.moderation.last_prompt())
    )

    assert (approve.status_code, approve.content) == (HTTPStatus.OK, b"")
    assert reply.status_code == HTTPStatus.OK
    [original] = listed(site, "ru")
    [translated] = listed(site, "en")
    assert (original["text"], original["lang"], original["translated"]) == (SUBMISSION["text"], "ru", False)
    assert (translated["text"], translated["lang"], translated["translated"]) == (
        "A great course about neurons.",
        "en",
        True,
    )


def test_a_rejected_review_is_never_listed_in_any_language() -> None:
    site = Site()
    review_id = UUID(submitted_review_id(site))

    site.send(tap_update(1, decision_token(Decision.REJECT, review_id)))

    assert listed(site, "ru") == []
    assert listed(site, "en") == []
    assert site.reviews.store.tombstones == {str(review_id)}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-Telegram-Bot-Api-Secret-Token": ""},
        {"X-Telegram-Bot-Api-Secret-Token": SECRET[:-1]},
        {"X-Telegram-Bot-Api-Secret-Token": SECRET + "w"},
        {"X-Telegram-Bot-Api-Secret-Token": SECRET.upper()},
        {"X-Telegram-Bot-Api-Secret-Token": f" {SECRET}"},
    ],
    ids=["missing", "empty", "prefix", "longer", "case", "padded"],
)
def test_a_wrong_secret_looks_exactly_like_an_unknown_path_and_does_no_work(
    headers: dict[str, str], caplog: pytest.LogCaptureFixture
) -> None:
    site = Site()
    review = site.moderation
    caplog.set_level(logging.DEBUG)

    response = site.client.post(WEBHOOK, content=json.dumps(tap_update(1, "m:r:x")).encode(), headers=headers)
    unknown = site.client.post("/api/telegram/unknown", content=b"{}", headers=headers)

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.content == unknown.content
    assert response.headers["content-type"] == unknown.headers["content-type"]
    assert_error(response, HTTPStatus.NOT_FOUND, "not_found")
    assert review.updates.claimed == set()
    assert review.chat.calls == []
    assert SECRET not in logged_text(caplog)


def test_an_unconfigured_webhook_is_503_whatever_it_is_sent() -> None:
    app = create_app(Settings(), Harness().endpoints(), TelegramEndpoints(moderate=None))
    client = TestClient(app)

    for headers in ({}, HEADERS):
        response = client.post(WEBHOOK, content=b"{}", headers=headers)
        assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"not json",
        b"[]",
        b"{}",
        b'{"update_id": "1"}',
        b'{"update_id": 1.5}',
        b'{"update_id": 1, "message": {"message_id": 1}}',
        b'{"update_id": 1, "callback_query": {"id": "c", "from": {"id": "4242"}}}',
    ],
)
def test_a_malformed_update_with_the_right_secret_is_acknowledged_and_ignored(body: bytes) -> None:
    site = Site()

    response = site.client.post(WEBHOOK, content=body, headers=HEADERS)

    assert (response.status_code, response.content) == (HTTPStatus.OK, b"")
    assert response.headers["cache-control"] == "no-store"
    assert site.moderation.updates.claimed == set()


@pytest.mark.parametrize(
    "update",
    [
        {"update_id": 1, "edited_message": {"message_id": 1, "chat": {"id": MODERATOR_ID}}},
        {"update_id": 1, "channel_post": {"message_id": 1, "chat": {"id": -100}}},
        {"update_id": 1, "callback_query": {"id": "c", "from": {"id": MODERATOR_ID}, "data": "m:a:x"}},
        {"update_id": 1, "message": {"message_id": 1, "chat": {"id": MODERATOR_ID}, "text": "/pending"}},
    ],
    ids=["edited", "channel", "inline-callback", "no-sender"],
)
def test_an_update_we_do_not_handle_is_acknowledged_and_ignored(update: dict[str, object]) -> None:
    site = Site()

    response = site.send(update)

    assert response.status_code == HTTPStatus.OK
    assert site.moderation.updates.claimed == set()
    assert site.moderation.chat.calls == []


def test_a_stranger_messaging_the_bot_is_acknowledged_and_gets_no_answer() -> None:
    site = Site()
    update = message_update(1, "/pending")
    message = update["message"]
    assert isinstance(message, dict)
    message["from"] = {"id": 999, "is_bot": False, "first_name": "S"}
    message["chat"] = {"id": 999, "type": "private"}

    response = site.send(update)

    assert response.status_code == HTTPStatus.OK
    assert site.moderation.chat.calls == []


def test_a_replayed_update_changes_nothing_the_second_time() -> None:
    site = Site()
    review_id = UUID(submitted_review_id(site))
    update = tap_update(7, decision_token(Decision.APPROVE, review_id))

    first, second = site.send(update), site.send(update)

    assert (first.status_code, second.status_code) == (HTTPStatus.OK, HTTPStatus.OK)
    assert len(site.moderation.chat.named("ask_translation")) == 1


def test_a_long_but_legitimate_update_is_accepted_above_the_review_body_limit() -> None:
    site = Site()
    update = message_update(1, "Я" * 4096)
    body = json.dumps(update, ensure_ascii=False).encode() + b" " * (20 * 1024)

    response = site.client.post(WEBHOOK, content=body, headers=HEADERS)

    assert response.status_code == HTTPStatus.OK
    assert site.moderation.chat.named("tell") != []


def test_an_update_beyond_the_webhook_limit_is_refused_before_parsing() -> None:
    site = Site()

    response = site.client.post(WEBHOOK, content=b" " * (64 * 1024 + 1), headers=HEADERS)

    assert_error(response, HTTPStatus.UNPROCESSABLE_ENTITY, "validation_failed")


def test_the_review_endpoint_keeps_its_own_smaller_body_limit() -> None:
    site = Site()

    response = site.client.post("/api/reviews", content=b" " * (16 * 1024 + 1))

    assert_error(response, HTTPStatus.UNPROCESSABLE_ENTITY, "validation_failed")


@pytest.mark.parametrize(
    "url",
    [
        "/api/index?__path=telegram%2Fwebhook&__api_path=telegram%2Fwebhook",
        "/api/index?__path=telegram/webhook&__api_path=telegram/webhook",
        "/api/index?__path=telegram%2Fwebhook&__api_path=telegram&__api_path=webhook",
    ],
)
def test_the_webhook_is_not_reached_through_the_former_function_url(url: str) -> None:
    site = Site()
    body = json.dumps(message_update(1, "/help")).encode()

    response = site.client.post(url, content=body, headers=HEADERS)

    assert_error(response, HTTPStatus.NOT_FOUND, "not_found")
    assert site.moderation.chat.named("tell") == []


def test_the_webhook_answers_only_post() -> None:
    response = Site().client.get(WEBHOOK)

    assert_error(response, HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed")
    assert response.headers["allow"] == "POST"


def test_the_webhook_is_in_neither_the_served_nor_the_committed_schema() -> None:
    served = Site().client.get("/api/openapi.json").json()

    assert all("telegram" not in path for path in served["paths"])
    assert all("telegram" not in path for path in node("paths"))


def test_the_secret_never_appears_in_the_endpoints_repr() -> None:
    endpoints = TelegramEndpoints(moderate=None, secret=SECRET.encode())

    assert SECRET not in repr(endpoints)


def failing_telegram_chat() -> TelegramModeratorChat:
    def down(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(502, content=b"Bad Gateway")

    client = httpx.AsyncClient(transport=httpx.MockTransport(down))
    return TelegramModeratorChat(TelegramBotApi(client, "1:" + "t" * 35), MODERATOR_ID)


def test_a_failing_bot_never_fails_the_visitors_submission(caplog: pytest.LogCaptureFixture) -> None:
    harness = Harness(notifier_port=failing_telegram_chat())
    client = TestClient(
        create_app(Settings(), harness.endpoints()), headers={"x-vercel-forwarded-for": CLIENT_ADDRESS}
    )

    response = client.post("/api/reviews", json=SUBMISSION)

    assert response.status_code == HTTPStatus.ACCEPTED
    [stored] = harness.store.reviews.values()
    assert stored.status is ReviewStatus.PENDING
    logged = logged_text(caplog)
    assert "moderation_notify_failed" in logged
    assert REVIEW_TEXT not in logged


def test_an_update_naming_the_sender_by_its_python_name_is_not_telegrams_format() -> None:
    site = Site()
    update = message_update(1, "/pending")
    message = update["message"]
    assert isinstance(message, dict)
    message["sender"] = message.pop("from")

    response = site.send(update)

    assert response.status_code == HTTPStatus.OK
    assert site.moderation.chat.calls == []
