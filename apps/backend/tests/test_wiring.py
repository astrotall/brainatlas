import asyncio
import logging
from contextlib import suppress
from uuid import UUID

import pytest

from neuroctivity.application.errors import HumanCheckFailedError, RateLimitedError
from neuroctivity.config import Settings
from neuroctivity.domain.review import ReviewPosition
from neuroctivity.infrastructure.memory import MemoryReviewStore
from neuroctivity.main import create_app
from neuroctivity.transport.review_cursor import ReviewCursors
from neuroctivity.transport.reviews import ReviewEndpoints
from neuroctivity.wiring import (
    build_endpoints,
    build_listing,
    build_questions,
    build_storage,
    build_telegram,
    build_telegram_chat,
    missing_listing_settings,
    missing_storage_settings,
    missing_submission_settings,
)
from tests.fakes import RecordingSender, StubHumanCheck
from tests.logs import logged_text

UPSTASH = {
    "upstash_redis_rest_url": "https://example.invalid",
    "upstash_redis_rest_token": "rest-token",
    "redis_key_prefix": "preview",
}
SUBMISSION = {"turnstile_secret_key": "real-secret", "client_hash_secret": "h" * 32}
LISTING = {"review_cursor_secret": "k" * 32}
CURSOR_POSITION = ReviewPosition(1_764_325_800_000, UUID(int=7))
TEST_SECRET = "1x0000000000000000000000000000000AA"


def settings(**values: object) -> Settings:
    return Settings.model_validate(values)


def build_review_endpoints(configured: Settings) -> ReviewEndpoints:
    return build_endpoints(configured).reviews


def test_a_complete_upstash_configuration_wires_both_endpoints() -> None:
    endpoints = build_review_endpoints(settings(**UPSTASH, **SUBMISSION, **LISTING))

    assert endpoints.listing is not None
    assert endpoints.submit is not None


def test_the_memory_backend_wires_both_endpoints_locally() -> None:
    endpoints = build_review_endpoints(settings(storage_backend="memory", **SUBMISSION, **LISTING))

    assert endpoints.listing is not None
    assert endpoints.submit is not None


@pytest.mark.parametrize("missing", sorted(UPSTASH))
def test_a_missing_storage_variable_disables_both_endpoints_and_names_it(
    missing: str, caplog: pytest.LogCaptureFixture
) -> None:
    values = {key: value for key, value in UPSTASH.items() if key != missing}

    endpoints = build_review_endpoints(settings(**values, **SUBMISSION))

    assert (endpoints.listing, endpoints.submit) == (None, None)
    record = next(
        record for record in caplog.records if record.getMessage() == "review_configuration_missing"
    )
    assert missing.upper() in str(record.__dict__["variables"])
    assert "rest-token" not in str(record.__dict__)


@pytest.mark.parametrize("missing", sorted(SUBMISSION))
def test_a_missing_submission_variable_disables_only_submission(missing: str) -> None:
    values = {key: value for key, value in SUBMISSION.items() if key != missing}

    endpoints = build_review_endpoints(settings(**UPSTASH, **values, **LISTING))

    assert endpoints.listing is not None
    assert endpoints.submit is None
    assert missing_submission_settings(settings(**values)) == [missing.upper()]


def configuration_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.getMessage() == "review_configuration_missing"]


def test_a_missing_cursor_secret_disables_only_the_list_and_names_it(
    caplog: pytest.LogCaptureFixture,
) -> None:
    endpoints = build_review_endpoints(settings(**UPSTASH, **SUBMISSION))

    assert endpoints.listing is None
    assert endpoints.submit is not None
    [record] = configuration_records(caplog)
    assert record.__dict__["variables"] == ["REVIEW_CURSOR_SECRET"]


def test_a_missing_cursor_secret_is_named_with_the_storage_variables(
    caplog: pytest.LogCaptureFixture,
) -> None:
    build_review_endpoints(settings(**SUBMISSION))

    [record] = configuration_records(caplog)
    assert "REVIEW_CURSOR_SECRET" in record.__dict__["variables"]


