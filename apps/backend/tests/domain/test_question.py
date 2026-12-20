import random
import re
import string
import sys
import unicodedata

import pytest

from neuroctivity.domain.links import contains_link
from neuroctivity.domain.question import EMAIL_ADDRESS, TELEGRAM_HANDLE, Question, new_question
from neuroctivity.domain.review import (
    ReviewField,
    ReviewRuleError,
    RuleViolation,
    normalize_author_name,
    validated_name,
    validated_text,
)
from tests.domain.test_review import hostile_name

TEXT = "Как справиться с тревогой?"
COMBINING_ACUTE = chr(0x0301)
HANGUL_FILLER = chr(0x3164)
BLANK_NAMES = [
    pytest.param(None, id="null"),
    pytest.param("", id="empty"),
    pytest.param("   ", id="spaces"),
    pytest.param(chr(0x00A0) + chr(0x202F) + chr(0x3000), id="wide-spaces"),
    pytest.param("\r\n\t", id="line-breaks"),
    pytest.param(chr(0x200B) + chr(0x200D) + chr(0xFEFF), id="zero-width"),
    pytest.param(chr(0x202E), id="bidi-override"),
    pytest.param(chr(0xD800), id="lone-surrogate"),
    pytest.param(HANGUL_FILLER * 60, id="sixty-fillers"),
    pytest.param(chr(0x2800), id="braille-blank"),
    pytest.param(COMBINING_ACUTE, id="lone-mark"),
    pytest.param(chr(0xFE0F), id="lone-variation-selector"),
    pytest.param(chr(0x10FFFF) * 60, id="sixty-non-characters"),
]


@pytest.mark.parametrize("name", BLANK_NAMES)
def test_a_name_with_nothing_visible_makes_the_question_anonymous(name: str | None) -> None:
    assert new_question(TEXT, name) == Question(text=TEXT, name=None)


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        ("Я", "Я"),
        ("🧠", "🧠"),
        ("  Анна \n Мария\t", "Анна Мария"),
        ("e" + COMBINING_ACUTE, "é"),
        (COMBINING_ACUTE + "Anna", "Anna"),
        ("x" * 50, "x" * 50),
        ("🧠" * 50, "🧠" * 50),
        ("x" * 50 + HANGUL_FILLER * 10, "x" * 50),
        ("Аноним", "Аноним"),
    ],
)
def test_a_visible_name_is_normalized_like_the_name_of_a_review(raw: str, name: str) -> None:
    assert new_question(TEXT, raw).name == name


@pytest.mark.parametrize(
    ("raw", "violation"),
    [
        ("x" * 51, RuleViolation.TOO_LONG),
        ("🧠" * 51, RuleViolation.TOO_LONG),
        ("x" * 50 + chr(0x0332), RuleViolation.TOO_LONG),
        ("site.com", RuleViolation.LINKS_NOT_ALLOWED),
        ("site" + HANGUL_FILLER + ".com", RuleViolation.LINKS_NOT_ALLOWED),
    ],
)
def test_a_bad_name_is_refused_and_never_reported_as_required(raw: str, violation: RuleViolation) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        new_question(TEXT, raw)

    assert (raised.value.field, raised.value.violation) == (ReviewField.NAME, violation)


@pytest.mark.parametrize(
    ("raw", "text"),
    [
        ("x" * 10, "x" * 10),
        ("🧠" * 1000, "🧠" * 1000),
        (f"  {'x' * 10}\r\n", "x" * 10),
        ("one line\n\n\n\nanother", "one line\n\nanother"),
        (COMBINING_ACUTE + "x" * 10, "x" * 10),
    ],
)
def test_the_text_is_normalized_like_the_text_of_a_review(raw: str, text: str) -> None:
    assert new_question(raw, None).text == text


@pytest.mark.parametrize(
    ("raw", "violation"),
    [
        ("", RuleViolation.TOO_SHORT),
        ("x" * 9, RuleViolation.TOO_SHORT),
        ("x" * 9 + HANGUL_FILLER, RuleViolation.TOO_SHORT),
        (COMBINING_ACUTE + "x" * 9, RuleViolation.TOO_SHORT),
        ("🧠" * 9, RuleViolation.TOO_SHORT),
        ("x" * 1001, RuleViolation.TOO_LONG),
        ("🧠" * 1001, RuleViolation.TOO_LONG),
        ("see example.com for more", RuleViolation.LINKS_NOT_ALLOWED),
    ],
)
def test_a_bad_text_is_refused(raw: str, violation: RuleViolation) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        new_question(raw, None)

    assert (raised.value.field, raised.value.violation) == (ReviewField.TEXT, violation)


def text_verdict(raw: str) -> str | RuleViolation:
    try:
        return validated_text(raw)
    except ReviewRuleError as error:
        return error.violation


