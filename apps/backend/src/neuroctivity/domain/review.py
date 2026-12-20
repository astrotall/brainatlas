import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from neuroctivity.domain.links import contains_link

MIN_RATING = 1
MAX_RATING = 5
MIN_TEXT_LENGTH = 10
MAX_TEXT_LENGTH = 1000
MIN_TRANSLATION_LENGTH = 2
MAX_NAME_LENGTH = 50
REVIEW_PAGE_SIZE = 6
MILLISECONDS = 1000
MAX_POSITION_MILLISECONDS = 2**48 - 1

ZERO_WIDTH_JOINER = chr(0x200D)
BLANK_LOOKALIKES = frozenset(chr(code) for code in (0x115F, 0x1160, 0x3164, 0xFFA0, 0x2800))
KEPT_CONTROLS = frozenset({"\n"})
SPACE_CONTROLS = frozenset({"\t", "\v", "\f"})
LINE_BREAKS = ("\r\n", "\r", chr(0x2028), chr(0x2029), chr(0x85))
REMOVED_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co"})
NONCHARACTER_SUFFIX = 0xFFFE
REMOVED_CODE_POINT_RANGES = (
    (0x2065, 0x2065),
    (0xFDD0, 0xFDEF),
    (0xFFF0, 0xFFF8),
    (0xE0000, 0xE00FF),
    (0xE01F0, 0xE0FFF),
)
COMBINING_CATEGORIES = frozenset({"Mn", "Me"})
MAX_COMBINING_RUN = 4
MAX_BLANK_LINES = 1
STRAY_JOINER = re.compile(
    rf"(?<![^\s{ZERO_WIDTH_JOINER}]){ZERO_WIDTH_JOINER}|{ZERO_WIDTH_JOINER}(?![^\s{ZERO_WIDTH_JOINER}])"
)
BLANK_LINES = re.compile(rf"\n[^\S\n]*(?:\n[^\S\n]*){{{MAX_BLANK_LINES + 1},}}")


class Language(StrEnum):
    RU = "ru"
    EN = "en"


class ReviewStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ReviewField(StrEnum):
    RATING = "rating"
    TEXT = "text"
    NAME = "name"
    CONTACT = "contact"


class RuleViolation(StrEnum):
    INVALID = "invalid"
    TOO_SHORT = "too_short"
    TOO_LONG = "too_long"
    LINKS_NOT_ALLOWED = "links_not_allowed"
    REQUIRED = "required"


class ReviewRuleError(ValueError):
    def __init__(self, review_field: ReviewField, violation: RuleViolation) -> None:
        super().__init__(f"{review_field}: {violation}")
        self.field = review_field
        self.violation = violation


def is_unusable_code_point(character: str) -> bool:
    code = ord(character)
    return code & NONCHARACTER_SUFFIX == NONCHARACTER_SUFFIX or any(
        first <= code <= last for first, last in REMOVED_CODE_POINT_RANGES
    )


def visible_character(character: str) -> str:
    if character in KEPT_CONTROLS or character == ZERO_WIDTH_JOINER:
        return character
    if character in SPACE_CONTROLS:
        return " "
    if (
        character in BLANK_LOOKALIKES
        or unicodedata.category(character) in REMOVED_CATEGORIES
        or is_unusable_code_point(character)
    ):
        return ""
    return character


def is_visible_base(character: str) -> bool:
    return (
        not character.isspace()
        and character != ZERO_WIDTH_JOINER
        and unicodedata.category(character) not in COMBINING_CATEGORIES
    )


def from_first_visible_base(text: str) -> str:
    return next((text[index:] for index, character in enumerate(text) if is_visible_base(character)), "")


def unify_line_breaks(text: str) -> str:
    for line_break in LINE_BREAKS:
        text = text.replace(line_break, "\n")
    return text


def limit_combining_marks(text: str) -> str:
    kept: list[str] = []
    run = 0
    for character in text:
        run = run + 1 if unicodedata.category(character) in COMBINING_CATEGORIES else 0
        if run <= MAX_COMBINING_RUN:
            kept.append(character)
    return "".join(kept)


