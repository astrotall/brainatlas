import hashlib
import logging
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID

from neuroctivity.application.errors import DamagedRecordError, Dependency, DependencyUnavailableError
from neuroctivity.application.ports import (
    ApprovedPage,
    MessageRef,
    PendingReviews,
    PromptEntry,
    RecordedVisit,
    VisitCounts,
    VisitOutcome,
)
from neuroctivity.domain.rate_limit import RateWindow, window_index, window_subject
from neuroctivity.domain.review import (
    MAX_NAME_LENGTH,
    MAX_POSITION_MILLISECONDS,
    MAX_RATING,
    MAX_TEXT_LENGTH,
    MILLISECONDS,
    MIN_RATING,
    Language,
    ReviewPosition,
    ReviewStatus,
    StoredReview,
    to_milliseconds,
)
from neuroctivity.domain.visit import VISIT_WINDOW_SECONDS, next_visit_day
from neuroctivity.infrastructure.redis_scripts import (
    ACQUIRE_WINDOWS,
    APPROVE_REVIEW,
    CLAIM_TOKEN,
    COUNT_QUESTION,
    CREATE_REVIEW,
    LIST_APPROVED,
    LIST_APPROVED_AFTER,
    LIST_PENDING,
    READ_HASH,
    READ_QUESTION_COUNT,
    READ_VISIT_STATS,
    RECORD_VISIT,
    REJECT_REVIEW,
    RELEASE_WINDOWS,
    REMEMBER_PROMPT,
    Script,
)

VISITOR_UNIT = 2**32
VISIT_OUTCOMES = {
    1: VisitOutcome.COUNTED,
    0: VisitOutcome.REPEATED,
    -1: VisitOutcome.REQUESTS_EXCEEDED,
    -2: VisitOutcome.VISITORS_EXCEEDED,
}
TRANSLATION_FIELD_PREFIX = "translation_"
STATUS_FIELD = "status"
CREATED_FIELD = "created_at"
NAME_FIELD = "name"
TRANSLATION_FIELDS = tuple(f"{TRANSLATION_FIELD_PREFIX}{lang.value}" for lang in Language)
CONTENT_FIELDS = ("rating", "text", "lang", *TRANSLATION_FIELDS, NAME_FIELD)
MEMBER_FIELDS = (STATUS_FIELD, CREATED_FIELD, *CONTENT_FIELDS)
LEGACY_MEMBER_FIELDS = MEMBER_FIELDS[:-1]
MEMBER_LAYOUTS = {len(layout): layout for layout in (MEMBER_FIELDS, LEGACY_MEMBER_FIELDS)}
MEMBER_SEPARATOR = b"|"
LENGTH_SEPARATOR = b":"
DAMAGED_REVIEW_REASON = "review_record_malformed"
TIE_ALLOWANCE = 32
CONFIRMED = frozenset({1})
CLAIM_ANSWERS = frozenset({0, 1})

logger = logging.getLogger(__name__)


class ScriptRunner(Protocol):
    async def run(self, script: Script, keys: Sequence[str], args: Sequence[str]) -> object: ...


class MalformedRecordError(ValueError):
    pass


@contextmanager
def reading(script: Script) -> Iterator[None]:
    try:
        yield
    except (KeyError, ValueError) as error:
        raise DependencyUnavailableError(Dependency.STORE, script.name, type(error).__name__) from error


def as_text(value: object) -> str:
    if isinstance(value, bytes):
        try:
            return value.decode()
        except UnicodeDecodeError as error:
            raise MalformedRecordError(type(error).__name__) from error
    if isinstance(value, str):
        return value
    message = f"expected a string, got {type(value).__name__}"
    raise MalformedRecordError(message)


def as_bytes(value: object) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode()
    raise MalformedRecordError(type(value).__name__)


def as_int(value: object) -> int:
    if isinstance(value, bool):
        raise MalformedRecordError(type(value).__name__)
    if isinstance(value, int):
        return value
    text = as_text(value)
    if not text.isascii() or not text.lstrip("-").isdigit():
        raise MalformedRecordError(text[:16])
    return int(text)


