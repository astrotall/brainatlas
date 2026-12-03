import random
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID

import pytest

from neuroctivity.domain.review import (
    BLANK_LOOKALIKES,
    COMBINING_CATEGORIES,
    MAX_COMBINING_RUN,
    MAX_NAME_LENGTH,
    Language,
    ReviewField,
    ReviewRuleError,
    ReviewStatus,
    ReviewSubmission,
    RuleViolation,
    StoredReview,
    is_untranslated,
    is_unusable_code_point,
    new_pending_review,
    normalize_author_name,
    normalize_review_text,
    other_language,
    publish,
    validated_name,
    validated_rating,
    validated_text,
    validated_translation,
)

NO_BREAK_SPACE = chr(0x00A0)
IDEOGRAPHIC_SPACE = chr(0x3000)
LINE_SEPARATOR = chr(0x2028)
ZERO_WIDTH_SPACE = chr(0x200B)
ZERO_WIDTH_JOINER = chr(0x200D)
RIGHT_TO_LEFT_OVERRIDE = chr(0x202E)
BYTE_ORDER_MARK = chr(0xFEFF)
SOFT_HYPHEN = chr(0x00AD)
LONE_SURROGATE = chr(0xD800)
PRIVATE_USE = chr(0xE000)
TAG_LETTER_A = chr(0xE0061)
COMBINING_ACUTE = chr(0x0301)
HANGUL_FILLER = chr(0x3164)
HALFWIDTH_HANGUL_FILLER = chr(0xFFA0)
HANGUL_CHOSEONG_FILLER = chr(0x115F)
HANGUL_JUNGSEONG_FILLER = chr(0x1160)
BRAILLE_BLANK = chr(0x2800)
FILLERS = (
    HANGUL_FILLER,
    HALFWIDTH_HANGUL_FILLER,
    HANGUL_CHOSEONG_FILLER,
    HANGUL_JUNGSEONG_FILLER,
    BRAILLE_BLANK,
)
COMBINING_GRAPHEME_JOINER = chr(0x034F)
EMOJI_VARIATION_SELECTOR = chr(0xFE0F)
COMBINING_KEYCAP = chr(0x20E3)
DEVANAGARI_VISARGA = chr(0x0903)
SKIN_TONE = chr(0x1F3FB)
CHECKED_UNICODE_VERSION = "15.0.0"
NONCHARACTERS = (
    *range(0xFDD0, 0xFDF0),
    *(plane << 16 | low for plane in range(0x11) for low in (0xFFFE, 0xFFFF)),
)
RESERVED_IGNORABLE_SAMPLES = (
    0x2065,
    0xFFF0,
    0xFFF4,
    0xFFF8,
    0xE0000,
    0xE0002,
    0xE0080,
    0xE00FF,
    0xE01F0,
    0xE0800,
    0xE0FFF,
)
UNUSABLE_CODE_POINT_COUNT = 66 + 3866
KEPT_NEIGHBOURS = (0xFDCF, 0xFDF0, 0xFFEF, 0xFFFC, 0xFFFD, 0x1FFFD, 0xDFFFD, 0xE0100, 0xE01EF, 0xE1000)
NEWER_THAN_THE_DATABASE = (0x0378, 0x1FAE9, 0x1FAC6, 0x1FAEA, 0x2EBF0)
T0 = datetime(2026, 11, 28, 10, 30, tzinfo=UTC)
REVIEW_ID = UUID(int=7)


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        ("", ""),
        (" \t\r\n ", ""),
        (f"{NO_BREAK_SPACE}{IDEOGRAPHIC_SPACE}text{LINE_SEPARATOR}", "text"),
        ("  two  inner  spaces  ", "two  inner  spaces"),
        ("first line\r\nsecond\rthird", "first line\nsecond\nthird"),
        (f"a{LINE_SEPARATOR}b", "a\nb"),
        ("tab\there", "tab here"),
        ("nul\x00bell\x07escape\x1b", "nulbellescape"),
        (f"zero{ZERO_WIDTH_SPACE}width", "zerowidth"),
        (f"{RIGHT_TO_LEFT_OVERRIDE}reversed", "reversed"),
        (f"{BYTE_ORDER_MARK}bom", "bom"),
        (f"soft{SOFT_HYPHEN}hyphen", "softhyphen"),
        (f"lone{LONE_SURROGATE}surrogate", "lonesurrogate"),
        (f"private{PRIVATE_USE}use", "privateuse"),
        (f"hidden{TAG_LETTER_A}tag", "hiddentag"),
        (f"e{COMBINING_ACUTE}", "é"),
        (f"👩{ZERO_WIDTH_JOINER}🔬", f"👩{ZERO_WIDTH_JOINER}🔬"),
        ("❤️", "❤️"),
        ("№ 10²", "№ 10²"),
        (ZERO_WIDTH_JOINER * 20, ""),
        (f"{ZERO_WIDTH_JOINER} word {ZERO_WIDTH_JOINER}", "word"),
        (f"a{ZERO_WIDTH_JOINER} b", "a b"),
        (f"👩{ZERO_WIDTH_JOINER}{ZERO_WIDTH_JOINER}🔬", "👩🔬"),
        (f"x{COMBINING_ACUTE * 50}", f"x{COMBINING_ACUTE * 4}"),
        (f"q{COMBINING_ACUTE * 5}x{COMBINING_ACUTE * 5}", f"q{COMBINING_ACUTE * 4}x{COMBINING_ACUTE * 4}"),
        ("one\n\ntwo", "one\n\ntwo"),
        ("one\n\n\n\n\ntwo", "one\n\ntwo"),
        ("one\n \n\t\n  \ntwo", "one\n\ntwo"),
    ],
)
def test_normalizes_to_visible_nfc_text(raw: str, normalized: str) -> None:
    assert normalize_review_text(raw) == normalized


