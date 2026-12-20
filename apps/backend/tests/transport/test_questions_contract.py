import json
from collections.abc import Callable
from http import HTTPStatus

import httpx
import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from neuroctivity.application.questions import (
    QuestionEffects,
    QuestionGuards,
    ReadQuestionStats,
    SubmitQuestion,
)
from neuroctivity.config import Settings
from neuroctivity.domain.question import Question
from neuroctivity.domain.rate_limit import question_window
from neuroctivity.infrastructure.redis_store import (
    RedisKeys,
    RedisQuestionCounter,
    RedisRateLimiter,
    RedisReplayGuard,
)
from neuroctivity.infrastructure.telegram import TelegramBotApi, TelegramModeratorChat
from neuroctivity.main import create_app
from neuroctivity.transport import questions
from neuroctivity.transport.errors import FIELD_MESSAGES
from neuroctivity.transport.middleware import MAX_BODY_BYTES
from neuroctivity.transport.questions import QUESTION_ENDPOINTS_STATE, QuestionEndpoints
from tests.fakes import T0, Clock, DownQuestionCounter, Harness, RecordingSender, StubHumanCheck
from tests.redis_runner import FakeRedisRunner
from tests.transport.openapi import assert_documented, assert_error, field_reasons, node

URL = "/api/questions"
STATS = "/api/questions/stats"
STATS_CACHE = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400"
TEXT = "Как справиться с тревогой?"
VALID: dict[str, object] = {"text": TEXT, "turnstileToken": "token", "name": "Анна"}
HANDLE = "@Anna_Private"
EMAIL = "anna.private+tag@mail.ru"
JSON_HEADERS = {"Content-Type": "application/json"}
HANGUL_FILLER = chr(0x3164)
COMBINING_ACUTE = chr(0x0301)


def post(client: TestClient, **changes: object) -> httpx2.Response:
    response = client.post(URL, json={**VALID, **changes})
    assert_documented(response, URL, "post")
    return response


def assert_delivered(response: httpx2.Response) -> None:
    assert response.status_code == HTTPStatus.ACCEPTED, response.text
    assert response.json() == {"status": "delivered"}
    assert response.headers["cache-control"] == "no-store"
    assert "set-cookie" not in response.headers


def assert_untouched(harness: Harness) -> None:
    assert harness.human_check.tokens == []
    assert harness.limiter.counters == {}
    assert harness.sender.attempts == 0
    assert harness.question_counter.delivered == 0


def test_a_question_is_delivered_and_shows_up_in_the_total(client: TestClient, harness: Harness) -> None:
    assert_delivered(post(client))

    assert harness.sender.sent == [Question(text=TEXT, name="Анна")]
    assert client.get(STATS).json() == {"total": 1}


def test_a_question_needs_no_client_address(harness: Harness) -> None:
    assert_delivered(post(TestClient(harness.app())))


@pytest.mark.parametrize(
    "name",
    [None, "", "   ", "\n\t", chr(0x00A0), chr(0x200B) + chr(0x202E), HANGUL_FILLER * 60, COMBINING_ACUTE],
)
def test_a_blank_name_is_an_anonymous_question_and_never_an_error(
    client: TestClient, harness: Harness, name: str | None
) -> None:
    assert_delivered(post(client, name=name))

    assert harness.sender.sent == [Question(text=TEXT, name=None)]


def test_an_omitted_name_is_an_anonymous_question(client: TestClient, harness: Harness) -> None:
    assert_delivered(client.post(URL, json={"text": TEXT, "turnstileToken": "token"}))

    assert harness.sender.sent == [Question(text=TEXT, name=None)]


def test_a_lone_surrogate_name_is_anonymous(client: TestClient, harness: Harness) -> None:
    body = json.dumps({**VALID, "name": chr(0xD800)}).encode()

    assert_delivered(client.post(URL, content=body, headers=JSON_HEADERS))

    assert harness.sender.sent == [Question(text=TEXT, name=None)]


