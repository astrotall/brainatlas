import asyncio
import sys
from argparse import ArgumentParser
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TextIO

import httpx
from pydantic import BaseModel, ConfigDict, JsonValue, ValidationError

from neuroctivity.application.errors import NotificationFailedError
from neuroctivity.config import Settings
from neuroctivity.infrastructure.telegram import TelegramBotApi, quiet_http_client_logs
from neuroctivity.transport.telegram import WEBHOOK_URL

ALLOWED_UPDATES = ("message", "callback_query")
SECURE_SCHEME = "https://"
TIMEOUT_SECONDS = 10.0
SET = "set"
INFO = "info"
DELETE = "delete"
NO_BOT_CONFIGURED = "error: TELEGRAM_BOT_TOKEN is not set\n"
NO_WEBHOOK_KEY_CONFIGURED = "error: TELEGRAM_WEBHOOK_SECRET is not set\n"
BAD_URL = f"error: the webhook URL must start with https:// and end with {WEBHOOK_URL}\n"
FAILED = "error: Telegram refused the call or could not be reached\n"
UNEXPECTED = "error: Telegram answered in an unexpected shape\n"


@dataclass(frozen=True, slots=True)
class Registration:
    url: str
    drop_pending: bool


class WebhookInfo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    url: str = ""
    pending_update_count: int = 0
    last_error_date: int | None = None
    last_error_message: str | None = None
    allowed_updates: list[str] | None = None


def parser() -> ArgumentParser:
    root = ArgumentParser(prog="telegram_webhook")
    commands = root.add_subparsers(dest="command", required=True)
    register = commands.add_parser(SET)
    register.add_argument("url")
    register.add_argument("--drop-pending", action="store_true")
    commands.add_parser(INFO)
    remove = commands.add_parser(DELETE)
    remove.add_argument("--drop-pending", action="store_true")
    return root


def describe(result: JsonValue) -> str:
    info = WebhookInfo.model_validate(result)
    lines = [
        f"url: {info.url or '(none)'}",
        f"pending_update_count: {info.pending_update_count}",
        f"allowed_updates: {','.join(info.allowed_updates or []) or '(all)'}",
        f"last_error_date: {info.last_error_date or '(none)'}",
        f"last_error_message: {info.last_error_message or '(none)'}",
    ]
    return "\n".join(lines) + "\n"


async def execute(
    arguments: Sequence[str], settings: Settings, client: httpx.AsyncClient, out: TextIO
) -> int:
    options = parser().parse_args(arguments)
    command: str = options.command
    token = settings.telegram_bot_token
    if token is None:
        out.write(NO_BOT_CONFIGURED)
        return 1
    api = TelegramBotApi(client, token.get_secret_value())
    try:
        if command == INFO:
            out.write(describe(await api.call("getWebhookInfo", {})))
            return 0
        drop_pending: bool = options.drop_pending
        if command == DELETE:
            await api.call("deleteWebhook", {"drop_pending_updates": drop_pending})
            out.write("ok: webhook deleted\n")
            return 0
        return await register(api, settings, Registration(options.url, drop_pending), out)
    except NotificationFailedError:
        out.write(FAILED)
    except ValidationError:
        out.write(UNEXPECTED)
    return 1


async def register(api: TelegramBotApi, settings: Settings, registration: Registration, out: TextIO) -> int:
    secret = settings.telegram_webhook_secret
    if secret is None:
        out.write(NO_WEBHOOK_KEY_CONFIGURED)
        return 1
    if not registration.url.startswith(SECURE_SCHEME) or not registration.url.endswith(WEBHOOK_URL):
        out.write(BAD_URL)
        return 1
    payload = {
        "url": registration.url,
        "secret_token": secret.get_secret_value(),
        "allowed_updates": list(ALLOWED_UPDATES),
        "drop_pending_updates": registration.drop_pending,
    }
    await api.call("setWebhook", payload)
    out.write(f"ok: webhook set to {registration.url}\n")
    return 0


async def run(arguments: Sequence[str]) -> int:
    quiet_http_client_logs()
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        return await execute(arguments, Settings(), client, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run(sys.argv[1:])))
