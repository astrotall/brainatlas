import pytest

from tests.transport.openapi import declared_statuses, node

SCHEMAS = ("components", "schemas")


@pytest.mark.parametrize(
    ("schema", "field", "limits"),
    [
        ("CreateReviewRequest", "rating", {"type": "integer", "minimum": 1, "maximum": 5}),
        ("CreateReviewRequest", "text", {"type": "string", "minLength": 10, "maxLength": 1000}),
        ("CreateReviewRequest", "turnstileToken", {"type": "string", "minLength": 1, "maxLength": 2048}),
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


def test_publishes_lang_as_the_only_list_parameter() -> None:
    parameters = node("paths", "/api/reviews")["get"]
    assert isinstance(parameters, dict)

    assert [(item["name"], item["in"], item["required"]) for item in parameters["parameters"]] == [
        ("lang", "query", True)
    ]


def test_publishes_the_fixed_page_size_of_the_list() -> None:
    items = node("components", "schemas", "ReviewList", "properties", "items")

    assert items["maxItems"] == 50


@pytest.mark.parametrize(
    ("path", "method", "statuses"),
    [
        ("/api/health", "get", {200, 500}),
        ("/api/reviews", "get", {200, 308, 422, 500, 503}),
        ("/api/reviews", "post", {202, 403, 422, 429, 500, 503}),
        ("/api/visit", "post", {204, 422, 429, 500, 503}),
        ("/api/stats", "get", {200, 308, 422, 500, 503}),
    ],
)
def test_declares_every_status_of_an_operation(path: str, method: str, statuses: set[int]) -> None:
    assert declared_statuses(path, method) == statuses


def test_documents_retry_after_on_the_rate_limit_response() -> None:
    headers = node("paths", "/api/reviews", "post", "responses", "429", "headers")

    assert "Retry-After" in headers


def test_no_longer_publishes_the_default_framework_error_shape() -> None:
    assert "HTTPValidationError" not in node(*SCHEMAS)
