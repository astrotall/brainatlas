from http import HTTPStatus
from itertools import product

import httpx2
import pytest
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from neuroctivity.transport.forwarded_path import RestoreForwardedPath, split_forwarded_path
from tests.transport.openapi import assert_error, field_reasons

SUBMISSION = {"rating": 5, "text": "A clear course.", "lang": "en", "turnstileToken": "token"}
STATS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400"
REVIEWS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800"


@pytest.mark.parametrize(
    ("query", "forwarded", "kept"),
    [
        (b"", None, b""),
        (b"lang=ru", None, b"lang=ru"),
        (b"__path=health", "health", b""),
        (b"__path=", "", b""),
        (b"__path", "", b""),
        (b"lang=ru&limit=5&__path=reviews", "reviews", b"lang=ru&limit=5"),
        (b"x=1&__path=stats&y=2", "stats", b"x=1&y=2"),
        (b"__path=a%2Fb", "a/b", b""),
        (b"%5F%5Fpath=health", "health", b""),
        (b"__path=reviews&__api_path=reviews&lang=ru", "reviews", b"lang=ru"),
        (b"__path=reviews&__api_path=reviews&lang=ru&limit=5", "reviews", b"lang=ru&limit=5"),
        (b"__path=a%2Fb&__api_path=a&__api_path=b", "a/b", b""),
        (b"__path=a%2Fb%2Fc&__api_path=a&__api_path=b&__api_path=c&lang=ru", "a/b/c", b"lang=ru"),
        (b"__path=nope%2Fdeep&__api_path=nope%2Fdeep", "nope/deep", b""),
        (b"__path=nope/deep&__api_path=nope/deep", "nope/deep", b""),
        (b"__path=nope%2Fdeep&__api_path=nope/deep&lang=ru", "nope/deep", b"lang=ru"),
        (b"__path=nope%2Fdeep&__api_path=nope%2fdeep", "nope/deep", b""),
        (b"__path=health&__api_path=health", "health", b""),
        (b"__path=st%61ts&__api_path=stats", "stats", b""),
        (b"__path=stats&__api_path=stats&", "stats", b""),
        (b"lang=ru&lang=en&__path=reviews", "reviews", b"lang=ru&lang=en"),
        (b"__paths=health&x__path=health", None, b"__paths=health&x__path=health"),
        (b"a=1&&b=%26", None, b"a=1&&b=%26"),
        (b"__path=%ff", "�", b""),
    ],
)
def test_strips_exactly_what_the_rewrite_added(query: bytes, forwarded: str | None, kept: bytes) -> None:
    assert split_forwarded_path(query) == (forwarded, kept)