def test_is_idempotent_on_its_own_output() -> None:
    once = normalize_review_text(f" {ZERO_WIDTH_SPACE}e{COMBINING_ACUTE}\r\nx{TAG_LETTER_A} ")

    assert normalize_review_text(once) == once


def test_the_blank_lookalikes_are_exactly_the_hangul_fillers_and_the_braille_blank() -> None:
    assert frozenset(FILLERS) == BLANK_LOOKALIKES


@pytest.mark.parametrize("filler", FILLERS)
@pytest.mark.parametrize(
    ("template", "normalized"),
    [
        ("{f}", ""),
        ("{f}{f}{f}{f}{f}{f}{f}{f}{f}{f}{f}{f}", ""),
        ("{f}word{f}", "word"),
        ("wo{f}rd", "word"),
        (" {f} word {f} ", "word"),
        ("one\n{f}\n{f}\n{f}\ntwo", "one\n\ntwo"),
        (f"{RIGHT_TO_LEFT_OVERRIDE}{{f}}{ZERO_WIDTH_JOINER}{{f}}", ""),
        (f"👩{ZERO_WIDTH_JOINER}{{f}}", "👩"),
        (f"{{f}}{ZERO_WIDTH_JOINER}🔬", "🔬"),
        (f"a{ZERO_WIDTH_JOINER}{{f}}b", f"a{ZERO_WIDTH_JOINER}b"),
        (f"x{COMBINING_ACUTE * 3}{{f}}{COMBINING_ACUTE * 3}", f"x{COMBINING_ACUTE * 4}"),
    ],
)
def test_blank_lookalikes_are_removed_like_invisible_characters(
    filler: str, template: str, normalized: str
) -> None:
    assert normalize_review_text(template.format(f=filler)) == normalized


@pytest.mark.parametrize(
    "kept",
    [
        "김민준",
        "\uac00",
        "\u314b\u314b",
        "\u1100\u1161\u11a8",
        "\u115a",
        "дом 가 house",
    ],
    ids=["syllables", "syllable", "compatibility-jamo", "conjoining-jamo", "archaic-choseong", "mixed"],
)
def test_real_hangul_is_kept(kept: str) -> None:
    assert normalize_review_text(kept) == unicodedata.normalize("NFC", kept)


def test_conjoining_hangul_jamo_compose_to_a_syllable() -> None:
    assert normalize_review_text("\u1100\u1161") == "\uac00"


@pytest.mark.parametrize(
    "raw",
    [
        COMBINING_ACUTE,
        COMBINING_ACUTE * 20,
        EMOJI_VARIATION_SELECTOR,
        COMBINING_KEYCAP,
        COMBINING_GRAPHEME_JOINER,
        f"{COMBINING_ACUTE} " * 6,
        f"{COMBINING_ACUTE}\n" * 6,
        f"{COMBINING_ACUTE}{ZERO_WIDTH_JOINER}{COMBINING_ACUTE}",
        f"{HANGUL_FILLER}{COMBINING_ACUTE}{BRAILLE_BLANK}",
        f"{ZERO_WIDTH_SPACE}{COMBINING_ACUTE}{NO_BREAK_SPACE}",
    ],
    ids=[
        "lone-mark",
        "marks-only",
        "lone-variation-selector",
        "lone-keycap",
        "lone-grapheme-joiner",
        "marks-between-spaces",
        "marks-between-lines",
        "joiner-between-marks",
        "mark-between-fillers",
        "mark-between-invisibles",
    ],
)
def test_a_value_without_a_visible_base_character_normalizes_to_nothing(raw: str) -> None:
    assert normalize_review_text(raw) == ""
    assert normalize_author_name(raw) == ""


