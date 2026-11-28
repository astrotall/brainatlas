import asyncio
import io
import json

import httpx
import pytest

from neuroctivity.config import Settings
from neuroctivity.telegram_webhook import execute, run

BOT_TOKEN = "4242424:" + "x" * 40
WEBHOOK_SECRET = "s" * 40
URL = "https://neuroctivity.example/api/telegram/webhook"
INFO = {
    "url": URL,
    "has_custom_certificate": False,
    "pending_update_count": 2,
    "last_error_date": 1795862400,
    "last_error_message": "Wrong response from the webhook: 404 Not Found",
    "allowed_updates": ["message", "callback_query"],
}


class Telegram:
    def __init__(self, result: object = None, status: int = 200) -> None:
        self.requests: list[httpx.Request] = []
        self._result = result
        self._status = status

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        result = True if self._result is None else self._result
        return httpx.Response(self._status, json={"ok": self._status == 200, "result": result})

    def calls(self) -> list[tuple[str, dict[str, object]]]:
        decoded: list[tuple[str, dict[str, object]]] = [
            (request.url.path.rsplit("/", 1)[-1], json.loads(request.content)) for request in self.requests
        ]
        return decoded


def invoke(arguments: list[str], telegram: Telegram, **values: object) -> tuple[int, str]:
    configured = Settings.model_validate(
        {"telegram_bot_token": BOT_TOKEN, "telegram_webhook_secret": WEBHOOK_SECRET, **values}
    )
    out = io.StringIO()

    async def scenario() -> int:
        async with httpx.AsyncClient(transport=httpx.MockTransport(telegram)) as client:
            return await execute(arguments, configured, client, out)

    return asyncio.run(scenario()), out.getvalue()


def test_set_registers_the_secret_and_only_the_updates_the_bot_handles() -> None:
    telegram = Telegram()

    status, output = invoke(["set", URL], telegram)

    assert status == 0
    assert telegram.calls() == [
        (
            "setWebhook",
            {
                "url": URL,
                "secret_token": WEBHOOK_SECRET,
                "allowed_updates": ["message", "callback_query"],
                "drop_pending_updates": False,
            },
        )
    ]
    assert URL in output
    assert WEBHOOK_SECRET not in output
    assert BOT_TOKEN not in output


def test_set_can_drop_the_updates_queued_while_no_webhook_answered() -> None:
    telegram = Telegram()

    invoke(["set", URL, "--drop-pending"], telegram)

    assert telegram.calls()[0][1]["drop_pending_updates"] is True


@pytest.mark.parametrize("url", ["http://neuroctivity.example/api/telegram/webhook", "neuroctivity.example"])
def test_set_refuses_a_url_that_is_not_https_and_calls_nothing(url: str) -> None:
    telegram = Telegram()

    status, output = invoke(["set", url], telegram)

    assert status == 1
    assert "https://" in output
    assert telegram.requests == []


def test_set_without_a_webhook_secret_calls_nothing() -> None:
    telegram = Telegram()

    status, output = invoke(["set", URL], telegram, telegram_webhook_secret=None)

    assert status == 1
    assert "TELEGRAM_WEBHOOK_SECRET" in output
    assert telegram.requests == []


@pytest.mark.parametrize("arguments", [["set", URL], ["info"], ["delete"]])
def test_every_command_needs_the_bot_token(arguments: list[str]) -> None:
    telegram = Telegram()

    status, output = invoke(arguments, telegram, telegram_bot_token=None)

    assert status == 1
    assert "TELEGRAM_BOT_TOKEN" in output
    assert telegram.requests == []


def test_info_prints_the_registration_without_any_secret() -> None:
    telegram = Telegram(result=INFO)

    status, output = invoke(["info"], telegram)

    assert status == 0
    assert telegram.calls() == [("getWebhookInfo", {})]
    assert f"url: {URL}" in output
    assert "pending_update_count: 2" in output
    assert "allowed_updates: message,callback_query" in output
    assert "404 Not Found" in output
    assert BOT_TOKEN not in output


def test_info_for_a_bot_without_a_webhook_says_so() -> None:
    status, output = invoke(["info"], Telegram(result={"url": "", "pending_update_count": 0}))

    assert status == 0
    assert "url: (none)" in output
    assert "allowed_updates: (all)" in output


@pytest.mark.parametrize("arguments", [[], ["--drop-pending"]])
def test_delete_removes_the_webhook(arguments: list[str]) -> None:
    telegram = Telegram()

    status, _ = invoke(["delete", *arguments], telegram)

    assert status == 0
    assert telegram.calls() == [("deleteWebhook", {"drop_pending_updates": bool(arguments)})]


@pytest.mark.parametrize("arguments", [["set", URL], ["info"], ["delete"]])
def test_a_refusal_from_telegram_is_reported_without_details(arguments: list[str]) -> None:
    status, output = invoke(arguments, Telegram(status=401))

    assert status == 1
    assert output.startswith("error:")
    assert BOT_TOKEN not in output


def test_an_unexpected_info_shape_is_an_error() -> None:
    status, output = invoke(["info"], Telegram(result={"pending_update_count": "many"}))

    assert status == 1
    assert "unexpected" in output


def test_running_without_configuration_fails_before_any_network_call(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert asyncio.run(run(["info"])) == 1
    assert "TELEGRAM_BOT_TOKEN" in capsys.readouterr().out


@pytest.mark.parametrize(
    "url",
    [
        "https://neuroctivity.example/api/telegram/webhook/",
        "https://neuroctivity.example/api/reviews",
        "https://neuroctivity.example/",
        "https://neuroctivity.example/api/telegram/webhook?x=1",
    ],
)
def test_set_refuses_a_url_that_does_not_end_at_the_webhook_path(url: str) -> None:
    telegram = Telegram()

    status, output = invoke(["set", url], telegram)

    assert status == 1
    assert "/api/telegram/webhook" in output
    assert telegram.requests == []
