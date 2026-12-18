import asyncio
import random
import re
from collections.abc import Callable, Collection
from http import HTTPStatus
from itertools import product
from urllib.parse import unquote

import httpx2
import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from starlette.types import Message, Scope

from neuroctivity.application.ports import ApprovedPage, VisitCounts
from neuroctivity.domain.review import ReviewPosition
from neuroctivity.infrastructure.memory import MemoryQuestionCounter, MemoryReviewStore, MemoryVisitCounter
from neuroctivity.transport.canonical_query import redirect_to_canonical
from tests.fakes import BROWSER_AGENT, CLIENT_ADDRESS, Harness
from tests.transport.openapi import assert_documented, assert_error, field_reasons

REVIEWS = "/api/reviews"
STATS = "/api/stats"
QUESTION_STATS = "/api/questions/stats"
STATS_URLS = [STATS, QUESTION_STATS]
HEADERS = {"x-vercel-forwarded-for": CLIENT_ADDRESS, "user-agent": BROWSER_AGENT}
REVIEWS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800"
STATS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400"
CANONICAL_REVIEWS = re.compile(r"/api/reviews\?lang=(ru|en)")


def encoded_at(text: str, positions: Collection[int], hex_case: str = "X") -> str:
    return "".join(
        f"%{ord(character):02{hex_case}}" if index in positions else character
        for index, character in enumerate(text)
    )


PATH_SPELLINGS: dict[str, Callable[[str], str]] = {
    "canonical": lambda name: name,
    "first-letter-encoded": lambda name: encoded_at(name, {0}),
    "last-letter-encoded": lambda name: encoded_at(name, {len(name) - 1}, "x"),
    "every-letter-encoded": lambda name: encoded_at(name, range(len(name))),
}


def spelled(spelling: str, name: str, query: str) -> str:
    path = f"/api/{PATH_SPELLINGS[spelling](name)}"
    return f"{path}?{query}" if query else path


class CountingStore(MemoryReviewStore):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def list_approved(self, limit: int, after: ReviewPosition | None = None) -> ApprovedPage:
        self.reads += 1
        return await super().list_approved(limit, after)


class CountingVisitCounter(MemoryVisitCounter):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def counts(self, day: str) -> VisitCounts:
        self.reads += 1
        return await super().counts(day)


class CountingQuestionCounter(MemoryQuestionCounter):
    def __init__(self) -> None:
        super().__init__()
        self.reads = 0

    async def total(self) -> int:
        self.reads += 1
        return await super().total()


@pytest.fixture
def harness() -> Harness:
    return Harness(
        store=CountingStore(),
        visit_counter=CountingVisitCounter(),
        question_counter=CountingQuestionCounter(),
    )


@pytest.fixture
def client(harness: Harness) -> TestClient:
    return TestClient(harness.app(), headers=HEADERS, follow_redirects=False)


def store_reads(harness: Harness) -> int:
    assert isinstance(harness.store, CountingStore)
    assert isinstance(harness.visit_counter, CountingVisitCounter)
    assert isinstance(harness.question_counter, CountingQuestionCounter)
    return harness.store.reads + harness.visit_counter.reads + harness.question_counter.reads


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


@pytest.mark.parametrize("spelling", list(PATH_SPELLINGS))
def test_the_redirect_is_the_same_for_every_spelling_of_the_path(client: TestClient, spelling: str) -> None:
    assert_redirected(client.get(spelled(spelling, "reviews", "l%61ng=ru")), "/api/reviews?lang=ru")


ENCODED_PATH_REDIRECTS = [
    ("/api/%72eviews?lang=ru", "/api/reviews?lang=ru"),
    ("/api/review%73?lang=en", "/api/reviews?lang=en"),
    ("/api/%72%65%76%69%65%77%73?lang=ru", "/api/reviews?lang=ru"),
    ("/api%2Freviews?lang=ru", "/api/reviews?lang=ru"),
    ("/api%2freviews?lang=en", "/api/reviews?lang=en"),
    ("/%61pi/reviews?lang=ru", "/api/reviews?lang=ru"),
    ("/api/%72eviews?l%61ng=r%75&", "/api/reviews?lang=ru"),
    ("/api/stat%73", "/api/stats"),
    ("/api/%73%74%61%74%73", "/api/stats"),
    ("/api%2Fstats", "/api/stats"),
    ("/api/%73tats?&", "/api/stats"),
]


@pytest.mark.parametrize(("target", "location"), ENCODED_PATH_REDIRECTS)
def test_a_percent_encoded_path_is_redirected_once_to_the_canonical_url_without_touching_the_store(
    client: TestClient, harness: Harness, target: str, location: str
) -> None:
    get, head = client.get(target), client.head(target)

    assert_redirected(get, location)
    assert_redirected(head, location)
    assert_documented(get, location.partition("?")[0], "get")
    assert store_reads(harness) == 0
    assert client.get(location).status_code == HTTPStatus.OK
    assert client.head(location).status_code == HTTPStatus.OK
    assert store_reads(harness) == 1