@pytest.mark.parametrize(
    ("query", "forwarded", "kept"),
    [
        (b"__path=reviews&__path=health", "reviews", b"__path=health"),
        (b"__path=stats&__api_path=stats&__path=bust", "stats", b"__path=bust"),
        (b"__path=stats&__api_path=stats&%5F%5Fpath=bust", "stats", b"%5F%5Fpath=bust"),
        (b"__path=stats&__api_path=stats&__api_path=bust", "stats", b"__api_path=bust"),
        (b"__path=stats&__api_path=stats&__api_path=stats", "stats", b"__api_path=stats"),
        (b"__path=stats&__api_path=bust", "stats", b"__api_path=bust"),
        (b"__path=stats&__api_path=", "stats", b"__api_path="),
        (b"__path=stats&lang=ru&__api_path=stats", "stats", b"lang=ru&__api_path=stats"),
        (b"__api_path=stats&__path=stats", "stats", b"__api_path=stats"),
        (b"__api_path=x%2Cy&__path=stats", "stats", b"__api_path=x%2Cy"),
        (b"__path=&__api_path=", "", b"__api_path="),
        (b"__path=a%2Fb&__api_path=a", "a/b", b"__api_path=a"),
        (b"__path=a%2Fb&__api_path=a&__api_path=x", "a/b", b"__api_path=a&__api_path=x"),
        (b"__path=a%2Fb&__api_path=x&__api_path=b", "a/b", b"__api_path=x&__api_path=b"),
        (b"__path=a%2Fb&__api_path=b&__api_path=a", "a/b", b"__api_path=b&__api_path=a"),
        (b"__path=a%2Fb&__api_path=a%2Fb&__api_path=a%2Fb", "a/b", b"__api_path=a%2Fb"),
        (b"__path=a%2Fb&__api_path=a%2Fb&__api_path=a&__api_path=b", "a/b", b"__api_path=a&__api_path=b"),
        (b"__path=a%2Fb&__api_path=a&__api_path=b&__api_path=a%2Fb", "a/b", b"__api_path=a%2Fb"),
        (b"__path=a%2Fb&__api_path=a%2Fb&__api_path=b", "a/b", b"__api_path=b"),
        (b"__path=a%2Fb&__api_path=a%2Fc", "a/b", b"__api_path=a%2Fc"),
        (b"__path=a%2Fb&__api_path=a%2F", "a/b", b"__api_path=a%2F"),
        (b"__path=a%2Fb&__api_path=a%2Fb%2F", "a/b", b"__api_path=a%2Fb%2F"),
        (b"__path=a%2Fb&__api_path=A%2FB", "a/b", b"__api_path=A%2FB"),
        (b"__path=a%2Fb&lang=ru&__api_path=a%2Fb", "a/b", b"lang=ru&__api_path=a%2Fb"),
        (b"__path=a%2Fb&__api_path=a&__api_path=b&__api_path=b", "a/b", b"__api_path=b"),
        (b"__api_path=health", None, b"__api_path=health"),
        (b"%5F%5Fapi_path=x&path=x", None, b"%5F%5Fapi_path=x&path=x"),
    ],
)
def test_keeps_every_reserved_parameter_the_rewrite_did_not_add(
    query: bytes, forwarded: str | None, kept: bytes
) -> None:
    assert split_forwarded_path(query) == (forwarded, kept)


@pytest.mark.parametrize("function", ["/api/index", "/api/index.py"])
def test_restores_the_path_when_the_function_sees_the_rewrite_destination(
    client: TestClient, function: str
) -> None:
    response = client.get(f"{function}?__path=health")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("url", "status"),
    [
        ("/api/index?__path=reviews&lang=ru", HTTPStatus.OK),
        ("/api/index?lang=ru&limit=5&__path=reviews", HTTPStatus.OK),
        ("/api/index?__path=stats", HTTPStatus.OK),
        ("/api/index?__path=openapi.json", HTTPStatus.OK),
    ],
)
def test_keeps_the_original_query_after_restoring_the_path(
    client: TestClient, url: str, status: HTTPStatus
) -> None:
    assert client.get(url).status_code == status


def test_restores_the_path_of_a_write_with_its_body(client: TestClient) -> None:
    response = client.post("/api/index?__path=reviews", json=SUBMISSION)

    assert response.status_code == HTTPStatus.ACCEPTED


