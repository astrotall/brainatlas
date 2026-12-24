import logging
from collections.abc import Sequence
from dataclasses import dataclass
from hmac import compare_digest

import httpx

from neuroctivity.application.moderation import (
    Moderate,
    ModerationPolicy,
    ModerationPorts,
    ModeratorAccess,
)
from neuroctivity.application.ports import (
    HumanCheck,
    ModerationNotifier,
    ModerationStore,
    PromptBook,
    QuestionCounter,
    QuestionSender,
    RateLimiter,
    ReplayGuard,
    ReviewStore,
    UpdateLedger,
    VisitCounter,
)
from neuroctivity.application.questions import (
    QuestionEffects,
    QuestionGuards,
    ReadQuestionStats,
    SubmitQuestion,
)
from neuroctivity.application.reviews import ListReviews, SubmissionEffects, SubmissionGuards, SubmitReview
from neuroctivity.application.visits import ReadVisitStats, RecordVisit, VisitPolicy
from neuroctivity.config import ClientIpSource, Settings, StorageBackend
from neuroctivity.domain.rate_limit import ReviewLimits, question_window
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
from neuroctivity.infrastructure.notifier import UnconfiguredModerationNotifier
from neuroctivity.infrastructure.redis_store import (
    RedisKeys,
    RedisPromptBook,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
    RedisReviewStore,
    RedisUpdateLedger,
    RedisVisitCounter,
)
from neuroctivity.infrastructure.system import monotonic_seconds, new_review_id, utc_now
from neuroctivity.infrastructure.telegram import TelegramBotApi, TelegramModeratorChat, quiet_http_client_logs
from neuroctivity.infrastructure.turnstile import TEST_SECRET_KEYS, TurnstileVerifier
from neuroctivity.infrastructure.upstash import BoundedScriptRunner, UpstashEvaluate
from neuroctivity.transport.questions import QuestionEndpoints
from neuroctivity.transport.review_cursor import ReviewCursors
from neuroctivity.transport.reviews import (
    ClientAddressReader,
    ReviewEndpoints,
    ReviewListing,
    peer_client_address,
    vercel_client_address,
)
from neuroctivity.transport.telegram import TelegramEndpoints
from neuroctivity.transport.visits import VisitEndpoints

REDIS_TIMEOUT_SECONDS = 2.0
TURNSTILE_TIMEOUT_SECONDS = 3.0
TELEGRAM_TIMEOUT_SECONDS = 3.0
TOKEN_TTL_SECONDS = 300
UPDATE_TTL_SECONDS = 24 * 60 * 60
PROMPT_TTL_SECONDS = 7 * 24 * 60 * 60
TOMBSTONE_TTL_SECONDS = 30 * 24 * 60 * 60
PENDING_RESEND_LIMIT = 10
PENDING_BUDGET_SECONDS = 5.0

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Storage:
    store: ReviewStore
    moderation: ModerationStore
    rate_limiter: RateLimiter
    replay_guard: ReplayGuard
    prompts: PromptBook
    updates: UpdateLedger
    visits: VisitCounter
    questions: QuestionCounter


@dataclass(frozen=True, slots=True)
class Endpoints:
    reviews: ReviewEndpoints
    telegram: TelegramEndpoints
    visits: VisitEndpoints
    questions: QuestionEndpoints


def report_missing(variables: Sequence[str]) -> None:
    logger.warning("review_configuration_missing", extra={"variables": sorted(variables)})


def missing_storage_settings(settings: Settings) -> list[str]:
    if settings.storage_backend is StorageBackend.MEMORY:
        return ["STORAGE_BACKEND=memory is not allowed on Vercel"] if settings.vercel else []
    required = {
        "UPSTASH_REDIS_REST_URL": settings.upstash_redis_rest_url,
        "UPSTASH_REDIS_REST_TOKEN": settings.upstash_redis_rest_token,
        "REDIS_KEY_PREFIX": settings.redis_key_prefix,
    }
    return [name for name, value in required.items() if value is None]


def missing_turnstile_settings(settings: Settings) -> list[str]:
    secret = settings.turnstile_secret_key
    missing = ["TURNSTILE_SECRET_KEY"] if secret is None else []
    if settings.is_production and secret is not None and secret.get_secret_value() in TEST_SECRET_KEYS:
        missing.append("TURNSTILE_SECRET_KEY (a test key is refused in production)")
    if settings.is_production and not settings.turnstile_replay_guard:
        missing.append("TURNSTILE_REPLAY_GUARD=false is refused in production")
    return missing


def missing_visit_settings(settings: Settings) -> list[str]:
    return [] if settings.client_hash_secret is not None else ["CLIENT_HASH_SECRET"]


def missing_submission_settings(settings: Settings) -> list[str]:
    return [*missing_turnstile_settings(settings), *missing_visit_settings(settings)]


