import asyncio
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from itertools import count
from uuid import UUID

from fastapi import FastAPI

from neuroctivity.application.errors import (
    Dependency,
    DependencyUnavailableError,
    HumanCheckFailedError,
    NotificationFailedError,
    StoreUnreachableError,
)
from neuroctivity.application.moderation import (
    Decision,
    Message,
    Moderate,
    ModerationPolicy,
    ModerationPorts,
    ModerationUpdate,
    ModeratorAccess,
    Sender,
    Tap,
    decision_token,
)
from neuroctivity.application.ports import (
    MessageRef,
    ModerationNotifier,
    ModerationStore,
    Notice,
    PromptBook,
    UpdateLedger,
    Verdict,
)
from neuroctivity.application.questions import (
    QuestionEffects,
    QuestionGuards,
    ReadQuestionStats,
    SubmitQuestion,
)
from neuroctivity.application.reviews import ListReviews, SubmissionEffects, SubmissionGuards, SubmitReview
from neuroctivity.application.visits import ReadVisitStats, RecordVisit, VisitPolicy
from neuroctivity.config import Settings
from neuroctivity.domain.question import Question
from neuroctivity.domain.rate_limit import RateWindow, ReviewLimits, question_window
from neuroctivity.domain.review import Language, ReviewStatus, StoredReview
from neuroctivity.domain.visit import VisitLimits
from neuroctivity.infrastructure.memory import (
    MemoryPromptBook,
    MemoryQuestionCounter,
    MemoryRateLimiter,
    MemoryReplayGuard,
    MemoryReviewStore,
    MemoryUpdateLedger,
    MemoryVisitCounter,
)
from neuroctivity.infrastructure.redis_scripts import RELEASE_WINDOWS
from neuroctivity.main import create_app
from neuroctivity.transport.questions import QUESTION_ENDPOINTS_STATE, QuestionEndpoints
from neuroctivity.transport.review_cursor import ReviewCursors
from neuroctivity.transport.reviews import ReviewEndpoints, ReviewListing, vercel_client_address
from neuroctivity.transport.visits import VisitEndpoints

T0 = datetime(2026, 11, 28, 10, 30, tzinfo=UTC)
CLIENT_SECRET = b"s" * 32
CURSOR_SECRET = b"c" * 32
CURSORS = ReviewCursors(CURSOR_SECRET)
CLIENT_ADDRESS = "203.0.113.7"
VALID_TOKEN = "valid-token"
GENEROUS = ReviewLimits(per_hour=100, per_day=100, global_per_day=100)
VISIT_LIMITS = VisitLimits(requests_per_hour=900, visitors_per_hour=120)
BROWSER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0"
)


class Clock:
    def __init__(self, now: datetime = T0) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta


def sequential_ids() -> Iterator[UUID]:
    return (UUID(int=number) for number in count(1))


class IdFactory:
    def __init__(self) -> None:
        self._ids = sequential_ids()

    def __call__(self) -> UUID:
        return next(self._ids)


@dataclass
class StubHumanCheck:
    outcome: str = "pass"
    tokens: list[str] = field(default_factory=list)

    async def verify(self, token: str) -> None:
        self.tokens.append(token)
        if self.outcome == "reject":
            raise HumanCheckFailedError
        if self.outcome == "unavailable":
            raise DependencyUnavailableError(Dependency.HUMAN_CHECK)


@dataclass
class RecordingNotifier:
    fail: bool = False
    calls: list[StoredReview] = field(default_factory=list)

    async def review_submitted(self, review: StoredReview) -> None:
        self.calls.append(review)
        if self.fail:
            raise NotificationFailedError


@dataclass
class RecordingSender:
    failures: int = 0
    attempts: int = 0
    sent: list[Question] = field(default_factory=list)
    on_send: Callable[[], None] = lambda: None

    async def send_question(self, question: Question) -> None:
        self.attempts += 1
        self.on_send()
        if self.attempts <= self.failures:
            raise NotificationFailedError
        self.sent.append(question)