@pytest.mark.parametrize(
    "kept",
    [
        DEVANAGARI_VISARGA,
        SKIN_TONE,
        "🧠",
        f"1{COMBINING_KEYCAP}",
        f"❤{EMOJI_VARIATION_SELECTOR}",
        f"a {COMBINING_ACUTE}",
        ".",
    ],
    ids=[
        "spacing-mark",
        "skin-tone",
        "emoji",
        "keycap",
        "emoji-presentation",
        "mark-after-space",
        "dot",
    ],
)
def test_one_visible_base_character_is_enough(kept: str) -> None:
    assert normalize_review_text(kept) == kept


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        (f"{COMBINING_ACUTE}a", "a"),
        (f" {COMBINING_ACUTE}Anna", "Anna"),
        (f"{COMBINING_ACUTE} Anna", "Anna"),
        (f"{COMBINING_ACUTE}{ZERO_WIDTH_JOINER}Anna", "Anna"),
        (f"{EMOJI_VARIATION_SELECTOR}{COMBINING_KEYCAP}\n{COMBINING_GRAPHEME_JOINER} Anna", "Anna"),
        (f"{HANGUL_FILLER}{COMBINING_ACUTE}{chr(0xFFFE)}Anna", "Anna"),
        (f"{COMBINING_ACUTE * 6}e{COMBINING_ACUTE}", "é"),
    ],
    ids=[
        "mark-before",
        "mark-after-a-leading-space",
        "mark-before-a-space",
        "mark-before-a-joiner",
        "marks-across-a-line",
        "mark-between-removed-characters",
        "marks-before-a-composed-letter",
    ],
)
def test_a_value_starts_at_its_first_visible_base_character(raw: str, normalized: str) -> None:
    assert normalize_review_text(raw) == normalized
    assert normalize_author_name(raw) == normalized


@pytest.mark.parametrize(
    "kept",
    [
        f"{DEVANAGARI_VISARGA}Anna",
        f"one\n{COMBINING_ACUTE}two",
        f"one {COMBINING_ACUTE}two",
        f"1{COMBINING_KEYCAP}{COMBINING_ACUTE}",
    ],
    ids=[
        "leading-spacing-mark",
        "mark-after-a-line-break",
        "mark-after-an-inner-space",
        "marks-after-a-base",
    ],
)
def test_marks_after_the_first_visible_base_character_are_kept(kept: str) -> None:
    assert normalize_review_text(kept) == kept


def test_the_unicode_version_is_the_one_the_rules_were_checked_against() -> None:
    assert unicodedata.unidata_version == CHECKED_UNICODE_VERSION


def test_the_unusable_code_points_are_exactly_the_noncharacters_and_the_reserved_ignorables() -> None:
    unusable = [code for code in range(0x110000) if is_unusable_code_point(chr(code))]

    assert len(unusable) == UNUSABLE_CODE_POINT_COUNT
    assert set(NONCHARACTERS) <= set(unusable)
    assert {unicodedata.category(chr(code)) for code in unusable} == {"Cn", "Cf"}


@pytest.mark.parametrize("code", [*NONCHARACTERS, *RESERVED_IGNORABLE_SAMPLES], ids=hex)
@pytest.mark.parametrize(
    ("template", "normalized"),
    [
        ("{c}", ""),
        ("{c}{c}{c}{c}{c}{c}{c}{c}{c}{c}{c}{c}", ""),
        ("{c}word{c}", "word"),
        ("wo{c}rd", "word"),
        (" {c} word {c} ", "word"),
        ("one\n{c}\n{c}\n{c}\ntwo", "one\n\ntwo"),
        (f"👩{ZERO_WIDTH_JOINER}{{c}}", "👩"),
        (f"a{ZERO_WIDTH_JOINER}{{c}}b", f"a{ZERO_WIDTH_JOINER}b"),
        (f"e{{c}}{COMBINING_ACUTE}", "é"),
        (f"x{COMBINING_ACUTE * 3}{{c}}{COMBINING_ACUTE * 3}", f"x{COMBINING_ACUTE * 4}"),
    ],
)
def test_unusable_code_points_are_removed_like_invisible_characters(
    code: int, template: str, normalized: str
) -> None:
    assert normalize_review_text(template.format(c=chr(code))) == normalized


@pytest.mark.parametrize("code", [*KEPT_NEIGHBOURS, *NEWER_THAN_THE_DATABASE], ids=hex)
def test_assigned_neighbours_and_characters_newer_than_the_database_are_kept(code: int) -> None:
    assert normalize_review_text(f"a{chr(code)}b") == f"a{chr(code)}b"


@pytest.mark.parametrize("code", [0xFFFC, 0xFFFD, *NEWER_THAN_THE_DATABASE], ids=hex)
def test_a_character_the_database_does_not_know_yet_is_a_visible_base(code: int) -> None:
    assert validated_name(chr(code)) == chr(code)


@pytest.mark.parametrize(
    ("raw", "normalized"),
    [
        (f"x{COMBINING_ACUTE * 4}{ZERO_WIDTH_JOINER * 2}{COMBINING_ACUTE}", f"x{COMBINING_ACUTE * 4}"),
        (f"x{COMBINING_ACUTE * 4}{ZERO_WIDTH_SPACE}{COMBINING_ACUTE}", f"x{COMBINING_ACUTE * 4}"),
        (f"e{ZERO_WIDTH_JOINER * 2}{COMBINING_ACUTE}", "é"),
        (f"e{BRAILLE_BLANK}{COMBINING_ACUTE}", "é"),
        (f"e{ZERO_WIDTH_SPACE}{COMBINING_ACUTE}", "é"),
    ],
    ids=[
        "joiners-merge-mark-runs",
        "invisible-merges-mark-runs",
        "joiners-hide-nfc",
        "filler-hides-nfc",
        "invisible-hides-nfc",
    ],
)
def test_one_pass_is_enough_for_the_mark_cap_and_nfc(raw: str, normalized: str) -> None:
    once = normalize_review_text(raw)

    assert once == normalized
    assert unicodedata.is_normalized("NFC", once)


