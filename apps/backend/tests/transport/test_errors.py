import logging
from collections.abc import Iterator
from dataclasses import replace
from http import HTTPStatus

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel
from starlette.responses import JSONResponse, StreamingResponse

from neuroctivity.application.reviews import ListReviews
from neuroctivity.application.visits import ReadVisitStats
from neuroctivity.config import Settings
from neuroctivity.main import create_app
from neuroctivity.transport.errors import RouteNotImplementedError
from neuroctivity.transport.middleware import MAX_BODY_BYTES
from neuroctivity.transport.reviews import ReviewEndpoints, ReviewListing
from neuroctivity.transport.visits import VisitEndpoints
from tests.application.test_visits import DownCounter
from tests.fakes import CLIENT_ADDRESS, CURSORS, Harness
from tests.transport.openapi import assert_error
from tests.transport.test_reviews_flow import DownStore

PRIVATE_TEXT = "private-review-text"
CACHED = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800"


class Strict(BaseModel):
    number: int


def failing_app() -> FastAPI:
    app = create_app(Settings())

    def explode() -> None:
        raise RuntimeError(PRIVATE_TEXT)

    def leak_invalid_response() -> Strict:
        return Strict.model_validate({"number": PRIVATE_TEXT})

    def teapot() -> None:
        raise HTTPException(status_code=HTTPStatus.IM_A_TEAPOT, detail=PRIVATE_TEXT)

    def break_midway() -> StreamingResponse:
        def chunks() -> Iterator[bytes]:
            yield b"partial"
            raise RuntimeError(PRIVATE_TEXT)

        return StreamingResponse(chunks())

    def cached() -> JSONResponse:
        return JSONResponse({}, headers={"Cache-Control": CACHED})

    app.get("/api/cached")(cached)
    app.get("/api/explode")(explode)
    app.get("/api/invalid-response")(leak_invalid_response)
    app.get("/api/teapot")(teapot)
    app.get("/api/midway")(break_midway)
    return app


@pytest.mark.parametrize(
    "url",
    [
        "/api",
        "/api/",
        "/api/unknown",
        "/api/health/",
        "/api/health/extra",
        "/api/HEALTH",
        "/api//health",
        "/api/%2e%2e/health",
        "/api/<script>",
        "/",
    ],
)
@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_an_unknown_path_answers_the_not_found_envelope(client: TestClient, method: str, url: str) -> None:
    response = client.request(method, url, follow_redirects=False)

    assert_error(response, HTTPStatus.NOT_FOUND, "not_found")
    assert response.json() == {"error": {"code": "not_found", "message": "Not found"}}


@pytest.mark.parametrize(
    ("method", "url", "allowed"),
    [
        ("POST", "/api/health", "GET, HEAD"),
        ("DELETE", "/api/health", "GET, HEAD"),
        ("PUT", "/api/reviews", "GET, HEAD, POST"),
        ("OPTIONS", "/api/reviews", "GET, HEAD, POST"),
        ("GET", "/api/visit", "POST"),
        ("HEAD", "/api/visit", "POST"),
        ("POST", "/api/stats", "GET, HEAD"),
        ("POST", "/api/openapi.json", "GET, HEAD"),
        ("GET", "/api/questions", "POST"),
        ("HEAD", "/api/questions", "POST"),
        ("OPTIONS", "/api/questions", "POST"),
        ("POST", "/api/questions/stats", "GET, HEAD"),
        ("PROPFIND", "/api/health", "GET, HEAD"),
    ],
)
def test_a_wrong_method_lists_every_allowed_method(
    client: TestClient, method: str, url: str, allowed: str
) -> None:
    response = client.request(method, url)

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert response.headers["allow"] == allowed
    if method != "HEAD":
        assert_error(response, HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed")


@pytest.mark.parametrize(
    "url",
    [
        "/api/health",
        "/api/openapi.json",
        "/api/reviews",
        "/api/reviews?lang=de",
        "/api/reviews?lang=r%75",
        "/api/stats?x=1",
        "/api/questions/stats?x=1",
        "/api/questions/stat%73",
        "/api/nope",
    ],
)
def test_head_answers_like_get_without_a_body(client: TestClient, url: str) -> None:
    get = client.get(url)
    head = client.head(url)

    assert head.status_code == get.status_code
    assert head.content == b""
    assert head.headers == get.headers
    assert head.headers["content-length"] == str(len(get.content))
    assert head.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    "url", ["/api/reviews?lang=ru", "/api/reviews?lang=en", "/api/stats", "/api/questions/stats"]
)
def test_head_on_a_cached_answer_has_the_get_headers_without_a_length_and_no_body(
    client: TestClient, url: str
) -> None:
    get = client.get(url)
    head = client.head(url)

    assert (head.status_code, get.status_code) == (HTTPStatus.OK, HTTPStatus.OK)
    assert head.content == b""
    assert "content-length" not in head.headers
    assert "transfer-encoding" not in head.headers
    assert dict(head.headers) == {
        name: value for name, value in get.headers.items() if name != "content-length"
    }
    assert head.headers["content-type"] == "application/json"
    assert head.headers["x-content-type-options"] == "nosniff"