def as_count(value: object) -> int:
    count = as_int(value)
    if count < 0:
        message = "negative count"
        raise MalformedRecordError(message)
    return count


def as_expected(value: object, expected: frozenset[int]) -> int:
    if type(value) is not int or value not in expected:
        raise MalformedRecordError(type(value).__name__)
    return value


def as_list(value: object) -> list[object]:
    if not isinstance(value, list):
        raise MalformedRecordError(type(value).__name__)
    items: list[object] = list(value)
    return items


def as_fields(value: object) -> dict[str, str]:
    flat = [as_text(item) for item in as_list(value)]
    if len(flat) % 2:
        message = "odd number of hash fields"
        raise MalformedRecordError(message)
    return dict(zip(flat[::2], flat[1::2], strict=True))


def from_milliseconds(milliseconds: int) -> datetime:
    if not 0 <= milliseconds <= MAX_POSITION_MILLISECONDS:
        message = "time outside the stored range"
        raise MalformedRecordError(message)
    return datetime.fromtimestamp(milliseconds / MILLISECONDS, UTC)


def bounded_text(value: str) -> str:
    if not value or len(value) > MAX_TEXT_LENGTH:
        message = "text outside the stored bounds"
        raise MalformedRecordError(message)
    return value


def bounded_rating(value: str) -> int:
    rating = as_int(value)
    if not MIN_RATING <= rating <= MAX_RATING:
        raise MalformedRecordError(str(rating))
    return rating


def bounded_name(value: str) -> str | None:
    if len(value) > MAX_NAME_LENGTH:
        message = "name outside the stored bounds"
        raise MalformedRecordError(message)
    return value or None


def translations(fields: Mapping[str, str]) -> dict[Language, str]:
    return {
        lang: bounded_text(fields[name])
        for lang in Language
        if (name := f"{TRANSLATION_FIELD_PREFIX}{lang.value}") in fields and fields[name]
    }


def parse_review(review_id: str, fields: Mapping[str, str]) -> StoredReview:
    try:
        return StoredReview(
            id=UUID(review_id),
            rating=bounded_rating(fields["rating"]),
            text=bounded_text(fields["text"]),
            lang=Language(fields["lang"]),
            status=ReviewStatus(fields["status"]),
            created_at=from_milliseconds(as_int(fields[CREATED_FIELD])),
            translations=translations(fields),
            name=bounded_name(fields.get(NAME_FIELD, "")),
        )
    except (KeyError, ValueError) as error:
        raise MalformedRecordError(type(error).__name__) from error


def parse_listing(answer: object) -> list[StoredReview]:
    items = as_list(answer)
    reviews: list[StoredReview] = []
    for index in range(0, len(items) - 1, 2):
        try:
            reviews.append(parse_review(as_text(items[index]), as_fields(items[index + 1])))
        except MalformedRecordError as error:
            logger.warning("review_record_skipped", extra={"error": str(error)[:32]})
    return reviews


def member_values(member: bytes) -> list[str]:
    values: list[str] = []
    start = 0
    while True:
        colon = member.find(LENGTH_SEPARATOR, start)
        length = member[start:colon]
        if colon < 0 or not length.isdigit():
            message = "member length"
            raise MalformedRecordError(message)
        end = colon + 1 + int(length)
        values.append(member[colon + 1 : end].decode())
        if end == len(member):
            return values
        if member[end : end + 1] != MEMBER_SEPARATOR:
            message = "member separator"
            raise MalformedRecordError(message)
        start = end + 1


def parse_published_member(member: object) -> StoredReview:
    try:
        review_id, *values = member_values(as_bytes(member))
        layout = MEMBER_LAYOUTS.get(len(values), ())
        return parse_review(review_id, dict(zip(layout, values, strict=True)))
    except ValueError as error:
        raise MalformedRecordError(type(error).__name__) from error


def parse_published(members: Sequence[object]) -> list[StoredReview]:
    reviews: list[StoredReview] = []
    for member in members:
        try:
            reviews.append(parse_published_member(member))
        except MalformedRecordError as error:
            logger.warning("review_record_skipped", extra={"error": str(error)[:32]})
    return reviews