@pytest.mark.parametrize("name", ["review_cursor_secret", "review_cursor_previous_secret"])
def test_a_cursor_secret_equal_to_the_client_hash_secret_disables_the_list_without_logging_it(
    name: str, caplog: pytest.LogCaptureFixture
) -> None:
    shared = SUBMISSION["client_hash_secret"]
    endpoints = build_review_endpoints(settings(**UPSTASH, **{**SUBMISSION, **LISTING, name: shared}))

    assert endpoints.listing is None
    assert endpoints.submit is not None
    [record] = configuration_records(caplog)
    assert record.__dict__["variables"] == [f"{name.upper()} (must differ from CLIENT_HASH_SECRET)"]
    assert shared not in str(record.__dict__)


def test_a_cursor_secret_needs_no_client_hash_secret_to_differ_from() -> None:
    assert missing_listing_settings(settings(**LISTING)) == []
    assert build_review_endpoints(settings(storage_backend="memory", **LISTING)).listing is not None


def test_the_list_signs_with_the_secret_and_still_reads_the_previous_one() -> None:
    previous = "p" * 32
    rotated = settings(
        **UPSTASH, **SUBMISSION, review_cursor_secret="n" * 32, review_cursor_previous_secret=previous
    )

    listing = build_review_endpoints(rotated).listing

    assert listing is not None
    old_cursor = ReviewCursors(previous.encode()).encode(CURSOR_POSITION)
    assert listing.cursors.decode(old_cursor) == CURSOR_POSITION
    assert listing.cursors.encode(CURSOR_POSITION) == ReviewCursors(b"n" * 32).encode(CURSOR_POSITION)


def test_building_the_list_without_its_secret_names_the_secret() -> None:
    with pytest.raises(ValueError, match="REVIEW_CURSOR_SECRET"):
        build_listing(settings(), MemoryReviewStore())


def test_the_memory_backend_is_refused_on_vercel() -> None:
    endpoints = build_review_endpoints(settings(storage_backend="memory", vercel="1", **SUBMISSION))

    assert (endpoints.listing, endpoints.submit) == (None, None)


@pytest.mark.parametrize(
    "values",
    [
        {"turnstile_secret_key": TEST_SECRET},
        {"turnstile_replay_guard": False},
    ],
)
def test_production_refuses_test_keys_and_a_disabled_replay_guard(values: dict[str, object]) -> None:
    production = settings(**UPSTASH, **{**SUBMISSION, **values}, vercel="1", vercel_env="production")
    preview = settings(**UPSTASH, **{**SUBMISSION, **values}, vercel="1", vercel_env="preview")

    assert build_review_endpoints(production).submit is None
    assert build_review_endpoints(preview).submit is not None


def test_nothing_is_missing_for_a_complete_configuration() -> None:
    complete = settings(**UPSTASH, **SUBMISSION, **LISTING)

    assert (
        missing_storage_settings(complete),
        missing_submission_settings(complete),
        missing_listing_settings(complete),
    ) == ([], [], [])


@pytest.mark.parametrize(
    "values",
    [
        {"redis_key_prefix": "Prod"},
        {"redis_key_prefix": "a b"},
        {"redis_key_prefix": "x" * 41},
        {"client_hash_secret": "short"},
        {"review_cursor_secret": "k" * 31},
        {"review_cursor_previous_secret": "p" * 31},
        {"review_limit_per_hour": 0},
        {"review_limit_per_day": "many"},
        {"storage_backend": "postgres"},
        {"client_ip_source": "x-forwarded-for"},
    ],
)
def test_a_malformed_value_fails_at_startup(values: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="validation error"):
        settings(**values)


def test_limits_and_hostnames_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REVIEW_LIMIT_PER_HOUR", "5")
    monkeypatch.setenv("REVIEW_LIMIT_PER_DAY", "20")
    monkeypatch.setenv("REVIEW_GLOBAL_LIMIT_PER_DAY", "300")
    monkeypatch.setenv("TURNSTILE_HOSTNAMES", " neuroctivity.example , www.neuroctivity.example ,")

    loaded = Settings()

    assert (
        loaded.review_limit_per_hour,
        loaded.review_limit_per_day,
        loaded.review_global_limit_per_day,
    ) == (5, 20, 300)
    assert loaded.turnstile_hostnames == ["neuroctivity.example", "www.neuroctivity.example"]