def missing_listing_settings(settings: Settings) -> list[str]:
    secret = settings.review_cursor_secret
    if secret is None:
        return ["REVIEW_CURSOR_SECRET"]
    client_secret = settings.client_hash_secret
    if client_secret is None:
        return []
    cursor_secrets = {
        "REVIEW_CURSOR_SECRET": secret,
        "REVIEW_CURSOR_PREVIOUS_SECRET": settings.review_cursor_previous_secret,
    }
    return [
        f"{name} (must differ from CLIENT_HASH_SECRET)"
        for name, value in cursor_secrets.items()
        if value is not None
        and compare_digest(value.get_secret_value().encode(), client_secret.get_secret_value().encode())
    ]


def missing_chat_settings(settings: Settings) -> list[str]:
    required = {
        "TELEGRAM_BOT_TOKEN": settings.telegram_bot_token,
        "TELEGRAM_MODERATION_CHAT_ID": settings.telegram_moderation_chat_id,
    }
    return [name for name, value in required.items() if value is None]


def missing_telegram_settings(settings: Settings) -> list[str]:
    required = {
        "TELEGRAM_WEBHOOK_SECRET": settings.telegram_webhook_secret,
        "TELEGRAM_MODERATOR_IDS": settings.telegram_moderator_ids or None,
    }
    missing = [name for name, value in required.items() if value is None]
    return [*missing_chat_settings(settings), *missing]


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend is StorageBackend.MEMORY:
        store = MemoryReviewStore()
        return Storage(
            store=store,
            moderation=store,
            rate_limiter=MemoryRateLimiter(),
            replay_guard=MemoryReplayGuard(utc_now, TOKEN_TTL_SECONDS),
            prompts=MemoryPromptBook(),
            updates=MemoryUpdateLedger(),
            visits=MemoryVisitCounter(),
            questions=MemoryQuestionCounter(),
        )
    url, token, prefix = (
        settings.upstash_redis_rest_url,
        settings.upstash_redis_rest_token,
        settings.redis_key_prefix,
    )
    if url is None or token is None or prefix is None:
        raise ValueError(", ".join(missing_storage_settings(settings)))
    runner = BoundedScriptRunner(UpstashEvaluate(url, token.get_secret_value()), REDIS_TIMEOUT_SECONDS)
    keys = RedisKeys(prefix)
    redis_store = RedisReviewStore(runner, keys, TOMBSTONE_TTL_SECONDS)
    return Storage(
        store=redis_store,
        moderation=redis_store,
        rate_limiter=RedisRateLimiter(runner, keys),
        replay_guard=RedisReplayGuard(runner, keys, TOKEN_TTL_SECONDS),
        prompts=RedisPromptBook(runner, keys, PROMPT_TTL_SECONDS),
        updates=RedisUpdateLedger(runner, keys, UPDATE_TTL_SECONDS),
        visits=RedisVisitCounter(runner, keys),
        questions=RedisQuestionCounter(runner, keys),
    )


def build_telegram_chat(settings: Settings) -> TelegramModeratorChat | None:
    token, chat_id = settings.telegram_bot_token, settings.telegram_moderation_chat_id
    if token is None or chat_id is None:
        return None
    quiet_http_client_logs()
    api = TelegramBotApi(httpx.AsyncClient(timeout=TELEGRAM_TIMEOUT_SECONDS), token.get_secret_value())
    return TelegramModeratorChat(api, chat_id)


def build_human_check(settings: Settings) -> HumanCheck | None:
    secret = settings.turnstile_secret_key
    if missing_turnstile_settings(settings) or secret is None:
        return None
    return TurnstileVerifier(
        httpx.AsyncClient(timeout=TURNSTILE_TIMEOUT_SECONDS),
        secret.get_secret_value(),
        settings.turnstile_hostnames,
    )


def replay_guard_for(settings: Settings, storage: Storage) -> ReplayGuard | None:
    return storage.replay_guard if settings.turnstile_replay_guard else None


def build_submit(
    settings: Settings, storage: Storage, notifier: ModerationNotifier, human_check: HumanCheck | None
) -> SubmitReview | None:
    hash_secret = settings.client_hash_secret
    if human_check is None or hash_secret is None:
        return None
    limits = ReviewLimits(
        per_hour=settings.review_limit_per_hour,
        per_day=settings.review_limit_per_day,
        global_per_day=settings.review_global_limit_per_day,
    )
    guards = SubmissionGuards(
        human_check=human_check,
        replay_guard=replay_guard_for(settings, storage),
        rate_limiter=storage.rate_limiter,
        limits=limits,
        client_secret=hash_secret.get_secret_value().encode(),
    )
    effects = SubmissionEffects(store=storage.store, notifier=notifier, clock=utc_now, new_id=new_review_id)
    return SubmitReview(guards, effects)


def build_listing(settings: Settings, store: ReviewStore) -> ReviewListing:
    secret, previous = settings.review_cursor_secret, settings.review_cursor_previous_secret
    if secret is None:
        raise ValueError(", ".join(missing_listing_settings(settings)))
    cursors = ReviewCursors(
        secret.get_secret_value().encode(),
        None if previous is None else previous.get_secret_value().encode(),
    )
    return ReviewListing(read=ListReviews(store), cursors=cursors)