def member_prefix(review_id: UUID) -> str:
    text = str(review_id)
    return f"{len(text)}{LENGTH_SEPARATOR.decode()}{text}"


def as_score(value: object) -> int:
    try:
        score = float(as_text(value))
    except ValueError as error:
        raise MalformedRecordError(type(error).__name__) from error
    if not score.is_integer():
        raise MalformedRecordError(str(score)[:16])
    return int(score)


def member_position(member: object, score: object) -> ReviewPosition:
    length, separator, rest = as_bytes(member).partition(LENGTH_SEPARATOR)
    if not separator or not length.isdigit():
        message = "member id"
        raise MalformedRecordError(message)
    try:
        return ReviewPosition(as_score(score), UUID(rest[: int(length)].decode()))
    except ValueError as error:
        raise MalformedRecordError(type(error).__name__) from error


def parse_page(answer: object) -> ApprovedPage:
    more, *rows = as_list(answer)
    if len(rows) % 2:
        message = "odd number of page rows"
        raise MalformedRecordError(message)
    reviews = parse_published(rows[::2])
    if not as_int(more):
        return ApprovedPage(reviews=reviews, next=None)
    if not rows:
        message = "more rows without a page"
        raise MalformedRecordError(message)
    return ApprovedPage(reviews=reviews, next=member_position(rows[-2], rows[-1]))


class RedisKeys:
    def __init__(self, prefix: str) -> None:
        self._prefix = prefix

    def review(self, review_id: UUID | str = "") -> str:
        return f"{self._prefix}:review:{review_id}"

    def index(self, status: ReviewStatus) -> str:
        return f"{self._prefix}:reviews:{status.value}"

    def published(self) -> str:
        return f"{self._prefix}:reviews:published"

    def window(self, window: RateWindow, client: str, now: datetime) -> str:
        subject = window_subject(window, client)
        return f"{self._prefix}:rl:{window.name}:{subject}:{window_index(now, window.seconds)}"

    def token(self, token: str) -> str:
        return f"{self._prefix}:turnstile:{hashlib.sha256(token.encode()).hexdigest()}"

    def update(self, update_id: int) -> str:
        return f"{self._prefix}:tg:update:{update_id}"

    def prompt(self, prompt: MessageRef) -> str:
        return f"{self._prefix}:tg:prompt:{prompt.chat_id}:{prompt.message_id}"

    def visit_limit(self, client: str, now: datetime) -> str:
        return f"{self._prefix}:rl:visit-hour:{client}:{window_index(now, VISIT_WINDOW_SECONDS)}"

    def visit_meta(self) -> str:
        return f"{self._prefix}:visits:meta"

    def visit_day(self, day: str = "") -> str:
        return f"{self._prefix}:visits:day:{day}"

    def question_total(self) -> str:
        return f"{self._prefix}:questions:total"


def parse_status(answer: object) -> ReviewStatus | None:
    text = as_text(answer)
    return ReviewStatus(text) if text else None


def parse_lookup(review_id: UUID, answer: object) -> StoredReview | ReviewStatus | None:
    try:
        fields = as_fields(answer)
        if not fields:
            return None
        status = ReviewStatus(fields[STATUS_FIELD])
        if status is not ReviewStatus.PENDING:
            return status
        return parse_review(str(review_id), fields)
    except (MalformedRecordError, KeyError, ValueError) as error:
        cause = type(error).__name__
        raise DamagedRecordError(READ_HASH.name, DAMAGED_REVIEW_REASON, cause, review_id) from error


def parse_pending(answer: object) -> PendingReviews:
    items = as_list(answer)
    total, removed = (as_int(item) for item in items[:2])
    if total < 0 or removed < 0:
        message = "negative pending count"
        raise MalformedRecordError(message)
    if removed:
        logger.warning("pending_orphan_removed", extra={"count": removed})
    reviews = [review for review in parse_listing(items[2:]) if review.status is ReviewStatus.PENDING]
    return PendingReviews(reviews=reviews, total=total)


