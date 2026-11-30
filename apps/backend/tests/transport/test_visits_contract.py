import logging
from http import HTTPStatus

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from neuroctivity.config import Settings
from neuroctivity.domain.visit import VisitLimits
from neuroctivity.main import create_app
from neuroctivity.transport import visits
from neuroctivity.transport.visits import VisitEndpoints
from tests.application.test_visits import DownCounter
from tests.fakes import BROWSER_AGENT, CLIENT_ADDRESS, Harness
from tests.logs import logged_text
from tests.transport.openapi import assert_documented, assert_error, field_reasons, node

BROWSER = {
    "x-vercel-forwarded-for": CLIENT_ADDRESS,
    "user-agent": BROWSER_AGENT,
    "sec-fetch-site": "same-origin",
}
STATS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400"


def client_for(harness: Harness, endpoints: VisitEndpoints | None = None) -> TestClient:
    app = create_app(Settings(), harness.endpoints(), visit_endpoints=endpoints or harness.visits())
    return TestClient(app, headers=BROWSER)


def stats(client: TestClient) -> object:
    response = client.get("/api/stats")
    assert response.status_code == HTTPStatus.OK
    return response.json()


def test_a_visit_is_204_with_no_body_and_shows_up_in_the_stats() -> None:
    client = client_for(Harness())

    response = client.post("/api/visit")

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert response.content == b""
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers
    assert_documented(response, "/api/visit", "post")
    assert stats(client) == {"today": 1, "total": 1}


def test_the_stats_are_cached_briefly_and_match_the_schema() -> None:
    response = client_for(Harness()).get("/api/stats")

    assert response.headers["cache-control"] == STATS_CACHE
    assert response.headers["x-content-type-options"] == "nosniff"
    assert_documented(response, "/api/stats", "get")


def test_head_on_the_stats_has_the_same_status_and_headers_and_no_body() -> None:
    client = client_for(Harness())

    head, get = client.head("/api/stats"), client.get("/api/stats")

    assert (head.status_code, head.content) == (HTTPStatus.OK, b"")
    assert head.headers["cache-control"] == get.headers["cache-control"]


def test_repeated_page_loads_do_not_inflate_the_numbers() -> None:
    client = client_for(Harness())

    for _ in range(5):
        assert client.post("/api/visit").status_code == HTTPStatus.NO_CONTENT

    assert stats(client) == {"today": 1, "total": 1}


@pytest.mark.parametrize(
    "headers",
    [
        {"user-agent": ""},
        {"user-agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"},
        {"sec-fetch-site": "cross-site"},
        {"sec-fetch-site": "same-site"},
    ],
)
def test_a_skipped_visit_is_still_204_and_counts_nothing(headers: dict[str, str]) -> None:
    harness = Harness()
    client = client_for(harness)

    response = client.post("/api/visit", headers=headers)

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert harness.visit_counter.windows == {}
    assert stats(client) == {"today": 0, "total": 0}


def test_a_missing_user_agent_header_is_skipped() -> None:
    harness = Harness()
    client = client_for(harness)
    del client.headers["user-agent"]

    assert client.post("/api/visit").status_code == HTTPStatus.NO_CONTENT
    assert harness.visit_counter.windows == {}


def test_a_client_without_sec_fetch_site_is_counted() -> None:
    harness = Harness()
    client = client_for(harness)
    del client.headers["sec-fetch-site"]

    assert client.post("/api/visit").status_code == HTTPStatus.NO_CONTENT
    assert stats(client) == {"today": 1, "total": 1}


@pytest.mark.parametrize(
    ("content", "content_type"),
    [(b"not json", "text/plain"), (b'{"today": 999}', "application/json"), (b"", "application/json")],
)
def test_the_visit_endpoint_ignores_whatever_body_it_is_given(content: bytes, content_type: str) -> None:
    client = client_for(Harness())

    response = client.post("/api/visit", content=content, headers={"Content-Type": content_type})

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert stats(client) == {"today": 1, "total": 1}


def test_an_oversized_body_is_refused_before_counting() -> None:
    harness = Harness()

    response = client_for(harness).post("/api/visit", content=b"x" * (16 * 1024 + 1))

    assert_error(response, HTTPStatus.UNPROCESSABLE_ENTITY, "validation_failed")
    assert_documented(response, "/api/visit", "post")
    assert harness.visit_counter.windows == {}


def test_over_the_request_cap_is_429_with_retry_after_and_never_cached() -> None:
    client = client_for(Harness(visit_limits=VisitLimits(requests_per_hour=2, visitors_per_hour=100)))
    client.post("/api/visit")
    client.post("/api/visit")

    response = client.post("/api/visit")

    assert_error(response, HTTPStatus.TOO_MANY_REQUESTS, "rate_limited")
    assert_documented(response, "/api/visit", "post")
    assert response.headers["retry-after"] == str(30 * 60)


@pytest.mark.parametrize("address", [None, "", "not-an-ip"])
def test_an_unusable_client_address_fails_closed(address: str | None) -> None:
    harness = Harness()
    client = client_for(harness)
    if address is None:
        del client.headers["x-vercel-forwarded-for"]
    else:
        client.headers["x-vercel-forwarded-for"] = address

    response = client.post("/api/visit")

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert_documented(response, "/api/visit", "post")
    assert harness.visit_counter.windows == {}