@pytest.mark.parametrize(
    ("raw", "name"),
    [
        ("Я", "Я"),
        ("🧠" * 50, "🧠" * 50),
        (f"{'x' * 50}{HANGUL_FILLER * 10}", "x" * 50),
        ("  Анна\r\n Мария ", "Анна Мария"),
        ("null", "null"),
        ("👩‍🔬", "👩‍🔬"),
    ],
)
def test_a_visible_name_is_sent_normalized(client: TestClient, harness: Harness, raw: str, name: str) -> None:
    assert_delivered(post(client, name=raw))

    assert harness.sender.sent == [Question(text=TEXT, name=name)]


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("x" * 51, "too_long"),
        ("🧠" * 51, "too_long"),
        ("site.com", "links_not_allowed"),
        ("t.me/someone", "links_not_allowed"),
        ("a@example.com", "links_not_allowed"),
        (5, "invalid"),
        (0, "invalid"),
        (False, "invalid"),
        ([], "invalid"),
        (["Анна"], "invalid"),
        ({}, "invalid"),
    ],
)
def test_a_bad_name_is_refused_before_anything_else_runs(
    client: TestClient, harness: Harness, name: object, reason: str
) -> None:
    assert field_reasons(post(client, name=name)) == [("name", reason)]
    assert_untouched(harness)


@pytest.mark.parametrize(
    "text", ["x" * 10, "x" * 1000, "🧠" * 10, "🧠" * 1000, f"{' ' * 2000}{'x' * 10}\n\t"]
)
def test_a_text_inside_the_limits_is_delivered_normalized(
    client: TestClient, harness: Harness, text: str
) -> None:
    assert_delivered(post(client, text=text))

    assert harness.sender.sent[0].text == text.strip()


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", "too_short"),
        ("x" * 9, "too_short"),
        ("🧠" * 9, "too_short"),
        (HANGUL_FILLER * 50, "too_short"),
        (f"{COMBINING_ACUTE}{'x' * 9}", "too_short"),
        ("x" * 1001, "too_long"),
        ("🧠" * 1001, "too_long"),
        ("look at https://example.com", "links_not_allowed"),
        ("look at example(dot)com please", "links_not_allowed"),
        (None, "invalid"),
        (1234567890, "invalid"),
    ],
)
def test_a_bad_text_is_refused_before_anything_else_runs(
    client: TestClient, harness: Harness, text: object, reason: str
) -> None:
    assert field_reasons(post(client, text=text)) == [("text", reason)]
    assert_untouched(harness)


@pytest.mark.parametrize(
    ("token", "reason"), [("", "too_short"), ("t" * 2049, "too_long"), (None, "invalid"), (1, "invalid")]
)
def test_a_bad_token_shape_is_refused(client: TestClient, token: object, reason: str) -> None:
    assert field_reasons(post(client, turnstileToken=token)) == [("turnstileToken", reason)]


def test_every_bad_field_is_reported_at_once_and_no_value_is_echoed(client: TestClient) -> None:
    private = "private"
    response = post(client, text=private, name=private * 10, turnstileToken="")

    assert field_reasons(response) == [
        ("text", "too_short"),
        ("turnstileToken", "too_short"),
        ("name", "too_long"),
    ]
    assert private not in response.text


@pytest.mark.parametrize("contact", [None, "", "   ", "\n\t", chr(0x200B) + chr(0xFEFF), HANGUL_FILLER * 300])
def test_a_blank_contact_is_no_contact_and_never_an_error(
    client: TestClient, harness: Harness, contact: str | None
) -> None:
    assert_delivered(post(client, contact=contact))

    assert harness.sender.sent == [Question(text=TEXT, name="Анна", contact=None)]


@pytest.mark.parametrize("name", [None, "Анна"])
@pytest.mark.parametrize(
    "contact", [HANDLE, f" {HANDLE}\n", EMAIL, "A@B.ru", "@" + "a" * 32 + HANGUL_FILLER * 300]
)
def test_a_contact_is_delivered_normalized_with_or_without_a_name(
    client: TestClient, harness: Harness, contact: str, name: str | None
) -> None:
    assert_delivered(post(client, name=name, contact=contact))

    normalized = contact.strip(f" \n{HANGUL_FILLER}")
    assert harness.sender.sent == [Question(text=TEXT, name=name, contact=normalized)]