def parse_prompt(answer: object) -> PromptEntry | None:
    fields = as_fields(answer)
    if not fields:
        return None
    card = MessageRef(chat_id=as_int(fields["card_chat"]), message_id=as_int(fields["card_message"]))
    return PromptEntry(review_id=UUID(fields["review"]), card=card)


def parse_visit_counts(answer: object) -> VisitCounts:
    today, total = (as_int(item) for item in as_list(answer))
    if not 0 <= today <= total:
        message = "visit counts out of order"
        raise MalformedRecordError(message)
    return VisitCounts(today=today, total=total)


async def claim_once(runner: ScriptRunner, key: str, ttl_seconds: int) -> bool:
    answer = await runner.run(CLAIM_TOKEN, [key], [str(ttl_seconds)])
    with reading(CLAIM_TOKEN):
        return as_expected(answer, CLAIM_ANSWERS) == 1


class RedisReviewStore:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys, tombstone_seconds: int) -> None:
        self._runner = runner
        self._keys = keys
        self._tombstone_seconds = tombstone_seconds

    async def add_pending(self, review: StoredReview) -> None:
        keys = [self._keys.review(review.id), self._keys.index(review.status)]
        created = str(to_milliseconds(review.created_at))
        args = [
            str(review.rating),
            review.text,
            review.lang.value,
            review.status.value,
            created,
            str(review.id),
            review.name or "",
        ]
        answer = await self._runner.run(CREATE_REVIEW, keys, args)
        with reading(CREATE_REVIEW):
            as_expected(answer, CONFIRMED)

    async def list_approved(self, limit: int, after: ReviewPosition | None = None) -> ApprovedPage:
        keys = [self._keys.published(), self._keys.index(ReviewStatus.APPROVED)]
        rebuild = [self._keys.review(), *MEMBER_FIELDS]
        if after is None:
            script, position = LIST_APPROVED, []
        else:
            script = LIST_APPROVED_AFTER
            position = [str(after.created_ms), member_prefix(after.id), str(TIE_ALLOWANCE)]
        answer = await self._runner.run(script, keys, [str(limit), *position, *rebuild])
        with reading(script):
            return parse_page(answer)

    async def lookup(self, review_id: UUID) -> StoredReview | ReviewStatus | None:
        answer = await self._runner.run(READ_HASH, [self._keys.review(review_id)], [])
        return parse_lookup(review_id, answer)

    async def approve(self, review_id: UUID, lang: Language, translation: str) -> ReviewStatus | None:
        keys = [
            self._keys.review(review_id),
            self._keys.index(ReviewStatus.PENDING),
            self._keys.index(ReviewStatus.APPROVED),
            self._keys.published(),
        ]
        args = [
            str(review_id),
            ReviewStatus.PENDING.value,
            ReviewStatus.APPROVED.value,
            f"{TRANSLATION_FIELD_PREFIX}{lang.value}",
            translation,
            self._keys.review(),
            *MEMBER_FIELDS,
        ]
        answer = await self._runner.run(APPROVE_REVIEW, keys, args)
        with reading(APPROVE_REVIEW):
            return parse_status(answer)

    async def reject(self, review_id: UUID) -> ReviewStatus | None:
        keys = [self._keys.review(review_id), self._keys.index(ReviewStatus.PENDING)]
        args = [
            str(review_id),
            ReviewStatus.PENDING.value,
            ReviewStatus.REJECTED.value,
            str(self._tombstone_seconds),
            *CONTENT_FIELDS,
        ]
        answer = await self._runner.run(REJECT_REVIEW, keys, args)
        with reading(REJECT_REVIEW):
            return parse_status(answer)

    async def list_pending(self, limit: int) -> PendingReviews:
        keys = [self._keys.index(ReviewStatus.PENDING)]
        answer = await self._runner.run(LIST_PENDING, keys, [str(limit), self._keys.review()])
        with reading(LIST_PENDING):
            return parse_pending(answer)


