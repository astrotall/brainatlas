import logging
from dataclasses import dataclass

from neuroctivity.application.errors import RateLimitedError, StoreUnreachableError
from neuroctivity.application.ports import Clock, RecordedVisit, VisitCounter, VisitCounts, VisitOutcome
from neuroctivity.domain.client import client_key
from neuroctivity.domain.rate_limit import seconds_until_window_end
from neuroctivity.domain.visit import (
    VISIT_WINDOW_SECONDS,
    SkipReason,
    VisitLimits,
    VisitRequest,
    daily_salt,
    screen_visit,
    visit_day,
    visitor_hash,
)

logger = logging.getLogger(__name__)

LIMITED_OUTCOMES = frozenset({VisitOutcome.REQUESTS_EXCEEDED, VisitOutcome.VISITORS_EXCEEDED})


@dataclass(frozen=True, slots=True)
class VisitPolicy:
    limits: VisitLimits
    client_secret: bytes


class RecordVisit:
    def __init__(self, counter: VisitCounter, policy: VisitPolicy, clock: Clock) -> None:
        self._counter = counter
        self._policy = policy
        self._clock = clock

    async def __call__(self, request: VisitRequest) -> VisitOutcome | SkipReason:
        screened = screen_visit(request.user_agent, request.fetch_site)
        if isinstance(screened, SkipReason):
            logger.info("visit_skipped", extra={"reason": screened.value})
            return screened
        now = self._clock()
        day = visit_day(now)
        secret = self._policy.client_secret
        visit = RecordedVisit(
            day=day,
            visitor=visitor_hash(request.client_address, screened, daily_salt(secret, day)),
            client=client_key(request.client_address, secret),
            now=now,
            limits=self._policy.limits,
        )
        try:
            outcome = await self._counter.record(visit)
        except StoreUnreachableError as error:
            logger.warning("visit_not_recorded", extra=error.log_fields)
            return VisitOutcome.NOT_RECORDED
        if outcome in LIMITED_OUTCOMES:
            logger.info("visit_rate_limited", extra={"limit": outcome.value})
            raise RateLimitedError(seconds_until_window_end(now, VISIT_WINDOW_SECONDS))
        return outcome


class ReadVisitStats:
    def __init__(self, counter: VisitCounter, clock: Clock) -> None:
        self._counter = counter
        self._clock = clock

    async def __call__(self) -> VisitCounts:
        return await self._counter.counts(visit_day(self._clock()))