@pytest.mark.parametrize("rating", [1, 2, 5])
def test_accepts_an_integer_rating_from_one_to_five(rating: int) -> None:
    assert validated_rating(rating) == rating


@pytest.mark.parametrize("rating", [-1, 0, 6, True, False, "5", 5.0, None, 10**30])
def test_rejects_every_other_rating(rating: object) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        validated_rating(rating)

    assert (raised.value.field, raised.value.violation) == (ReviewField.RATING, RuleViolation.INVALID)


@pytest.mark.parametrize(
    "text",
    [
        "x" * 10,
        "x" * 1000,
        "🧠" * 1000,
        f"{ZERO_WIDTH_SPACE * 500}{'x' * 1000}",
        f"{COMBINING_ACUTE}{'x' * 10}",
        f"{chr(0xFFFF) * 500}{'x' * 1000}",
    ],
)
def test_accepts_text_whose_normalized_length_is_inside_the_limits(text: str) -> None:
    assert 10 <= len(validated_text(text)) <= 1000


@pytest.mark.parametrize(
    ("text", "violation"),
    [
        ("x" * 9, RuleViolation.TOO_SHORT),
        (" " * 30, RuleViolation.TOO_SHORT),
        (HANGUL_FILLER * 30, RuleViolation.TOO_SHORT),
        (BRAILLE_BLANK * 30, RuleViolation.TOO_SHORT),
        (f"{'x' * 9}{HANGUL_FILLER}", RuleViolation.TOO_SHORT),
        (f"{COMBINING_ACUTE} " * 6, RuleViolation.TOO_SHORT),
        (f"great course, see example{BRAILLE_BLANK}.com", RuleViolation.LINKS_NOT_ALLOWED),
        (ZERO_WIDTH_SPACE * 30, RuleViolation.TOO_SHORT),
        (f"{'x' * 9}{ZERO_WIDTH_SPACE}", RuleViolation.TOO_SHORT),
        ("\x00" * 12, RuleViolation.TOO_SHORT),
        (ZERO_WIDTH_JOINER * 12, RuleViolation.TOO_SHORT),
        (f"x{COMBINING_ACUTE * 999}", RuleViolation.TOO_SHORT),
        (f"ab{chr(10) * 600}cd", RuleViolation.TOO_SHORT),
        (f"{COMBINING_ACUTE}{'x' * 9}", RuleViolation.TOO_SHORT),
        (f" {COMBINING_ACUTE}{'x' * 9}", RuleViolation.TOO_SHORT),
        (chr(0xFFFE) * 30, RuleViolation.TOO_SHORT),
        (f"{'x' * 5}{chr(0xE0FFF) * 10}{'x' * 4}", RuleViolation.TOO_SHORT),
        (f"great course, see example{chr(0xFFFF)}.com", RuleViolation.LINKS_NOT_ALLOWED),
        ("x" * 1001, RuleViolation.TOO_LONG),
        ("🧠" * 1001, RuleViolation.TOO_LONG),
        ("great course, see example.com", RuleViolation.LINKS_NOT_ALLOWED),
    ],
)
def test_rejects_text_that_breaks_a_rule_after_normalization(text: str, violation: RuleViolation) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        validated_text(text)

    assert (raised.value.field, raised.value.violation) == (ReviewField.TEXT, violation)


def test_a_new_review_is_pending_with_the_given_id_and_time() -> None:
    review = new_pending_review(
        ReviewSubmission(rating=4, text="  A clear course.  ", lang=Language.EN, name=" Anna "), REVIEW_ID, T0
    )

    assert review == StoredReview(
        id=REVIEW_ID,
        rating=4,
        text="A clear course.",
        lang=Language.EN,
        status=ReviewStatus.PENDING,
        created_at=T0,
        name="Anna",
    )


def stored(status: ReviewStatus, translations: dict[Language, str] | None = None) -> StoredReview:
    return StoredReview(
        id=REVIEW_ID,
        rating=5,
        text="Отличный курс.",
        lang=Language.RU,
        status=status,
        created_at=T0,
        translations=translations or {},
    )


@pytest.mark.parametrize("status", [ReviewStatus.PENDING, ReviewStatus.REJECTED])
@pytest.mark.parametrize("lang", list(Language))
def test_never_publishes_a_review_that_is_not_approved(status: ReviewStatus, lang: Language) -> None:
    assert publish(stored(status, {Language.EN: "Great course."}), lang) is None


def test_publishes_the_original_in_its_own_language() -> None:
    published = publish(stored(ReviewStatus.APPROVED, {Language.EN: "Great course."}), Language.RU)

    assert published is not None
    assert (published.text, published.lang, published.translated) == ("Отличный курс.", Language.RU, False)


def test_publishes_the_translation_when_one_exists() -> None:
    published = publish(stored(ReviewStatus.APPROVED, {Language.EN: "Great course."}), Language.EN)

    assert published is not None
    assert (published.text, published.lang, published.translated) == ("Great course.", Language.EN, True)


