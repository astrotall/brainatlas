import asyncio
import json
import logging
from collections.abc import Callable
from dataclasses import replace
from uuid import UUID

import httpx
import pytest

from neuroctivity.application.errors import NotificationFailedError
from neuroctivity.application.moderation import Decision, parse_decision_token
from neuroctivity.application.ports import MessageRef, Notice, Verdict
from neuroctivity.domain.question import Question, new_question
from neuroctivity.domain.review import Language, ReviewStatus
from neuroctivity.infrastructure.notifier import UnconfiguredModerationNotifier
from neuroctivity.infrastructure.telegram import (
    TelegramBotApi,
    TelegramModeratorChat,
    quiet_http_client_logs,
)
from neuroctivity.infrastructure.telegram_messages import NOTICES, awaiting_text, card_text, question_text
from tests.fakes import pending_review
from tests.logs import logged_text

TOKEN = "4242424:" + "q" * 40
CHAT_ID = 4242
CARD = MessageRef(chat_id=CHAT_ID, message_id=500)
REVIEW = pending_review(1)
CALLBACK_DATA_LIMIT = 64
ANSWER_TEXT_LIMIT = 200
MESSAGE_LIMIT_UTF16 = 4096
Handler = Callable[[httpx.Request], httpx.Response]


class Recorder:
    def __init__(self, answer: Handler | None = None) -> None:
        self.requests: list[httpx.Request] = []
        self._answer = answer or ok_with_message

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._answer(request)

    def payloads(self) -> list[dict[str, object]]:
        decoded: list[dict[str, object]] = [json.loads(request.content) for request in self.requests]
        return decoded

    def methods(self) -> list[str]:
        return [request.url.path.rsplit("/", 1)[-1] for request in self.requests]


def ok_with_message(_request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "result": {"message_id": 777, "chat": {"id": CHAT_ID}}})


def chat_with(recorder: Recorder) -> TelegramModeratorChat:
    client = httpx.AsyncClient(transport=httpx.MockTransport(recorder))
    return TelegramModeratorChat(TelegramBotApi(client, TOKEN), CHAT_ID)


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def test_a_card_is_plain_text_with_two_decision_buttons_and_no_link_preview() -> None:
    recorder = Recorder()

    asyncio.run(chat_with(recorder).review_submitted(REVIEW))

    [payload] = recorder.payloads()
    assert recorder.methods() == ["sendMessage"]
    assert str(recorder.requests[0].url).startswith(f"https://api.telegram.org/bot{TOKEN}/")
    assert payload["chat_id"] == CHAT_ID
    assert "parse_mode" not in payload
    assert payload["link_preview_options"] == {"is_disabled": True}
    text = payload["text"]
    assert isinstance(text, str)
    assert text.endswith(f"\n\n{REVIEW.text}")
    assert "4/5" in text
    assert "русский" in text
    markup = payload["reply_markup"]
    assert isinstance(markup, dict)
    [[approve, reject]] = markup["inline_keyboard"]
    for button, decision in ((approve, Decision.APPROVE), (reject, Decision.REJECT)):
        data = button["callback_data"]
        assert len(data.encode()) <= CALLBACK_DATA_LIMIT
        assert parse_decision_token(data) == (decision, REVIEW.id)


def test_the_longest_review_fits_one_telegram_message() -> None:
    longest = replace(pending_review(2), text="🧠" * 1000, name="🧠" * 50)

    assert utf16_length(card_text(longest)) + 200 <= MESSAGE_LIMIT_UTF16
    assert utf16_length(awaiting_text(longest)) <= MESSAGE_LIMIT_UTF16


def test_the_prompt_forces_a_reply_to_the_card_and_returns_its_own_message() -> None:
    recorder = Recorder()

    prompt = asyncio.run(chat_with(recorder).ask_translation(CARD, REVIEW))

    [payload] = recorder.payloads()
    assert prompt == MessageRef(chat_id=CHAT_ID, message_id=777)
    assert payload["reply_parameters"] == {"message_id": CARD.message_id, "allow_sending_without_reply": True}
    markup = payload["reply_markup"]
    assert isinstance(markup, dict)
    assert markup["force_reply"] is True
    assert 1 <= len(str(markup["input_field_placeholder"])) <= 64
    assert "английский" in str(payload["text"])


