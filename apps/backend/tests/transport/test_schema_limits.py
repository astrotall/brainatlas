import pytest

from neuroctivity.domain.review import REVIEW_PAGE_SIZE
from neuroctivity.transport.review_cursor import CURSOR_PATTERN
from tests.transport.openapi import declared_statuses, node

SCHEMAS = ("components", "schemas")


@pytest.mark.parametrize(
    ("schema", "field", "limits"),
    [
        ("CreateReviewRequest", "rating", {"type": "integer", "minimum": 1, "maximum": 5}),
        ("CreateReviewRequest", "text", {"type": "string", "minLength": 10, "maxLength": 1000}),
        ("CreateReviewRequest", "turnstileToken", {"type": "string", "minLength": 1, "maxLength": 2048}),
        ("CreateQuestionRequest", "text", {"type": "string", "minLength": 10, "maxLength": 1000}),
        ("CreateQuestionRequest", "turnstileToken", {"type": "string", "minLength": 1, "maxLength": 2048}),
        ("QuestionStats", "total", {"type": "integer", "minimum": 0}),
        ("QuestionAccepted", "status", {"type": "string", "const": "delivered"}),
        ("Review", "rating", {"type": "integer", "minimum": 1, "maximum": 5}),
        ("Review", "name", {"type": "string", "minLength": 1, "maxLength": 50}),
    ],
)
def test_publishes_the_limits_of_a_field(schema: str, field: str, limits: dict[str, object]) -> None:
    published = node(*SCHEMAS, schema, "properties", field)

    assert {key: published[key] for key in limits} == limits


def test_publishes_the_request_name_as_a_required_string_of_one_to_fifty_never_null() -> None:
    request = node(*SCHEMAS, "CreateReviewRequest")
    published = node(*SCHEMAS, "CreateReviewRequest", "properties", "name")

    assert request["required"] == ["rating", "text", "lang", "turnstileToken", "name"]
    assert {key: published[key] for key in ("type", "minLength", "maxLength")} == {
        "type": "string",
        "minLength": 1,
        "maxLength": 50,
    }
    assert "anyOf" not in published
    assert "default" not in published


def test_publishes_the_question_name_as_optional_nullable_and_without_a_default() -> None:
    request = node(*SCHEMAS, "CreateQuestionRequest")
    published = node(*SCHEMAS, "CreateQuestionRequest", "properties", "name")

    assert request["required"] == ["text", "turnstileToken"]
    assert request["additionalProperties"] is False
    assert published["anyOf"] == [{"maxLength": 50, "type": "string"}, {"type": "null"}]
    assert "default" not in published


def test_publishes_the_contact_as_optional_nullable_with_its_limit_and_its_formats() -> None:
    published = node(*SCHEMAS, "CreateQuestionRequest", "properties", "contact")

    assert published["anyOf"] == [{"maxLength": 254, "type": "string"}, {"type": "null"}]
    assert "default" not in published
    for part in ("Optional", "Telegram handle", "email", "Phone numbers", "never stored or logged"):
        assert part in str(published["description"])


def test_publishes_required_as_a_field_reason() -> None:
    assert node(*SCHEMAS, "FieldReason")["enum"] == [
        "missing",
        "invalid",
        "too_short",
        "too_long",
        "links_not_allowed",
        "unknown_field",
        "required",
    ]


def test_publishes_the_listed_name_as_optional_and_never_null() -> None:
    review = node(*SCHEMAS, "Review")
    published = node(*SCHEMAS, "Review", "properties", "name")

    assert review["required"] == ["id", "rating", "text", "lang", "translated", "createdAt"]
    assert "anyOf" not in published
    assert "default" not in published


def test_publishes_the_languages_as_an_enum() -> None:
    assert node(*SCHEMAS, "Language")["enum"] == ["ru", "en"]


def test_publishes_exactly_the_stable_error_codes() -> None:
    assert node(*SCHEMAS, "ErrorCode")["enum"] == [
        "validation_failed",
        "turnstile_failed",
        "rate_limited",
        "not_found",
        "method_not_allowed",
        "service_unavailable",
        "not_implemented",
        "internal",
    ]


def test_publishes_the_optional_cursor_and_lang_as_the_only_list_parameters() -> None:
    parameters = node("paths", "/api/reviews")["get"]
    assert isinstance(parameters, dict)

    assert [(item["name"], item["in"], item["required"]) for item in parameters["parameters"]] == [
        ("cursor", "query", False),
        ("lang", "query", True),
    ]
    assert parameters["parameters"][0]["schema"]["pattern"] == CURSOR_PATTERN


def test_publishes_the_fixed_page_size_of_the_list_and_a_required_nullable_next_cursor() -> None:
    page = node("components", "schemas", "ReviewList")
    properties = page["properties"]
    assert isinstance(properties, dict)

    assert properties["items"]["maxItems"] == REVIEW_PAGE_SIZE == 6
    assert properties["nextCursor"]["anyOf"] == [
        {"pattern": CURSOR_PATTERN, "type": "string"},
        {"type": "null"},
    ]
    assert page["required"] == ["items", "nextCursor"]


@pytest.mark.parametrize(
    ("path", "method", "statuses"),
    [
        ("/api/health", "get", {200, 500}),
        ("/api/reviews", "get", {200, 308, 422, 500, 503}),
        ("/api/reviews", "post", {202, 403, 422, 429, 500, 503}),
        ("/api/visit", "post", {204, 422, 429, 500, 503}),
        ("/api/stats", "get", {200, 308, 422, 500, 503}),
        ("/api/questions", "post", {202, 403, 422, 429, 500, 503}),
        ("/api/questions/stats", "get", {200, 308, 422, 500, 503}),
    ],
)
def test_declares_every_status_of_an_operation(path: str, method: str, statuses: set[int]) -> None:
    assert declared_statuses(path, method) == statuses


@pytest.mark.parametrize("path", ["/api/reviews", "/api/questions"])
def test_documents_retry_after_on_the_rate_limit_response(path: str) -> None:
    headers = node("paths", path, "post", "responses", "429", "headers")

    assert "Retry-After" in headers


def test_no_longer_publishes_the_default_framework_error_shape() -> None:
    assert "HTTPValidationError" not in node(*SCHEMAS)