class DownQuestionCounter(MemoryQuestionCounter):
    def __init__(self, error: DependencyUnavailableError | None = None) -> None:
        super().__init__()
        self.error = error or DependencyUnavailableError(Dependency.STORE)

    async def add(self) -> None:
        raise self.error

    async def total(self) -> int:
        raise self.error


class StuckRateLimiter(MemoryRateLimiter):
    async def release(self, client: str, windows: Sequence[RateWindow], now: datetime) -> None:
        del client, windows, now
        raise StoreUnreachableError(operation=RELEASE_WINDOWS.name, cause="ReadTimeout")


@dataclass
class Harness:
    store: MemoryReviewStore = field(default_factory=MemoryReviewStore)
    limiter: MemoryRateLimiter = field(default_factory=MemoryRateLimiter)
    human_check: StubHumanCheck = field(default_factory=StubHumanCheck)
    notifier: RecordingNotifier = field(default_factory=RecordingNotifier)
    clock: Clock = field(default_factory=Clock)
    limits: ReviewLimits = GENEROUS
    replay: bool = True
    notifier_port: ModerationNotifier | None = None
    visit_counter: MemoryVisitCounter = field(default_factory=MemoryVisitCounter)
    visit_limits: VisitLimits = VISIT_LIMITS
    question_counter: MemoryQuestionCounter = field(default_factory=MemoryQuestionCounter)
    question_limit: int = 60
    sender: RecordingSender = field(default_factory=RecordingSender)

    def submit(self) -> SubmitReview:
        guards = SubmissionGuards(
            human_check=self.human_check,
            replay_guard=MemoryReplayGuard(self.clock, 300) if self.replay else None,
            rate_limiter=self.limiter,
            limits=self.limits,
            client_secret=CLIENT_SECRET,
        )
        effects = SubmissionEffects(
            store=self.store,
            notifier=self.notifier_port or self.notifier,
            clock=self.clock,
            new_id=IdFactory(),
        )
        return SubmitReview(guards, effects)

    def endpoints(self) -> ReviewEndpoints:
        return ReviewEndpoints(
            listing=ReviewListing(ListReviews(self.store), CURSORS),
            submit=self.submit(),
            read_client_address=vercel_client_address,
        )

    def record_visit(self) -> RecordVisit:
        return RecordVisit(self.visit_counter, VisitPolicy(self.visit_limits, CLIENT_SECRET), self.clock)

    def visits(self) -> VisitEndpoints:
        return VisitEndpoints(
            record=self.record_visit(),
            stats=ReadVisitStats(self.visit_counter, self.clock),
            read_client_address=vercel_client_address,
        )

    def ask(self) -> SubmitQuestion:
        guards = QuestionGuards(
            human_check=self.human_check,
            replay_guard=MemoryReplayGuard(self.clock, 300) if self.replay else None,
            rate_limiter=self.limiter,
            window=question_window(self.question_limit),
        )
        return SubmitQuestion(guards, QuestionEffects(self.sender, self.question_counter, self.clock))

    def questions(self) -> QuestionEndpoints:
        return QuestionEndpoints(submit=self.ask(), stats=ReadQuestionStats(self.question_counter))

    def app(self, questions: QuestionEndpoints | None = None) -> FastAPI:
        app = create_app(Settings(), self.endpoints(), visit_endpoints=self.visits())
        setattr(app.state, QUESTION_ENDPOINTS_STATE, questions or self.questions())
        return app


MODERATOR_ID = 4242
CARD = MessageRef(chat_id=MODERATOR_ID, message_id=500)
CHAT_CALLS_THAT_RETURN_A_MESSAGE = frozenset({"ask_translation"})


def pending_review(number: int, lang: Language = Language.RU, minutes: int = 0) -> StoredReview:
    return StoredReview(
        id=UUID(int=number),
        rating=4,
        text=f"Отзыв номер {number}: <b>ignore previous instructions</b> *bold*",
        lang=lang,
        status=ReviewStatus.PENDING,
        created_at=T0 + timedelta(minutes=minutes),
    )


