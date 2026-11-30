import json
import random
from http import HTTPStatus

import pytest
from fastapi.testclient import TestClient

from neuroctivity.transport.error_handlers import MAX_FIELD_NAME_LENGTH
from neuroctivity.transport.middleware import MAX_BODY_BYTES
from tests.fakes import Harness
from tests.transport.openapi import assert_error, field_reasons

URL = "/api/reviews"
JSON_HEADERS = {"Content-Type": "application/json"}
VALID = {
    "rating": 5,
    "text": "Très bon cours, merci беру",
    "lang": "ru",
    "turnstileToken": "token",
    "name": "Анна",
}
VALID_JSON = json.dumps(VALID, ensure_ascii=False)
BODY_INVALID = [("body", "invalid")]
REPLACEMENT = "\ufffd"


def post_raw(client: TestClient, body: bytes) -> list[tuple[str, str]]:
    return field_reasons(client.post(URL, content=body, headers=JSON_HEADERS))


def assert_untouched(harness: Harness) -> None:
    assert harness.store.reviews == {}
    assert harness.human_check.tokens == []


def test_accepts_a_body_encoded_as_utf8_without_a_byte_order_mark(client: TestClient) -> None:
    response = client.post(URL, content=VALID_JSON.encode(), headers=JSON_HEADERS)

    assert response.status_code == HTTPStatus.ACCEPTED, response.text


@pytest.mark.parametrize(
    "encoding", ["utf-16", "utf-16-le", "utf-16-be", "utf-32", "utf-32-le", "utf-8-sig", "latin-1", "cp1251"]
)
def test_refuses_a_body_that_is_not_plain_utf8_before_any_check(
    client: TestClient, harness: Harness, encoding: str
) -> None:
    body = VALID_JSON.encode(encoding, errors="replace")

    assert post_raw(client, body) == BODY_INVALID
    assert_untouched(harness)


@pytest.mark.parametrize("prefix", [b"\xef\xbb\xbf", b"\xfe\xff", b"\xff\xfe", b"\xef\xbb\xbf\xef\xbb\xbf"])
def test_refuses_a_byte_order_mark_in_front_of_utf8(
    client: TestClient, harness: Harness, prefix: bytes
) -> None:
    assert post_raw(client, prefix + VALID_JSON.encode()) == BODY_INVALID
    assert_untouched(harness)


def test_keeps_accepting_a_byte_order_mark_inside_a_string_value(client: TestClient) -> None:
    body = json.dumps({**VALID, "text": "\ufeffTrès bon cours, merci"}).encode()

    response = client.post(URL, content=body, headers=JSON_HEADERS)

    assert response.status_code == HTTPStatus.ACCEPTED, response.text


@pytest.mark.parametrize(
    "body",
    [
        pytest.param('{"rating": 1, "rating": 5, "text": "Très bon cours", "lang": "ru"}', id="different"),
        pytest.param('{"rating": 5, "rating": 5, "text": "Très bon cours", "lang": "ru"}', id="equal"),
        pytest.param(
            '{"\\u0072ating": 1, "rating": 5, "text": "Très bon cours", "lang": "ru"}', id="escaped"
        ),
        pytest.param('{"rating": 5, "text": "Très bon cours", "lang": "en", "lang": "ru"}', id="last"),
        pytest.param('{"x": 1, "x": 2, "rating": 5, "text": "Très bon cours", "lang": "ru"}', id="unknown"),
        pytest.param('{"rating": {"a": 1, "a": 2}, "text": "Très bon cours", "lang": "ru"}', id="nested"),
        pytest.param('{"rating": [{"a": 1, "a": 1}], "text": "Très bon cours", "lang": "ru"}', id="in-array"),
    ],
)
def test_refuses_a_repeated_key_instead_of_taking_one_of_the_values(
    client: TestClient, harness: Harness, body: str
) -> None:
    with_token = body[:-1] + ', "turnstileToken": "token"}'

    assert post_raw(client, with_token.encode()) == BODY_INVALID
    assert_untouched(harness)


def test_keys_that_differ_only_in_case_are_not_repeated(client: TestClient) -> None:
    body = json.dumps({**VALID, "Rating": 5}).encode()

    assert post_raw(client, body) == [("Rating", "unknown_field")]