class RedisRateLimiter:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys) -> None:
        self._runner = runner
        self._keys = keys

    async def acquire(self, client: str, windows: Sequence[RateWindow], now: datetime) -> RateWindow | None:
        keys = self._window_keys(client, windows, now)
        args = [str(window.limit) for window in windows] + [str(window.seconds) for window in windows]
        answer = await self._runner.run(ACQUIRE_WINDOWS, keys, args)
        with reading(ACQUIRE_WINDOWS):
            exceeded = as_expected(as_int(answer), frozenset(range(len(windows) + 1)))
        return windows[exceeded - 1] if exceeded else None

    async def release(self, client: str, windows: Sequence[RateWindow], now: datetime) -> None:
        answer = await self._runner.run(RELEASE_WINDOWS, self._window_keys(client, windows, now), [])
        with reading(RELEASE_WINDOWS):
            as_expected(answer, CONFIRMED)

    def _window_keys(self, client: str, windows: Sequence[RateWindow], now: datetime) -> list[str]:
        return [self._keys.window(window, client, now) for window in windows]


class RedisReplayGuard:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys, ttl_seconds: int) -> None:
        self._runner = runner
        self._keys = keys
        self._ttl_seconds = ttl_seconds

    async def claim(self, token: str) -> bool:
        return await claim_once(self._runner, self._keys.token(token), self._ttl_seconds)


class RedisPromptBook:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys, ttl_seconds: int) -> None:
        self._runner = runner
        self._keys = keys
        self._ttl_seconds = ttl_seconds

    async def remember(self, prompt: MessageRef, entry: PromptEntry) -> None:
        args = [
            str(entry.review_id),
            str(entry.card.chat_id),
            str(entry.card.message_id),
            str(self._ttl_seconds),
        ]
        answer = await self._runner.run(REMEMBER_PROMPT, [self._keys.prompt(prompt)], args)
        with reading(REMEMBER_PROMPT):
            as_expected(answer, CONFIRMED)

    async def find(self, prompt: MessageRef) -> PromptEntry | None:
        answer = await self._runner.run(READ_HASH, [self._keys.prompt(prompt)], [])
        with reading(READ_HASH):
            return parse_prompt(answer)


class RedisUpdateLedger:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys, ttl_seconds: int) -> None:
        self._runner = runner
        self._keys = keys
        self._ttl_seconds = ttl_seconds

    async def claim(self, update_id: int) -> bool:
        return await claim_once(self._runner, self._keys.update(update_id), self._ttl_seconds)


class RedisVisitCounter:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys) -> None:
        self._runner = runner
        self._keys = keys

    async def record(self, visit: RecordedVisit) -> VisitOutcome:
        keys = [self._keys.visit_limit(visit.client, visit.now), self._keys.visit_meta()]
        args = [
            visit.day,
            visit.visitor,
            str(visit.limits.requests_per_hour),
            str(visit.limits.visitors_per_hour),
            str(VISIT_WINDOW_SECONDS),
            self._keys.visit_day(),
            next_visit_day(visit.day),
            str(VISITOR_UNIT),
        ]
        answer = await self._runner.run(RECORD_VISIT, keys, args)
        with reading(RECORD_VISIT):
            return VISIT_OUTCOMES[as_int(answer)]

    async def counts(self, day: str) -> VisitCounts:
        answer = await self._runner.run(
            READ_VISIT_STATS, [self._keys.visit_meta()], [day, self._keys.visit_day()]
        )
        with reading(READ_VISIT_STATS):
            return parse_visit_counts(answer)


class RedisQuestionCounter:
    def __init__(self, runner: ScriptRunner, keys: RedisKeys) -> None:
        self._runner = runner
        self._keys = keys

    async def add(self) -> None:
        answer = await self._runner.run(COUNT_QUESTION, [self._keys.question_total()], [])
        with reading(COUNT_QUESTION):
            as_count(answer)

    async def total(self) -> int:
        answer = await self._runner.run(READ_QUESTION_COUNT, [self._keys.question_total()], [])
        with reading(READ_QUESTION_COUNT):
            return as_count(answer)