@pytest.mark.parametrize(
    ("target", "reasons"),
    [
        ("/api/%72eviews?lang=RU", [("lang", "invalid")]),
        ("/api/%72eviews?lang=ru&lang=ru", [("lang", "invalid")]),
        ("/api/%72eviews?lang=ru&limit=5", [("limit", "unknown_field")]),
        ("/api/%72eviews", [("lang", "missing")]),
        ("/api/stat%73?x=1", [("x", "unknown_field")]),
        ("/api/stat%73?__path=stats", [("__path", "unknown_field")]),
    ],
)
def test_an_invalid_query_on_a_percent_encoded_path_stays_a_422_and_is_never_redirected(
    client: TestClient, harness: Harness, target: str, reasons: list[tuple[str, str]]
) -> None:
    for response in (client.get(target), client.head(target)):
        assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
        assert response.headers["cache-control"] == "no-store"
        assert "location" not in response.headers
    assert sorted(field_reasons(client.get(target))) == sorted(reasons)
    assert store_reads(harness) == 0


@pytest.mark.parametrize("location", ["/api/reviews?lang=ru", "/api/reviews?lang=en", *STATS_URLS])
def test_a_canonical_url_holds_no_percent_sign_so_it_can_never_redirect_to_itself(
    client: TestClient, location: str
) -> None:
    assert "%" not in location
    response = client.get(location)

    assert response.status_code == HTTPStatus.OK
    assert "location" not in response.headers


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


@pytest.mark.parametrize("url", STATS_URLS)
@pytest.mark.parametrize("method", ["get", "head"])
def test_the_stats_without_a_query_are_answered_and_cached(client: TestClient, method: str, url: str) -> None:
    response = client.request(method, url)

    assert response.status_code == HTTPStatus.OK
    assert response.headers["cache-control"] == STATS_CACHE


@pytest.mark.parametrize("url", STATS_URLS)
@pytest.mark.parametrize("query", ["&", "&&", "&&&"])
def test_the_stats_redirect_an_empty_but_present_query(
    client: TestClient, harness: Harness, query: str, url: str
) -> None:
    get, head = client.get(f"{url}?{query}"), client.head(f"{url}?{query}")

    assert_redirected(get, url)
    assert_redirected(head, url)
    assert_documented(get, url, "get")
    assert store_reads(harness) == 0


@pytest.mark.parametrize("url", STATS_URLS)
@pytest.mark.parametrize("query", ["x=1", "&x=1", "x=1&", "%61=1", "=", "today=5&today=5", "__path=x"])
def test_any_stats_parameter_stays_a_422(client: TestClient, harness: Harness, query: str, url: str) -> None:
    response = client.get(f"{url}?{query}")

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


@pytest.mark.parametrize("spelling", list(PATH_SPELLINGS))
def test_every_rendering_of_a_logical_request_reaches_exactly_its_one_canonical_url(
    client: TestClient, harness: Harness, spelling: str
) -> None:
    for query, expected in RENDERED:
        url = spelled(spelling, "reviews", query)
        response = client.get(url)
        if url == expected:
            assert response.status_code == HTTPStatus.OK, query
            continue
        assert_redirected(response, expected)
        final = client.get(expected)
        assert final.status_code == HTTPStatus.OK, (query, expected)
    assert store_reads(harness) == len(RENDERED)


@pytest.mark.parametrize("spelling", list(PATH_SPELLINGS))
def test_every_redirect_lands_on_a_canonical_url_that_answers_without_a_loop(
    client: TestClient, spelling: str
) -> None:
    for query in QUERIES:
        response = client.get(spelled(spelling, "reviews", query))
        if response.status_code != HTTPStatus.PERMANENT_REDIRECT:
            assert response.status_code in ANSWERED, query
            continue
        location = response.headers["location"]
        assert CANONICAL_REVIEWS.fullmatch(location), (query, location)
        final = client.get(location)
        assert final.status_code == HTTPStatus.OK, (query, location)
        assert final.headers["cache-control"] == REVIEWS_CACHE


@pytest.mark.parametrize("spelling", list(PATH_SPELLINGS))
def test_only_the_canonical_form_of_a_logical_request_gets_a_cacheable_answer(
    client: TestClient, spelling: str
) -> None:
    cached: set[str] = set()
    for query in QUERIES:
        url = spelled(spelling, "reviews", query)
        if client.get(url).headers["cache-control"] != "no-store":
            cached.add(url)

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


