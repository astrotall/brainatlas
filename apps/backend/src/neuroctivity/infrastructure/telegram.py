import logging
from collections.abc import Mapping
from http import HTTPStatus
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, JsonValue, StrictBool, StrictInt, ValidationError

from neuroctivity.application.errors import NotificationFailedError
from neuroctivity.application.moderation import Decision, decision_token
from neuroctivity.application.ports import MessageRef, Notice, Verdict
from neuroctivity.domain.question import Question
from neuroctivity.domain.review import StoredReview
from neuroctivity.infrastructure.telegram_messages import (
    APPROVE_LABEL,
    NOTICES,
    REJECT_LABEL,
    awaiting_text,
    card_text,
    pending_report,
    prompt_placeholder,
    prompt_text,
    question_text,
    verdict_text,
)

TELEGRAM_API = "https://api.telegram.org"
SEND_MESSAGE = "sendMessage"
EDIT_MESSAGE_TEXT = "editMessageText"
ANSWER_CALLBACK_QUERY = "answerCallbackQuery"
NOT_MODIFIED = "message is not modified"
HTTP_CLIENT_LOGGERS = ("httpx", "httpcore")

Payload = Mapping[str, object]

logger = logging.getLogger(__name__)


def quiet_http_client_logs() -> None:
    for name in HTTP_CLIENT_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)


class BotAnswer(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    ok: StrictBool
    result: JsonValue = None
    error_code: StrictInt | None = None
    description: str | None = None


class SentChat(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    id: StrictInt


class SentMessage(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    message_id: StrictInt
    chat: SentChat


def call_failed(method: str, **detail: object) -> NotificationFailedError:
    logger.warning("telegram_call_failed", extra={"method": method, **detail})
    return NotificationFailedError()


class TelegramBotApi:
    def __init__(self, client: httpx.AsyncClient, token: str) -> None:
        self._client = client
        self._base = f"{TELEGRAM_API}/bot{token}"

    async def call(self, method: str, payload: Payload) -> JsonValue:
        try:
            response = await self._client.post(f"{self._base}/{method}", json=dict(payload))
        except httpx.HTTPError as error:
            raise call_failed(method, error=type(error).__name__) from None
        try:
            answer = BotAnswer.model_validate_json(response.content)
        except ValidationError:
            raise call_failed(method, status=response.status_code, error="malformed_answer") from None
        if answer.ok and response.status_code == HTTPStatus.OK:
            return answer.result
        if method == EDIT_MESSAGE_TEXT and NOT_MODIFIED in (answer.description or ""):
            return None
        raise call_failed(method, status=response.status_code, error_code=answer.error_code)


def decision_keyboard(review_id: UUID) -> Payload:
    buttons = [
        {"text": APPROVE_LABEL, "callback_data": decision_token(Decision.APPROVE, review_id)},
        {"text": REJECT_LABEL, "callback_data": decision_token(Decision.REJECT, review_id)},
    ]
    return {"inline_keyboard": [buttons]}


def sent_message(result: JsonValue) -> MessageRef:
    try:
        sent = SentMessage.model_validate(result)
    except ValidationError:
        raise call_failed(SEND_MESSAGE, error="malformed_result") from None
    return MessageRef(chat_id=sent.chat.id, message_id=sent.message_id)


def reply_parameters(message_id: int) -> Payload:
    return {"message_id": message_id, "allow_sending_without_reply": True}


class TelegramModeratorChat:
    def __init__(self, api: TelegramBotApi, chat_id: int) -> None:
        self._api = api
        self._chat_id = chat_id

    async def review_submitted(self, review: StoredReview) -> None:
        await self.send_card(review)

    async def send_card(self, review: StoredReview) -> None:
        await self._send(
            {
                "chat_id": self._chat_id,
                "text": card_text(review),
                "reply_markup": decision_keyboard(review.id),
            }
        )

    async def send_question(self, question: Question) -> None:
        await self._send({"chat_id": self._chat_id, "text": question_text(question)})

    async def ask_translation(self, card: MessageRef, review: StoredReview) -> MessageRef:
        force_reply = {"force_reply": True, "input_field_placeholder": prompt_placeholder(review)}
        result = await self._send(
            {
                "chat_id": card.chat_id,
                "text": prompt_text(review),
                "reply_parameters": reply_parameters(card.message_id),
                "reply_markup": force_reply,
            }
        )
        return sent_message(result)

    async def show_awaiting(self, card: MessageRef, review: StoredReview) -> None:
        await self._edit(card, {"text": awaiting_text(review), "reply_markup": decision_keyboard(review.id)})

    async def show_verdict(self, card: MessageRef, verdict: Verdict) -> None:
        await self._edit(card, {"text": verdict_text(verdict)})

    async def answer(self, callback_id: str, notice: Notice) -> None:
        await self._api.call(
            ANSWER_CALLBACK_QUERY, {"callback_query_id": callback_id, "text": NOTICES[notice]}
        )

    async def tell(self, chat_id: int, notice: Notice, reply_to: int | None) -> None:
        payload: dict[str, object] = {"chat_id": chat_id, "text": NOTICES[notice]}
        if reply_to is not None:
            payload["reply_parameters"] = reply_parameters(reply_to)
        await self._send(payload)

    async def report_pending(self, chat_id: int, shown: int, total: int) -> None:
        await self._send({"chat_id": chat_id, "text": pending_report(shown, total)})

    async def _send(self, payload: Payload) -> JsonValue:
        return await self._api.call(SEND_MESSAGE, {**payload, "link_preview_options": {"is_disabled": True}})

    async def _edit(self, card: MessageRef, payload: Payload) -> None:
        message = {"chat_id": card.chat_id, "message_id": card.message_id}
        await self._api.call(
            EDIT_MESSAGE_TEXT, {**message, **payload, "link_preview_options": {"is_disabled": True}}
        )