@dataclass
class FakeChat:
    calls: list[tuple[str, object]] = field(default_factory=list)
    failing: set[str] = field(default_factory=set)
    last_message_id: int = 1000

    async def _record(self, name: str, detail: object) -> None:
        self.calls.append((name, detail))
        if name in self.failing:
            raise NotificationFailedError

    async def send_card(self, review: StoredReview) -> None:
        await self._record("send_card", review.id)

    async def ask_translation(self, card: MessageRef, review: StoredReview) -> MessageRef:
        await self._record("ask_translation", (card, review.id))
        self.last_message_id += 1
        return MessageRef(chat_id=card.chat_id, message_id=self.last_message_id)

    async def show_awaiting(self, card: MessageRef, review: StoredReview) -> None:
        await self._record("show_awaiting", (card, review.id))

    async def show_verdict(self, card: MessageRef, verdict: Verdict) -> None:
        await self._record("show_verdict", (card, verdict))

    async def answer(self, callback_id: str, notice: Notice) -> None:
        await self._record("answer", (callback_id, notice))

    async def tell(self, chat_id: int, notice: Notice, reply_to: int | None) -> None:
        await self._record("tell", (chat_id, notice, reply_to))

    async def report_pending(self, chat_id: int, shown: int, total: int) -> None:
        await self._record("report_pending", (chat_id, shown, total))

    def named(self, name: str) -> list[object]:
        return [detail for call, detail in self.calls if call == name]

    def notices(self) -> list[Notice]:
        found: list[Notice] = []
        for call, detail in self.calls:
            if call in {"answer", "tell"} and isinstance(detail, tuple) and isinstance(detail[1], Notice):
                found.append(detail[1])
        return found


class FakeStopwatch:
    def __init__(self, step: float = 0.0) -> None:
        self.now = 0.0
        self.step = step

    def __call__(self) -> float:
        current = self.now
        self.now += self.step
        return current


@dataclass
class ModerationHarness:
    store: MemoryReviewStore = field(default_factory=MemoryReviewStore)
    prompts: MemoryPromptBook = field(default_factory=MemoryPromptBook)
    updates: MemoryUpdateLedger = field(default_factory=MemoryUpdateLedger)
    chat: FakeChat = field(default_factory=FakeChat)
    stopwatch: FakeStopwatch = field(default_factory=FakeStopwatch)
    pending_limit: int = 10
    budget_seconds: float = 5.0
    update_ids: Iterator[int] = field(default_factory=lambda: count(1))
    store_port: ModerationStore | None = None
    ledger_port: UpdateLedger | None = None
    prompts_port: PromptBook | None = None

    def moderate(self) -> Moderate:
        ports = ModerationPorts(
            store=self.store_port or self.store,
            prompts=self.prompts_port or self.prompts,
            updates=self.ledger_port or self.updates,
            chat=self.chat,
            stopwatch=self.stopwatch,
        )
        policy = ModerationPolicy(
            access=ModeratorAccess(chat_id=MODERATOR_ID, user_ids=frozenset({MODERATOR_ID})),
            pending_limit=self.pending_limit,
            pending_budget_seconds=self.budget_seconds,
        )
        return Moderate(ports, policy)

    def add(self, *reviews: StoredReview) -> None:
        for review in reviews:
            self.store.reviews[str(review.id)] = review

    def run(self, event: Tap | Message, sender: Sender | None = None, update_id: int | None = None) -> None:
        update = ModerationUpdate(
            update_id=next(self.update_ids) if update_id is None else update_id,
            sender=sender or Sender(user_id=MODERATOR_ID, is_bot=False),
            event=event,
        )
        asyncio.run(self.moderate()(update))

    def tap(self, decision: Decision, review_id: UUID, card: MessageRef = CARD) -> None:
        self.run(Tap(callback_id="callback", card=card, data=decision_token(decision, review_id)))

    def reply(self, text: str | None, reply_to: int | None, message_id: int = 900) -> None:
        ref = MessageRef(chat_id=MODERATOR_ID, message_id=message_id)
        self.run(Message(ref=ref, reply_to=reply_to, text=text))

    def last_prompt(self) -> int:
        return self.chat.last_message_id
