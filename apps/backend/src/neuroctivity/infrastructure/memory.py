import hashlib
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

from neuroctivity.application.ports import Clock, MessageRef, PendingReviews, PromptEntry
from neuroctivity.domain.rate_limit import RateWindow, window_index, window_subject
from neuroctivity.domain.review import Language, ReviewStatus, StoredReview


class MemoryReviewStore:
    def __init__(self) -> None:
        self.reviews: dict[str, StoredReview] = {}
        self.tombstones: set[str] = set()

    async def add_pending(self, review: StoredReview) -> None:
        self.reviews[str(review.id)] = review

    async def list_approved(self, limit: int) -> list[StoredReview]:
        approved = [review for review in self.reviews.values() if review.status is ReviewStatus.APPROVED]
        return sorted(approved, key=lambda review: review.created_at, reverse=True)[:limit]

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
        keys = [
            f"{window.name}:{window_subject(window, client)}:{window_index(now, window.seconds)}"
            for window in windows
        ]
        for window, key in zip(windows, keys, strict=True):
            if self.counters.get(key, 0) >= window.limit:
                return window
        for key in keys:
            self.counters[key] = self.counters.get(key, 0) + 1
        return None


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