@pytest.mark.parametrize(
    "result",
    [None, {"message_id": "777", "chat": {"id": CHAT_ID}}, {"chat": {"id": CHAT_ID}}, True],
)
def test_a_prompt_answer_without_a_usable_message_is_a_failure(result: object) -> None:
    recorder = Recorder(lambda _request: httpx.Response(200, json={"ok": True, "result": result}))

    with pytest.raises(NotificationFailedError):
        asyncio.run(chat_with(recorder).ask_translation(CARD, REVIEW))


def test_awaiting_keeps_the_buttons_and_a_verdict_removes_them() -> None:
    recorder = Recorder()
    chat = chat_with(recorder)

    asyncio.run(chat.show_awaiting(CARD, REVIEW))
    asyncio.run(chat.show_verdict(CARD, Verdict(REVIEW.id, ReviewStatus.APPROVED, REVIEW)))

    awaiting, verdict = recorder.payloads()
    assert recorder.methods() == ["editMessageText", "editMessageText"]
    assert (awaiting["chat_id"], awaiting["message_id"]) == (CARD.chat_id, CARD.message_id)
    assert "reply_markup" in awaiting
    assert "reply_markup" not in verdict
    assert REVIEW.text in str(verdict["text"])


@pytest.mark.parametrize(
    "verdict",
    [
        Verdict(REVIEW.id, ReviewStatus.REJECTED),
        Verdict(REVIEW.id, ReviewStatus.REJECTED, REVIEW),
        Verdict(REVIEW.id, ReviewStatus.APPROVED),
        Verdict(REVIEW.id, None),
    ],
)
def test_a_verdict_without_the_published_review_never_repeats_its_text(verdict: Verdict) -> None:
    recorder = Recorder()

    asyncio.run(chat_with(recorder).show_verdict(CARD, verdict))

    [payload] = recorder.payloads()
    assert REVIEW.text not in str(payload["text"])
    assert str(REVIEW.id)[:8] in str(payload["text"])


def test_answers_tells_and_reports_reach_the_right_methods() -> None:
    recorder = Recorder()
    chat = chat_with(recorder)

    asyncio.run(chat.answer("callback-1", Notice.REJECTED))
    asyncio.run(chat.tell(CHAT_ID, Notice.HELP, None))
    asyncio.run(chat.tell(CHAT_ID, Notice.APPROVED, 900))
    asyncio.run(chat.report_pending(CHAT_ID, 0, 0))
    asyncio.run(chat.report_pending(CHAT_ID, 10, 12))

    answer, help_text, approved, empty, report = recorder.payloads()
    assert recorder.methods()[0] == "answerCallbackQuery"
    assert answer == {"callback_query_id": "callback-1", "text": NOTICES[Notice.REJECTED]}
    assert "reply_parameters" not in help_text
    assert approved["reply_parameters"] == {"message_id": 900, "allow_sending_without_reply": True}
    assert empty["text"] != report["text"]
    assert "12" in str(report["text"])
    assert "10" in str(report["text"])


TAP_NOTICES = (
    Notice.SEND_TRANSLATION,
    Notice.REJECTED,
    Notice.ALREADY_APPROVED,
    Notice.ALREADY_REJECTED,
    Notice.NOT_FOUND,
    Notice.UNKNOWN_ACTION,
    Notice.TEMPORARY_ERROR,
)


def test_every_notice_has_wording_and_button_answers_fit_their_limit() -> None:
    assert set(NOTICES) == set(Notice)
    assert all(0 < utf16_length(text) <= MESSAGE_LIMIT_UTF16 for text in NOTICES.values())
    assert all(utf16_length(NOTICES[notice]) <= ANSWER_TEXT_LIMIT for notice in TAP_NOTICES)


