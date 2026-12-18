import asyncio
import logging
import random
import re
from dataclasses import replace
from datetime import timedelta
from uuid import UUID

import pytest

from neuroctivity.domain.review import Language, ReviewStatus, StoredReview, other_language, to_milliseconds
from neuroctivity.infrastructure import redis_scripts
from neuroctivity.infrastructure.redis_scripts import APPROVE_REVIEW, LIST_APPROVED, PUBLISHED_MEMBER, Script
from neuroctivity.infrastructure.redis_store import (
    LEGACY_MEMBER_FIELDS,
    MEMBER_FIELDS,
    MalformedRecordError,
    RedisKeys,
    RedisReviewStore,
    parse_listing,
    parse_published,
    parse_published_member,
)
from tests.fakes import T0
from tests.legacy_scripts import LEGACY_APPROVE_REVIEW, LEGACY_LIST_APPROVED
from tests.logs import logged_text
from tests.redis_runner import FakeRedisRunner

KEYS = RedisKeys("dev")
TOMBSTONE_SECONDS = 30 * 24 * 60 * 60
ENCODE = Script("encode_member", f"{PUBLISHED_MEMBER}\nreturn published_member(ARGV[1], {{unpack(ARGV, 2)}})")
CODE_POINT_POOLS = (
    "abcxyz XYZ0123456789|:|:.,!?-_",
    "абвгдеёжзийклмнопрстуфхцчшщъыьэюяАБВЖЯ",
    "🧠🙂🚀🌍🧪👩‍🔬",
    "中文字テスト한국",
    "éä",
    "\n",
)
MAX_TEXT = 1000
MAX_NAME = 50


def pending(
    number: int, minutes: int = 0, text: str = "Хороший курс.", lang: Language = Language.RU
) -> StoredReview:
    return StoredReview(
        id=UUID(int=number),
        rating=1 + number % 5,
        text=text,
        lang=lang,
        status=ReviewStatus.PENDING,
        created_at=T0 + timedelta(minutes=minutes),
    )


def named(review: StoredReview, name: str | None) -> StoredReview:
    return replace(review, name=name)


def approved(review: StoredReview, translation: str) -> StoredReview:
    return replace(
        review, status=ReviewStatus.APPROVED, translations={other_language(review.lang): translation}
    )


def store_for(runner: FakeRedisRunner) -> RedisReviewStore:
    return RedisReviewStore(runner, KEYS, TOMBSTONE_SECONDS)


def approve_new(runner: FakeRedisRunner, review: StoredReview, translation: str) -> ReviewStatus | None:
    store = store_for(runner)
    asyncio.run(store.add_pending(review))
    return asyncio.run(store.approve(review.id, other_language(review.lang), translation))


def approve_legacy(runner: FakeRedisRunner, review: StoredReview, translation: str) -> None:
    asyncio.run(store_for(runner).add_pending(review))
    keys = [KEYS.review(review.id), KEYS.index(ReviewStatus.PENDING), KEYS.index(ReviewStatus.APPROVED)]
    args = [
        str(review.id),
        ReviewStatus.PENDING.value,
        ReviewStatus.APPROVED.value,
        f"translation_{other_language(review.lang).value}",
        translation,
    ]
    assert asyncio.run(runner.run(LEGACY_APPROVE_REVIEW, keys, args)) == b"pending"


def legacy_list(runner: FakeRedisRunner, limit: int) -> list[StoredReview]:
    keys = [KEYS.index(ReviewStatus.APPROVED)]
    return parse_listing(asyncio.run(runner.run(LEGACY_LIST_APPROVED, keys, [str(limit), KEYS.review()])))


def listed(runner: FakeRedisRunner, limit: int = 50) -> list[StoredReview]:
    return list(asyncio.run(store_for(runner).list_approved(limit)).reviews)


def projection_size(runner: FakeRedisRunner) -> int:
    return int(runner.redis.zcard(KEYS.published()))


def snapshot(runner: FakeRedisRunner) -> dict[bytes, object]:
    state: dict[bytes, object] = {}
    for key in sorted(runner.redis.scan_iter("dev:*")):
        kind = runner.redis.type(key)
        if kind == b"hash":
            state[key] = runner.redis.hgetall(key)
        elif kind == b"zset":
            state[key] = runner.redis.zrange(key, 0, -1, withscores=True)
        else:
            state[key] = runner.redis.get(key)
    return state