@pytest.mark.parametrize(
    ("contact", "reason"),
    [
        ("@abcd", "invalid"),
        ("anna_private", "invalid"),
        ("+7 999 123-45-67", "invalid"),
        (f"a@{'d' * 64}.ru", "links_not_allowed"),
        ("x" * 255, "too_long"),
        (f"https://x.ru/{'x' * 15000}", "too_long"),
        ("t.me/anna_private", "links_not_allowed"),
        ("https://x.ru", "links_not_allowed"),
        ("user@x.ru/path", "links_not_allowed"),
        (79991234567, "invalid"),
        (0, "invalid"),
        (False, "invalid"),
        ([], "invalid"),
        ([HANDLE], "invalid"),
        ([EMAIL], "invalid"),
        ({}, "invalid"),
        ({"telegram": HANDLE}, "invalid"),
    ],
)
def test_a_bad_contact_is_refused_before_anything_else_runs_and_never_echoed(
    client: TestClient, harness: Harness, contact: object, reason: str
) -> None:
    response = post(client, contact=contact)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert field_reasons(response) == [("contact", reason)]
    assert response.json()["error"]["fields"][0]["message"] in FIELD_MESSAGES.values()
    if isinstance(contact, str):
        assert contact not in response.text
    assert "private" not in response.text.lower()
    assert_untouched(harness)


def test_an_email_is_a_contact_but_still_a_link_in_the_name(client: TestClient, harness: Harness) -> None:
    assert field_reasons(post(client, name=EMAIL, contact=EMAIL)) == [("name", "links_not_allowed")]
    assert_untouched(harness)


def test_a_bad_contact_is_reported_together_with_the_other_bad_fields(client: TestClient) -> None:
    response = post(client, text="short", name="site.com", contact="@abcd")

    assert field_reasons(response) == [
        ("text", "too_short"),
        ("name", "links_not_allowed"),
        ("contact", "invalid"),
    ]


def test_a_failed_delivery_with_a_contact_is_503_without_it_and_is_not_counted() -> None:
    harness = Harness(sender=RecordingSender(failures=1))
    client = TestClient(harness.app())

    response = post(client, contact=HANDLE)

    assert_error(response, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert HANDLE not in response.text
    assert (harness.sender.attempts, sum(harness.limiter.counters.values())) == (1, 0)
    assert client.get(STATS).json() == {"total": 0}


def test_a_link_in_the_name_is_reported_together_with_the_other_bad_fields(client: TestClient) -> None:
    response = post(client, text="short", name="site.com")

    assert field_reasons(response) == [("text", "too_short"), ("name", "links_not_allowed")]


def test_an_empty_object_misses_the_text_and_the_token_but_never_the_name(client: TestClient) -> None:
    assert field_reasons(client.post(URL, json={})) == [("text", "missing"), ("turnstileToken", "missing")]


@pytest.mark.parametrize(
    "extra", ["rating", "lang", "Name", "Contact", "turnstile_token", "email", "__proto__"]
)
def test_an_undeclared_field_is_refused(client: TestClient, harness: Harness, extra: str) -> None:
    assert field_reasons(post(client, **{extra: "x"})) == [(extra, "unknown_field")]
    assert_untouched(harness)


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (b"", "application/json"),
        (b"{", "application/json"),
        (json.dumps(VALID).encode("utf-16"), "application/json"),
        (b"\xef\xbb\xbf" + json.dumps(VALID).encode(), "application/json"),
        (
            b'{"text": "a long enough text", "text": "another text", "turnstileToken": "t"}',
            "application/json",
        ),
        (json.dumps(VALID).encode(), "text/plain"),
    ],
)
def test_a_body_that_is_not_strict_json_is_refused(
    client: TestClient, harness: Harness, content: bytes, content_type: str
) -> None:
    response = client.post(URL, content=content, headers={"Content-Type": content_type})

    assert [field for field, _ in field_reasons(response)] == ["body"]
    assert_untouched(harness)


def test_an_oversized_body_is_refused_before_it_is_parsed(client: TestClient, harness: Harness) -> None:
    response = client.post(URL, content=b"x" * (MAX_BODY_BYTES + 1), headers=JSON_HEADERS)

    assert field_reasons(response) == [("body", "too_long")]
    assert_untouched(harness)


