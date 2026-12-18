import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from uuid import UUID

from neuroctivity.application.ports import (
    ApprovedPage,
    Clock,
    MessageRef,
    PendingReviews,
    PromptEntry,
    RecordedVisit,
    VisitCounts,
    VisitOutcome,
)
from neuroctivity.domain.rate_limit import RateWindow, window_index, window_subject
from neuroctivity.domain.review import Language, ReviewPosition, ReviewStatus, StoredReview, position_of
from neuroctivity.domain.visit import VISIT_WINDOW_SECONDS, next_visit_day


class MemoryReviewStore:
    def __init__(self) -> None:
        self.reviews: dict[str, StoredReview] = {}
        self.tombstones: set[str] = set()

    async def add_pending(self, review: StoredReview) -> None:
        self.reviews[str(review.id)] = review

    async def list_approved(self, limit: int, after: ReviewPosition | None = None) -> ApprovedPage:
        approved = [review for review in self.reviews.values() if review.status is ReviewStatus.APPROVED]
        newest_first = sorted(approved, key=position_of, reverse=True)
        following = [review for review in newest_first if after is None or position_of(review) < after]
        page = following[:limit]
        more = len(following) > len(page)
        return ApprovedPage(reviews=page, next=position_of(page[-1]) if more else None)

    async def lookup(self, review_id: UUID) -> StoredReview | ReviewStatus | None:
        review = self.reviews.get(str(review_id))
        if review is None:
            return ReviewStatus.REJECTED if str(review_id) in self.tombstones else None
        return review if review.status is ReviewStatus.PENDING else review.status

    async def approve(self, review_id: UUID, lang: Language, translation: str) -> ReviewStatus | None:
        found = await self.lookup(review_id)
        if not isinstance(found, StoredReview):
            return found
        approved = replace(found, status=ReviewStatus.APPROVED, translations={lang: translation})
        self.reviews[str(review_id)] = approved
        return ReviewStatus.PENDING

    async def reject(self, review_id: UUID) -> ReviewStatus | None:
        found = await self.lookup(review_id)
        if not isinstance(found, StoredReview):
            return found
        del self.reviews[str(review_id)]
        self.tombstones.add(str(review_id))
        return ReviewStatus.PENDING

    async def list_pending(self, limit: int) -> PendingReviews:
        pending = [review for review in self.reviews.values() if review.status is ReviewStatus.PENDING]
        oldest = sorted(pending, key=lambda review: review.created_at)
        return PendingReviews(reviews=oldest[:limit], total=len(oldest))


class MemoryPromptBook:
    def __init__(self) -> None:
        self.prompts: dict[MessageRef, PromptEntry] = {}

    async def remember(self, prompt: MessageRef, entry: PromptEntry) -> None:
        self.prompts[prompt] = entry

    async def find(self, prompt: MessageRef) -> PromptEntry | None:
        return self.prompts.get(prompt)


class MemoryUpdateLedger:
    def __init__(self) -> None:
        self.claimed: set[int] = set()

    async def claim(self, update_id: int) -> bool:
        if update_id in self.claimed:
            return False
        self.claimed.add(update_id)
        return True


class MemoryRateLimiter:
    def __init__(self) -> None:
        self.counters: dict[str, int] = {}

    async def acquire(self, client: str, windows: Sequence[RateWindow], now: datetime) -> RateWindow | None:
        keys = self._window_keys(client, windows, now)
        for window, key in zip(windows, keys, strict=True):
            if self.counters.get(key, 0) >= window.limit:
                return window
        for key in keys:
            self.counters[key] = self.counters.get(key, 0) + 1
        return None

    async def release(self, client: str, windows: Sequence[RateWindow], now: datetime) -> None:
        for key in self._window_keys(client, windows, now):
            self.counters[key] = max(0, self.counters.get(key, 0) - 1)

    @staticmethod
    def _window_keys(client: str, windows: Sequence[RateWindow], now: datetime) -> list[str]:
        return [
            f"{window.name}:{window_subject(window, client)}:{window_index(now, window.seconds)}"
            for window in windows
        ]


class MemoryReplayGuard:
    def __init__(self, clock: Clock, ttl_seconds: int) -> None:
        self._clock = clock
        self._ttl = timedelta(seconds=ttl_seconds)
        self.claims: dict[str, datetime] = {}

    async def claim(self, token: str) -> bool:
        now = self._clock()
        self.claims = {digest: expiry for digest, expiry in self.claims.items() if expiry > now}
        digest = hashlib.sha256(token.encode()).hexdigest()
        if digest in self.claims:
            return False
        self.claims[digest] = now + self._ttl
        return True


@dataclass
class AddressWindow:
    requests: int = 0
    visitors: int = 0


class MemoryVisitCounter:
    def __init__(self) -> None:
        self.days: dict[str, set[str]] = {}
        self.open_day: str | None = None
        self.closed = 0
        self.windows: dict[tuple[str, int], AddressWindow] = {}

    async def record(self, visit: RecordedVisit) -> VisitOutcome:
        key = (visit.client, window_index(visit.now, VISIT_WINDOW_SECONDS))
        window = self.windows.setdefault(key, AddressWindow())
        window.requests += 1
        if window.requests > visit.limits.requests_per_hour:
            return VisitOutcome.REQUESTS_EXCEEDED
        if window.visitors >= visit.limits.visitors_per_hour:
            return VisitOutcome.VISITORS_EXCEEDED
        late = self.open_day is not None and visit.day < self.open_day <= next_visit_day(visit.day)
        day = self.open_day if late and self.open_day is not None else visit.day
        if self.open_day != day:
            if self.open_day is not None:
                self.closed += len(self.days.pop(self.open_day, set()))
            self.open_day = day
        visitors = self.days.setdefault(day, set())
        if visit.visitor in visitors:
            return VisitOutcome.REPEATED
        visitors.add(visit.visitor)
        window.visitors += 1
        return VisitOutcome.COUNTED

    async def counts(self, day: str) -> VisitCounts:
        if self.open_day is None:
            return VisitCounts(today=0, total=0)
        count = len(self.days.get(self.open_day, set()))
        return VisitCounts(today=count if self.open_day >= day else 0, total=self.closed + count)


class MemoryQuestionCounter:
    def __init__(self) -> None:
        self.delivered = 0

    async def add(self) -> None:
        self.delivered += 1

    async def total(self) -> int:
        return self.delivered
