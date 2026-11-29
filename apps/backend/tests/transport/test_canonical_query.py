import asyncio
import random
import re
from http import HTTPStatus
from itertools import product
from urllib.parse import unquote

import httpx2
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.types import Message, Scope

from neuroctivity.application.ports import VisitCounts
from neuroctivity.config import Settings
from neuroctivity.domain.review import StoredReview
from neuroctivity.infrastructure.memory import MemoryReviewStore, MemoryVisitCounter
from neuroctivity.main import create_app
from neuroctivity.transport.canonical_query import redirect_to_canonical
from tests.fakes import BROWSER_AGENT, CLIENT_ADDRESS, Harness
from tests.transport.openapi import assert_documented, assert_error, field_reasons

REVIEWS = "/api/reviews"
STATS = "/api/stats"
HEADERS = {"x-vercel-forwarded-for": CLIENT_ADDRESS, "user-agent": BROWSER_AGENT}
REVIEWS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800"
STATS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400"
CANONICAL_REVIEWS = re.compile(r"/api/reviews\?lang=(ru|en)")
REWRITE_SHAPES = {
    "direct": "/api/{name}?{query}",
    "vercel": "/api/index?__path={name}&__api_path={name}&{query}",
    "next-start": "/api/index?{query}&__path={name}",
}


class CountingStore(MemoryReviewStore):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def list_approved(self, limit: int) -> list[StoredReview]:
        self.reads += 1
        return await super().list_approved(limit)


class CountingVisitCounter(MemoryVisitCounter):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def counts(self, day: str) -> VisitCounts:
        self.reads += 1
        return await super().counts(day)


@pytest.fixture
def harness() -> Harness:
    return Harness(store=CountingStore(), visit_counter=CountingVisitCounter())


@pytest.fixture
def client(harness: Harness) -> TestClient:
    app = create_app(Settings(), harness.endpoints(), visit_endpoints=harness.visits())
    return TestClient(app, headers=HEADERS, follow_redirects=False)


def store_reads(harness: Harness) -> int:
    assert isinstance(harness.store, CountingStore)
    assert isinstance(harness.visit_counter, CountingVisitCounter)
    return harness.store.reads + harness.visit_counter.reads


def assert_redirected(response: httpx2.Response, location: str) -> None:
    assert response.status_code == HTTPStatus.PERMANENT_REDIRECT, response.text
    assert response.headers["location"] == location
    assert response.headers["cache-control"] == "no-store"
    assert response.content == b""


REVIEW_REDIRECTS = [
    ("lang=r%75", "/api/reviews?lang=ru"),
    ("lang=%72%75", "/api/reviews?lang=ru"),
    ("lang=e%6E", "/api/reviews?lang=en"),
    ("lang=e%6e", "/api/reviews?lang=en"),
    ("%6Cang=ru", "/api/reviews?lang=ru"),
    ("%6cang=ru", "/api/reviews?lang=ru"),
    ("l%61ng=en", "/api/reviews?lang=en"),
    ("%6C%61%6E%67=%65%6E", "/api/reviews?lang=en"),
    ("lang=ru&", "/api/reviews?lang=ru"),
    ("&lang=ru", "/api/reviews?lang=ru"),
    ("lang=ru&&", "/api/reviews?lang=ru"),
    ("&&lang=en&&", "/api/reviews?lang=en"),
]


@pytest.mark.parametrize(("query", "location"), REVIEW_REDIRECTS)
def test_a_non_canonical_list_query_is_redirected_without_touching_the_store(
    client: TestClient, harness: Harness, query: str, location: str
) -> None:
    get, head = client.get(f"{REVIEWS}?{query}"), client.head(f"{REVIEWS}?{query}")

    assert_redirected(get, location)
    assert_redirected(head, location)
    assert_documented(get, REVIEWS, "get")
    assert store_reads(harness) == 0


@pytest.mark.parametrize(("query", "location"), REVIEW_REDIRECTS)
def test_the_redirect_target_is_answered_without_another_redirect(
    client: TestClient, query: str, location: str
) -> None:
    assert client.get(f"{REVIEWS}?{query}").headers["location"] == location

    final = client.get(location)

    assert final.status_code == HTTPStatus.OK
    assert final.headers["cache-control"] == REVIEWS_CACHE