def broken_endpoints(state: str) -> tuple[ReviewEndpoints, VisitEndpoints]:
    harness = Harness()
    reviews, visits = harness.endpoints(), harness.visits()
    if state == "unconfigured":
        return replace(reviews, listing=None), replace(visits, stats=None)
    down = ReadVisitStats(DownCounter(), harness.clock)
    return replace(reviews, listing=ReviewListing(ListReviews(DownStore()), CURSORS)), replace(
        visits, stats=down
    )


@pytest.mark.parametrize("state", ["unconfigured", "store down"])
@pytest.mark.parametrize(
    "url",
    [
        "/api/reviews?lang=r%75",
        "/api/%72eviews?lang=en",
        "/api/stat%73",
        "/api/reviews?lang=de",
        "/api/reviews?lang=ru&lang=ru",
        "/api/stats?x=1",
    ],
)
def test_head_on_a_broken_store_still_answers_a_bad_url_exactly_like_get(state: str, url: str) -> None:
    reviews, visits = broken_endpoints(state)
    client = TestClient(
        create_app(Settings(), reviews, visit_endpoints=visits),
        headers={"x-vercel-forwarded-for": CLIENT_ADDRESS},
        follow_redirects=False,
    )

    get, head = client.get(url), client.head(url)

    assert get.status_code in {HTTPStatus.PERMANENT_REDIRECT, HTTPStatus.UNPROCESSABLE_ENTITY}
    assert (head.status_code, head.content) == (get.status_code, b"")
    assert head.headers == get.headers


@pytest.mark.parametrize("url", ["/api/reviews?lang=ru", "/api/stats", "/api/questions/stats"])
def test_an_oversized_head_on_a_cached_url_is_the_body_limit_422_not_a_200(
    client: TestClient, url: str
) -> None:
    response = client.request("HEAD", url, content=b"x" * (MAX_BODY_BYTES + 1))

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("url", ["/api/explode", "/api/invalid-response"])
def test_an_unhandled_error_answers_the_internal_envelope_and_logs_no_values(
    url: str, caplog: pytest.LogCaptureFixture
) -> None:
    client = TestClient(failing_app())

    with caplog.at_level(logging.DEBUG):
        response = client.get(url)

    assert_error(response, HTTPStatus.INTERNAL_SERVER_ERROR, "internal")
    assert response.json() == {"error": {"code": "internal", "message": "Internal error"}}
    assert "unhandled_error" in caplog.text
    assert "RedactedError" in caplog.text
    assert PRIVATE_TEXT not in caplog.text


def test_an_unexpected_http_error_hides_its_detail() -> None:
    response = TestClient(failing_app()).get("/api/teapot")

    assert_error(response, HTTPStatus.INTERNAL_SERVER_ERROR, "internal")
    assert PRIVATE_TEXT not in response.text


def test_an_error_after_the_response_started_sends_no_second_response(
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = TestClient(failing_app(), raise_server_exceptions=False)

    response = client.get("/api/midway")

    assert response.status_code == HTTPStatus.OK
    assert response.content == b"partial"
    assert "unhandled_error" in caplog.text
    assert PRIVATE_TEXT not in caplog.text


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_keeps_a_cache_policy_that_a_route_sets_itself(method: str) -> None:
    response = TestClient(failing_app()).request(method, "/api/cached")

    assert response.headers["cache-control"] == CACHED
    assert response.headers["x-content-type-options"] == "nosniff"


def test_a_route_that_is_not_implemented_yet_answers_501_in_the_envelope() -> None:
    app = create_app(Settings())

    @app.get("/api/planned-route")
    def planned_route() -> None:
        raise RouteNotImplementedError

    assert_error(TestClient(app).get("/api/planned-route"), HTTPStatus.NOT_IMPLEMENTED, "not_implemented")