def build_telegram(settings: Settings, storage: Storage, chat: TelegramModeratorChat) -> TelegramEndpoints:
    secret, chat_id = settings.telegram_webhook_secret, settings.telegram_moderation_chat_id
    if secret is None or chat_id is None:
        raise ValueError(", ".join(missing_telegram_settings(settings)))
    ports = ModerationPorts(
        store=storage.moderation,
        prompts=storage.prompts,
        updates=storage.updates,
        chat=chat,
        stopwatch=monotonic_seconds,
    )
    policy = ModerationPolicy(
        access=ModeratorAccess(chat_id=chat_id, user_ids=frozenset(settings.telegram_moderator_ids)),
        pending_limit=PENDING_RESEND_LIMIT,
        pending_budget_seconds=PENDING_BUDGET_SECONDS,
    )
    return TelegramEndpoints(moderate=Moderate(ports, policy), secret=secret.get_secret_value().encode())


def client_address_reader(settings: Settings) -> ClientAddressReader:
    return peer_client_address if settings.client_ip_source is ClientIpSource.PEER else vercel_client_address


def disabled_review_endpoints(settings: Settings) -> ReviewEndpoints:
    return ReviewEndpoints(listing=None, submit=None, read_client_address=client_address_reader(settings))


def build_visits(settings: Settings, storage: Storage | None) -> VisitEndpoints:
    reader = client_address_reader(settings)
    missing = [
        *(missing_storage_settings(settings) if storage is None else []),
        *missing_visit_settings(settings),
    ]
    if missing:
        logger.warning("visit_configuration_missing", extra={"variables": sorted(missing)})
    if storage is None:
        return VisitEndpoints(record=None, stats=None, read_client_address=reader)
    secret = settings.client_hash_secret
    limits = VisitLimits(
        requests_per_hour=settings.visit_request_limit_per_hour,
        visitors_per_hour=settings.visit_visitor_limit_per_hour,
    )
    record = (
        None
        if secret is None
        else RecordVisit(storage.visits, VisitPolicy(limits, secret.get_secret_value().encode()), utc_now)
    )
    return VisitEndpoints(
        record=record,
        stats=ReadVisitStats(storage.visits, utc_now),
        read_client_address=reader,
        total_offset=settings.visits_total_offset,
    )


def build_questions(
    settings: Settings, storage: Storage, human_check: HumanCheck | None, sender: QuestionSender | None
) -> QuestionEndpoints:
    stats = ReadQuestionStats(storage.questions)
    if human_check is None or sender is None:
        return QuestionEndpoints(submit=None, stats=stats)
    guards = QuestionGuards(
        human_check=human_check,
        replay_guard=replay_guard_for(settings, storage),
        rate_limiter=storage.rate_limiter,
        window=question_window(settings.question_global_limit_per_hour),
    )
    effects = QuestionEffects(sender=sender, counter=storage.questions, clock=utc_now)
    return QuestionEndpoints(submit=SubmitQuestion(guards, effects), stats=stats)


def report_missing_question_settings(settings: Settings) -> None:
    missing = [
        *missing_storage_settings(settings),
        *missing_turnstile_settings(settings),
        *missing_chat_settings(settings),
    ]
    if missing:
        logger.warning("question_configuration_missing", extra={"variables": sorted(missing)})


def build_endpoints(settings: Settings) -> Endpoints:
    report_missing_question_settings(settings)
    disabled = disabled_review_endpoints(settings)
    missing_telegram = missing_telegram_settings(settings)
    if missing_telegram:
        logger.warning("moderation_notifier_unconfigured", extra={"variables": sorted(missing_telegram)})
    missing_storage = missing_storage_settings(settings)
    if missing_storage:
        report_missing(
            [*missing_storage, *missing_submission_settings(settings), *missing_listing_settings(settings)]
        )
        return Endpoints(
            reviews=disabled,
            telegram=TelegramEndpoints(moderate=None),
            visits=build_visits(settings, None),
            questions=QuestionEndpoints(submit=None, stats=None),
        )
    storage = build_storage(settings)
    chat = build_telegram_chat(settings)
    moderator_chat = None if missing_telegram else chat
    telegram = (
        TelegramEndpoints(moderate=None)
        if moderator_chat is None
        else build_telegram(settings, storage, moderator_chat)
    )
    human_check = build_human_check(settings)
    missing_submission = missing_submission_settings(settings)
    if missing_submission:
        report_missing(missing_submission)
    submit = build_submit(settings, storage, moderator_chat or UnconfiguredModerationNotifier(), human_check)
    missing_listing = missing_listing_settings(settings)
    if missing_listing:
        report_missing(missing_listing)
    listing = None if missing_listing else build_listing(settings, storage.store)
    reviews = ReviewEndpoints(
        listing=listing, submit=submit, read_client_address=disabled.read_client_address
    )
    return Endpoints(
        reviews=reviews,
        telegram=telegram,
        visits=build_visits(settings, storage),
        questions=build_questions(settings, storage, human_check, chat),
    )