def test_the_defaults_are_three_per_hour_ten_per_day_and_two_hundred_globally() -> None:
    defaults = Settings()

    assert (
        defaults.review_limit_per_hour,
        defaults.review_limit_per_day,
        defaults.review_global_limit_per_day,
    ) == (
        3,
        10,
        200,
    )
    assert defaults.turnstile_replay_guard is True


def test_secrets_never_appear_in_the_settings_repr() -> None:
    text = repr(settings(**UPSTASH, **SUBMISSION, **LISTING, review_cursor_previous_secret="p" * 32))

    assert "rest-token" not in text
    assert "real-secret" not in text
    assert "k" * 32 not in text
    assert "p" * 32 not in text


def test_a_missing_configuration_is_logged_once_at_startup(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        build_review_endpoints(Settings())

    assert [record.getMessage() for record in caplog.records].count("review_configuration_missing") == 1


BOT_TOKEN = "4242424:" + "x" * 40
WEBHOOK_SECRET = "s" * 40
TELEGRAM = {
    "telegram_bot_token": BOT_TOKEN,
    "telegram_webhook_secret": WEBHOOK_SECRET,
    "telegram_moderation_chat_id": 4242,
    "telegram_moderator_ids": "4242",
}


def test_a_complete_telegram_configuration_enables_the_webhook_with_its_secret(
    caplog: pytest.LogCaptureFixture,
) -> None:
    endpoints = build_endpoints(settings(**UPSTASH, **SUBMISSION, **TELEGRAM))

    assert endpoints.telegram.moderate is not None
    assert endpoints.telegram.secret == WEBHOOK_SECRET.encode()
    assert endpoints.reviews.submit is not None
    assert "moderation_notifier_unconfigured" not in caplog.text
    assert BOT_TOKEN not in repr(endpoints)
    assert WEBHOOK_SECRET not in repr(endpoints)


@pytest.mark.parametrize("missing", sorted(TELEGRAM))
def test_a_missing_telegram_variable_disables_only_the_webhook_and_names_it(
    missing: str, caplog: pytest.LogCaptureFixture
) -> None:
    values = {key: value for key, value in TELEGRAM.items() if key != missing}

    endpoints = build_endpoints(settings(**UPSTASH, **SUBMISSION, **LISTING, **values))

    assert endpoints.telegram.moderate is None
    assert endpoints.reviews.submit is not None
    assert endpoints.reviews.listing is not None
    record = next(
        record for record in caplog.records if record.getMessage() == "moderation_notifier_unconfigured"
    )
    assert record.__dict__["variables"] == [missing.upper()]
    for secret in (BOT_TOKEN, WEBHOOK_SECRET):
        assert secret not in str(record.__dict__)


def test_telegram_without_storage_leaves_the_webhook_disabled() -> None:
    endpoints = build_endpoints(settings(**SUBMISSION, **TELEGRAM))

    assert endpoints.telegram.moderate is None


def test_the_memory_backend_wires_the_webhook_locally() -> None:
    endpoints = build_endpoints(settings(storage_backend="memory", **SUBMISSION, **TELEGRAM))

    assert endpoints.telegram.moderate is not None


@pytest.mark.parametrize(
    "values",
    [
        {"telegram_bot_token": "not-a-token"},
        {"telegram_bot_token": "123:short"},
        {"telegram_bot_token": f"{BOT_TOKEN}\n"},
        {"telegram_webhook_secret": "s" * 31},
        {"telegram_webhook_secret": "s" * 257},
        {"telegram_webhook_secret": "s" * 39 + "!"},
        {"telegram_moderator_ids": "abc"},
        {"telegram_moderator_ids": "0"},
        {"telegram_moderator_ids": "4242,-5"},
        {"telegram_moderation_chat_id": "me"},
    ],
)
def test_a_malformed_telegram_value_fails_at_startup(values: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="validation error"):
        settings(**values)


@pytest.mark.parametrize(
    "values",
    [
        {"telegram_bot_token": "123:leaked-but-malformed"},
        {"telegram_webhook_secret": "leaked-but-short"},
        {"client_hash_secret": "leaked-short"},
    ],
)
def test_a_malformed_secret_is_never_echoed_in_the_startup_error(values: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="validation error") as caught:
        settings(**values)

    assert "leaked" not in str(caught.value)


def test_telegram_ids_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TELEGRAM_MODERATOR_IDS", " 4242 , 4343 ,")
    monkeypatch.setenv("TELEGRAM_MODERATION_CHAT_ID", "-1001234")

    loaded = Settings()

    assert loaded.telegram_moderator_ids == [4242, 4343]
    assert loaded.telegram_moderation_chat_id == -1001234


def test_building_the_webhook_from_an_incomplete_configuration_is_a_programming_error() -> None:
    complete = settings(storage_backend="memory", **TELEGRAM)
    chat = build_telegram_chat(complete)
    assert chat is not None

    with pytest.raises(ValueError, match="TELEGRAM_WEBHOOK_SECRET"):
        build_telegram(settings(storage_backend="memory"), build_storage(complete), chat)


def visit_variables(caplog: pytest.LogCaptureFixture) -> list[str]:
    record = next(record for record in caplog.records if record.getMessage() == "visit_configuration_missing")
    variables: list[str] = record.__dict__["variables"]
    return variables


def test_the_visit_counter_needs_storage_and_the_hash_secret_but_not_turnstile(
    caplog: pytest.LogCaptureFixture,
) -> None:
    endpoints = build_endpoints(settings(**UPSTASH, client_hash_secret="h" * 32)).visits

    assert endpoints.record is not None
    assert endpoints.stats is not None
    assert "visit_configuration_missing" not in caplog.text


def test_without_the_hash_secret_only_the_visit_write_is_disabled(caplog: pytest.LogCaptureFixture) -> None:
    endpoints = build_endpoints(settings(**UPSTASH, turnstile_secret_key="real-secret")).visits

    assert endpoints.record is None
    assert endpoints.stats is not None
    assert visit_variables(caplog) == ["CLIENT_HASH_SECRET"]


@pytest.mark.parametrize("missing", sorted(UPSTASH))
def test_without_storage_both_visit_endpoints_are_disabled_and_named(
    missing: str, caplog: pytest.LogCaptureFixture
) -> None:
    values = {key: value for key, value in UPSTASH.items() if key != missing}

    endpoints = build_endpoints(settings(**values, **SUBMISSION)).visits

    assert (endpoints.record, endpoints.stats) == (None, None)
    assert visit_variables(caplog) == [missing.upper()]
    assert "h" * 32 not in caplog.text


def test_the_memory_backend_wires_the_visit_counter_locally() -> None:
    endpoints = build_endpoints(settings(storage_backend="memory", client_hash_secret="h" * 32)).visits

    assert endpoints.record is not None
    assert endpoints.stats is not None


def test_the_visit_limits_default_to_900_requests_and_120_visitors_per_hour() -> None:
    defaults = Settings()

    assert (defaults.visit_request_limit_per_hour, defaults.visit_visitor_limit_per_hour) == (900, 120)


def test_the_visit_limits_are_read_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISIT_REQUEST_LIMIT_PER_HOUR", "50")
    monkeypatch.setenv("VISIT_VISITOR_LIMIT_PER_HOUR", "7")

    loaded = Settings()

    assert (loaded.visit_request_limit_per_hour, loaded.visit_visitor_limit_per_hour) == (50, 7)


@pytest.mark.parametrize(
    "values",
    [
        {"visit_request_limit_per_hour": 0},
        {"visit_visitor_limit_per_hour": 0},
        {"visit_visitor_limit_per_hour": "x"},
        {"visit_request_limit_per_hour": 1_000_001},
        {"visit_visitor_limit_per_hour": 1_000_001},
    ],
)
def test_a_malformed_visit_limit_fails_at_startup(values: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="validation error"):
        settings(**values)


def test_the_largest_visit_limits_the_packed_counter_allows_are_accepted() -> None:
    loaded = settings(visit_request_limit_per_hour=1_000_000, visit_visitor_limit_per_hour=1_000_000)

    assert (loaded.visit_request_limit_per_hour, loaded.visit_visitor_limit_per_hour) == (
        1_000_000,
        1_000_000,
    )


QUESTION_CHAT = {"telegram_bot_token": BOT_TOKEN, "telegram_moderation_chat_id": 4242}
QUESTION_TURNSTILE = {"turnstile_secret_key": "real-secret"}


def question_variables(caplog: pytest.LogCaptureFixture) -> list[list[str]]:
    return [
        record.__dict__["variables"]
        for record in caplog.records
        if record.getMessage() == "question_configuration_missing"
    ]


def test_questions_need_only_storage_turnstile_the_bot_token_and_the_chat(
    caplog: pytest.LogCaptureFixture,
) -> None:
    endpoints = build_endpoints(settings(**UPSTASH, **QUESTION_TURNSTILE, **QUESTION_CHAT))

    assert endpoints.questions.submit is not None
    assert endpoints.questions.stats is not None
    assert endpoints.telegram.moderate is None
    assert endpoints.reviews.submit is None
    assert question_variables(caplog) == []


@pytest.mark.parametrize("missing", sorted({**QUESTION_TURNSTILE, **QUESTION_CHAT}))
def test_a_missing_question_variable_disables_only_the_question_and_names_it(
    missing: str, caplog: pytest.LogCaptureFixture
) -> None:
    complete = {**SUBMISSION, **LISTING, **TELEGRAM}
    values = {key: value for key, value in complete.items() if key != missing}

    endpoints = build_endpoints(settings(**UPSTASH, **values))

    assert endpoints.questions.submit is None
    assert endpoints.questions.stats is not None
    assert endpoints.reviews.listing is not None
    assert question_variables(caplog) == [[missing.upper()]]
    assert BOT_TOKEN not in str([record.__dict__ for record in caplog.records])


@pytest.mark.parametrize("missing", sorted(UPSTASH))
def test_without_storage_both_question_endpoints_are_disabled_and_named(
    missing: str, caplog: pytest.LogCaptureFixture
) -> None:
    values = {key: value for key, value in UPSTASH.items() if key != missing}

    endpoints = build_endpoints(settings(**values, **SUBMISSION, **TELEGRAM)).questions

    assert (endpoints.submit, endpoints.stats) == (None, None)
    assert question_variables(caplog) == [[missing.upper()]]


@pytest.mark.parametrize("values", [{"turnstile_secret_key": TEST_SECRET}, {"turnstile_replay_guard": False}])
def test_production_refuses_questions_on_test_keys_or_without_the_replay_guard(
    values: dict[str, object],
) -> None:
    shared = {**UPSTASH, **QUESTION_TURNSTILE, **QUESTION_CHAT, **values, "vercel": "1"}

    assert build_endpoints(settings(**shared, vercel_env="production")).questions.submit is None
    assert build_endpoints(settings(**shared, vercel_env="preview")).questions.submit is not None


def test_the_memory_backend_wires_the_questions_locally() -> None:
    configured = settings(storage_backend="memory", **QUESTION_TURNSTILE, **QUESTION_CHAT)
    endpoints = build_endpoints(configured).questions

    assert endpoints.submit is not None
    assert endpoints.stats is not None


def test_the_question_cap_defaults_to_sixty_and_is_read_from_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caps = [Settings().question_global_limit_per_hour]
    for value in ("", "7"):
        monkeypatch.setenv("QUESTION_GLOBAL_LIMIT_PER_HOUR", value)
        caps.append(Settings().question_global_limit_per_hour)

    assert caps == [60, 60, 7]


def test_the_configured_cap_is_the_one_the_endpoint_enforces() -> None:
    configured = settings(
        storage_backend="memory", question_global_limit_per_hour=7, **QUESTION_TURNSTILE, **QUESTION_CHAT
    )

    questions = build_questions(configured, build_storage(configured), StubHumanCheck(), RecordingSender())

    async def deliver_until_refused() -> int:
        assert questions.submit is not None
        for number in range(20):
            try:
                await questions.submit("Как справиться с тревогой?", None, f"token-{number}")
            except RateLimitedError:
                return number
        return 20

    assert asyncio.run(deliver_until_refused()) == 7


@pytest.mark.parametrize(("guard", "sent"), [("true", 1), ("false", 2)])
def test_the_replay_guard_setting_decides_whether_one_token_can_ask_twice(guard: str, sent: int) -> None:
    configured = settings(storage_backend="memory", turnstile_replay_guard=guard)
    sender = RecordingSender()
    questions = build_questions(configured, build_storage(configured), StubHumanCheck(), sender)

    async def ask_twice() -> None:
        assert questions.submit is not None
        for _ in range(2):
            with suppress(HumanCheckFailedError):
                await questions.submit("Как справиться с тревогой?", None, "one-token")

    asyncio.run(ask_twice())

    assert len(sender.sent) == sent


@pytest.mark.parametrize("value", ["0", "-1", "1201", "1.5", "many", "1e3", "inf"])
def test_a_malformed_question_cap_fails_at_startup(value: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QUESTION_GLOBAL_LIMIT_PER_HOUR", value)

    with pytest.raises(ValueError, match="validation error"):
        Settings()


@pytest.mark.parametrize("value", [1, 1200])
def test_the_question_cap_accepts_its_bounds(value: int) -> None:
    assert settings(question_global_limit_per_hour=value).question_global_limit_per_hour == value


@pytest.mark.parametrize(
    ("value", "offset"),
    [
        ("0", 0),
        ("432", 432),
        (" 432 ", 432),
        ("\t432\n", 432),
        ("000432", 432),
        ("10000000", 10_000_000),
    ],
)
def test_the_visits_total_offset_is_read_from_the_environment(
    value: str, offset: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISITS_TOTAL_OFFSET", value)

    assert Settings().visits_total_offset == offset


def test_an_unset_visits_total_offset_is_zero() -> None:
    assert Settings().visits_total_offset == 0


def test_an_empty_visits_total_offset_counts_as_unset_and_is_zero(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VISITS_TOTAL_OFFSET", "")

    assert Settings().visits_total_offset == 0


@pytest.mark.parametrize(
    "value",
    [
        "10000001",
        "-1",
        "-0",
        " ",
        "\t\n",
        "abc",
        "1.5",
        "1.0",
        "432.",
        "1e3",
        "0x10",
        "+5",
        "1_000",
        "1,000",
        "4 32",
        "\u0664\u0663\u0662",
        "\uff14\uff13\uff12",
        "4\u0663",
        "\u00b2",
        "\ufeff432",
        "432\u200b",
        "true",
        "9" * 30,
        "9" * 5000,
    ],
)
def test_a_malformed_visits_total_offset_fails_at_startup(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISITS_TOTAL_OFFSET", value)

    with pytest.raises(ValueError, match="validation error for Settings\nvisits_total_offset\n"):
        Settings()


@pytest.mark.parametrize("value", ["10000001", "-7654321", "7654321.5", "7_654_321"])
def test_a_refused_visits_total_offset_is_not_repeated_in_the_error(
    value: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("VISITS_TOTAL_OFFSET", value)

    with pytest.raises(ValueError, match="visits_total_offset") as failure:
        create_app()

    assert value not in str(failure.value)
    assert value not in repr(failure.value)
    assert value not in logged_text(caplog)


@pytest.mark.parametrize(
    "value", [" ", "1.0", "+5", "1_000", "-0", "\u0664\u0663\u0662", "\uff14\uff13\uff12"]
)
def test_the_visits_total_offset_is_refused_by_its_digit_rule(
    value: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VISITS_TOTAL_OFFSET", value)

    with pytest.raises(ValueError, match="must be written with the digits 0-9 only"):
        Settings()


@pytest.mark.parametrize("value", [-1, 10_000_001])
def test_the_visits_total_offset_is_bounded_even_when_passed_as_a_number(value: int) -> None:
    with pytest.raises(ValueError, match="validation error"):
        settings(visits_total_offset=value)