@pytest.mark.parametrize("translations", [{}, {Language.EN: ""}])
def test_falls_back_to_the_original_when_no_translation_exists(translations: dict[Language, str]) -> None:
    published = publish(stored(ReviewStatus.APPROVED, translations), Language.EN)

    assert published is not None
    assert (published.text, published.lang, published.translated) == ("Отличный курс.", Language.RU, False)


def test_ignores_a_translation_into_the_original_language() -> None:
    review = replace(stored(ReviewStatus.APPROVED), translations={Language.RU: "Подмена."})

    published = publish(review, Language.RU)

    assert published is not None
    assert (published.text, published.translated) == ("Отличный курс.", False)


@pytest.mark.parametrize("lang", list(Language))
def test_every_language_has_a_distinct_counterpart_that_leads_back(lang: Language) -> None:
    assert other_language(lang) is not lang
    assert other_language(other_language(lang)) is lang


@pytest.mark.parametrize(
    ("raw", "stored"),
    [
        ("ok", "ok"),
        (" ok \r\n", "ok"),
        ("🧠🧠", "🧠🧠"),
        (f"{ZERO_WIDTH_SPACE}ok{ZERO_WIDTH_SPACE}", "ok"),
        ("x" * 1000, "x" * 1000),
        ("👩\u200d🔬!", "👩\u200d🔬!"),
        (f"{HANGUL_FILLER}ok{BRAILLE_BLANK}", "ok"),
        (f"x{COMBINING_ACUTE * 4}{ZERO_WIDTH_JOINER * 2}{COMBINING_ACUTE}!", f"x{COMBINING_ACUTE * 4}!"),
        (f"e{ZERO_WIDTH_JOINER * 2}{COMBINING_ACUTE}!", "é!"),
    ],
)
def test_a_translation_needs_two_visible_characters_and_is_stored_normalized(raw: str, stored: str) -> None:
    assert validated_translation(raw) == stored


@pytest.mark.parametrize(
    ("raw", "violation"),
    [
        ("", RuleViolation.TOO_SHORT),
        ("a", RuleViolation.TOO_SHORT),
        (f" a{ZERO_WIDTH_SPACE}{BYTE_ORDER_MARK} ", RuleViolation.TOO_SHORT),
        ("🧠", RuleViolation.TOO_SHORT),
        (HANGUL_FILLER * 5, RuleViolation.TOO_SHORT),
        (f"a{HALFWIDTH_HANGUL_FILLER}", RuleViolation.TOO_SHORT),
        (COMBINING_ACUTE * 2, RuleViolation.TOO_SHORT),
        (f"{COMBINING_ACUTE}a", RuleViolation.TOO_SHORT),
        (f"a{chr(0xFDD0)}", RuleViolation.TOO_SHORT),
        ("x" * 1001, RuleViolation.TOO_LONG),
        ("go to example.com", RuleViolation.LINKS_NOT_ALLOWED),
        ("https://x", RuleViolation.LINKS_NOT_ALLOWED),
    ],
)
def test_a_translation_follows_the_review_text_rules_except_the_minimum(
    raw: str, violation: RuleViolation
) -> None:
    with pytest.raises(ReviewRuleError) as caught:
        validated_translation(raw)

    assert (caught.value.field, caught.value.violation) == (ReviewField.TEXT, violation)


def test_the_review_minimum_still_applies_to_review_text() -> None:
    with pytest.raises(ReviewRuleError):
        validated_text("ok")


@pytest.mark.parametrize(
    ("translation", "original"),
    [
        ("Хороший курс.", "Хороший курс."),
        ("хороший курс.".upper(), "хороший курс."),
        ("STRASSE gut", "straße gut"),
        ("\u0439od", "\u0438\u0306od"),
        (" Good\u200b course ", "Good course"),
        ("Good\tcourse", "Good course"),
        ("课程很好", "课程很好"),
        ("Good course", f"{COMBINING_ACUTE}Good course{chr(0xFFFE)}"),
    ],
    ids=["exact", "case", "casefold", "nfc-nfd", "invisible-and-trim", "tab", "cjk", "legacy-leading-mark"],
)
def test_a_translation_equal_to_the_original_after_normalization_and_case_is_untranslated(
    translation: str, original: str
) -> None:
    assert is_untranslated(translation, original)


@pytest.mark.parametrize(
    ("translation", "original"),
    [
        ("Good course.", "Хороший курс."),
        ("Good course!", "Good course."),
        ("Good  course", "Good course"),
        ("👍👍👍", "👍👍👍"),
        ("10/10 !!!", "10/10 !!!"),
        ("★★★★★ 5+", "★★★★★ 5+"),
        ("👍👍👍", f"{HANGUL_FILLER}👍👍👍"),
    ],
    ids=[
        "translated",
        "punctuation",
        "inner-space",
        "emoji-only",
        "digits-only",
        "symbols-only",
        "legacy-filler",
    ],
)
def test_a_different_text_or_one_without_letters_is_not_untranslated(translation: str, original: str) -> None:
    assert not is_untranslated(translation, original)


