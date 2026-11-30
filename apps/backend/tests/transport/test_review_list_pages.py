from dataclasses import replace
from datetime import timedelta
from http import HTTPStatus
from uuid import UUID

import httpx2
import pytest
from fastapi.testclient import TestClient

from neuroctivity.config import Settings
from neuroctivity.domain.review import Language, ReviewPosition, ReviewStatus, StoredReview, position_of
from neuroctivity.main import create_app
from neuroctivity.transport.review_cursor import ReviewCursors
from tests.fakes import CLIENT_ADDRESS, CURSORS, T0, Harness
from tests.transport.openapi import assert_documented, field_reasons
from tests.transport.test_canonical_query import CountingStore

REVIEWS = "/api/reviews"
FIRST_PAGE_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800"
LATER_PAGE_CACHE = "public, s-maxage=86400, stale-while-revalidate=86400, stale-if-error=604800"
APPROVED = 13


def approved(number: int) -> StoredReview:
    return StoredReview(
        id=UUID(int=number),
        rating=5,
        text=f"Отзыв номер {number}.",
        lang=Language.RU,
        status=ReviewStatus.APPROVED,
        created_at=T0 + timedelta(minutes=number),
        translations={Language.EN: f"Review number {number}."},
    )


@pytest.fixture
def harness() -> Harness:
    store = CountingStore()
    store.reviews = {str(UUID(int=number)): approved(number) for number in range(1, APPROVED + 1)}
    store.reviews[str(UUID(int=100))] = replace(approved(100), status=ReviewStatus.PENDING)
    return Harness(store=store)


@pytest.fixture
def client(harness: Harness) -> TestClient:
    app = create_app(Settings(), harness.endpoints())
    return TestClient(app, headers={"x-vercel-forwarded-for": CLIENT_ADDRESS}, follow_redirects=False)


def reads(harness: Harness) -> int:
    assert isinstance(harness.store, CountingStore)
    return harness.store.reads


def cursor_of(number: int) -> str:
    return CURSORS.encode(position_of(approved(number)))


def page_url(cursor: str, lang: str = "ru") -> str:
    return f"{REVIEWS}?cursor={cursor}&lang={lang}"


def ids(response: httpx2.Response) -> list[int]:
    return [UUID(item["id"]).int for item in response.json()["items"]]


def walk(client: TestClient, lang: str) -> list[httpx2.Response]:
    responses = [client.get(f"{REVIEWS}?lang={lang}")]
    while (cursor := responses[-1].json()["nextCursor"]) is not None:
        responses.append(client.get(page_url(cursor, lang)))
    return responses


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_walking_the_pages_returns_every_approved_review_once_newest_first(
    client: TestClient, lang: str
) -> None:
    responses = walk(client, lang)

    assert [ids(response) for response in responses] == [
        list(range(13, 7, -1)),
        list(range(7, 1, -1)),
        [1],
    ]
    for response in responses:
        assert response.status_code == HTTPStatus.OK
        assert_documented(response, REVIEWS, "get")
        assert {item["lang"] for item in response.json()["items"]} == {lang}
    assert [response.headers["cache-control"] for response in responses] == [
        FIRST_PAGE_CACHE,
        LATER_PAGE_CACHE,
        LATER_PAGE_CACHE,
    ]
    assert responses[0].json()["nextCursor"] == cursor_of(8)
    assert responses[-1].json()["nextCursor"] is None


def test_a_cursor_is_the_same_in_both_languages_and_works_in_either(client: TestClient) -> None:
    russian, english = walk(client, "ru"), walk(client, "en")

    assert [page.json()["nextCursor"] for page in russian] == [page.json()["nextCursor"] for page in english]
    crossed = client.get(page_url(russian[0].json()["nextCursor"], "en"))
    assert crossed.status_code == HTTPStatus.OK
    assert ids(crossed) == ids(english[1])
    assert crossed.json() == english[1].json()


def test_a_small_store_has_one_page_and_a_null_next_cursor(harness: Harness, client: TestClient) -> None:
    assert isinstance(harness.store, CountingStore)
    harness.store.reviews = {str(UUID(int=1)): approved(1)}

    response = client.get(f"{REVIEWS}?lang=ru")

    assert response.json()["nextCursor"] is None
    assert ids(response) == [1]