def encode(values: list[str]) -> bytes:
    member = asyncio.run(FakeRedisRunner().run(ENCODE, [], values))
    assert isinstance(member, bytes)
    return member


def member_values(review: StoredReview) -> list[str]:
    return [
        str(review.id),
        review.status.value,
        str(to_milliseconds(review.created_at)),
        str(review.rating),
        review.text,
        review.lang.value,
        *(review.translations.get(lang, "") for lang in Language),
        review.name or "",
    ]


def generated_text(generator: random.Random, minimum: int) -> str:
    length = generator.randint(minimum, MAX_TEXT)
    pool = "".join(generator.sample(CODE_POINT_POOLS, generator.randint(1, len(CODE_POINT_POOLS))))
    text = "".join(generator.choice(pool) for _ in range(length))
    return text if text.strip() else f"x{text[1:]}"


EDGE_TEXTS = [
    pytest.param("Отличный курс про мозг.", "A great course about the brain.", id="cyrillic"),
    pytest.param("🧠" * 10, "🧠🙂", id="four-byte-emoji"),
    pytest.param("a|b:c 12:x|3:yy|", "|:|:||::", id="separators-inside"),
    pytest.param("36:00000000-0000-0000-0000-000000000001|", "8:approved|", id="looks-like-a-member"),
    pytest.param("first line\nsecond line\n\nthird", "one\ntwo", id="newlines"),
    pytest.param("nul \x00 rtl \u202e zwsp \u200b end", "\x00|\u202e:", id="raw-controls-from-a-legacy-hash"),
    pytest.param("🧠" * MAX_TEXT, "ж" * MAX_TEXT, id="maximum-length-in-bytes"),
    pytest.param("x" * MAX_TEXT, "👩‍🔬" * 333, id="maximum-length-ascii"),
]


@pytest.mark.parametrize(("text", "translation"), EDGE_TEXTS)
def test_an_approved_review_comes_back_exactly_through_the_lua_builder_and_the_byte_parser(
    text: str, translation: str
) -> None:
    runner = FakeRedisRunner()
    review = pending(7, text=text)

    assert approve_new(runner, review, translation) is ReviewStatus.PENDING

    assert listed(runner) == [approved(review, translation)]
    assert listed(runner) == legacy_list(runner, 50)


def test_the_original_language_slot_stays_empty_and_means_no_translation() -> None:
    runner = FakeRedisRunner()
    review = pending(3, lang=Language.EN, text="An English review.")
    approve_new(runner, review, "Русский перевод.")

    [stored] = listed(runner)

    assert stored.translations == {Language.RU: "Русский перевод."}
    assert Language.EN not in stored.translations


def test_the_round_trip_holds_for_generated_strings() -> None:
    generator = random.Random(2611)
    for number in range(400):
        lang = generator.choice(list(Language))
        translation = generated_text(generator, 1) if generator.random() < 0.8 else ""
        name = generated_text(generator, 1)[:MAX_NAME] if generator.random() < 0.5 else None
        review = replace(
            named(pending(number, minutes=number, text=generated_text(generator, 1), lang=lang), name),
            status=ReviewStatus.APPROVED,
            translations={other_language(lang): translation} if translation else {},
        )

        assert parse_published_member(encode(member_values(review))) == review, number


def test_lengths_are_bytes_so_a_member_measured_in_code_points_is_refused() -> None:
    review = approved(pending(1, text="🧠" * 10), "🧠🙂")
    values = member_values(review)
    in_code_points = "|".join(f"{len(value)}:{value}" for value in values).encode()

    assert parse_published_member(encode(values)) == review
    with pytest.raises(MalformedRecordError):
        parse_published_member(in_code_points)


GOOD = approved(pending(1), "Good course.")


def good_member() -> bytes:
    return encode(member_values(GOOD))


def with_value(index: int, value: str) -> bytes:
    values = member_values(GOOD)
    values[index] = value
    return encode(values)