LEFT_TO_RIGHT_MARK = chr(0x200E)
RIGHT_TO_LEFT_MARK = chr(0x200F)
FIRST_STRONG_ISOLATE = chr(0x2068)
POP_DIRECTIONAL_ISOLATE = chr(0x2069)
ARABIC_LETTER_MARK = chr(0x061C)
NARROW_NO_BREAK_SPACE = chr(0x202F)
NEXT_LINE = chr(0x85)
VARIATION_SELECTOR = chr(0xFE0F)
SCIENTIST = f"👩{ZERO_WIDTH_JOINER}🔬"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        NO_BREAK_SPACE,
        NARROW_NO_BREAK_SPACE,
        IDEOGRAPHIC_SPACE,
        ZERO_WIDTH_SPACE,
        ZERO_WIDTH_JOINER,
        BYTE_ORDER_MARK,
        RIGHT_TO_LEFT_OVERRIDE,
        LONE_SURROGATE,
        "\t\n\r\v\f",
        f"{LINE_SEPARATOR}{NEXT_LINE}\x00",
        f"{ZERO_WIDTH_SPACE} {SOFT_HYPHEN} {PRIVATE_USE}",
        *FILLERS,
        HANGUL_FILLER * (MAX_NAME_LENGTH + 10),
        f"{RIGHT_TO_LEFT_MARK}{HANGUL_FILLER}",
        f"{HANGUL_FILLER} {HALFWIDTH_HANGUL_FILLER}\n{BRAILLE_BLANK}",
        COMBINING_ACUTE,
        COMBINING_ACUTE * 30,
        EMOJI_VARIATION_SELECTOR,
        f"{COMBINING_ACUTE}{ZERO_WIDTH_JOINER}{COMBINING_ACUTE}",
        chr(0xFFFE),
        chr(0x10FFFF) * (MAX_NAME_LENGTH + 10),
        f"{chr(0x2065)} {chr(0xFFF0)} {chr(0xE0000)}",
        f"{COMBINING_ACUTE}{chr(0xFDEF)}{COMBINING_ACUTE}",
    ],
)
def test_a_name_that_is_blank_after_normalization_is_required(raw: str) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        validated_name(raw)

    assert (raised.value.field, raised.value.violation) == (ReviewField.NAME, RuleViolation.REQUIRED)


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        (" Анна ", "Анна"),
        ("Anna\nMaria", "Anna Maria"),
        ("Anna\r\nMaria", "Anna Maria"),
        (f"Anna{LINE_SEPARATOR}Maria", "Anna Maria"),
        (f"Anna{NEXT_LINE}Maria", "Anna Maria"),
        ("Anna\tMaria", "Anna Maria"),
        ("Anna  \n\n  Maria", "Anna Maria"),
        (f"Anna{NO_BREAK_SPACE}Maria", "Anna Maria"),
        (f"Anna{NARROW_NO_BREAK_SPACE}{IDEOGRAPHIC_SPACE}Maria", "Anna Maria"),
        (f"An{ZERO_WIDTH_SPACE}na", "Anna"),
        (f"{RIGHT_TO_LEFT_OVERRIDE}anna", "anna"),
        (f"{LEFT_TO_RIGHT_MARK}a{RIGHT_TO_LEFT_MARK}b{ARABIC_LETTER_MARK}c", "abc"),
        (f"{FIRST_STRONG_ISOLATE}anna{POP_DIRECTIONAL_ISOLATE}", "anna"),
        ("nul\x00name", "nulname"),
        (f"a{LONE_SURROGATE}", "a"),
        (f"e{COMBINING_ACUTE}", "é"),
        (f"x{COMBINING_ACUTE * 10}", f"x{COMBINING_ACUTE * 4}"),
        (SCIENTIST, SCIENTIST),
        (f"a{ZERO_WIDTH_JOINER} b", "a b"),
        (f"❤{VARIATION_SELECTOR}", f"❤{VARIATION_SELECTOR}"),
        ("דוד", "דוד"),
        ("محمد", "محمد"),
        ("Anna אבי", "Anna אבי"),
        ("a|b:c", "a|b:c"),
        ("36:00000000-0000-0000-0000-000000000001|", "36:00000000-0000-0000-0000-000000000001|"),
        ("J.R.R. Tolkien", "J.R.R. Tolkien"),
        ("г.Москва", "г.Москва"),
        ("<b>Anna</b>", "<b>Anna</b>"),
        ("x" * MAX_NAME_LENGTH, "x" * MAX_NAME_LENGTH),
        ("🧠" * MAX_NAME_LENGTH, "🧠" * MAX_NAME_LENGTH),
        (f"  {'ж' * MAX_NAME_LENGTH}\n ", "ж" * MAX_NAME_LENGTH),
        (f"{'x' * MAX_NAME_LENGTH}{ZERO_WIDTH_SPACE * 20}", "x" * MAX_NAME_LENGTH),
        (f"{'x' * MAX_NAME_LENGTH}{HANGUL_FILLER * 10}", "x" * MAX_NAME_LENGTH),
        (f"{'x' * 25}{BRAILLE_BLANK * 30}{'x' * 25}", "x" * MAX_NAME_LENGTH),
        (f"{HANGUL_FILLER}Anna{HANGUL_FILLER}", "Anna"),
        (f"Anna{BRAILLE_BLANK}Maria", "AnnaMaria"),
        (f"Anna {HALFWIDTH_HANGUL_FILLER} Maria", "Anna Maria"),
        (f"{HANGUL_FILLER}דוד", "דוד"),
        ("김민준", "김민준"),
        ("🧠", "🧠"),
        (f"q{COMBINING_ACUTE * 50}", f"q{COMBINING_ACUTE * 4}"),
        ("не указано", "не указано"),
        (f"{COMBINING_ACUTE}{'x' * MAX_NAME_LENGTH}", "x" * MAX_NAME_LENGTH),
        (f" {COMBINING_ACUTE}Anna", "Anna"),
        (f"{'x' * MAX_NAME_LENGTH}{chr(0xFFFF) * 10}", "x" * MAX_NAME_LENGTH),
        (f"{'x' * 25}{chr(0xE01F0) * 30}{'x' * 25}", "x" * MAX_NAME_LENGTH),
        (f"Anna{chr(0xE0100)}", f"Anna{chr(0xE0100)}"),
        (f"Anna {chr(0x1FAE9)}", f"Anna {chr(0x1FAE9)}"),
    ],
)
def test_a_name_is_normalized_to_one_visible_line(raw: str, name: str) -> None:
    assert validated_name(raw) == name


