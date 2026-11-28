import hmac
import logging
from dataclasses import dataclass, field
from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError
from starlette.exceptions import HTTPException

from neuroctivity.application.errors import Dependency, DependencyUnavailableError
from neuroctivity.application.moderation import Message, Moderate, ModerationUpdate, Sender, Tap
from neuroctivity.application.ports import MessageRef
from neuroctivity.transport.forwarded_path import API_PREFIX

WEBHOOK_PATH = "/telegram/webhook"
WEBHOOK_URL = f"{API_PREFIX}{WEBHOOK_PATH}"
WEBHOOK_MAX_BODY_BYTES = 64 * 1024
AUTH_HEADER = "X-Telegram-Bot-Api-Secret-Token"
TELEGRAM_ENDPOINTS_STATE = "telegram_endpoints"

router = APIRouter()
logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TelegramEndpoints:
    moderate: Moderate | None
    secret: bytes | None = field(default=None, repr=False)


class TelegramModel(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class TelegramUser(TelegramModel):
    id: StrictInt
    is_bot: StrictBool = False


class TelegramChat(TelegramModel):
    id: StrictInt


class RepliedMessage(TelegramModel):
    message_id: StrictInt


class TelegramMessage(TelegramModel):
    message_id: StrictInt
    chat: TelegramChat
    sender: Annotated[TelegramUser | None, Field(alias="from")] = None
    text: str | None = None
    reply_to_message: RepliedMessage | None = None


class CallbackMessage(TelegramModel):
    message_id: StrictInt
    chat: TelegramChat


class CallbackQuery(TelegramModel):
    id: str
    sender: Annotated[TelegramUser, Field(alias="from")]
    message: CallbackMessage | None = None
    data: str | None = None


class TelegramUpdate(TelegramModel):
    update_id: StrictInt
    message: TelegramMessage | None = None
    callback_query: CallbackQuery | None = None


def sender_of(user: TelegramUser) -> Sender:
    return Sender(user_id=user.id, is_bot=user.is_bot)


def to_moderation_update(update: TelegramUpdate) -> ModerationUpdate | None:
    callback, message = update.callback_query, update.message
    if callback is not None and callback.message is not None:
        card = MessageRef(chat_id=callback.message.chat.id, message_id=callback.message.message_id)
        tap = Tap(callback_id=callback.id, card=card, data=callback.data)
        return ModerationUpdate(update_id=update.update_id, sender=sender_of(callback.sender), event=tap)
    if callback is None and message is not None and message.sender is not None:
        ref = MessageRef(chat_id=message.chat.id, message_id=message.message_id)
        reply_to = message.reply_to_message.message_id if message.reply_to_message else None
        event = Message(ref=ref, reply_to=reply_to, text=message.text)
        return ModerationUpdate(update_id=update.update_id, sender=sender_of(message.sender), event=event)
    return None


def telegram_endpoints(request: Request) -> TelegramEndpoints:
    endpoints: object = getattr(request.app.state, TELEGRAM_ENDPOINTS_STATE, None)
    if not isinstance(endpoints, TelegramEndpoints):
        message = f"{TELEGRAM_ENDPOINTS_STATE} is not wired into the application state"
        raise TypeError(message)
    return endpoints


def ignored(reason: str) -> Response:
    logger.info("telegram_update_ignored", extra={"reason": reason})
    return Response(status_code=HTTPStatus.OK)


@router.post(WEBHOOK_PATH, include_in_schema=False, response_class=Response)
async def telegram_webhook(
    request: Request, endpoints: Annotated[TelegramEndpoints, Depends(telegram_endpoints)]
) -> Response:
    if endpoints.moderate is None or endpoints.secret is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    presented = request.headers.get(AUTH_HEADER, "").encode()
    if not hmac.compare_digest(presented, endpoints.secret):
        logger.info("telegram_secret_rejected")
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND)
    try:
        update = TelegramUpdate.model_validate_json(await request.body())
    except ValidationError:
        return ignored("malformed")
    moderation_update = to_moderation_update(update)
    if moderation_update is None:
        return ignored("unsupported")
    await endpoints.moderate(moderation_update)
    return Response(status_code=HTTPStatus.OK)
