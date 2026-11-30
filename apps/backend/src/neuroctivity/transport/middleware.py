import logging
from collections.abc import Mapping, Sequence

from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from starlette.routing import BaseRoute, Match
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from neuroctivity.transport.errors import ErrorCode, FieldReason, error_response, field_error
from neuroctivity.transport.head import HEAD_REQUEST_STATE
from neuroctivity.transport.telegram import WEBHOOK_MAX_BODY_BYTES, WEBHOOK_URL

MAX_BODY_BYTES = 16 * 1024
BODY_FIELD = "body"

logger = logging.getLogger(__name__)


class RedactedError(Exception):
    pass


class ApplyResponseDefaults:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        async def send_with_defaults(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("Cache-Control", "no-store")
                headers["X-Content-Type-Options"] = "nosniff"
            await send(message)

        await self._app(scope, receive, send_with_defaults)


class AnswerHeadAsGet:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] != "HEAD":
            await self._app(scope, receive, send)
            return

        async def send_without_body(message: Message) -> None:
            if message["type"] == "http.response.body":
                message = {**message, "body": b""}
            await send(message)

        state = {**scope.get("state", {}), HEAD_REQUEST_STATE: True}
        await self._app({**scope, "method": "GET", "state": state}, receive, send_without_body)


class ContainUnhandledErrors:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        started = False

        async def send_and_track(message: Message) -> None:
            nonlocal started
            started = True
            await send(message)

        try:
            await self._app(scope, receive, send_and_track)
        except Exception as error:
            redacted = RedactedError(type(error).__name__)
            logger.exception(
                "unhandled_error",
                exc_info=(RedactedError, redacted, error.__traceback__),
                extra={"error": type(error).__name__},
            )
            if not started:
                await error_response(ErrorCode.INTERNAL)(scope, receive, send)


def has_route(routes: Sequence[BaseRoute], scope: Scope) -> bool:
    return any(route.matches(scope)[0] is Match.FULL for route in routes)


class LimitBodySize:
    def __init__(
        self,
        app: ASGIApp,
        max_bytes: int,
        routes: Sequence[BaseRoute],
        path_limits: Mapping[str, int] | None = None,
    ) -> None:
        self._app = app
        self._max_bytes = max_bytes
        self._routes = routes
        self._path_limits = dict(path_limits or {})

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not has_route(self._routes, scope):
            await self._app(scope, receive, send)
            return
        max_bytes = self._path_limits.get(scope["path"], self._max_bytes)
        body = bytearray()
        more_body = True
        while more_body:
            message = await receive()
            if message["type"] != "http.request":
                return
            body.extend(message.get("body", b""))
            if len(body) > max_bytes:
                too_long = field_error(BODY_FIELD, FieldReason.TOO_LONG)
                await error_response(ErrorCode.VALIDATION_FAILED, [too_long])(scope, receive, send)
                return
            more_body = message.get("more_body", False)
        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self._app(scope, replay, send)


def register_middleware(app: FastAPI) -> None:
    app.add_middleware(
        LimitBodySize,
        max_bytes=MAX_BODY_BYTES,
        routes=app.routes,
        path_limits={WEBHOOK_URL: WEBHOOK_MAX_BODY_BYTES},
    )
    app.add_middleware(ContainUnhandledErrors)
    app.add_middleware(AnswerHeadAsGet)
    app.add_middleware(ApplyResponseDefaults)