@pytest.mark.parametrize(
    ("url", "cache"),
    [
        ("/api/index?__path=stats&__api_path=stats&", STATS_CACHE),
        ("/api/index?&__path=stats", STATS_CACHE),
        ("/api/index?__path=reviews&__api_path=reviews&lang=ru", REVIEWS_CACHE),
        ("/api/index?lang=ru&__path=reviews", REVIEWS_CACHE),
    ],
)
def test_one_empty_segment_left_by_a_rewrite_is_not_a_redirect_so_a_canonical_url_cannot_loop(
    client: TestClient, url: str, cache: str
) -> None:
    response = client.get(url)

    assert response.status_code == HTTPStatus.OK
    assert response.headers["cache-control"] == cache


@pytest.mark.parametrize("shape", list(REWRITE_SHAPES))
def test_the_redirect_is_the_same_through_every_rewrite_shape(client: TestClient, shape: str) -> None:
    url = REWRITE_SHAPES[shape].format(name="reviews", query="l%61ng=ru")

    assert_redirected(client.get(url), "/api/reviews?lang=ru")


@pytest.mark.parametrize(
    ("query", "reasons"),
    [
        ("lang=RU", [("lang", "invalid")]),
        ("lang=Ru", [("lang", "invalid")]),
        ("LANG=ru", [("lang", "missing"), ("LANG", "unknown_field")]),
        ("lang=ru&Limit=5", [("Limit", "unknown_field")]),
        ("lang=ru&lang=ru", [("lang", "invalid")]),
        ("lang=ru&l%61ng=en", [("lang", "invalid")]),
        ("limit=5&lang=ru&limit=5", [("limit", "invalid")]),
        ("limit=50&lang=ru&limit=50", [("limit", "invalid")]),
        ("lang=ru&x=1", [("x", "unknown_field")]),
        ("limit=50&lang=ru&x=1", [("limit", "unknown_field"), ("x", "unknown_field")]),
        ("limit=5&lang=ru&__path=x", [("limit", "unknown_field"), ("__path", "unknown_field")]),
        ("lang=ru&limit=50&__api_path=x", [("limit", "unknown_field"), ("__api_path", "unknown_field")]),
        ("lang=", [("lang", "invalid")]),
        ("lang", [("lang", "invalid")]),
        ("lang=ru&limit=", [("limit", "unknown_field")]),
        ("lang=ru&limit", [("limit", "unknown_field")]),
        ("lang=ru&=x", [("", "unknown_field")]),
        ("limit=05&lang=ru", [("limit", "unknown_field")]),
        ("lang=ru&limit=+5", [("limit", "unknown_field")]),
        ("lang=ru&limit=101", [("limit", "unknown_field")]),
        ("limit=0&lang=ru", [("limit", "unknown_field")]),
        ("lang=ru+", [("lang", "invalid")]),
        ("lang=ru%26limit%3D5", [("lang", "invalid")]),
        ("lang=ru;limit=5", [("lang", "invalid")]),
        ("lang=%FF", [("lang", "invalid")]),
        ("lang=r%2575", [("lang", "invalid")]),
        ("lang=ru&limit=%2535", [("limit", "unknown_field")]),
        ("", [("lang", "missing")]),
        ("&", [("lang", "missing")]),
    ],
)
def test_a_list_query_that_was_invalid_stays_a_422_and_is_never_redirected(
    client: TestClient, harness: Harness, query: str, reasons: list[tuple[str, str]]
) -> None:
    response = client.get(f"{REVIEWS}?{query}")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.headers["cache-control"] == "no-store"
    assert "location" not in response.headers
    assert sorted(field_reasons(response)) == sorted(reasons)
    assert store_reads(harness) == 0


@pytest.mark.parametrize("query", ["lang=ru", "lang=en"])
def test_a_canonical_list_query_is_answered_and_cached(
    client: TestClient, harness: Harness, query: str
) -> None:
    response = client.get(f"{REVIEWS}?{query}")

    assert response.status_code == HTTPStatus.OK
    assert response.headers["cache-control"] == REVIEWS_CACHE
    assert store_reads(harness) == 1