@pytest.mark.parametrize("spelling", list(PATH_SPELLINGS))
def test_every_limit_that_was_answered_or_redirected_is_now_an_unknown_field_without_a_store_read(
    client: TestClient, harness: Harness, spelling: str
) -> None:
    for query in FORMER_LIMIT_QUERIES:
        url = spelled(spelling, "reviews", query)
        for response in (client.get(url), client.head(url)):
            assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY, query
            assert response.headers["cache-control"] == "no-store"
            assert "location" not in response.headers
        assert field_reasons(client.get(url)) == [("limit", "unknown_field")], query
    assert store_reads(harness) == 0


FORMER_REWRITE_QUERIES = [
    "__path={name}",
    "__path={name}&__api_path={name}",
    "__path={name}&{query}",
    "{query}&__path={name}",
    "__path={name}&__api_path={name}&{query}",
    "_%5Fpath={name}&{query}",
    "__path=%72eviews&{query}",
]


def former_rewrite_urls(name: str, query: str) -> list[str]:
    queries = [template.format(name=name, query=query).strip("&") for template in FORMER_REWRITE_QUERIES]
    return [
        f"{path}?{former}"
        for path in ("/api/index", "/api/index.py", "/api/ind%65x", f"/api/{name}")
        for former in queries
    ]


FORMER_REWRITE_BASES = {
    "reviews": ["lang=ru", "lang=en", "lang=r%75", "lang=ru&", ""],
    "stats": ["", "&"],
    "questions/stats": ["", "&"],
}


def cacheable_urls(client: TestClient, name: str, queries: list[str]) -> set[str]:
    spellings = [spelled(spelling, name, query) for spelling in PATH_SPELLINGS for query in queries]
    formers = [url for query in FORMER_REWRITE_BASES[name] for url in former_rewrite_urls(name, query)]
    return {
        url
        for url in [*spellings, *formers]
        for method in ("GET", "HEAD")
        if client.request(method, url).headers["cache-control"] != "no-store"
    }


def test_the_review_list_has_exactly_two_cache_keys(client: TestClient) -> None:
    queries = [*QUERIES, *FORMER_LIMIT_QUERIES, *(query for query, _ in RENDERED)]

    assert cacheable_urls(client, "reviews", queries) == {f"{REVIEWS}?lang=ru", f"{REVIEWS}?lang=en"}


@pytest.mark.parametrize("name", ["stats", "questions/stats"])
def test_the_stats_have_exactly_one_cache_key(client: TestClient, name: str) -> None:
    queries = ["", *QUERIES, *FORMER_LIMIT_QUERIES, "today=1", "total=1", "&&"]

    assert cacheable_urls(client, name, queries) == {f"/api/{name}"}


def asgi_answer(
    app: FastAPI, method: str, target: bytes, *, with_raw_path: bool = True
) -> tuple[int, dict[str, str]]:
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

    if not with_raw_path:
        del scope["raw_path"]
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
    "double-encoded-letter": b"/api/%2572%2565{name}",
    "lone-percent": b"/api/{name}%",
    "malformed-escape": b"/api/{name}%zz",
    "encoded-null": b"/api/{name}%00",
    "encoded-trailing-slash": b"/api/{name}%2F",
    "encoded-query-mark": b"/api/{name}%3Fx=1",
}
CACHED_QUERIES = {"reviews": b"?lang=ru", "stats": b"", "questions/stats": b""}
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


@pytest.mark.parametrize(
    ("name", "query"),
    [("reviews", "lang=ru"), ("reviews", "lang=en"), ("stats", ""), ("questions/stats", "")],
)
def test_every_former_rewrite_shape_is_a_404_or_an_unknown_field_and_never_cached(
    client: TestClient, harness: Harness, name: str, query: str
) -> None:
    for url, method in product(former_rewrite_urls(name, query), ("GET", "HEAD")):
        response = client.request(method, url)
        expected = (
            HTTPStatus.UNPROCESSABLE_ENTITY if url.startswith(f"/api/{name}?") else HTTPStatus.NOT_FOUND
        )
        assert response.status_code == expected, url
        assert response.headers["cache-control"] == "no-store"
        assert "location" not in response.headers
    assert store_reads(harness) == 0


@pytest.mark.parametrize(
    ("url", "reasons"),
    [
        ("/api/reviews?__path=reviews&lang=ru", [("__path", "unknown_field")]),
        ("/api/reviews?__api_path=reviews&lang=ru", [("__api_path", "unknown_field")]),
        (
            "/api/reviews?__path=reviews&__api_path=reviews&lang=ru",
            [("__path", "unknown_field"), ("__api_path", "unknown_field")],
        ),
        ("/api/stats?__path=stats", [("__path", "unknown_field")]),
        (
            "/api/stats?__path=stats&__api_path=stats",
            [("__path", "unknown_field"), ("__api_path", "unknown_field")],
        ),
    ],
)
def test_the_former_reserved_parameters_are_ordinary_unknown_fields(
    client: TestClient, url: str, reasons: list[tuple[str, str]]
) -> None:
    response = client.get(url)

    assert_error(response, HTTPStatus.UNPROCESSABLE_ENTITY, "validation_failed")
    assert sorted(field_reasons(response)) == sorted(reasons)