DAMAGED = [
    pytest.param(b"", id="empty"),
    pytest.param(b"36", id="no-colon"),
    pytest.param(b"x:abc", id="length-not-a-number"),
    pytest.param(b"-3:abc", id="negative-length"),
    pytest.param(b"+3:abc", id="signed-length"),
    pytest.param(b"\xd9\xa3:abc", id="non-ascii-digit-length"),
    pytest.param(b"99:abc", id="length-past-the-end"),
    pytest.param(b"3:abcX3:def", id="no-separator"),
    pytest.param(b"36:" + b"0" * 36 + b"|", id="trailing-separator"),
    pytest.param(b"2:\xff\xfe", id="invalid-utf8"),
    pytest.param(b"1" * 5000 + b":a", id="huge-length"),
    pytest.param("separator-replaced", id="one-separator-replaced"),
    pytest.param("signed-field-length", id="one-signed-field-length"),
    pytest.param("last-field-without-colon", id="last-field-without-colon"),
    pytest.param("too-few", id="too-few-fields"),
    pytest.param("too-many", id="too-many-fields"),
    pytest.param("bad-id", id="bad-id"),
    pytest.param("bad-status", id="bad-status"),
    pytest.param("bad-time", id="bad-time"),
    pytest.param("bad-rating", id="bad-rating"),
    pytest.param("bad-lang", id="bad-lang"),
    pytest.param("empty-text", id="empty-text"),
    pytest.param("long-text", id="text-too-long"),
    pytest.param("long-translation", id="translation-too-long"),
    pytest.param("long-name", id="name-too-long"),
    pytest.param(5, id="integer"),
    pytest.param(None, id="null"),
    pytest.param([b"1:a"], id="list"),
]


def without_last_colon(review: StoredReview) -> bytes:
    prefix = encode(member_values(review)[:-1]) + b"|"
    length = next(str(n) for n in range(len(prefix), 2 * len(prefix)) if n == len(prefix) + len(str(n)) + 1)
    return prefix + length.encode() + b"x"


def damaged_member(case: object) -> object:
    named = {
        "separator-replaced": lambda: good_member().replace(b"|", b"X", 1),
        "signed-field-length": lambda: good_member().replace(b"|8:", b"|+8:", 1),
        "last-field-without-colon": lambda: without_last_colon(GOOD),
        "too-few": lambda: encode(member_values(GOOD)[:-2]),
        "too-many": lambda: encode([*member_values(GOOD), "extra"]),
        "bad-id": lambda: with_value(0, "not-a-uuid"),
        "bad-status": lambda: with_value(1, "published"),
        "bad-time": lambda: with_value(2, "yesterday"),
        "bad-rating": lambda: with_value(3, "6"),
        "bad-lang": lambda: with_value(5, "de"),
        "empty-text": lambda: with_value(4, ""),
        "long-text": lambda: with_value(4, "x" * (MAX_TEXT + 1)),
        "long-translation": lambda: with_value(7, "x" * (MAX_TEXT + 1)),
        "long-name": lambda: with_value(8, "x" * (MAX_NAME + 1)),
    }
    return named[case]() if isinstance(case, str) else case


