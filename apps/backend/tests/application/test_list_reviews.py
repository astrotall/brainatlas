import asyncio
from datetime import timedelta
from uuid import UUID

import pytest

from neuroctivity.application.ports import ApprovedPage
from neuroctivity.application.reviews import ListReviews
from neuroctivity.domain.review import (
    REVIEW_PAGE_SIZE,
    Language,
    ReviewPosition,
    ReviewStatus,
    StoredReview,
    position_of,
)
from neuroctivity.infrastructure.memory import MemoryReviewStore
from tests.fakes import T0


def review(number: int, status: ReviewStatus, minutes: int) -> StoredReview:
    return StoredReview(
        id=UUID(int=number),
        rating=5,
        text=f"Review number {number}.",
        lang=Language.RU,
        status=status,
        created_at=T0 + timedelta(minutes=minutes),
        translations={Language.EN: f"Translated {number}."},
    )


def store_with(*reviews: StoredReview) -> MemoryReviewStore:
    store = MemoryReviewStore()
    store.reviews = {str(item.id): item for item in reviews}
    return store


def test_lists_approved_reviews_only_newest_first_in_the_requested_language() -> None:
    store = store_with(
        review(1, ReviewStatus.APPROVED, 1),
        review(2, ReviewStatus.PENDING, 2),
        review(3, ReviewStatus.REJECTED, 3),
        review(4, ReviewStatus.APPROVED, 4),
    )

    page = asyncio.run(ListReviews(store)(Language.EN))

    assert [(item.id.int, item.text, item.translated) for item in page.reviews] == [
        (4, "Translated 4.", True),
        (1, "Translated 1.", True),
    ]
    assert page.next is None


class RecordingStore(MemoryReviewStore):
    def __init__(self) -> None:
        super().__init__()
        self.requests: list[tuple[int, ReviewPosition | None]] = []

    async def list_approved(self, limit: int, after: ReviewPosition | None = None) -> ApprovedPage:
        self.requests.append((limit, after))
        return await super().list_approved(limit, after)


def sixty_approved() -> RecordingStore:
    store = RecordingStore()
    store.reviews = {
        str(item.id): item
        for item in (review(number, ReviewStatus.APPROVED, number) for number in range(1, 61))
    }
    return store


@pytest.mark.parametrize("lang", list(Language))
def test_the_first_page_is_the_six_newest_and_points_at_its_last_review(lang: Language) -> None:
    store = sixty_approved()

    page = asyncio.run(ListReviews(store)(lang))

    assert [item.id.int for item in page.reviews] == list(range(60, 54, -1))
    assert page.next == position_of(review(55, ReviewStatus.APPROVED, 55))
    assert store.requests == [(REVIEW_PAGE_SIZE, None)]


def test_a_later_page_starts_strictly_after_the_given_position() -> None:
    store = sixty_approved()
    after = position_of(review(55, ReviewStatus.APPROVED, 55))

    page = asyncio.run(ListReviews(store)(Language.RU, after))

    assert [item.id.int for item in page.reviews] == list(range(54, 48, -1))
    assert store.requests == [(REVIEW_PAGE_SIZE, after)]


def test_returns_fewer_and_no_next_page_when_fewer_are_approved() -> None:
    store = store_with(*(review(number, ReviewStatus.APPROVED, number) for number in range(1, 6)))

    page = asyncio.run(ListReviews(store)(Language.RU))

    assert [item.id.int for item in page.reviews] == list(range(5, 0, -1))
    assert page.next is None


class LeakyStore(MemoryReviewStore):
    async def list_approved(self, limit: int, after: ReviewPosition | None = None) -> ApprovedPage:
        del limit, after
        leaked = [review(1, ReviewStatus.PENDING, 1), review(2, ReviewStatus.APPROVED, 2)]
        return ApprovedPage(reviews=leaked, next=position_of(leaked[0]))


def test_drops_a_pending_review_but_keeps_the_store_position() -> None:
    page = asyncio.run(ListReviews(LeakyStore())(Language.RU))

    assert [item.id.int for item in page.reviews] == [2]
    assert page.next == position_of(review(1, ReviewStatus.PENDING, 1))