def test_a_cursor_with_nothing_left_after_it_is_an_empty_cacheable_page(client: TestClient) -> None:
    response = client.get(page_url(cursor_of(1)))

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": [], "nextCursor": None}
    assert response.headers["cache-control"] == LATER_PAGE_CACHE


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_a_head_on_a_page_answers_its_cache_policy_without_reading_the_store(
    harness: Harness, client: TestClient, lang: str
) -> None:
    for url, cache in (
        (f"{REVIEWS}?lang={lang}", FIRST_PAGE_CACHE),
        (page_url(cursor_of(8), lang), LATER_PAGE_CACHE),
    ):
        head = client.head(url)
        get = client.get(url)

        assert (head.status_code, head.content) == (HTTPStatus.OK, b"")
        assert head.headers["cache-control"] == cache
        assert "content-length" not in head.headers
        assert dict(head.headers) == {
            name: value for name, value in get.headers.items() if name != "content-length"
        }
    assert reads(harness) == 2


def forged_cursors() -> list[str]:
    valid = cursor_of(8)
    flipped_last = valid[:-1] + ("A" if valid[-1] != "A" else "B")
    flipped_first = ("B" if valid[0] != "B" else "C") + valid[1:]
    return [
        flipped_last,
        flipped_first,
        valid.swapcase(),
        ReviewCursors(b"o" * 32).encode(position_of(approved(8))),
        "A" * 52,
        valid[:-1],
        valid + "A",
        valid[:-1] + "=",
        valid[:-1] + "+",
        valid[:-1] + "%2F",
        valid[:-1] + "%20",
        valid[:-1] + "%0A",
        valid + "%0A",
        "",
    ]


@pytest.mark.parametrize("cursor", forged_cursors())
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_forged_or_malformed_cursor_is_a_422_on_the_cursor_without_a_store_read(
    harness: Harness, client: TestClient, cursor: str, method: str
) -> None:
    get = client.get(page_url(cursor))
    head = client.request(method, page_url(cursor))

    assert field_reasons(get) == [("cursor", "invalid")]
    assert (head.status_code, head.headers["cache-control"]) == (HTTPStatus.UNPROCESSABLE_ENTITY, "no-store")
    assert "location" not in head.headers
    assert reads(harness) == 0


@pytest.mark.parametrize(
    ("query", "reasons"),
    [
        ("cursor&lang=ru", [("cursor", "invalid")]),
        ("cursor=&lang=ru", [("cursor", "invalid")]),
        ("cursor={c}&cursor={c}&lang=ru", [("cursor", "invalid")]),
        ("cursor={c}&c%75rsor={c}&lang=ru", [("cursor", "invalid")]),
        ("cursor={c}", [("lang", "missing")]),
        ("cursor={c}&lang=de", [("lang", "invalid")]),
        ("cursor={c}&lang=ru&limit=6", [("limit", "unknown_field")]),
        ("cursor={c}&lang=ru&limit=50", [("limit", "unknown_field")]),
        ("Cursor={c}&lang=ru", [("Cursor", "unknown_field")]),
        ("CURSOR={c}&lang=ru", [("CURSOR", "unknown_field")]),
        ("cursor={c}&lang=ru&__path=reviews", [("__path", "unknown_field")]),
        ("cursor={c}&lang=ru&__api_path=reviews", [("__api_path", "unknown_field")]),
        ("cursor={c}&lang=ru&x=1", [("x", "unknown_field")]),
        ("lang=ru&cursor={c}%26lang%3Dru", [("cursor", "invalid")]),
    ],
)
def test_an_invalid_cursor_query_is_a_422_and_never_reaches_the_store(
    harness: Harness, client: TestClient, query: str, reasons: list[tuple[str, str]]
) -> None:
    url = f"{REVIEWS}?{query.format(c=cursor_of(8))}"

    assert field_reasons(client.get(url)) == reasons
    assert client.head(url).status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert reads(harness) == 0


def non_canonical_spellings(cursor: str) -> list[str]:
    encoded_letter = next(index for index, character in enumerate(cursor) if character.isalpha())
    encoded = f"{cursor[:encoded_letter]}%{ord(cursor[encoded_letter]):02X}{cursor[encoded_letter + 1 :]}"
    return [
        f"{REVIEWS}?lang=ru&cursor={cursor}",
        f"{REVIEWS}?cursor={cursor}&lang=ru&",
        f"{REVIEWS}?&cursor={cursor}&lang=ru",
        f"{REVIEWS}?cursor={cursor}&lang=r%75",
        f"{REVIEWS}?c%75rsor={cursor}&lang=ru",
        f"{REVIEWS}?cursor={encoded}&lang=ru",
        f"/api/%72eviews?cursor={cursor}&lang=ru",
        f"/api/%72eviews?lang=ru&cursor={cursor}",
    ]