def normalize_review_text(text: str) -> str:
    unified = unify_line_breaks(text)
    visible = "".join(visible_character(character) for character in unified)
    joined = STRAY_JOINER.sub("", visible)
    composed = limit_combining_marks(unicodedata.normalize("NFC", joined))
    return from_first_visible_base(BLANK_LINES.sub("\n" * (MAX_BLANK_LINES + 1), composed).strip())


def text_violation(text: str, min_length: int = MIN_TEXT_LENGTH) -> RuleViolation | None:
    if len(text) < min_length:
        return RuleViolation.TOO_SHORT
    if len(text) > MAX_TEXT_LENGTH:
        return RuleViolation.TOO_LONG
    if contains_link(text):
        return RuleViolation.LINKS_NOT_ALLOWED
    return None


def validated_text(raw: str, min_length: int = MIN_TEXT_LENGTH) -> str:
    text = normalize_review_text(raw)
    violation = text_violation(text, min_length)
    if violation is not None:
        raise ReviewRuleError(ReviewField.TEXT, violation)
    return text


def normalize_author_name(name: str) -> str:
    return " ".join(normalize_review_text(name).split())


def validated_name(raw: str) -> str:
    name = normalize_author_name(raw)
    if not name:
        raise ReviewRuleError(ReviewField.NAME, RuleViolation.REQUIRED)
    if len(name) > MAX_NAME_LENGTH:
        raise ReviewRuleError(ReviewField.NAME, RuleViolation.TOO_LONG)
    if contains_link(name):
        raise ReviewRuleError(ReviewField.NAME, RuleViolation.LINKS_NOT_ALLOWED)
    return name


def validated_translation(raw: str) -> str:
    return validated_text(raw, MIN_TRANSLATION_LENGTH)


def is_untranslated(translation: str, original: str) -> bool:
    normalized_original = normalize_review_text(original)
    same = normalize_review_text(translation).casefold() == normalized_original.casefold()
    return same and any(character.isalpha() for character in normalized_original)


COUNTERPARTS: Mapping[Language, Language] = {Language.RU: Language.EN, Language.EN: Language.RU}


def other_language(lang: Language) -> Language:
    return COUNTERPARTS[lang]


def validated_rating(rating: object) -> int:
    if type(rating) is not int or not MIN_RATING <= rating <= MAX_RATING:
        raise ReviewRuleError(ReviewField.RATING, RuleViolation.INVALID)
    return rating


@dataclass(frozen=True, slots=True)
class ReviewSubmission:
    rating: int
    text: str
    lang: Language
    name: str


@dataclass(frozen=True, slots=True)
class StoredReview:
    id: UUID
    rating: int
    text: str
    lang: Language
    status: ReviewStatus
    created_at: datetime
    translations: Mapping[Language, str] = field(default_factory=dict)
    name: str | None = None


@dataclass(frozen=True, slots=True, order=True)
class ReviewPosition:
    created_ms: int
    id: UUID

    def __post_init__(self) -> None:
        if not 0 <= self.created_ms <= MAX_POSITION_MILLISECONDS:
            message = "the position is outside the stored range"
            raise ValueError(message)


def to_milliseconds(moment: datetime) -> int:
    return round(moment.timestamp() * MILLISECONDS)


def position_of(review: StoredReview) -> ReviewPosition:
    return ReviewPosition(to_milliseconds(review.created_at), review.id)


@dataclass(frozen=True, slots=True)
class PublishedReview:
    id: UUID
    rating: int
    text: str
    lang: Language
    translated: bool
    created_at: datetime
    name: str | None = None


def new_pending_review(submission: ReviewSubmission, review_id: UUID, created_at: datetime) -> StoredReview:
    return StoredReview(
        id=review_id,
        rating=validated_rating(submission.rating),
        text=validated_text(submission.text),
        lang=submission.lang,
        status=ReviewStatus.PENDING,
        created_at=created_at,
        name=validated_name(submission.name),
    )


def publish(review: StoredReview, lang: Language) -> PublishedReview | None:
    if review.status is not ReviewStatus.APPROVED:
        return None
    translation = review.translations.get(lang) if lang is not review.lang else None
    return PublishedReview(
        id=review.id,
        rating=review.rating,
        text=translation or review.text,
        lang=lang if translation else review.lang,
        translated=bool(translation),
        created_at=review.created_at,
        name=review.name,
    )
