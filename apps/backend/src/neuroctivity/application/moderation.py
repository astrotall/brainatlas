import logging
import re
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from neuroctivity.application.errors import DependencyUnavailableError, NotificationFailedError
from neuroctivity.application.ports import (
    MessageRef,
    ModerationStore,
    ModeratorChat,
    Notice,
    PromptBook,
    PromptEntry,
    Stopwatch,
    UpdateLedger,
    Verdict,
)
from neuroctivity.domain.review import (
    ReviewRuleError,
    ReviewStatus,
    RuleViolation,
    StoredReview,
    is_untranslated,
    other_language,
    validated_translation,
)

DECISION_TOKEN = re.compile(r"m:([ar]):([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
COMMAND_PREFIX = "/"
BOT_NAME_SEPARATOR = "@"

logger = logging.getLogger(__name__)


class Decision(StrEnum):
    APPROVE = "a"
    REJECT = "r"


class Command(StrEnum):
    PENDING = "/pending"
    START = "/start"
    HELP = "/help"


SETTLED_NOTICES: Mapping[ReviewStatus | None, Notice] = {
    ReviewStatus.APPROVED: Notice.ALREADY_APPROVED,
    ReviewStatus.REJECTED: Notice.ALREADY_REJECTED,
    ReviewStatus.PENDING: Notice.TEMPORARY_ERROR,
    None: Notice.NOT_FOUND,
}

VIOLATION_NOTICES: Mapping[RuleViolation, Notice] = {
    RuleViolation.INVALID: Notice.NOT_TEXT,
    RuleViolation.TOO_SHORT: Notice.TOO_SHORT,
    RuleViolation.TOO_LONG: Notice.TOO_LONG,
    RuleViolation.LINKS_NOT_ALLOWED: Notice.LINKS_NOT_ALLOWED,
}


def decision_token(decision: Decision, review_id: UUID) -> str:
    return f"m:{decision.value}:{review_id}"


def parse_decision_token(data: str | None) -> tuple[Decision, UUID] | None:
    match = DECISION_TOKEN.fullmatch(data or "")
    if match is None:
        return None
    return Decision(match.group(1)), UUID(match.group(2))


def parse_command(text: str | None) -> Command | None:
    if text is None or not text.startswith(COMMAND_PREFIX):
        return None
    word = text.split(maxsplit=1)[0].partition(BOT_NAME_SEPARATOR)[0].lower()
    return Command(word) if word in set(Command) else Command.HELP


def fallback_notice(command: Command | None, reply_to: int | None) -> Notice:
    if command is not None:
        return Notice.HELP
    return Notice.NOT_A_PROMPT if reply_to is not None else Notice.NOT_A_REPLY


@dataclass(frozen=True, slots=True)
class Sender:
    user_id: int
    is_bot: bool


@dataclass(frozen=True, slots=True)
class Tap:
    callback_id: str
    card: MessageRef
    data: str | None


@dataclass(frozen=True, slots=True)
class Message:
    ref: MessageRef
    reply_to: int | None
    text: str | None


@dataclass(frozen=True, slots=True)
class ModerationUpdate:
    update_id: int
    sender: Sender
    event: Tap | Message

    @property
    def chat_id(self) -> int:
        return self.event.card.chat_id if isinstance(self.event, Tap) else self.event.ref.chat_id


@dataclass(frozen=True, slots=True)
class ModeratorAccess:
    chat_id: int
    user_ids: frozenset[int]

    def allows(self, update: ModerationUpdate) -> bool:
        sender = update.sender
        return not sender.is_bot and sender.user_id in self.user_ids and update.chat_id == self.chat_id


@dataclass(frozen=True, slots=True)
class ModerationPorts:
    store: ModerationStore
    prompts: PromptBook
    updates: UpdateLedger
    chat: ModeratorChat
    stopwatch: Stopwatch


@dataclass(frozen=True, slots=True)
class ModerationPolicy:
    access: ModeratorAccess
    pending_limit: int
    pending_budget_seconds: float


class Moderate:
    def __init__(self, ports: ModerationPorts, policy: ModerationPolicy) -> None:
        self._ports = ports
        self._policy = policy

    async def __call__(self, update: ModerationUpdate) -> None:
        if not self._policy.access.allows(update):
            logger.info("telegram_update_ignored", extra={"reason": "not_allowed"})
            return
        try:
            if not await self._ports.updates.claim(update.update_id):
                logger.info("telegram_update_ignored", extra={"reason": "duplicate"})
                return
            await self._dispatch(update)
        except DependencyUnavailableError as error:
            logger.warning(
                "moderation_store_unavailable", extra={"update_id": update.update_id, **error.log_fields}
            )
            if isinstance(update.event, Tap):
                await self._answer(update.event, Notice.TEMPORARY_ERROR)
            await self._tell(update.chat_id, Notice.TEMPORARY_ERROR, None)
        except NotificationFailedError:
            logger.warning("moderator_chat_failed", extra={"update_id": update.update_id})

    async def _dispatch(self, update: ModerationUpdate) -> None:
        event = update.event
        if isinstance(event, Tap):
            await self._tap(event)
        else:
            await self._message(event)

    async def _tap(self, tap: Tap) -> None:
        parsed = parse_decision_token(tap.data)
        if parsed is None:
            await self._answer(tap, Notice.UNKNOWN_ACTION)
            return
        decision, review_id = parsed
        if decision is Decision.APPROVE:
            await self._approve_tap(tap, review_id)
        else:
            await self._reject_tap(tap, review_id)

    async def _approve_tap(self, tap: Tap, review_id: UUID) -> None:
        found = await self._ports.store.lookup(review_id)
        if not isinstance(found, StoredReview):
            await self._settled(tap, review_id, found)
            return
        try:
            prompt = await self._ports.chat.ask_translation(tap.card, found)
        except NotificationFailedError:
            await self._answer(tap, Notice.TEMPORARY_ERROR)
            return
        await self._ports.prompts.remember(prompt, PromptEntry(review_id=review_id, card=tap.card))
        await self._answer(tap, Notice.SEND_TRANSLATION)
        await self._ports.chat.show_awaiting(tap.card, found)

    async def _reject_tap(self, tap: Tap, review_id: UUID) -> None:
        previous = await self._ports.store.reject(review_id)
        if previous is not ReviewStatus.PENDING:
            await self._settled(tap, review_id, previous)
            return
        logger.info("review_rejected", extra={"review_id": str(review_id)})
        await self._answer(tap, Notice.REJECTED)
        await self._ports.chat.show_verdict(tap.card, Verdict(review_id, ReviewStatus.REJECTED))

    async def _settled(self, tap: Tap, review_id: UUID, status: ReviewStatus | None) -> None:
        await self._answer(tap, SETTLED_NOTICES[status])
        await self._ports.chat.show_verdict(tap.card, Verdict(review_id, status))

    async def _message(self, message: Message) -> None:
        if message.reply_to is not None:
            prompt = MessageRef(chat_id=message.ref.chat_id, message_id=message.reply_to)
            entry = await self._ports.prompts.find(prompt)
            if entry is not None:
                await self._translation(message, entry)
                return
        command = parse_command(message.text)
        if command is Command.PENDING:
            await self._pending(message.ref.chat_id)
            return
        await self._reply(message, fallback_notice(command, message.reply_to))

    async def _translation(self, message: Message, entry: PromptEntry) -> None:
        if message.text is None:
            await self._reply(message, Notice.NOT_TEXT)
            return
        found = await self._ports.store.lookup(entry.review_id)
        if not isinstance(found, StoredReview):
            await self._reply(message, SETTLED_NOTICES[found])
            return
        try:
            translation = validated_translation(message.text)
        except ReviewRuleError as error:
            await self._reply(message, VIOLATION_NOTICES[error.violation])
            return
        if is_untranslated(translation, found.text):
            await self._reply(message, Notice.SAME_AS_ORIGINAL)
            return
        previous = await self._ports.store.approve(found.id, other_language(found.lang), translation)
        if previous is not ReviewStatus.PENDING:
            await self._reply(message, SETTLED_NOTICES[previous])
            return
        logger.info("review_approved", extra={"review_id": str(found.id)})
        await self._ports.chat.show_verdict(entry.card, Verdict(found.id, ReviewStatus.APPROVED, found))
        await self._reply(message, Notice.APPROVED)

    async def _pending(self, chat_id: int) -> None:
        page = await self._ports.store.list_pending(self._policy.pending_limit)
        started = self._ports.stopwatch()
        shown = 0
        for review in page.reviews:
            await self._ports.chat.send_card(review)
            shown += 1
            if self._ports.stopwatch() - started >= self._policy.pending_budget_seconds:
                break
        if shown < len(page.reviews):
            logger.info("pending_resend_cut_short", extra={"shown": shown})
        await self._ports.chat.report_pending(chat_id, shown, page.total)

    async def _answer(self, tap: Tap, notice: Notice) -> None:
        try:
            await self._ports.chat.answer(tap.callback_id, notice)
        except NotificationFailedError:
            logger.info("callback_answer_failed")

    async def _reply(self, message: Message, notice: Notice) -> None:
        await self._ports.chat.tell(message.ref.chat_id, notice, message.ref.message_id)

    async def _tell(self, chat_id: int, notice: Notice, reply_to: int | None) -> None:
        try:
            await self._ports.chat.tell(chat_id, notice, reply_to)
        except NotificationFailedError:
            logger.warning("moderator_chat_failed")