@pytest.mark.parametrize(("method", "url"), [("post", "/api/visit"), ("get", "/api/stats")])
def test_a_store_outage_is_503_and_never_cached(method: str, url: str) -> None:
    harness = Harness(visit_counter=DownCounter())

    response = client_for(harness).request(method, url)

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert_documented(response, url, method)


@pytest.mark.parametrize(("method", "url"), [("post", "/api/visit"), ("get", "/api/stats")])
def test_missing_configuration_is_503(method: str, url: str) -> None:
    harness = Harness()
    disabled = VisitEndpoints(
        record=None, stats=None, read_client_address=harness.visits().read_client_address
    )

    response = client_for(harness, disabled).request(method, url)

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")


def test_a_head_on_unconfigured_stats_is_the_same_503_as_the_get() -> None:
    harness = Harness()
    disabled = VisitEndpoints(
        record=None, stats=None, read_client_address=harness.visits().read_client_address
    )
    client = client_for(harness, disabled)

    head, get = client.head("/api/stats"), client.get("/api/stats")

    assert (head.status_code, head.content) == (HTTPStatus.SERVICE_UNAVAILABLE, b"")
    assert head.headers == get.headers


def test_a_head_on_the_stats_during_a_store_outage_is_200_because_it_never_reads_the_store() -> None:
    client = client_for(Harness(visit_counter=DownCounter()))

    head = client.head("/api/stats")

    assert (head.status_code, head.content) == (HTTPStatus.OK, b"")
    assert head.headers["cache-control"] == STATS_CACHE
    assert "content-length" not in head.headers
    assert client.get("/api/stats").status_code == HTTPStatus.SERVICE_UNAVAILABLE


def test_an_app_built_without_visit_endpoints_answers_503_not_500() -> None:
    client = TestClient(create_app(Settings(), Harness().endpoints()), headers=BROWSER)

    assert client.post("/api/visit").status_code == HTTPStatus.SERVICE_UNAVAILABLE


@pytest.mark.parametrize("query", ["?x=1", "?today=5", "?a=1&a=2", "?cache=1&bust=2"])
def test_any_query_on_the_stats_is_422_and_never_cached(query: str) -> None:
    response = client_for(Harness()).get(f"/api/stats{query}")

    assert_error(response, HTTPStatus.UNPROCESSABLE_ENTITY, "validation_failed")
    assert_documented(response, "/api/stats", "get")
    names = [name for name, _ in field_reasons(response)]
    assert all(reason == "unknown_field" for _, reason in field_reasons(response))
    assert len(names) == len(set(names))


def test_the_former_function_url_reaches_neither_route() -> None:
    harness = Harness()
    client = client_for(harness)

    visit = client.post("/api/index?__path=visit&__api_path=visit")
    read = client.get("/api/index?__path=stats&__api_path=stats")

    assert_error(visit, HTTPStatus.NOT_FOUND, "not_found")
    assert_error(read, HTTPStatus.NOT_FOUND, "not_found")
    assert harness.visit_counter.windows == {}


def test_options_on_the_visit_endpoint_is_405_and_counts_nothing() -> None:
    harness = Harness()

    response = client_for(harness).options("/api/visit")

    assert_error(response, HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed")
    assert response.headers["allow"] == "POST"
    assert harness.visit_counter.windows == {}


def test_nothing_identifying_reaches_the_counter_or_the_logs(caplog: pytest.LogCaptureFixture) -> None:
    harness = Harness()
    caplog.set_level(logging.DEBUG)
    client = client_for(harness)

    client.post("/api/visit")
    client.post("/api/visit", headers={"user-agent": "Googlebot/2.1"})
    client.get("/api/stats")

    stored = str(harness.visit_counter.days) + str(harness.visit_counter.windows)
    logged = logged_text(caplog)
    for value in (CLIENT_ADDRESS, BROWSER_AGENT, "Googlebot"):
        assert value not in stored
        assert value not in logged


def test_the_endpoints_are_no_longer_planned() -> None:
    for path, method in (("/api/visit", "post"), ("/api/stats", "get")):
        assert node("paths", path, method)["tags"] == ["stats"]


def test_the_visit_success_response_has_no_body() -> None:
    assert "content" not in node("paths", "/api/visit", "post", "responses", "204")


@pytest.mark.parametrize("counter", ["today", "total"])
def test_the_stats_counters_are_documented_as_non_negative_integers(counter: str) -> None:
    schema = node("components", "schemas", "VisitStats", "properties", counter)

    assert (schema["type"], schema["minimum"]) == ("integer", 0)


def test_an_unwired_visit_endpoint_fails_loudly() -> None:
    app = FastAPI()
    app.include_router(visits.router, prefix="/api")

    with pytest.raises(TypeError, match=visits.VISIT_ENDPOINTS_STATE):
        TestClient(app).get("/api/stats")


@pytest.mark.parametrize(
    ("url", "reasons"),
    [
        ("/api/stats?__path=bust", [("__path", "unknown_field")]),
        (
            "/api/stats?__path=stats&__api_path=stats",
            [("__path", "unknown_field"), ("__api_path", "unknown_field")],
        ),
    ],
)
def test_a_client_sent_routing_parameter_cannot_create_a_new_cache_entry(
    url: str, reasons: list[tuple[str, str]]
) -> None:
    response = client_for(Harness()).get(url)

    assert field_reasons(response) == reasons
    assert_documented(response, "/api/stats", "get")
