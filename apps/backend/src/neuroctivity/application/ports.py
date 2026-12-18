from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from neuroctivity.domain.question import Question
from neuroctivity.domain.rate_limit import RateWindow
from neuroctivity.domain.review import Language, ReviewPosition, ReviewStatus, StoredReview
from neuroctivity.domain.visit import VisitLimits

Clock = Callable[[], datetime]
IdFactory = Callable[[], UUID]
Stopwatch = Callable[[], float]


@dataclass(frozen=True, slots=True)
class ApprovedPage:
    reviews: Sequence[StoredReview]
    next: ReviewPosition | None


class ReviewStore(Protocol):
    async def add_pending(self, review: StoredReview) -> None: ...

    async def list_approved(self, limit: int, after: ReviewPosition | None = None) -> ApprovedPage: ...


@dataclass(frozen=True, slots=True)
class PendingReviews:
    reviews: Sequence[StoredReview]
    total: int


class ModerationStore(Protocol):
    async def lookup(self, review_id: UUID) -> StoredReview | ReviewStatus | None: ...

    async def approve(self, review_id: UUID, lang: Language, translation: str) -> ReviewStatus | None: ...

    async def reject(self, review_id: UUID) -> ReviewStatus | None: ...

    async def list_pending(self, limit: int) -> PendingReviews: ...


@dataclass(frozen=True, slots=True)
class MessageRef:
    chat_id: int
    message_id: int


@dataclass(frozen=True, slots=True)
class PromptEntry:
    review_id: UUID
    card: MessageRef


class PromptBook(Protocol):
    async def remember(self, prompt: MessageRef, entry: PromptEntry) -> None: ...

    async def find(self, prompt: MessageRef) -> PromptEntry | None: ...


class UpdateLedger(Protocol):
    async def claim(self, update_id: int) -> bool: ...


class Notice(StrEnum):
    SEND_TRANSLATION = "send_translation"
    APPROVED = "approved"
    REJECTED = "rejected"
    ALREADY_APPROVED = "already_approved"
    ALREADY_REJECTED = "already_rejected"
    NOT_FOUND = "not_found"
    UNKNOWN_ACTION = "unknown_action"
    NOT_TEXT = "not_text"
    TOO_SHORT = "too_short"
    TOO_LONG = "too_long"
    LINKS_NOT_ALLOWED = "links_not_allowed"
    SAME_AS_ORIGINAL = "same_as_original"
    NOT_A_PROMPT = "not_a_prompt"
    NOT_A_REPLY = "not_a_reply"
    HELP = "help"
    TEMPORARY_ERROR = "temporary_error"


@dataclass(frozen=True, slots=True)
class Verdict:
    review_id: UUID
    status: ReviewStatus | None
    review: StoredReview | None = None


class ModeratorChat(Protocol):
    async def send_card(self, review: StoredReview) -> None: ...

    async def ask_translation(self, card: MessageRef, review: StoredReview) -> MessageRef: ...

    async def show_awaiting(self, card: MessageRef, review: StoredReview) -> None: ...

    async def show_verdict(self, card: MessageRef, verdict: Verdict) -> None: ...

    async def answer(self, callback_id: str, notice: Notice) -> None: ...

    async def tell(self, chat_id: int, notice: Notice, reply_to: int | None) -> None: ...

    async def report_pending(self, chat_id: int, shown: int, total: int) -> None: ...


class HumanCheck(Protocol):
    async def verify(self, token: str) -> None: ...


class ReplayGuard(Protocol):
    async def claim(self, token: str) -> bool: ...


class RateLimiter(Protocol):
    async def acquire(
        self, client: str, windows: Sequence[RateWindow], now: datetime
    ) -> RateWindow | None: ...

    async def release(self, client: str, windows: Sequence[RateWindow], now: datetime) -> None: ...


class ModerationNotifier(Protocol):
    async def review_submitted(self, review: StoredReview) -> None: ...


class QuestionSender(Protocol):
    async def send_question(self, question: Question) -> None: ...


class QuestionCounter(Protocol):
    async def add(self) -> None: ...

    async def total(self) -> int: ...


class VisitOutcome(StrEnum):
    COUNTED = "counted"
    REPEATED = "repeated"
    REQUESTS_EXCEEDED = "requests_exceeded"
    VISITORS_EXCEEDED = "visitors_exceeded"
    NOT_RECORDED = "not_recorded"


@dataclass(frozen=True, slots=True)
class RecordedVisit:
    day: str
    visitor: str
    client: str
    now: datetime
    limits: VisitLimits


@dataclass(frozen=True, slots=True)
class VisitCounts:
    today: int
    total: int


class VisitCounter(Protocol):
    async def record(self, visit: RecordedVisit) -> VisitOutcome: ...

    async def counts(self, day: str) -> VisitCounts: ...
