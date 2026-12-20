import re
import unicodedata
from dataclasses import dataclass

from neuroctivity.domain.links import contains_link
from neuroctivity.domain.review import (
    ReviewField,
    ReviewRuleError,
    RuleViolation,
    normalize_author_name,
    validated_name,
    validated_text,
)

MAX_CONTACT_LENGTH = 254
REPLACEMENT_CHARACTER = "\N{REPLACEMENT CHARACTER}"
TELEGRAM_HANDLE = re.compile(r"@[A-Za-z0-9_]{5,32}")
EMAIL_ADDRESS = re.compile(
    r"(?=[^@]{1,64}@)[A-Za-z0-9_%+\-]+(?:\.[A-Za-z0-9_%+\-]+)*"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9\-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}"
)


@dataclass(frozen=True, slots=True)
class Question:
    text: str
    name: str | None
    contact: str | None = None


def optional_name(raw: str | None) -> str | None:
    if raw is None or not normalize_author_name(raw):
        return None
    return validated_name(raw)


def never_folded_into_ascii(character: str) -> str:
    folds = not character.isascii() and unicodedata.normalize("NFC", character).isascii()
    return REPLACEMENT_CHARACTER if folds else character


def normalize_contact(raw: str) -> str | None:
    return normalize_author_name("".join(map(never_folded_into_ascii, raw))) or None


def contact_violation(contact: str) -> RuleViolation | None:
    if len(contact) > MAX_CONTACT_LENGTH:
        return RuleViolation.TOO_LONG
    if not contact.isascii():
        return RuleViolation.INVALID
    if TELEGRAM_HANDLE.fullmatch(contact) or EMAIL_ADDRESS.fullmatch(contact):
        return None
    return RuleViolation.LINKS_NOT_ALLOWED if contains_link(contact) else RuleViolation.INVALID


def optional_contact(raw: str | None) -> str | None:
    contact = None if raw is None else normalize_contact(raw)
    if contact is None:
        return None
    violation = contact_violation(contact)
    if violation is not None:
        raise ReviewRuleError(ReviewField.CONTACT, violation)
    return contact


def new_question(text: str, name: str | None, contact: str | None = None) -> Question:
    return Question(text=validated_text(text), name=optional_name(name), contact=optional_contact(contact))
