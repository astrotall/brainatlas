import logging
from dataclasses import dataclass
from datetime import datetime

from neuroctivity.application.errors import (
    Dependency,
    DependencyUnavailableError,
    NotificationFailedError,
    RateLimitedError,
)
from neuroctivity.application.human_check import verify_human
from neuroctivity.application.ports import (
    Clock,
    HumanCheck,
    QuestionCounter,
    QuestionSender,
    RateLimiter,
    ReplayGuard,
)
from neuroctivity.domain.question import Question, new_question
from neuroctivity.domain.rate_limit import RateWindow, WindowScope, seconds_until_window_end

SEND_QUESTION = "send_question"
EVERYONE = WindowScope.GLOBAL.value

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class QuestionGuards:
    human_check: HumanCheck
    replay_guard: ReplayGuard | None
    rate_limiter: RateLimiter
    window: RateWindow


@dataclass(frozen=True, slots=True)
class QuestionEffects:
    sender: QuestionSender
    counter: QuestionCounter
    clock: Clock


class SubmitQuestion:
    def __init__(self, guards: QuestionGuards, effects: QuestionEffects) -> None:
        self._guards = guards
        self._effects = effects

    async def __call__(self, text: str, name: str | None, token: str, contact: str | None = None) -> None:
        question = new_question(text, name, contact)
        await verify_human(self._guards.human_check, self._guards.replay_guard, token)
        now = self._effects.clock()
        await self._reserve_slot(now)
        await self._deliver(question, now)
        await self._count()

    async def _reserve_slot(self, now: datetime) -> None:
        window = self._guards.window
        exceeded = await self._guards.rate_limiter.acquire(EVERYONE, (window,), now)
        if exceeded is not None:
            logger.warning("question_rate_limited", extra={"window": exceeded.name})
            raise RateLimitedError(seconds_until_window_end(now, exceeded.seconds))

    async def _deliver(self, question: Question, now: datetime) -> None:
        try:
            await self._effects.sender.send_question(question)
        except NotificationFailedError:
            await self._release_slot(now)
            raise DependencyUnavailableError(Dependency.TELEGRAM, SEND_QUESTION) from None

    async def _release_slot(self, now: datetime) -> None:
        try:
            await self._guards.rate_limiter.release(EVERYONE, (self._guards.window,), now)
        except DependencyUnavailableError as error:
            logger.warning("question_slot_not_released", extra=error.log_fields)

    async def _count(self) -> None:
        try:
            await self._effects.counter.add()
        except DependencyUnavailableError as error:
            logger.warning("question_not_counted", extra=error.log_fields)


class ReadQuestionStats:
    def __init__(self, counter: QuestionCounter) -> None:
        self._counter = counter

    async def __call__(self) -> int:
        return await self._counter.total()