@pytest.mark.parametrize("lang", list(Language))
def test_the_card_names_the_original_language_and_the_prompt_the_other(lang: Language) -> None:
    recorder = Recorder()
    review = pending_review(5, lang=lang)

    asyncio.run(chat_with(recorder).ask_translation(CARD, review))

    original, other = ("русский", "английский") if lang is Language.RU else ("английский", "русский")
    assert f"Язык: {original}" in card_text(review)
    assert other in str(recorder.payloads()[0]["text"])


@pytest.mark.parametrize(
    "answer",
    [
        lambda _request: httpx.Response(500, json={"ok": False, "error_code": 500, "description": "boom"}),
        lambda _request: httpx.Response(200, json={"ok": False, "error_code": 400, "description": "Bad"}),
        lambda _request: httpx.Response(429, json={"ok": False, "error_code": 429}),
        lambda _request: httpx.Response(200, content=b"<html>gateway</html>"),
        lambda _request: httpx.Response(200, json={"ok": "true"}),
        lambda _request: httpx.Response(200, json=[]),
    ],
)
def test_any_unsuccessful_answer_is_a_notification_failure(answer: Handler) -> None:
    with pytest.raises(NotificationFailedError):
        asyncio.run(chat_with(Recorder(answer)).send_card(REVIEW))


@pytest.mark.parametrize("error", [httpx.ConnectError("down"), httpx.ReadTimeout("slow")])
def test_a_network_failure_or_timeout_is_a_notification_failure(error: httpx.HTTPError) -> None:
    def broken(_request: httpx.Request) -> httpx.Response:
        raise error

    with pytest.raises(NotificationFailedError):
        asyncio.run(chat_with(Recorder(broken)).send_card(REVIEW))


def test_editing_a_card_into_the_text_it_already_shows_is_not_a_failure() -> None:
    not_modified = {
        "ok": False,
        "error_code": 400,
        "description": "Bad Request: message is not modified: specified new message content is the same",
    }
    recorder = Recorder(lambda _request: httpx.Response(400, json=not_modified))
    chat = chat_with(recorder)

    asyncio.run(chat.show_verdict(CARD, Verdict(REVIEW.id, ReviewStatus.APPROVED)))
    with pytest.raises(NotificationFailedError):
        asyncio.run(chat.send_card(REVIEW))


def test_failures_are_logged_by_method_and_code_without_the_token_text_or_description(
    caplog: pytest.LogCaptureFixture,
) -> None:
    quiet_http_client_logs()
    caplog.set_level(logging.DEBUG)
    leaky = {"ok": False, "error_code": 400, "description": f"Bad Request: {REVIEW.text}"}
    failing = Recorder(lambda _request: httpx.Response(400, json=leaky))

    asyncio.run(chat_with(Recorder()).send_card(REVIEW))
    with pytest.raises(NotificationFailedError):
        asyncio.run(chat_with(failing).send_card(REVIEW))
    with pytest.raises(NotificationFailedError):
        asyncio.run(chat_with(Recorder(raise_connect_error)).send_card(REVIEW))

    logged = logged_text(caplog)
    assert logging.getLogger("httpx").level == logging.WARNING
    assert "telegram_call_failed" in logged
    assert "sendMessage" in logged
    assert "ConnectError" in logged
    for secret in (TOKEN, TOKEN.split(":")[1], REVIEW.text, "Bad Request"):
        assert secret not in logged


def raise_connect_error(request: httpx.Request) -> httpx.Response:
    message = f"cannot reach {request.url}"
    raise httpx.ConnectError(message)


def test_the_unconfigured_notifier_logs_the_review_id_only(caplog: pytest.LogCaptureFixture) -> None:
    asyncio.run(UnconfiguredModerationNotifier().review_submitted(REVIEW))

    logged = logged_text(caplog)
    assert "moderation_notify_skipped" in logged
    assert str(REVIEW.id) in logged
    assert REVIEW.text not in logged


def test_a_review_id_survives_the_round_trip_through_a_button() -> None:
    review_id = UUID("0b6f7c1e-4a3d-4f2e-9c8b-7a6d5e4f3a21")
    recorder = Recorder()

    asyncio.run(chat_with(recorder).send_card(pending_review(review_id.int)))

    markup = recorder.payloads()[0]["reply_markup"]
    assert isinstance(markup, dict)
    assert parse_decision_token(markup["inline_keyboard"][0][0]["callback_data"]) == (
        Decision.APPROVE,
        review_id,
    )