def test_restores_the_path_before_choosing_the_allowed_methods(client: TestClient) -> None:
    response = client.post("/api/index?__path=health")

    assert_error(response, HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed")
    assert response.headers["allow"] == "GET, HEAD"


def test_restores_the_path_for_head(client: TestClient) -> None:
    response = client.head("/api/index?__path=health")

    assert response.status_code == HTTPStatus.OK
    assert response.content == b""


@pytest.mark.parametrize(
    "url",
    [
        "/api/index",
        "/api/index?__path=",
        "/api/index?__path=index",
        "/api/index?__path=%3Apath*",
        "/api/index?__path=unknown%2Fdeep",
        "/api/index?__path=..%2F..%2Fetc%2Fpasswd",
        "/api/index?__path=%2Fhealth",
        "/api/index?__path=health%3Fx%3D1",
        "/api/index?__path=%00",
    ],
)
def test_answers_not_found_for_a_forwarded_path_with_no_route(client: TestClient, url: str) -> None:
    assert_error(client.get(url), HTTPStatus.NOT_FOUND, "not_found")


@pytest.mark.parametrize(
    ("url", "status"),
    [
        ("/api/health?__path=health", HTTPStatus.OK),
        ("/api/health?__path=health&__api_path=health", HTTPStatus.OK),
        ("/api/reviews?lang=ru&__path=reviews", HTTPStatus.OK),
        ("/api/unknown?__path=unknown", HTTPStatus.NOT_FOUND),
    ],
)
def test_strips_the_parameters_naming_the_path_the_function_already_sees(
    client: TestClient, url: str, status: HTTPStatus
) -> None:
    assert client.get(url).status_code == status


VERCEL_FORWARDED = [
    ("/api/index?__path=reviews&__api_path=reviews&lang=ru", HTTPStatus.OK),
    ("/api/index?__path=reviews&__api_path=reviews&lang=ru&limit=5", HTTPStatus.OK),
    ("/api/index?__path=health&__api_path=health", HTTPStatus.OK),
    ("/api/index?__path=stats&__api_path=stats", HTTPStatus.OK),
    ("/api/index?__path=openapi.json&__api_path=openapi.json", HTTPStatus.OK),
    ("/api/reviews?__path=reviews&__api_path=reviews&lang=ru", HTTPStatus.OK),
    ("/api/health?__path=health&__api_path=health", HTTPStatus.OK),
    ("/api/stats?__path=stats&__api_path=stats", HTTPStatus.OK),
    ("/api/index?__path=st%61ts&__api_path=st%61ts", HTTPStatus.OK),
    ("/api/index?__path=r%65views&__api_path=reviews&lang=ru", HTTPStatus.OK),
]


@pytest.mark.parametrize(("url", "status"), VERCEL_FORWARDED)
def test_strips_the_parameters_vercel_adds_for_the_rewrite(
    client: TestClient, url: str, status: HTTPStatus
) -> None:
    assert client.get(url).status_code == status


@pytest.mark.parametrize(
    ("url", "cache"),
    [
        ("/api/index?__path=stats&__api_path=stats", STATS_CACHE),
        ("/api/index?__path=reviews&__api_path=reviews&lang=ru", REVIEWS_CACHE),
        ("/api/index?__path=stats", STATS_CACHE),
        ("/api/index?lang=ru&limit=5&__path=reviews", REVIEWS_CACHE),
    ],
)
def test_head_through_the_rewrite_matches_get(client: TestClient, url: str, cache: str) -> None:
    head = client.head(url)

    assert (head.status_code, head.content) == (HTTPStatus.OK, b"")
    assert head.headers["cache-control"] == cache == client.get(url).headers["cache-control"]


@pytest.mark.parametrize(
    "url",
    [
        "/api/index?__path=unknown%2Fdeeply%2Fnested&__api_path=unknown%2Fdeeply%2Fnested",
        "/api/index?__path=unknown%2Fdeeply%2Fnested&__api_path=unknown&__api_path=deeply&__api_path=nested",
        "/api/index?__path=reviews%2Fextra&__api_path=reviews%2Fextra&lang=ru",
        "/api/index?__path=reviews%2Fextra&__api_path=reviews&__api_path=extra&lang=ru",
        "/api/index?__path=nope%2Fdeep&__api_path=nope%2Fdeep",
        "/api/index?__path=nope/deep&__api_path=nope/deep",
    ],
)
def test_a_nested_forwarded_path_is_routed_whole_and_ends_in_not_found(client: TestClient, url: str) -> None:
    assert_error(client.get(url), HTTPStatus.NOT_FOUND, "not_found")


class ScopeRecorder:
    def __init__(self) -> None:
        self.seen: list[tuple[str, bytes, bytes]] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        del receive, send
        self.seen.append((scope["path"], scope["raw_path"], scope["query_string"]))


async def no_message() -> Message:
    return {"type": "http.disconnect"}


async def ignore(message: Message) -> None:
    del message


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("query", "kept"),
    [
        (b"__path=nope%2Fdeep&__api_path=nope%2Fdeep", b""),
        (b"__path=nope/deep&__api_path=nope/deep", b""),
        (b"__path=nope%2Fdeep&__api_path=nope&__api_path=deep", b""),
        (b"__path=nope%2Fdeep&__api_path=nope%2Fdeep&lang=ru", b"lang=ru"),
        (b"__path=nope%2Fdeep&__api_path=nope%2Fdeep&__api_path=nope%2Fdeep", b"__api_path=nope%2Fdeep"),
        (b"__path=nope%2Fdeep&__api_path=nope%2Fdeep&__path=bust", b"__path=bust"),
        (b"__path=nope%2Fdeep&__api_path=nope", b"__api_path=nope"),
        (b"__path=nope%2Fdeep&__api_path=deep%2Fnope", b"__api_path=deep%2Fnope"),
    ],
)
async def test_a_nested_path_reaches_the_app_with_only_the_rewrite_parameters_removed(
    query: bytes, kept: bytes
) -> None:
    recorder = ScopeRecorder()
    scope: Scope = {"type": "http", "path": "/api/index", "raw_path": b"/api/index", "query_string": query}

    await RestoreForwardedPath(recorder)(scope, no_message, ignore)

    assert recorder.seen == [("/api/nope/deep", b"/api/nope/deep", kept)]