@pytest.mark.parametrize(
    ("outcome", "status", "code"),
    [
        ("reject", HTTPStatus.FORBIDDEN, "turnstile_failed"),
        ("unavailable", HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable"),
    ],
)
def test_a_failed_human_check_sends_and_counts_nothing(outcome: str, status: HTTPStatus, code: str) -> None:
    harness = Harness(human_check=StubHumanCheck(outcome=outcome))

    assert_error(post(TestClient(harness.app())), status, code)
    assert (harness.sender.attempts, harness.question_counter.delivered) == (0, 0)


def test_replaying_a_request_is_403_and_sends_one_message(client: TestClient, harness: Harness) -> None:
    assert_delivered(post(client))
    assert_error(post(client), HTTPStatus.FORBIDDEN, "turnstile_failed")

    assert (len(harness.sender.sent), harness.question_counter.delivered) == (1, 1)


def test_over_the_cap_is_429_with_retry_after_for_every_address_and_nothing_is_sent() -> None:
    harness = Harness(question_limit=1)
    client = TestClient(harness.app())
    assert_delivered(post(client, turnstileToken="one"))

    response = client.post(
        URL, json={**VALID, "turnstileToken": "two"}, headers={"x-vercel-forwarded-for": "198.51.100.9"}
    )

    assert_error(response, HTTPStatus.TOO_MANY_REQUESTS, "rate_limited")
    assert_documented(response, URL, "post")
    assert response.headers["retry-after"] == str(30 * 60)
    assert "fields" not in response.json()["error"]
    assert (harness.sender.attempts, client.get(STATS).json()) == (1, {"total": 1})


def test_a_failed_delivery_is_503_never_202_and_is_not_counted() -> None:
    harness = Harness(sender=RecordingSender(failures=1))
    client = TestClient(harness.app())

    assert_error(post(client), HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert client.get(STATS).json() == {"total": 0}
    assert_delivered(post(client, turnstileToken="fresh"))
    assert client.get(STATS).json() == {"total": 1}


def test_a_delivered_question_is_202_even_when_the_counter_is_down() -> None:
    client = TestClient(Harness(question_counter=DownQuestionCounter()).app())

    assert_delivered(post(client))


def test_the_stats_are_cached_like_the_visit_stats_and_hold_only_the_total(client: TestClient) -> None:
    response = client.get(STATS)

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"total": 0}
    assert (
        response.headers["cache-control"] == STATS_CACHE == client.get("/api/stats").headers["cache-control"]
    )
    assert_documented(response, STATS, "get")


def test_a_store_outage_is_503_for_a_get_and_200_for_a_head_that_never_reads_it() -> None:
    client = TestClient(Harness(question_counter=DownQuestionCounter()).app())

    get, head = client.get(STATS), client.head(STATS)

    assert_error(get, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert_documented(get, STATS, "get")
    assert (head.status_code, head.content) == (HTTPStatus.OK, b"")
    assert head.headers["cache-control"] == STATS_CACHE
    assert "content-length" not in head.headers


def test_without_telegram_only_the_question_is_503_and_invalid_input_is_still_422(harness: Harness) -> None:
    client = TestClient(harness.app(QuestionEndpoints(submit=None, stats=harness.questions().stats)))

    assert_error(post(client), HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert field_reasons(post(client, text="short")) == [("text", "too_short")]
    assert client.get(STATS).status_code == HTTPStatus.OK
    assert client.get("/api/health").json() == {"status": "ok"}


def test_unconfigured_stats_are_the_same_503_for_get_and_head_and_a_bad_url_stays_422_or_308() -> None:
    client = TestClient(create_app(Settings()), follow_redirects=False)

    get, head = client.get(STATS), client.head(STATS)

    assert_error(get, HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert (head.status_code, head.content, head.headers) == (get.status_code, b"", get.headers)
    assert_error(post(client), HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert client.get(f"{STATS}?x=1").status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert client.get(f"{STATS}?&").status_code == HTTPStatus.PERMANENT_REDIRECT


def test_an_unwired_question_endpoint_fails_loudly() -> None:
    app = FastAPI()
    app.include_router(questions.router, prefix="/api")

    with pytest.raises(TypeError, match=QUESTION_ENDPOINTS_STATE):
        TestClient(app).get(STATS)


def test_both_operations_carry_the_questions_tag() -> None:
    for path, method in ((URL, "post"), (STATS, "get")):
        assert node("paths", path, method)["tags"] == ["questions"]


Handler = Callable[[httpx.Request], httpx.Response]
KEYS = RedisKeys("prod")


def accepted(_request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "result": {"message_id": 1, "chat": {"id": 1}}})


def timed_out(request: httpx.Request) -> httpx.Response:
    raise httpx.ReadTimeout(str(request.url))


def unreachable(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(str(request.url))


class Deployment:
    def __init__(self, answer: Handler, limit: int = 1) -> None:
        self.answer = answer
        self.requests: list[httpx.Request] = []
        self.runner = FakeRedisRunner()
        self.window = question_window(limit)
        counter = RedisQuestionCounter(self.runner, KEYS)
        api = TelegramBotApi(httpx.AsyncClient(transport=httpx.MockTransport(self.handle)), "1:x")
        guards = QuestionGuards(
            human_check=StubHumanCheck(),
            replay_guard=RedisReplayGuard(self.runner, KEYS, 300),
            rate_limiter=RedisRateLimiter(self.runner, KEYS),
            window=self.window,
        )
        effects = QuestionEffects(TelegramModeratorChat(api, -100), counter, Clock())
        endpoints = QuestionEndpoints(SubmitQuestion(guards, effects), ReadQuestionStats(counter))
        self.client = TestClient(Harness().app(endpoints))

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.answer(request)

    def slots(self) -> int:
        return int(self.runner.redis.get(KEYS.window(self.window, "global", T0)) or 0)


@pytest.mark.parametrize(
    "answer",
    [
        pytest.param(timed_out, id="timeout"),
        pytest.param(unreachable, id="unreachable"),
        pytest.param(lambda _: httpx.Response(429, json={"ok": False, "error_code": 429}), id="flood-limit"),
        pytest.param(lambda _: httpx.Response(400, json={"ok": False, "error_code": 400}), id="chat-moved"),
        pytest.param(lambda _: httpx.Response(200, json={"ok": False}), id="ok-false"),
        pytest.param(lambda _: httpx.Response(200, content=b"<html>"), id="not-json"),
        pytest.param(lambda _: httpx.Response(502, content=b""), id="bad-gateway"),
    ],
)
def test_every_telegram_failure_is_503_once_uncounted_and_leaves_the_cap_for_the_retry(
    answer: Handler,
) -> None:
    site = Deployment(answer)

    assert_error(post(site.client), HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
    assert (len(site.requests), site.slots()) == (1, 0)
    assert site.client.get(STATS).json() == {"total": 0}

    site.answer = accepted
    assert_error(post(site.client), HTTPStatus.FORBIDDEN, "turnstile_failed")
    assert len(site.requests) == 1
    assert_delivered(post(site.client, turnstileToken="fresh"))
    assert (len(site.requests), site.slots()) == (2, 1)
    assert site.client.get(STATS).json() == {"total": 1}


@pytest.mark.parametrize("contact", [None, HANDLE])
def test_nothing_the_visitor_wrote_is_stored(contact: str | None) -> None:
    site = Deployment(accepted)

    assert_delivered(post(site.client, contact=contact))

    keys = sorted(key.decode() for key in site.runner.redis.scan_iter("*"))
    assert [key.rsplit(":", 1)[0] for key in keys] == [
        "prod:questions",
        "prod:rl:question-hour:global",
        "prod:turnstile",
    ]
    assert [site.runner.redis.get(key) for key in keys] == [b"1", b"1", b"1"]


def test_a_damaged_total_is_a_503_for_the_stats() -> None:
    site = Deployment(accepted)
    site.runner.redis.set(KEYS.question_total(), "many")

    assert_error(site.client.get(STATS), HTTPStatus.SERVICE_UNAVAILABLE, "service_unavailable")