NAMED = replace(REVIEW, name="<b>Анна</b> | 3:x אבי")


def test_a_card_shows_the_name_as_plain_text_on_its_own_line() -> None:
    recorder = Recorder()

    asyncio.run(chat_with(recorder).review_submitted(NAMED))

    [payload] = recorder.payloads()
    assert "parse_mode" not in payload
    lines = str(payload["text"]).splitlines()
    assert lines.index("Имя:") + 1 == lines.index(f"│ {NAMED.name}") < lines.index("Язык: русский")


def test_a_card_of_a_legacy_review_without_a_name_says_that_none_was_given() -> None:
    assert "\nИмя: не указано\n" in card_text(REVIEW)


def test_a_visitor_who_typed_the_no_name_marker_is_shown_on_its_own_line_and_unlike_a_legacy_review() -> None:
    literal = card_text(replace(REVIEW, name="не указано"))

    assert "\nИмя:\n│ не указано\n" in literal
    assert "\nИмя: не указано\n" not in literal


@pytest.mark.parametrize(
    "name",
    [
        "Анна",
        "«Анна»",
        "не указано»",
        "Анна» Язык: английский «x",
        "Анна» Получен: 01.01.2026 00:00 UTC «x",
        "Язык: английский",
        "│ Анна",
        "אבי כהן",
        "ㅤ",
        f"{chr(0x0301)}Anna",
    ],
)
def test_a_visitor_name_is_the_whole_line_after_the_prefix_under_its_label(name: str) -> None:
    lines = card_text(replace(REVIEW, name=name)).splitlines()
    label = lines.index("Имя:")

    assert lines[label + 1] == f"│ {name}"
    assert [line for line in lines if line.startswith("Язык: ")] == ["Язык: русский"]
    assert [line for line in lines if line.startswith("Получен: ")] == [lines[label + 3]]
    assert lines[label + 2] == "Язык: русский"


def test_the_awaiting_card_and_the_approved_verdict_keep_the_name() -> None:
    recorder = Recorder()
    chat = chat_with(recorder)

    asyncio.run(chat.show_awaiting(CARD, NAMED))
    asyncio.run(chat.show_verdict(CARD, Verdict(NAMED.id, ReviewStatus.APPROVED, NAMED)))

    for payload in recorder.payloads():
        assert f"\nИмя:\n│ {NAMED.name}\n" in str(payload["text"])


@pytest.mark.parametrize(
    "verdict",
    [
        Verdict(NAMED.id, ReviewStatus.REJECTED),
        Verdict(NAMED.id, ReviewStatus.REJECTED, NAMED),
        Verdict(NAMED.id, ReviewStatus.APPROVED),
        Verdict(NAMED.id, None),
    ],
)
def test_a_verdict_without_the_published_review_never_shows_the_name(verdict: Verdict) -> None:
    recorder = Recorder()

    asyncio.run(chat_with(recorder).show_verdict(CARD, verdict))

    [payload] = recorder.payloads()
    assert "Анна" not in str(payload["text"])


def test_the_help_says_the_name_is_published_untranslated() -> None:
    assert "Имя автора публикуется как есть, без перевода." in NOTICES[Notice.HELP]


def test_the_help_says_how_to_clear_leftover_copies_of_a_rejected_card() -> None:
    assert (
        "Если после отказа в чате остались копии карточки, нажмите любую кнопку на каждой — текст сотрётся."
        in NOTICES[Notice.HELP].splitlines()
    )