def name_verdict(raw: str) -> str | RuleViolation | None:
    try:
        return validated_name(raw)
    except ReviewRuleError as error:
        return None if error.violation is RuleViolation.REQUIRED else error.violation


def question_verdict(text: str, name: str) -> Question | tuple[ReviewField, RuleViolation]:
    try:
        return new_question(text, name)
    except ReviewRuleError as error:
        return error.field, error.violation


def test_hostile_input_gets_the_verdict_of_a_review_except_that_a_blank_name_is_anonymous() -> None:
    generator = random.Random(5858)
    verdicts: set[str] = set()
    for case in range(3000):
        raw_text, raw_name = hostile_name(generator), hostile_name(generator)
        text, name = text_verdict(raw_text), name_verdict(raw_name)
        verdict = question_verdict(raw_text, raw_name)
        if isinstance(text, RuleViolation):
            assert verdict == (ReviewField.TEXT, text), (case, raw_text)
        elif isinstance(name, RuleViolation):
            assert verdict == (ReviewField.NAME, name), (case, raw_name)
        else:
            assert verdict == Question(text=text, name=name), (case, raw_text, raw_name)
            verdicts.add("anonymous" if name is None else "named")

    assert verdicts == {"anonymous", "named"}


LABEL = "d" * 63
LONGEST_EMAIL = f"{'a' * 64}@{LABEL}.{LABEL}.{'d' * 58}.ru"
KELVIN_SIGN = chr(0x212A)
LONG_S = chr(0x017F)
DOTLESS_I = chr(0x0131)
NFC_INTO_ASCII = (KELVIN_SIGN, chr(0x037E), chr(0x1FEF))
FULLWIDTH_AT = chr(0xFF20)
CYRILLIC_A = chr(0x0430)


@pytest.mark.parametrize("contact", BLANK_NAMES)
def test_a_contact_with_nothing_visible_means_no_contact(contact: str | None) -> None:
    assert new_question(TEXT, "Анна", contact) == Question(text=TEXT, name="Анна", contact=None)


@pytest.mark.parametrize(
    "contact",
    [
        "@abcde",
        "@" + "a" * 32,
        "@Anna_K",
        "@12345",
        "@_____",
        "a@b.ru",
        "Anna.K+tag@Mail.RU",
        "a_%+-z@b-c.co.uk",
        "-a-@1.2.ru",
        "a" * 64 + "@b.ru",
        f"a@{LABEL}.ru",
        f"a@b.{LABEL}",
        LONGEST_EMAIL,
    ],
)
def test_a_handle_or_an_email_is_kept_exactly_as_written(contact: str) -> None:
    assert new_question(TEXT, None, contact).contact == contact


@pytest.mark.parametrize(
    ("raw", "contact"),
    [
        ("@anna_k ", "@anna_k"),
        ("\r\n\t a@b.ru \n", "a@b.ru"),
        ("@anna" + chr(0x200B) + "_k" + HANGUL_FILLER, "@anna_k"),
        (COMBINING_ACUTE + "@anna_k", "@anna_k"),
        ("@" + "a" * 32 + " " * 500, "@" + "a" * 32),
        (LONGEST_EMAIL + HANGUL_FILLER * 10, LONGEST_EMAIL),
    ],
)
def test_a_contact_is_normalized_before_it_is_checked(raw: str, contact: str) -> None:
    assert new_question(TEXT, None, raw).contact == contact