@pytest.mark.parametrize("method", ["get", "head"])
def test_the_stats_without_a_query_are_answered_and_cached(client: TestClient, method: str) -> None:
    response = client.request(method, STATS)

    assert response.status_code == HTTPStatus.OK
    assert response.headers["cache-control"] == STATS_CACHE


@pytest.mark.parametrize("query", ["&", "&&", "&&&"])
def test_the_stats_redirect_an_empty_but_present_query(
    client: TestClient, harness: Harness, query: str
) -> None:
    get, head = client.get(f"{STATS}?{query}"), client.head(f"{STATS}?{query}")

    assert_redirected(get, STATS)
    assert_redirected(head, STATS)
    assert_documented(get, STATS, "get")
    assert store_reads(harness) == 0


@pytest.mark.parametrize("query", ["x=1", "&x=1", "x=1&", "%61=1", "=", "today=5&today=5", "__path=x"])
def test_any_stats_parameter_stays_a_422(client: TestClient, harness: Harness, query: str) -> None:
    response = client.get(f"{STATS}?{query}")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.headers["cache-control"] == "no-store"
    assert store_reads(harness) == 0


ANSWERED = {HTTPStatus.OK, HTTPStatus.NOT_FOUND, HTTPStatus.UNPROCESSABLE_ENTITY}
NAMES = ["lang", "limit", "LANG", "Limit", "l%61ng", "%6Cang", "li%6Dit", "x", "__path", "__api_path", ""]
VALUES = ["ru", "en", "RU", "r%75", "%65n", "5", "50", "05", "100", "101", "%35%30", "+5", "", "ru+"]


def generated_queries(count: int) -> list[str]:
    generator = random.Random(2626)
    segments = [*(f"{name}={value}" for name, value in product(NAMES, VALUES)), *NAMES]
    queries = {
        "&".join(generator.choice(segments) for _ in range(generator.randint(1, 3))) for _ in range(count)
    }
    queries.update(f"{first}&{second}" for first, second in product(["lang=ru", "lang=r%75", ""], repeat=2))
    return sorted(queries)


QUERIES = generated_queries(600)


def percent_encoded(text: str, generator: random.Random, share: float) -> str:
    return "".join(
        f"%{ord(character):02{generator.choice('Xx')}}" if generator.random() < share else character
        for character in text
    )


def rendered_request(generator: random.Random) -> tuple[str, str]:
    lang = generator.choice(["ru", "en"])
    share = generator.choice([0.0, 0.0, 0.3])
    segments = [f"{percent_encoded('lang', generator, share)}={percent_encoded(lang, generator, share)}"]
    for _ in range(generator.choice([0, 0, 0, 1, 2])):
        segments.insert(generator.randint(0, len(segments)), "")
    return "&".join(segments), f"{REVIEWS}?lang={lang}"


RENDERED = sorted({rendered_request(random.Random(seed)) for seed in range(800)})


def test_the_rendered_requests_cover_both_answers() -> None:
    canonical = [query for query, location in RENDERED if f"{REVIEWS}?{query}" == location]

    assert sorted(canonical) == ["lang=en", "lang=ru"]
    assert len(RENDERED) > 150


@pytest.mark.parametrize("shape", list(REWRITE_SHAPES))
def test_every_rendering_of_a_logical_request_reaches_exactly_its_one_canonical_url(
    client: TestClient, harness: Harness, shape: str
) -> None:
    for query, expected in RENDERED:
        response = client.get(REWRITE_SHAPES[shape].format(name="reviews", query=query))
        if f"{REVIEWS}?{query}" == expected:
            assert response.status_code == HTTPStatus.OK, query
            continue
        assert_redirected(response, expected)
        final = client.get(REWRITE_SHAPES[shape].format(name="reviews", query=expected.split("?")[1]))
        assert final.status_code == HTTPStatus.OK, (query, expected)
    assert store_reads(harness) == len(RENDERED)