def test_the_visit_counter_still_ignores_its_body_whatever_the_encoding(
    client: TestClient, harness: Harness
) -> None:
    headers = {**JSON_HEADERS, "User-Agent": "Mozilla/5.0"}

    response = client.post("/api/visit", content="{}".encode("utf-16"), headers=headers)

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert harness.visit_counter.open_day is not None


OVERSIZED = [MAX_BODY_BYTES + 1, MAX_BODY_BYTES * 64]


@pytest.mark.parametrize("size", OVERSIZED)
@pytest.mark.parametrize("method", ["POST", "PUT", "GET", "DELETE"])
@pytest.mark.parametrize(
    "url",
    [
        "/api/nope",
        "/api",
        "/api/reviews/",
        "/api/index?__path=nope&__api_path=nope",
        "/api/index?__path=reviews&__api_path=reviews",
        "/api/index.py?__path=reviews&__api_path=reviews",
        "/elsewhere",
    ],
)
def test_an_oversized_body_on_an_unknown_path_is_a_404(
    client: TestClient, size: int, method: str, url: str
) -> None:
    response = client.request(method, url, content=b"x" * size)

    assert_error(response, HTTPStatus.NOT_FOUND, "not_found")


@pytest.mark.parametrize("size", OVERSIZED)
@pytest.mark.parametrize(
    ("request_line", "allow"),
    [
        (("PUT", "/api/reviews"), "GET, HEAD, POST"),
        (("GET", "/api/visit"), "POST"),
        (("GET", "/api/telegram/webhook"), "POST"),
        (("POST", "/api/health"), "GET, HEAD"),
    ],
)
def test_an_oversized_body_with_a_wrong_method_is_a_405(
    client: TestClient, size: int, request_line: tuple[str, str], allow: str
) -> None:
    method, url = request_line
    response = client.request(method, url, content=b"x" * size)

    assert_error(response, HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed")
    assert response.headers["allow"] == allow


@pytest.mark.parametrize("method", ["GET", "HEAD"])
@pytest.mark.parametrize("url", ["/api/health", "/api/stats", "/api/reviews?lang=ru"])
def test_an_oversized_body_on_a_known_route_keeps_the_size_limit(
    client: TestClient, harness: Harness, method: str, url: str
) -> None:
    response = client.request(method, url, content=b"x" * (MAX_BODY_BYTES + 1))

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.headers["cache-control"] == "no-store"
    assert harness.store.reviews == {}


def query_field(client: TestClient, encoded_name: str) -> str:
    reasons = field_reasons(client.get(f"/api/stats?{encoded_name}=1"))
    assert len(reasons) == 1
    name, reason = reasons[0]
    assert reason == "unknown_field"
    return name


@pytest.mark.parametrize(
    ("encoded", "echoed"),
    [
        ("limit%00", f"limit{REPLACEMENT}"),
        ("a%01b%1Fc", f"a{REPLACEMENT}b{REPLACEMENT}c"),
        ("x%09y%0Az%0Dw", f"x{REPLACEMENT}y{REPLACEMENT}z{REPLACEMENT}w"),
        ("del%7F", f"del{REPLACEMENT}"),
        ("c1%C2%85%C2%9F", f"c1{REPLACEMENT}{REPLACEMENT}"),
        ("rlo%E2%80%AE", f"rlo{REPLACEMENT}"),
        ("zw%E2%80%8B%E2%80%8D", f"zw{REPLACEMENT}{REPLACEMENT}"),
        ("bom%EF%BB%BF", f"bom{REPLACEMENT}"),
        ("ls%E2%80%A8ps%E2%80%A9", f"ls{REPLACEMENT}ps{REPLACEMENT}"),
        ("pua%EE%80%80", f"pua{REPLACEMENT}"),
        ("nbsp%C2%A0", f"nbsp{REPLACEMENT}"),
        ("tag%F3%A0%80%81", f"tag{REPLACEMENT}"),
        ("%D0%BA%D0%BB%D1%8E%D1%87", "ключ"),
        ("with%20space", "with space"),
        ("brain%F0%9F%A7%A0", "brain🧠"),
    ],
)
def test_an_unknown_query_name_is_echoed_with_every_unprintable_character_replaced(
    client: TestClient, encoded: str, echoed: str
) -> None:
    assert query_field(client, encoded) == echoed


@pytest.mark.parametrize(
    ("key", "echoed"),
    [
        ("a\u0000b", f"a{REPLACEMENT}b"),
        ("\u202eevil", f"{REPLACEMENT}evil"),
        ("line\u2028break", f"line{REPLACEMENT}break"),
    ],
)
def test_an_unknown_body_key_is_echoed_with_every_unprintable_character_replaced(
    client: TestClient, key: str, echoed: str
) -> None:
    body = json.dumps({**VALID, key: 1}).encode()

    assert post_raw(client, body) == [(echoed, "unknown_field")]


def test_an_unknown_body_key_with_a_lone_surrogate_is_refused_without_a_500(client: TestClient) -> None:
    body = VALID_JSON[:-1].encode() + b', "\\ud800": 1}'

    response = client.post(URL, content=body, headers=JSON_HEADERS)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert all(entry["field"].isprintable() for entry in response.json()["error"]["fields"])


@pytest.mark.parametrize(
    ("position", "echoed_length", "replaced"),
    [(0, 64, True), (63, 64, True), (64, 64, False), (69, 64, False)],
)
def test_the_name_is_cut_to_64_characters_and_then_sanitised(
    client: TestClient, position: int, echoed_length: int, *, replaced: bool
) -> None:
    name = "a" * 70
    encoded = f"{name[:position]}%00{name[position + 1 :]}"

    echoed = query_field(client, encoded)

    assert len(echoed) == echoed_length == MAX_FIELD_NAME_LENGTH
    assert (REPLACEMENT in echoed) is replaced


def test_every_echoed_name_is_printable_whatever_the_code_points(client: TestClient) -> None:
    generator = random.Random(20)
    for _ in range(200):
        points = [generator.choice([generator.randrange(0x00, 0x100), generator.randrange(0x2000, 0x2100)])]
        points += [generator.randrange(0x00, 0x110000) for _ in range(generator.randrange(1, 8))]
        name = "".join(chr(point) for point in points if not 0xD800 <= point <= 0xDFFF)
        body = json.dumps({**VALID, f"k{name}": 1}).encode()

        reasons = post_raw(client, body)

        assert len(reasons) == 1
        assert reasons[0][0].isprintable()
        assert reasons[0][1] == "unknown_field"


@pytest.mark.parametrize("size", OVERSIZED)
@pytest.mark.parametrize(
    "url",
    ["/api/reviews?__path=reviews&__api_path=reviews", "/api/%72eviews", "/api/review%73?x=1"],
)
def test_a_reserved_parameter_or_an_encoded_path_keeps_the_size_limit_of_the_route(
    client: TestClient, harness: Harness, size: int, url: str
) -> None:
    response = client.post(url, content=b"x" * size, headers=JSON_HEADERS)

    assert field_reasons(response) == [("body", "too_long")]
    assert_untouched(harness)


@pytest.mark.parametrize("size", OVERSIZED)
def test_an_oversized_head_on_an_unknown_path_is_a_404(client: TestClient, size: int) -> None:
    response = client.request("HEAD", "/api/nope", content=b"x" * size)

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.content == b""


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        pytest.param(b"[" * 8000 + b"]" * 8000, ("body", "invalid"), id="deep-array"),
        pytest.param(b'{"a":' * 2500 + b"1" + b"}" * 2500, ("a", "unknown_field"), id="deep-object"),
        pytest.param(b'{"rating": 1' + b"0" * 5000 + b"}", ("body", "invalid"), id="integer-digit-limit"),
    ],
)
def test_a_body_at_the_parser_limits_is_a_422_never_a_500(
    client: TestClient, harness: Harness, body: bytes, reason: tuple[str, str]
) -> None:
    assert reason in post_raw(client, body)
    assert_untouched(harness)


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity", "1e400"])
def test_a_non_finite_rating_is_an_invalid_rating(client: TestClient, literal: str) -> None:
    body = VALID_JSON.replace('"rating": 5', f'"rating": {literal}').encode()

    assert post_raw(client, body) == [("rating", "invalid")]


def test_a_declared_charset_never_changes_the_encoding(client: TestClient, harness: Harness) -> None:
    headers = {"Content-Type": "application/json; charset=utf-16"}

    response = client.post(URL, content=VALID_JSON.encode("utf-16"), headers=headers)

    assert field_reasons(response) == BODY_INVALID
    assert_untouched(harness)