@pytest.mark.parametrize(
    "raw",
    [
        "x" * (MAX_NAME_LENGTH + 1),
        "🧠" * (MAX_NAME_LENGTH + 1),
        f"{'x' * 25} {'x' * 25}",
        SCIENTIST * 17,
        f"{'e' * MAX_NAME_LENGTH}{COMBINING_ACUTE}{COMBINING_ACUTE}",
        f"{COMBINING_ACUTE}{'x' * (MAX_NAME_LENGTH + 1)}",
        f"{'x' * (MAX_NAME_LENGTH + 1)}{chr(0xFFFE)}",
    ],
)
def test_a_name_longer_than_the_limit_in_code_points_is_too_long(raw: str) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        validated_name(raw)

    assert (raised.value.field, raised.value.violation) == (ReviewField.NAME, RuleViolation.TOO_LONG)


@pytest.mark.parametrize(
    "raw",
    [
        "site.com",
        "Anna from t.me/anna",
        "www.anna",
        "https://x",
        "anna@mail.ru",
        f"site{BRAILLE_BLANK}.com",
        f"site{HANGUL_FILLER}.com",
        f"site.{HALFWIDTH_HANGUL_FILLER}com",
        f"site{chr(0xFFFF)}.com",
        f"site.{chr(0xE0FFF)}com",
    ],
)
def test_a_name_with_a_link_is_refused(raw: str) -> None:
    with pytest.raises(ReviewRuleError) as raised:
        validated_name(raw)

    assert (raised.value.field, raised.value.violation) == (
        ReviewField.NAME,
        RuleViolation.LINKS_NOT_ALLOWED,
    )


def test_the_name_normalization_is_idempotent() -> None:
    once = normalize_author_name(f" {ZERO_WIDTH_SPACE}e{COMBINING_ACUTE}\r\n{NO_BREAK_SPACE}x{TAG_LETTER_A} ")

    assert normalize_author_name(once) == once == "é x"


def test_a_pending_review_keeps_the_validated_name() -> None:
    named = ReviewSubmission(rating=5, text="A clear course.", lang=Language.EN, name="  Anna\nMaria ")

    assert new_pending_review(named, REVIEW_ID, T0).name == "Anna Maria"


def test_a_pending_review_with_a_blank_name_is_refused_as_required() -> None:
    blank = ReviewSubmission(rating=5, text="A clear course.", lang=Language.EN, name=f" {ZERO_WIDTH_SPACE} ")

    with pytest.raises(ReviewRuleError) as raised:
        new_pending_review(blank, REVIEW_ID, T0)

    assert (raised.value.field, raised.value.violation) == (ReviewField.NAME, RuleViolation.REQUIRED)


def test_a_pending_review_reports_a_bad_text_before_a_blank_name() -> None:
    both = ReviewSubmission(rating=5, text="short", lang=Language.EN, name="")

    with pytest.raises(ReviewRuleError) as raised:
        new_pending_review(both, REVIEW_ID, T0)

    assert (raised.value.field, raised.value.violation) == (ReviewField.TEXT, RuleViolation.TOO_SHORT)


def test_a_pending_review_with_a_bad_name_is_refused_on_the_name() -> None:
    submission = ReviewSubmission(rating=5, text="A clear course.", lang=Language.EN, name="x" * 51)

    with pytest.raises(ReviewRuleError) as raised:
        new_pending_review(submission, REVIEW_ID, T0)

    assert raised.value.field is ReviewField.NAME


@pytest.mark.parametrize("original", list(Language))
@pytest.mark.parametrize("lang", list(Language))
@pytest.mark.parametrize("name", ["Анна", None])
def test_the_name_is_published_unchanged_in_both_languages(
    original: Language, lang: Language, name: str | None
) -> None:
    review = StoredReview(
        id=REVIEW_ID,
        rating=5,
        text="Отличный курс.",
        lang=original,
        status=ReviewStatus.APPROVED,
        created_at=T0,
        translations={other_language(original): "A great course."},
        name=name,
    )

    published = publish(review, lang)

    assert published is not None
    assert published.name == name