@pytest.mark.parametrize("shape", list(REWRITE_SHAPES))
def test_every_redirect_lands_on_a_canonical_url_that_answers_without_a_loop(
    client: TestClient, shape: str
) -> None:
    for query in QUERIES:
        response = client.get(REWRITE_SHAPES[shape].format(name="reviews", query=query))
        if response.status_code != HTTPStatus.PERMANENT_REDIRECT:
            assert response.status_code in ANSWERED, query
            continue
        location = response.headers["location"]
        assert CANONICAL_REVIEWS.fullmatch(location), (query, location)
        _, target = location.split("?")
        for target_shape in REWRITE_SHAPES.values():
            final = client.get(target_shape.format(name="reviews", query=target))
            assert final.status_code == HTTPStatus.OK, (query, location)
            assert final.headers["cache-control"] == REVIEWS_CACHE


@pytest.mark.parametrize("shape", list(REWRITE_SHAPES))
def test_only_the_canonical_form_of_a_logical_request_gets_a_cacheable_answer(
    client: TestClient, shape: str
) -> None:
    cached: dict[str, list[str]] = {}
    for query in QUERIES:
        response = client.get(REWRITE_SHAPES[shape].format(name="reviews", query=query))
        if response.headers["cache-control"] != "no-store":
            cached.setdefault(f"{REVIEWS}?{query}", []).append(query)

    assert all(CANONICAL_REVIEWS.fullmatch(url) for url in cached), sorted(cached)


def test_the_redirect_handler_passes_on_any_other_error() -> None:
    with pytest.raises(ValueError, match="other"):
        redirect_to_canonical(Request({"type": "http", "method": "GET", "headers": []}), ValueError("other"))


FORMER_LIMIT_QUERIES = [
    *(f"lang={lang}&limit={limit}" for lang in ("ru", "en") for limit in range(1, 101)),
    "limit=5&lang=ru",
    "limit=50&lang=en",
    "lang=ru&limit=%35",
    "lang=ru&limit=5%30",
    "l%61ng=en&l%69mit=7",
    "lang=ru&&limit=5",
    "&lang=en&limit=50&",
]


@pytest.mark.parametrize("shape", list(REWRITE_SHAPES))
def test_every_limit_that_was_answered_or_redirected_is_now_an_unknown_field_without_a_store_read(
    client: TestClient, harness: Harness, shape: str
) -> None:
    for query in FORMER_LIMIT_QUERIES:
        url = REWRITE_SHAPES[shape].format(name="reviews", query=query)
        for response in (client.get(url), client.head(url)):
            assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, query
            assert response.headers["cache-control"] == "no-store"
            assert "location" not in response.headers
        assert field_reasons(client.get(url)) == [("limit", "unknown_field")], query
    assert store_reads(harness) == 0


def cacheable_urls(client: TestClient, base: str, queries: list[str]) -> set[str]:
    cached: set[str] = set()
    for shape in REWRITE_SHAPES.values():
        for query in queries:
            response = client.get(shape.format(name=base.removeprefix("/api/"), query=query))
            if response.headers["cache-control"] != "no-store":
                cached.add(f"{base}?{query}" if query else base)
    return cached


def test_the_review_list_has_exactly_two_cache_keys(client: TestClient) -> None:
    queries = [*QUERIES, *FORMER_LIMIT_QUERIES, *(query for query, _ in RENDERED)]

    assert cacheable_urls(client, REVIEWS, queries) == {f"{REVIEWS}?lang=ru", f"{REVIEWS}?lang=en"}


def test_the_stats_have_exactly_one_cache_key(client: TestClient) -> None:
    queries = ["", *QUERIES, *FORMER_LIMIT_QUERIES, "today=1", "total=1", "&&"]

    assert cacheable_urls(client, STATS, queries) == {STATS}