@pytest.mark.parametrize(
    "url",
    [
        "/api/reviews?lang=ru&path=x",
        "/api/index?__path=reviews&__api_path=reviews&lang=ru&path=x",
        "/api/index?__path=reviews&__api_path=reviews&lang=ru&path=reviews",
    ],
)
def test_a_client_sent_path_parameter_is_still_an_unknown_field(client: TestClient, url: str) -> None:
    assert field_reasons(client.get(url)) == [("path", "unknown_field")]


CLIENT_RESERVED = [
    ("vercel-extra-path", "{vercel}&{query}&__path=bust", "__path"),
    ("vercel-extra-path-same-value", "{vercel}&{query}&__path={name}", "__path"),
    ("vercel-extra-encoded-path", "{vercel}&{query}&%5F%5Fpath=bust", "__path"),
    ("vercel-client-api-path", "{vercel}&{query}&__api_path=bust", "__api_path"),
    ("vercel-client-api-path-same-value", "{vercel}&{query}&__api_path={name}", "__api_path"),
    ("mismatching-api-path", "/api/index?__path={name}&__api_path=bust&{query}", "__api_path"),
    ("empty-api-path", "/api/index?__path={name}&__api_path=&{query}", "__api_path"),
    ("longer-joined-api-path", "/api/index?__path={name}&__api_path={name}%2Fbust&{query}", "__api_path"),
    ("trailing-slash-api-path", "/api/index?__path={name}&__api_path={name}/&{query}", "__api_path"),
    ("original-path-client-path", "/api/{name}?__path=bust&{query}", "__path"),
    ("original-path-client-api-path", "/api/{name}?__api_path={name}&{query}", "__api_path"),
    ("original-path-extra-path", "/api/{name}?__path={name}&__api_path={name}&__path=bust&{query}", "__path"),
    ("local-client-api-path", "/api/index?__api_path=bust&{query}&__path={name}", "__api_path"),
    ("local-joined-api-path", "/api/index?__api_path=x%2Cy&{query}&__path={name}", "__api_path"),
]
CACHED_ENDPOINTS = {"stats": "", "reviews": "lang=ru"}


def reserved_url(template: str, name: str, query: str) -> str:
    url = template.format(vercel=f"/api/index?__path={name}&__api_path={name}", name=name, query=query)
    return url.replace("&&", "&").replace("?&", "?").rstrip("&")


CACHED_CASES = [
    pytest.param(reserved_url(template, name, query), field, id=f"{name}-{case}")
    for name, query in CACHED_ENDPOINTS.items()
    for case, template, field in CLIENT_RESERVED
]
HEALTH_CASES = [
    pytest.param(reserved_url(template, "health", ""), field, id=case)
    for case, template, field in CLIENT_RESERVED
]