@pytest.mark.parametrize(
    ("raw", "violation"),
    [
        ("@abcd", RuleViolation.INVALID),
        ("@" + "a" * 33, RuleViolation.INVALID),
        ("@ab cde", RuleViolation.INVALID),
        ("@ab\ncde", RuleViolation.INVALID),
        ("@anna-k", RuleViolation.INVALID),
        ("@@anna_k", RuleViolation.INVALID),
        ("anna_k", RuleViolation.INVALID),
        (FULLWIDTH_AT + "anna_k", RuleViolation.INVALID),
        ("@" + CYRILLIC_A + "nna_k", RuleViolation.INVALID),
        ("@anna_" + chr(0x0661), RuleViolation.INVALID),
        ("@anna_k" + COMBINING_ACUTE, RuleViolation.INVALID),
        ("@" + chr(0xFF41) + "nna_k", RuleViolation.INVALID),
        ("a@b", RuleViolation.INVALID),
        ("a@b.r", RuleViolation.INVALID),
        ("a@b.r1", RuleViolation.INVALID),
        ("a@.zz", RuleViolation.INVALID),
        ("a@b..zz", RuleViolation.INVALID),
        ("a@b.zz.", RuleViolation.INVALID),
        ("@b.zz", RuleViolation.INVALID),
        ("a@@b.zz", RuleViolation.INVALID),
        ("a@c@b.zz", RuleViolation.INVALID),
        (".a@b.zz", RuleViolation.INVALID),
        ("a.@b.zz", RuleViolation.INVALID),
        ("a..b@b.zz", RuleViolation.INVALID),
        ("a@-b.zz", RuleViolation.INVALID),
        ("a@b-.zz", RuleViolation.INVALID),
        ("a@b_c.zz", RuleViolation.INVALID),
        ("a b@b.zz", RuleViolation.INVALID),
        ('"a"@b.zz', RuleViolation.INVALID),
        ("a(x)@b.zz", RuleViolation.INVALID),
        ("a" * 65 + "@b.zz", RuleViolation.INVALID),
        (f"a@{LABEL}d.zz", RuleViolation.INVALID),
        (f"a@b.{LABEL}d", RuleViolation.INVALID),
        ("a@1.2.3.4", RuleViolation.INVALID),
        ("a@[1.2.3.4]", RuleViolation.INVALID),
        ("a@b.xn--p1ai", RuleViolation.INVALID),
        (CYRILLIC_A + "@b.zz", RuleViolation.INVALID),
        ("a@" + CYRILLIC_A + ".zz", RuleViolation.INVALID),
        ("+7 999 123-45-67", RuleViolation.INVALID),
        ("79991234567", RuleViolation.INVALID),
        ("x" * 254, RuleViolation.INVALID),
        ("t.me/anna_k", RuleViolation.LINKS_NOT_ALLOWED),
        ("https://t.me/anna_k", RuleViolation.LINKS_NOT_ALLOWED),
        ("https://x.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("http://x.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("mail.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("user@x.ru/path", RuleViolation.LINKS_NOT_ALLOWED),
        ("mailto:a@b.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("a@b.ru, @anna_k", RuleViolation.LINKS_NOT_ALLOWED),
        ("a@@b.ru", RuleViolation.LINKS_NOT_ALLOWED),
        (".a@b.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("a..b@b.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("a@-b.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("a@b-.ru", RuleViolation.LINKS_NOT_ALLOWED),
        ("a@почта.рф", RuleViolation.INVALID),
        (CYRILLIC_A + "nna@mail.ru", RuleViolation.INVALID),
        ("t.me/" + CYRILLIC_A + "nna", RuleViolation.INVALID),
        ("x" * 255, RuleViolation.TOO_LONG),
        ("a" + LONGEST_EMAIL, RuleViolation.TOO_LONG),
        (LONGEST_EMAIL.replace(".ru", "d.ru"), RuleViolation.TOO_LONG),
        ("https://x.ru/" + "x" * 242, RuleViolation.TOO_LONG),
    ],
)
def test_a_bad_contact_is_refused_without_repeating_it(raw: str, violation: RuleViolation) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        new_question(TEXT, None, raw)

    assert (raised.value.field, raised.value.violation) == (ReviewField.CONTACT, violation)
    assert str(raised.value) == f"contact: {violation}"


@pytest.mark.parametrize("letter", [KELVIN_SIGN, LONG_S, DOTLESS_I], ids=["kelvin", "long-s", "dotless-i"])
@pytest.mark.parametrize(
    "template",
    ["@anna{}k", "@{}elvin", "an{}a@mail.ru", "anna@ma{}l.ru", "anna@mail.r{}", "anna@mail.{}u"],
)
def test_a_letter_that_only_folds_into_ascii_is_invalid(template: str, letter: str) -> None:
    assert contact_verdict(template.format(letter)) is RuleViolation.INVALID


def folds_into_ascii(character: str) -> bool:
    images = (
        unicodedata.normalize("NFKC", character),
        unicodedata.normalize("NFC", character),
        character.lower(),
        character.upper(),
        character.casefold(),
    )
    return any(image.isascii() for image in images)


def test_no_character_that_folds_into_ascii_is_ever_accepted() -> None:
    folding = [c for c in map(chr, range(0x80, sys.maxunicode + 1)) if folds_into_ascii(c)]

    assert {KELVIN_SIGN, LONG_S, DOTLESS_I, FULLWIDTH_AT, *NFC_INTO_ASCII} <= set(folding)
    for character in folding:
        for template in ("@anna{}k", "an{}a@mail.ru", "anna@ma{}l.ru", "anna@mail.r{}u"):
            verdict = contact_verdict(template.format(character))
            assert isinstance(verdict, RuleViolation), (hex(ord(character)), template)


def test_the_listed_characters_are_all_that_nfc_turns_into_ascii() -> None:
    found = [
        c for c in map(chr, range(0x80, sys.maxunicode + 1)) if unicodedata.normalize("NFC", c).isascii()
    ]

    assert tuple(found) == tuple(sorted(NFC_INTO_ASCII))


@pytest.mark.parametrize(
    ("pattern", "template"),
    [
        (TELEGRAM_HANDLE, "@anna{}k"),
        (EMAIL_ADDRESS, "an{}a@mail.ru"),
        (EMAIL_ADDRESS, "anna@ma{}l.ru"),
        (EMAIL_ADDRESS, "anna@mail.r{}u"),
    ],
    ids=["handle", "local-part", "domain", "last-label"],
)
def test_no_pattern_matches_a_character_outside_ascii(pattern: re.Pattern[str], template: str) -> None:
    before, after = template.split("{}")
    matched = [
        code for code in range(0x80, sys.maxunicode + 1) if pattern.fullmatch(f"{before}{chr(code)}{after}")
    ]

    assert matched == []


def test_the_longest_email_is_exactly_at_the_limit() -> None:
    assert len(LONGEST_EMAIL) == 254


@pytest.mark.parametrize(
    "unit", ["a", "a.", "a-", "a@", "@a", "a@a.", "-", ".", "a@" + "a-" * 30 + "a."], ids=repr
)
@pytest.mark.parametrize("ending", ["", "!", "@", ".", "-"], ids=repr)
def test_no_repeated_input_can_stall_the_patterns(unit: str, ending: str) -> None:
    longest = (unit * 254)[: 254 - len(ending)] + ending

    assert isinstance(contact_verdict(longest), RuleViolation)
    assert contact_verdict(longest + "!") is RuleViolation.TOO_LONG
    for pattern in (TELEGRAM_HANDLE, EMAIL_ADDRESS):
        assert pattern.fullmatch(unit * 4000 + ending + "!") is None


ALPHANUMERIC = frozenset(string.ascii_letters + string.digits)


def is_expected_handle(value: str) -> bool:
    return value[:1] == "@" and 5 <= len(value[1:]) <= 32 and set(value[1:]) <= ALPHANUMERIC | {"_"}


def is_expected_label(label: str) -> bool:
    inside = set(label) <= ALPHANUMERIC | {"-"}
    return inside and 1 <= len(label) <= 63 and label[0] != "-" and label[-1] != "-"


def is_expected_email(value: str) -> bool:
    if value.count("@") != 1:
        return False
    local, domain = value.split("@")
    labels = domain.split(".")
    return (
        1 <= len(local) <= 64
        and all(local.split("."))
        and set(local) <= ALPHANUMERIC | set("._%+-")
        and len(labels) > 1
        and all(is_expected_label(label) for label in labels)
        and len(labels[-1]) > 1
        and set(labels[-1]) <= set(string.ascii_letters)
    )


def expected_contact_verdict(raw: str) -> str | RuleViolation | None:
    contact = normalize_author_name("".join("?" if c in NFC_INTO_ASCII else c for c in raw))
    if not contact:
        return None
    if len(contact) > 254:
        return RuleViolation.TOO_LONG
    if not contact.isascii() or any(c in NFC_INTO_ASCII for c in raw):
        return RuleViolation.INVALID
    if is_expected_handle(contact) or is_expected_email(contact):
        return contact
    return RuleViolation.LINKS_NOT_ALLOWED if contains_link(contact) else RuleViolation.INVALID


def contact_verdict(raw: str) -> str | RuleViolation | None:
    try:
        return new_question(TEXT, None, raw).contact
    except ReviewRuleError as error:
        return error.violation


CONTACT_PIECES = (
    *("@", "@", ".", ".", "-", "_", "+", "%", "/", ":", " ", "\n", "ru", "zz", "a", "Z", "7", "anna", "mail"),
    *("a" * 31, "b" * 61, "c" * 64, CYRILLIC_A, FULLWIDTH_AT, HANGUL_FILLER, COMBINING_ACUTE, KELVIN_SIGN),
)
CONTACT_SEEDS = ("", "", "@anna", "@", "anna@mail.ru", "a@b-c.zz", LONGEST_EMAIL)


def hostile_contact(generator: random.Random) -> str:
    characters = list(generator.choice(CONTACT_SEEDS))
    for _ in range(generator.randint(0, 6)):
        characters.insert(generator.randint(0, len(characters)), generator.choice(CONTACT_PIECES))
    return "".join(characters)


def test_hostile_contacts_get_the_verdict_of_the_written_rules() -> None:
    generator = random.Random(6262)
    verdicts: set[str] = set()
    for case in range(20_000):
        raw = hostile_contact(generator)
        expected = expected_contact_verdict(raw)
        assert contact_verdict(raw) == expected, (case, raw)
        if isinstance(expected, RuleViolation):
            verdicts.add(expected.value)
        else:
            verdicts.add("none" if expected is None else "handle" if expected[0] == "@" else "email")

    assert verdicts == {"none", "handle", "email", "invalid", "too_long", "links_not_allowed"}