@pytest.mark.parametrize("case", DAMAGED)
def test_a_damaged_member_is_skipped_logged_and_the_good_ones_kept(
    case: object, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        reviews = parse_published([good_member(), damaged_member(case), good_member()])

    assert reviews == [GOOD, GOOD]
    assert [record.message for record in caplog.records] == ["review_record_skipped"]


def test_a_damaged_member_never_puts_review_text_in_the_logs(caplog: pytest.LogCaptureFixture) -> None:
    secret = "Секретный текст отзыва 🧠"
    member = with_value(1, "published").replace(b"Good course.", secret.encode())

    with caplog.at_level(logging.DEBUG):
        assert parse_published([member]) == []

    assert secret not in logged_text(caplog)
    assert "Секрет" not in logged_text(caplog)


def test_bytes_from_a_redis_client_and_strings_from_the_rest_api_read_the_same() -> None:
    member = good_member()

    assert parse_published([member.decode()]) == parse_published([member]) == [GOOD]


def legacy_reviews(runner: FakeRedisRunner, count: int) -> None:
    for number in range(1, count + 1):
        review = pending(number, minutes=number // 3, lang=list(Language)[number % 2])
        approve_legacy(runner, review, f"Translation {number}.")


@pytest.mark.parametrize("limit", [1, 3, 49, 50, 100])
def test_the_first_read_migrates_the_legacy_layout_and_answers_exactly_like_the_legacy_read(
    limit: int,
) -> None:
    runner = FakeRedisRunner()
    legacy_reviews(runner, 60)
    expected = legacy_list(runner, limit)

    assert listed(runner, limit) == expected
    assert projection_size(runner) == 60
    assert listed(runner, limit) == expected


@pytest.mark.parametrize("path", ["read", "approve"])
def test_the_projection_orders_by_time_not_by_id(path: str) -> None:
    runner = FakeRedisRunner()
    for number in range(1, 6):
        approve_legacy(runner, pending(number, minutes=10 - number), "Older ids are newer.")
    if path == "approve":
        approve_new(runner, pending(9, minutes=0), "Oldest.")

    expected = [1, 2, 3, 4, 5] if path == "read" else [1, 2, 3, 4, 5, 9]
    assert [review.id.int for review in listed(runner)] == expected
    assert listed(runner) == legacy_list(runner, 50)


def test_reviews_with_the_same_time_keep_the_legacy_order() -> None:
    runner = FakeRedisRunner()
    for number in (3, 1, 2, 0xFFFF, 0xFF):
        approve_legacy(runner, pending(number), "Same time.")

    assert [review.id.int for review in listed(runner)] == [0xFFFF, 0xFF, 3, 2, 1]
    assert listed(runner) == legacy_list(runner, 50)


def test_a_migration_larger_than_one_batch_keeps_every_review() -> None:
    runner = FakeRedisRunner()
    legacy_reviews(runner, 300)

    assert listed(runner, 100) == legacy_list(runner, 100)
    assert projection_size(runner) == 300


def test_without_any_approved_review_the_read_is_empty_and_builds_nothing() -> None:
    runner = FakeRedisRunner()
    asyncio.run(store_for(runner).add_pending(pending(1)))

    assert listed(runner) == []
    assert not runner.redis.exists(KEYS.published())


def test_a_legacy_hash_that_is_missing_or_damaged_is_skipped_like_the_legacy_read() -> None:
    runner = FakeRedisRunner()
    legacy_reviews(runner, 3)
    runner.redis.delete(KEYS.review(UUID(int=2)))
    runner.redis.hset(KEYS.review(UUID(int=3)), "rating", "9")

    assert [review.id.int for review in listed(runner)] == [1]
    assert listed(runner) == legacy_list(runner, 50)


def test_a_review_approved_by_old_code_is_missing_only_until_the_next_approve() -> None:
    runner = FakeRedisRunner()
    approve_new(runner, pending(1, minutes=1), "First.")
    approve_legacy(runner, pending(2, minutes=2), "Old code.")

    assert [review.id.int for review in listed(runner)] == [1]

    approve_new(runner, pending(3, minutes=3), "Heals.")

    assert [review.id.int for review in listed(runner)] == [3, 2, 1]
    assert listed(runner) == legacy_list(runner, 50)


def test_deleting_the_projection_rebuilds_it_on_the_next_read() -> None:
    runner = FakeRedisRunner()
    approve_new(runner, pending(1, minutes=1), "First.")
    approve_legacy(runner, pending(2, minutes=2), "Old code.")

    runner.redis.delete(KEYS.published())

    assert [review.id.int for review in listed(runner)] == [2, 1]


def test_the_first_new_approve_on_a_legacy_layout_builds_the_whole_projection() -> None:
    runner = FakeRedisRunner()
    legacy_reviews(runner, 5)

    approve_new(runner, pending(9, minutes=9), "New.")

    assert projection_size(runner) == 6
    assert listed(runner) == legacy_list(runner, 50)


def test_old_code_still_reads_everything_after_new_approvals() -> None:
    runner = FakeRedisRunner()
    legacy_reviews(runner, 2)
    for number in (5, 6):
        approve_new(runner, pending(number, minutes=number), f"New {number}.")

    assert [review.id.int for review in legacy_list(runner, 50)] == [6, 5, 2, 1]
    assert legacy_list(runner, 50) == listed(runner)


def test_a_pending_or_rejected_review_never_enters_the_projection() -> None:
    runner = FakeRedisRunner()
    store = store_for(runner)
    approve_new(runner, pending(1), "Approved.")
    for number in (2, 3):
        asyncio.run(store.add_pending(pending(number)))
    asyncio.run(store.reject(UUID(int=3)))

    assert projection_size(runner) == 1
    assert [review.id.int for review in listed(runner)] == [1]


@pytest.mark.parametrize("decision", ["reject", "approve"])
def test_a_decision_on_an_approved_review_changes_nothing_so_the_projection_cannot_go_stale(
    decision: str,
) -> None:
    runner = FakeRedisRunner()
    store = store_for(runner)
    review = pending(1)
    approve_new(runner, review, "Original translation.")
    before = snapshot(runner)

    if decision == "reject":
        outcome = asyncio.run(store.reject(review.id))
    else:
        outcome = asyncio.run(store.approve(review.id, Language.EN, "A different translation."))

    assert outcome is ReviewStatus.APPROVED
    assert snapshot(runner) == before
    assert listed(runner) == [approved(review, "Original translation.")]


WRITE_COMMAND = re.compile(r"'(HSET|HDEL|DEL|EXPIRE|ZADD|ZREM|SET|INCR|HINCRBY|PFADD|RENAME)'")
WRITING_SCRIPTS = {
    "create_review",
    "list_approved",
    "list_approved_after",
    "acquire_windows",
    "release_windows",
    "count_question",
    "claim_token",
    "approve_review",
    "reject_review",
    "list_pending",
    "record_visit",
    "remember_prompt",
}


def test_the_scripts_that_write_are_exactly_the_reviewed_ones() -> None:
    scripts = [value for value in vars(redis_scripts).values() if isinstance(value, Script)]

    assert {script.name for script in scripts if WRITE_COMMAND.search(script.source)} == WRITING_SCRIPTS


NAMED = replace(GOOD, name="Анна")

EDGE_NAMES = [
    pytest.param("Анна Мария", id="cyrillic"),
    pytest.param("🧠" * MAX_NAME, id="maximum-length-in-bytes"),
    pytest.param("x" * MAX_NAME, id="maximum-length-ascii"),
    pytest.param("a|b:c 3:x|", id="separators-inside"),
    pytest.param("36:00000000-0000-0000-0000-000000000001|", id="looks-like-a-member"),
    pytest.param("Anna אבי محمد", id="right-to-left"),
    pytest.param("👩\u200d🔬 e\u0301", id="joiner-and-combining"),
]


@pytest.mark.parametrize("name", EDGE_NAMES)
def test_a_named_review_comes_back_exactly_through_the_lua_builder_and_the_byte_parser(name: str) -> None:
    runner = FakeRedisRunner()
    review = named(pending(7), name)

    assert approve_new(runner, review, "Good course.") is ReviewStatus.PENDING

    assert listed(runner) == [approved(review, "Good course.")]
    assert listed(runner) == legacy_list(runner, 50)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        pytest.param(member_values(GOOD)[:-1], GOOD, id="legacy-eight-fields"),
        pytest.param(member_values(GOOD), GOOD, id="new-empty-name-slot"),
        pytest.param(member_values(NAMED), NAMED, id="new-with-name"),
        pytest.param([*member_values(GOOD)[:-1], " "], replace(GOOD, name=" "), id="name-kept-as-stored"),
    ],
)
def test_every_member_layout_parses_and_only_a_filled_slot_is_a_name(
    values: list[str], expected: StoredReview
) -> None:
    assert parse_published_member(encode(values)) == expected