def asgi_answer(app: FastAPI, method: str, target: bytes) -> tuple[int, dict[str, str]]:
    raw_path, _, query = target.partition(b"?")
    scope: Scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "https",
        "path": unquote(raw_path.decode("ascii")),
        "raw_path": raw_path,
        "query_string": query,
        "root_path": "",
        "headers": [(name.encode(), value.encode()) for name, value in HEADERS.items()],
        "client": (CLIENT_ADDRESS, 443),
        "server": ("testserver", 443),
    }
    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    asyncio.run(app(scope, receive, send))
    start = sent[0]
    return start["status"], {name.decode(): value.decode() for name, value in start["headers"]}


NOT_FOUND_PATHS = {
    "trailing-slash": b"/api/{name}/",
    "path-case": b"/api/{Name}",
    "prefix-case": b"/API/{name}",
    "leading-double-slash": b"//api/{name}",
    "inner-double-slash": b"/api//{name}",
    "trailing-double-slash": b"/api/{name}//",
    "encoded-trailing-dot": b"/api/{name}%2E",
    "encoded-dot-segment": b"/api/%2E/{name}",
    "encoded-dot-dot-segment": b"/api/%2e%2e/api/{name}",
    "dot-segment": b"/api/./{name}",
    "dot-dot-segment": b"/api/x/../{name}",
    "path-parameter": b"/api/{name};x=1",
    "encoded-path-parameter": b"/api/{name}%3Bx=1",
    "empty-path-parameter": b"/api/{name};",
    "encoded-non-ascii-suffix": b"/api/{name}%D1%84",
    "encoded-non-ascii-segment": b"/api/%D1%84/{name}",
    "encoded-non-ascii-name": b"/api/%D1%84%D0%BE",
}
CACHED_QUERIES = {"reviews": b"?lang=ru", "stats": b""}
NOT_FOUND_TARGETS = [
    pytest.param(
        template.replace(b"{name}", name.encode()).replace(b"{Name}", name.capitalize().encode()) + query,
        id=f"{name}-{variant}",
    )
    for name, query in CACHED_QUERIES.items()
    for variant, template in NOT_FOUND_PATHS.items()
]


@pytest.mark.parametrize("method", ["GET", "HEAD"])
@pytest.mark.parametrize("target", NOT_FOUND_TARGETS)
def test_a_path_variant_of_a_cached_endpoint_is_a_404_that_is_never_cached(
    client: TestClient, harness: Harness, method: str, target: bytes
) -> None:
    app = client.app
    assert isinstance(app, FastAPI)

    status, headers = asgi_answer(app, method, target)

    assert status == HTTPStatus.NOT_FOUND
    assert headers["cache-control"] == "no-store"
    assert store_reads(harness) == 0


@pytest.mark.parametrize("name", ["reviews", "stats"])
@pytest.mark.parametrize(
    "forwarded",
    [
        "{name}/",
        "{name}//",
        "/{name}",
        "Reviews",
        "STATS",
        "./{name}",
        "x/../{name}",
        "{name}.",
        "{name};x=1",
        "{name}%D1%84",
        "%D1%84/{name}",
        "{name}ф",
    ],
)
def test_a_forwarded_path_variant_of_a_cached_endpoint_is_a_404_that_is_never_cached(
    client: TestClient, harness: Harness, name: str, forwarded: str
) -> None:
    query = "&lang=ru" if name == "reviews" else ""

    response = client.get(f"/api/index?__path={forwarded.format(name=name)}{query}")

    assert_error(response, HTTPStatus.NOT_FOUND, "not_found")
    assert response.headers["cache-control"] == "no-store"
    assert store_reads(harness) == 0


@pytest.mark.parametrize("url", [f"{REVIEWS}?lang=ru", STATS])
def test_a_cached_answer_does_not_vary_on_any_request_header(client: TestClient, url: str) -> None:
    plain = client.get(url)
    varied = client.get(
        url,
        headers={
            "origin": "https://elsewhere.example",
            "accept-language": "en-GB,en;q=0.9",
            "cookie": "session=1",
            "accept-encoding": "gzip, br",
            "accept": "text/html",
        },
    )

    assert plain.status_code == varied.status_code == HTTPStatus.OK
    assert "vary" not in plain.headers
    assert "vary" not in varied.headers
    assert plain.content == varied.content
    assert plain.headers["cache-control"] == varied.headers["cache-control"]
