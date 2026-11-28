import logging

from neuroctivity.domain.review import StoredReview

logger = logging.getLogger(__name__)


class UnconfiguredModerationNotifier:
    async def review_submitted(self, review: StoredReview) -> None:
        logger.warning("moderation_notify_skipped", extra={"review_id": str(review.id)})