def test_the_new_layout_only_appends_the_name_so_a_legacy_member_is_its_prefix() -> None:
    assert MEMBER_FIELDS[:-1] == LEGACY_MEMBER_FIELDS
    assert MEMBER_FIELDS[-1] == "name"
    assert encode(member_values(GOOD)) == encode(member_values(GOOD)[:-1]) + b"|0:"


def stored_hash(runner: FakeRedisRunner, review: StoredReview) -> dict[bytes | str, bytes | str]:
    fields: dict[bytes | str, bytes | str] = runner.redis.hgetall(KEYS.review(review.id))
    return fields


def test_a_review_without_a_name_is_stored_exactly_like_a_legacy_hash() -> None:
    runner = FakeRedisRunner()
    asyncio.run(store_for(runner).add_pending(pending(1)))
    asyncio.run(store_for(runner).add_pending(named(pending(2), "Анна")))

    assert set(stored_hash(runner, pending(1))) == {b"rating", b"text", b"lang", b"status", b"created_at"}
    assert stored_hash(runner, pending(2))[b"name"] == "Анна".encode()


def test_a_rejected_review_keeps_neither_its_text_nor_its_name() -> None:
    runner = FakeRedisRunner()
    review = named(pending(1), "Анна")
    asyncio.run(store_for(runner).add_pending(review))

    assert asyncio.run(store_for(runner).reject(review.id)) is ReviewStatus.PENDING

    assert set(stored_hash(runner, review)) == {b"status", b"created_at"}


