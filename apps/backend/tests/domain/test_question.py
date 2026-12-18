import random

import pytest

from neuroctivity.domain.question import Question, new_question
from neuroctivity.domain.review import (
    ReviewField,
    ReviewRuleError,
    RuleViolation,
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