@pytest.mark.parametrize("url", ["/api/index?__path=reviews&lang=ru", "/api/index.py?__path=stats"])
def test_the_former_function_urls_are_not_found(client: TestClient, url: str) -> None:
    assert_error(client.get(url), HTTPStatus.NOT_FOUND, "not_found")


RAW_PATH_REDIRECTS = [
    (b"/api/%72eviews?lang=ru", "/api/reviews?lang=ru"),
    (b"/api/review%73?l%61ng=en", "/api/reviews?lang=en"),
    (b"/api%2Freviews?lang=ru", "/api/reviews?lang=ru"),
    (b"/api/stat%73", "/api/stats"),
    (b"/api/%73tats?&", "/api/stats"),
    (b"/api/questions%2Fstats", "/api/questions/stats"),
    (b"/api/questions%2fstats?&", "/api/questions/stats"),
    (b"/api/%71uestions/stats", "/api/questions/stats"),
    (b"/%61pi/questions/stat%73", "/api/questions/stats"),
]


@pytest.mark.parametrize(("target", "location"), RAW_PATH_REDIRECTS)
def test_the_redirect_is_decided_on_the_raw_path_of_the_asgi_scope(
    client: TestClient, harness: Harness, target: bytes, location: str
) -> None:
    app = client.app
    assert isinstance(app, FastAPI)

    for method in ("GET", "HEAD"):
        status, headers = asgi_answer(app, method, target)
        assert status == HTTPStatus.PERMANENT_REDIRECT
        assert headers["location"] == location
        assert headers["cache-control"] == "no-store"
    assert store_reads(harness) == 0


@pytest.mark.parametrize("target", [b"/api/reviews?lang=ru", b"/api/stats", b"/api/questions/stats"])
def test_a_scope_without_a_raw_path_is_judged_by_its_query_alone(client: TestClient, target: bytes) -> None:
    app = client.app
    assert isinstance(app, FastAPI)

    status, headers = asgi_answer(app, "GET", target, with_raw_path=False)

    assert status == HTTPStatus.OK
    assert headers["cache-control"] != "no-store"


def random_raw_target(generator: random.Random) -> tuple[bytes, str]:
    name = generator.choice(["reviews", "stats", "questions/stats"])
    positions = {
        index for index in range(len(name)) if generator.random() < generator.choice([0.0, 0.2, 0.6])
    }
    prefix = generator.choice(["/api/", "/api/", "/api%2F", "/api%2f", "/%61pi/"])
    path = f"{prefix}{encoded_at(name, positions, generator.choice('Xx'))}"
    if name != "reviews":
        query = generator.choice(["", "", "&", "&&"])
        return (f"{path}?{query}" if query else path).encode(), f"/api/{name}"
    query, location = rendered_request(generator)
    return f"{path}?{query}".encode(), location


RAW_TARGETS = sorted(
    {
        (QUESTION_STATS.encode(), QUESTION_STATS),
        *(random_raw_target(random.Random(seed)) for seed in range(900)),
    }
)


def test_the_random_raw_targets_cover_canonical_and_encoded_paths() -> None:
    canonical = [target for target, location in RAW_TARGETS if target.decode() == location]
    encoded = [target for target, _ in RAW_TARGETS if b"%" in target.partition(b"?")[0]]

    assert sorted(canonical) == [
        b"/api/questions/stats",
        b"/api/reviews?lang=en",
        b"/api/reviews?lang=ru",
        b"/api/stats",
    ]
    assert len(encoded) > 200


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_no_raw_path_spelling_ever_loops_and_only_the_canonical_url_is_cacheable(
    client: TestClient, harness: Harness, method: str
) -> None:
    app = client.app
    assert isinstance(app, FastAPI)
    answered = 0
    for target, location in RAW_TARGETS:
        status, headers = asgi_answer(app, method, target)
        if target.decode() == location:
            assert status == HTTPStatus.OK, target
            answered += 1
            continue
        assert status == HTTPStatus.PERMANENT_REDIRECT, target
        assert headers["location"] == location, target
        assert headers["cache-control"] == "no-store", target
        assert "%" not in location
        final, final_headers = asgi_answer(app, method, location.encode())
        assert final == HTTPStatus.OK, (target, location)
        assert final_headers["cache-control"] != "no-store"
        answered += 1
    assert store_reads(harness) == (answered if method == "GET" else 0)


@pytest.mark.parametrize("url", [f"{REVIEWS}?lang=ru", *STATS_URLS])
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
