import logging

from neuroctivity.application.errors import HumanCheckFailedError
from neuroctivity.application.ports import HumanCheck, ReplayGuard

logger = logging.getLogger(__name__)


async def verify_human(human_check: HumanCheck, replay_guard: ReplayGuard | None, token: str) -> None:
    await human_check.verify(token)
    if replay_guard is not None and not await replay_guard.claim(token):
        logger.info("turnstile_token_reused")
        raise HumanCheckFailedError