HOSTILE_POOLS = (
    "aZ09 .|:-_",
    "абвЖЯ דוד محمد",
    "🧠👩🔬❤",
    "".join(
        chr(code) for code in (0x00, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x1F, 0x7F, 0x85, 0xA0, 0x3000, 0x202F)
    ),
    "".join(chr(code) for code in (0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x202E, 0x2066, 0x2069, 0x061C)),
    "".join(chr(code) for code in (0xFEFF, 0x00AD, 0xE000, 0xE0061, 0xD800, 0x2028, 0x2029, 0xFE0F)),
    "".join(chr(code) for code in (0x0301, 0x0300, 0x030A, 0x0350, 0x0327, 0x1100, 0x1161, 0x11A8)),
    "".join(
        (*FILLERS, COMBINING_GRAPHEME_JOINER, EMOJI_VARIATION_SELECTOR, COMBINING_KEYCAP, DEVANAGARI_VISARGA)
    ),
    "".join(
        chr(code)
        for code in (
            0xFFFE,
            0xFFFF,
            0xFDD0,
            0x10FFFF,
            0x2065,
            0xFFF0,
            0xE0000,
            0xE0FFF,
            0xE0100,
            0x0378,
            0x1FAE9,
        )
    ),
)
REMOVED_CATEGORIES = frozenset({"Cc", "Cf", "Cs", "Co"})
REMOVED_FROM_NAMES = REMOVED_CATEGORIES | {"Zl", "Zp"}


def hostile_name(generator: random.Random) -> str:
    pool = "".join(generator.sample(HOSTILE_POOLS, generator.randint(1, len(HOSTILE_POOLS))))
    return "".join(generator.choice(pool) for _ in range(generator.randint(0, 80)))


def longest_combining_run(text: str) -> int:
    longest = run = 0
    for character in text:
        run = run + 1 if unicodedata.category(character) in COMBINING_CATEGORIES else 0
        longest = max(longest, run)
    return longest


def has_visible_base(text: str) -> bool:
    return any(
        not character.isspace()
        and character != ZERO_WIDTH_JOINER
        and unicodedata.category(character) not in COMBINING_CATEGORIES
        for character in text
    )


def has_stray_joiner(text: str) -> bool:
    padded = f" {text} "
    return any(
        character == ZERO_WIDTH_JOINER
        and (
            padded[index - 1].isspace()
            or padded[index + 1].isspace()
            or ZERO_WIDTH_JOINER in (padded[index - 1], padded[index + 1])
        )
        for index, character in enumerate(padded)
    )


def assert_one_pass_invariants(normalize: Callable[[str], str], raw: str, case: int) -> str:
    once = normalize(raw)

    assert normalize(raw) == once, (case, raw)
    assert normalize(once) == once, (case, raw)
    assert unicodedata.is_normalized("NFC", once), (case, raw)
    assert once == once.strip(), (case, raw)
    assert once == "" or has_visible_base(once[0]), (case, raw)
    assert not any(is_unusable_code_point(character) for character in once), (case, raw)
    assert longest_combining_run(once) <= MAX_COMBINING_RUN, (case, raw)
    assert not has_stray_joiner(once), (case, raw)
    assert not BLANK_LOOKALIKES & set(once), (case, raw)
    assert all(
        unicodedata.category(character) not in REMOVED_CATEGORIES or character in {ZERO_WIDTH_JOINER, "\n"}
        for character in once
    ), (case, raw)
    return once


def test_one_pass_of_the_text_normalization_is_a_stable_fixed_point() -> None:
    generator = random.Random(4042)
    for case in range(3000):
        assert_one_pass_invariants(normalize_review_text, hostile_name(generator), case)


def test_one_pass_of_the_name_normalization_is_a_single_trimmed_visible_line_and_stable() -> None:
    generator = random.Random(4040)
    for case in range(3000):
        raw = hostile_name(generator)
        stored = assert_one_pass_invariants(normalize_author_name, raw, case)

        assert "  " not in stored, (case, raw)
        assert all(not character.isspace() or character == " " for character in stored), (case, raw)
        assert all(
            unicodedata.category(character) not in REMOVED_FROM_NAMES
            for character in stored
            if character != ZERO_WIDTH_JOINER
        ), (case, raw)


def validation_outcome(raw: str) -> str | ReviewRuleError:
    try:
        return validated_name(normalize_author_name(raw))
    except ReviewRuleError as error:
        return error


def test_any_name_after_the_transport_either_validates_to_a_stable_name_or_is_refused_on_the_name() -> None:
    generator = random.Random(4041)
    for case in range(3000):
        raw = hostile_name(generator)
        outcome = validation_outcome(raw)
        if isinstance(outcome, ReviewRuleError):
            assert outcome.field is ReviewField.NAME, (case, raw)
        else:
            assert 1 <= len(outcome) <= MAX_NAME_LENGTH, (case, raw)
            assert validated_name(outcome) == outcome, (case, raw)