@pytest.mark.parametrize("index", range(len(non_canonical_spellings(cursor_of(8)))))
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_a_valid_cursor_spelled_another_way_is_redirected_once_to_cursor_then_lang(
    harness: Harness, client: TestClient, index: int, method: str
) -> None:
    cursor = cursor_of(8)
    response = client.request(method, non_canonical_spellings(cursor)[index])

    assert response.status_code == HTTPStatus.PERMANENT_REDIRECT
    assert response.headers["location"] == page_url(cursor)
    assert response.headers["cache-control"] == "no-store"
    assert reads(harness) == 0
    assert client.get(response.headers["location"]).status_code == HTTPStatus.OK


@pytest.mark.parametrize("cursor", forged_cursors()[:4])
def test_a_forged_cursor_in_a_non_canonical_spelling_is_a_422_never_a_redirect_carrying_it(
    harness: Harness, client: TestClient, cursor: str
) -> None:
    for url in (f"{REVIEWS}?lang=ru&cursor={cursor}", f"/api/%72eviews?cursor={cursor}&lang=ru"):
        response = client.get(url)
        assert field_reasons(response) == [("cursor", "invalid")]
        assert "location" not in response.headers
    assert reads(harness) == 0


def test_the_canonical_cursor_url_holds_only_unreserved_characters_and_never_redirects(
    client: TestClient,
) -> None:
    for response in walk(client, "ru")[:-1]:
        cursor = response.json()["nextCursor"]
        assert cursor.replace("-", "").replace("_", "").isalnum()
        assert cursor.isascii()
        assert "location" not in client.get(page_url(cursor)).headers


def test_the_review_list_has_one_cache_key_per_page_and_language(client: TestClient) -> None:
    cacheable = {
        url
        for lang in ("ru", "en")
        for url in [
            f"{REVIEWS}?lang={lang}",
            *(
                spelling.replace("lang=ru", f"lang={lang}")
                for spelling in non_canonical_spellings(cursor_of(8))
            ),
            *(page_url(cursor, lang) for cursor in forged_cursors()),
            page_url(cursor_of(8), lang),
            page_url(cursor_of(2), lang),
        ]
        if client.get(url).headers["cache-control"] != "no-store"
    }

    assert cacheable == {
        f"{REVIEWS}?lang=ru",
        f"{REVIEWS}?lang=en",
        page_url(cursor_of(8), "ru"),
        page_url(cursor_of(8), "en"),
        page_url(cursor_of(2), "ru"),
        page_url(cursor_of(2), "en"),
    }


def test_a_cursor_signed_with_the_previous_secret_is_answered_and_the_next_one_is_current(
    harness: Harness,
) -> None:
    rotated = ReviewCursors(b"n" * 32, CURSORS.secret)
    endpoints = harness.endpoints()
    assert endpoints.listing is not None
    endpoints = replace(endpoints, listing=replace(endpoints.listing, cursors=rotated))
    client = TestClient(create_app(Settings(), endpoints), follow_redirects=False)

    response = client.get(page_url(cursor_of(8)))

    assert ids(response) == list(range(7, 1, -1))
    assert response.json()["nextCursor"] == rotated.encode(
        ReviewPosition(position_of(approved(2)).created_ms, UUID(int=2))
    )
    assert response.json()["nextCursor"] != CURSORS.encode(position_of(approved(2)))


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_an_unconfigured_list_answers_a_cursor_with_a_503_before_judging_it(
    harness: Harness, method: str
) -> None:
    endpoints = replace(harness.endpoints(), listing=None)
    client = TestClient(create_app(Settings(), endpoints), follow_redirects=False)

    for url in (page_url(cursor_of(8)), page_url("A" * 52), f"{REVIEWS}?lang=ru&cursor={cursor_of(8)}"):
        response = client.request(method, url)
        assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
        assert response.headers["cache-control"] == "no-store"
    assert (
        client.request(method, f"{REVIEWS}?cursor=x&lang=ru").status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    )
    assert reads(harness) == 0