def previous_version_rebuild(runner: FakeRedisRunner) -> None:
    keys = [KEYS.published(), KEYS.index(ReviewStatus.APPROVED)]
    asyncio.run(runner.run(LIST_APPROVED, keys, ["50", KEYS.review(), *LEGACY_MEMBER_FIELDS]))


def previous_version_approve(runner: FakeRedisRunner, review: StoredReview, translation: str) -> None:
    asyncio.run(store_for(runner).add_pending(review))
    keys = [
        KEYS.review(review.id),
        KEYS.index(ReviewStatus.PENDING),
        KEYS.index(ReviewStatus.APPROVED),
        KEYS.published(),
    ]
    args = [
        str(review.id),
        ReviewStatus.PENDING.value,
        ReviewStatus.APPROVED.value,
        f"translation_{other_language(review.lang).value}",
        translation,
        KEYS.review(),
        *LEGACY_MEMBER_FIELDS,
    ]
    asyncio.run(runner.run(APPROVE_REVIEW, keys, args))


def test_a_projection_built_by_the_previous_version_is_read_and_a_delete_brings_the_names_back() -> None:
    runner = FakeRedisRunner()
    review = named(pending(1, minutes=1), "Анна")
    approve_new(runner, review, "First.")
    runner.redis.delete(KEYS.published())
    previous_version_rebuild(runner)

    assert listed(runner) == [replace(approved(review, "First."), name=None)]

    runner.redis.delete(KEYS.published())

    assert listed(runner) == [approved(review, "First.")]


def test_a_review_approved_by_an_in_flight_previous_version_misses_its_name_until_the_delete() -> None:
    runner = FakeRedisRunner()
    first = named(pending(1, minutes=1), "Анна")
    late = named(pending(2, minutes=2), "Мария")
    approve_new(runner, first, "First.")
    previous_version_approve(runner, late, "Late.")

    assert listed(runner) == [replace(approved(late, "Late."), name=None), approved(first, "First.")]

    runner.redis.delete(KEYS.published())

    assert listed(runner) == [approved(late, "Late."), approved(first, "First.")]


def test_the_healing_approve_rebuilds_the_names_of_reviews_approved_by_old_code() -> None:
    runner = FakeRedisRunner()
    approve_new(runner, pending(1, minutes=1), "First.")
    approve_legacy(runner, named(pending(2, minutes=2), "Анна"), "Old code.")

    approve_new(runner, named(pending(3, minutes=3), "Мария"), "Heals.")

    assert [(review.id.int, review.name) for review in listed(runner)] == [
        (3, "Мария"),
        (2, "Анна"),
        (1, None),
    ]
    assert listed(runner) == legacy_list(runner, 50)


def test_the_first_read_migrates_named_and_unnamed_legacy_reviews_with_their_names() -> None:
    runner = FakeRedisRunner()
    approve_legacy(runner, named(pending(1, minutes=1), "Анна"), "One.")
    approve_legacy(runner, pending(2, minutes=2), "Two.")

    assert [(review.id.int, review.name) for review in listed(runner)] == [(2, None), (1, "Анна")]
    assert projection_size(runner) == 2