@pytest.mark.parametrize(("url", "field"), CACHED_CASES)
def test_a_client_sent_reserved_parameter_on_a_cached_endpoint_is_an_unknown_field(
    client: TestClient, url: str, field: str
) -> None:
    assert field_reasons(client.get(url)) == [(field, "unknown_field")]


@pytest.mark.parametrize(("url", "field"), HEALTH_CASES)
def test_a_client_sent_reserved_parameter_on_the_health_check_is_never_cached(
    client: TestClient, url: str, field: str
) -> None:
    response = client.get(url)

    assert (response.status_code, response.json()) == (HTTPStatus.OK, {"status": "ok"}), field
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(("url", "field"), CACHED_CASES)
def test_head_with_a_client_sent_reserved_parameter_is_no_store_too(
    client: TestClient, url: str, field: str
) -> None:
    response = client.head(url)

    assert (response.status_code, response.content) == (HTTPStatus.UNPROCESSABLE_ENTITY, b""), field
    assert response.headers["cache-control"] == "no-store"


def test_repeated_client_sent_forwarded_paths_on_the_reviews_are_a_repeated_parameter(
    client: TestClient,
) -> None:
    response = client.get("/api/index?__path=reviews&__api_path=reviews&lang=ru&__path=a&__path=b")

    assert field_reasons(response) == [("__path", "invalid")]


@pytest.mark.parametrize(
    ("url", "reasons"),
    [
        ("/api/index?__path=reviews&__api_path=reviews&lang=ru&__path=health", [("__path", "unknown_field")]),
        ("/api/reviews?lang=ru&__path=health", [("__path", "unknown_field")]),
        ("/api/index?__path=stats&__api_path=stats&__path=reviews", [("__path", "unknown_field")]),
    ],
)
def test_a_client_sent_forwarded_path_never_changes_the_route(
    client: TestClient, url: str, reasons: list[tuple[str, str]]
) -> None:
    assert field_reasons(client.get(url)) == reasons


@pytest.mark.parametrize(
    "url",
    [
        "/api/index?__path=health&__api_path=health&__path=reviews",
        "/api/health?__path=unknown",
        "/api/health?__path=reviews&lang=ru",
    ],
)
def test_a_client_sent_forwarded_path_never_moves_the_health_check(client: TestClient, url: str) -> None:
    response = client.get(url)

    assert (response.status_code, response.json()) == (HTTPStatus.OK, {"status": "ok"})
    assert response.headers["cache-control"] == "no-store"


CLIENT_SEGMENTS = [
    "__path=bust",
    "__path=stats",
    "__path=reviews",
    "__path=",
    "__path",
    "%5F%5Fpath=stats",
    "__api_path=bust",
    "__api_path=stats",
    "__api_path=reviews",
    "__api_path=",
    "lang=ru",
    "x=1",
]
DEFINED_QUERIES = {"stats": [""], "reviews": ["lang=ru", "lang=en", "lang=ru&limit=5"]}
REWRITE_SHAPES = [
    "/api/index?__path={name}&__api_path={name}&{client}",
    "/api/{name}?__path={name}&__api_path={name}&{client}",
    "/api/index?{client}&__path={name}",
]


def client_queries() -> list[str]:
    singles = list(CLIENT_SEGMENTS)
    pairs = [f"{first}&{second}" for first, second in product(CLIENT_SEGMENTS, repeat=2)]
    return singles + pairs


def is_cacheable(response: httpx2.Response) -> bool:
    return response.headers["cache-control"] != "no-store"


@pytest.mark.parametrize("name", list(DEFINED_QUERIES))
@pytest.mark.parametrize("shape", REWRITE_SHAPES)
def test_no_client_query_but_the_defined_one_gets_a_cacheable_answer_through_the_rewrite(
    client: TestClient, name: str, shape: str
) -> None:
    cacheable = {
        client_query
        for client_query in client_queries()
        if is_cacheable(client.get(shape.format(name=name, client=client_query)))
    }

    assert cacheable <= set(DEFINED_QUERIES[name])