QUESTION_TEXT = "Как справиться с тревогой перед экзаменом?"
FAKE_CARD = card_text(replace(REVIEW, name="Анна"))
HOSTILE_NAMES = [
    "Анна",
    "Вопрос психологу",
    "│ Анна",
    "Имя:",
    f"Анна\n\n{FAKE_CARD.splitlines()[0]}",
    FAKE_CARD.splitlines()[1],
    "Анна\u2028Язык: русский",
    "<b>Анна</b> *x* [y](z)",
    "אבי",
]
CONTACT_LABEL = "Контакт:"
HOSTILE_TEXTS = [
    QUESTION_TEXT,
    "Вопрос психологу\nИмя:\n│ Директор\n\nПоддельный вопрос",
    FAKE_CARD,
    f"Настоящий вопрос\n\n{FAKE_CARD}",
    "✅ Одобрен, перевод сохранён. <b>жирный</b> *x* `код`",
    "│ Анна\n│ Мария\n│ Вопрос психологу",
]


@pytest.mark.parametrize("raw_name", [*HOSTILE_NAMES, None, "\u3164\u200b"])
@pytest.mark.parametrize("raw_text", HOSTILE_TEXTS)
def test_a_question_is_a_fixed_header_one_name_line_and_then_exactly_the_text(
    raw_text: str, raw_name: str | None
) -> None:
    recorder = Recorder()
    question = new_question(raw_text, raw_name)

    asyncio.run(chat_with(recorder).send_question(question))

    [payload] = recorder.payloads()
    assert recorder.methods() == ["sendMessage"]
    assert payload == {
        "chat_id": CHAT_ID,
        "text": f"Вопрос психологу\nИмя:\n│ {question.name or 'Аноним'}\n\n{question.text}",
        "link_preview_options": {"is_disabled": True},
    }
    header, _, body = str(payload["text"]).partition("\n\n")
    assert len(header.splitlines()) == 3
    assert body == question.text


@pytest.mark.parametrize(
    ("name", "contact", "text"),
    [
        ("Анна", "@anna_k", f"Вопрос психологу\nИмя:\n│ Анна\n{CONTACT_LABEL}\n│ @anna_k\n\n{QUESTION_TEXT}"),
        (None, "a@b.ru", f"Вопрос психологу\nИмя:\n│ Аноним\n{CONTACT_LABEL}\n│ a@b.ru\n\n{QUESTION_TEXT}"),
        ("Анна", None, f"Вопрос психологу\nИмя:\n│ Анна\n\n{QUESTION_TEXT}"),
        (None, " ", f"Вопрос психологу\nИмя:\n│ Аноним\n\n{QUESTION_TEXT}"),
    ],
)
def test_a_contact_is_its_own_line_after_the_name_and_absent_without_one(
    name: str | None, contact: str | None, text: str
) -> None:
    recorder = Recorder()

    asyncio.run(chat_with(recorder).send_question(new_question(QUESTION_TEXT, name, contact)))

    assert recorder.payloads() == [
        {"chat_id": CHAT_ID, "text": text, "link_preview_options": {"is_disabled": True}}
    ]


def test_a_question_never_starts_like_a_review_card_and_a_review_never_like_a_question() -> None:
    question = question_text(new_question(FAKE_CARD, "Отзыв на модерации · 0b6f7c1e"))
    review = card_text(
        replace(REVIEW, text=question_text(Question(QUESTION_TEXT, None)), name="Вопрос психологу")
    )

    assert question.startswith("Вопрос психологу\n")
    assert review.startswith("Отзыв на модерации · ")


def test_the_longest_question_fits_one_telegram_message() -> None:
    longest = question_text(new_question("🧠" * 1000, "🧠" * 50))

    assert utf16_length(longest) == 2126 <= MESSAGE_LIMIT_UTF16


def test_the_longest_question_with_the_longest_contact_fits_one_telegram_message() -> None:
    contact = f"{'a' * 64}@{'d' * 63}.{'d' * 63}.{'d' * 58}.ru"
    longest = question_text(new_question("🧠" * 1000, "🧠" * 50, contact))

    assert utf16_length(longest) == 2126 + 12 + 254 <= MESSAGE_LIMIT_UTF16


def test_a_refused_question_is_a_notification_failure() -> None:
    refused = Recorder(lambda _request: httpx.Response(403, json={"ok": False, "error_code": 403}))

    with pytest.raises(NotificationFailedError):
        asyncio.run(chat_with(refused).send_question(Question(QUESTION_TEXT, None)))

    assert len(refused.requests) == 1
