import json
from collections.abc import Callable, Coroutine

from fastapi import Request, Response
from fastapi.routing import APIRoute

RouteHandler = Callable[[Request], Coroutine[object, object, Response]]


def object_without_repeated_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    parsed: dict[str, object] = {}
    for key, value in pairs:
        if key in parsed:
            message = "Repeated key"
            raise json.JSONDecodeError(message, key, 0)
        parsed[key] = value
    return parsed


def parse_strict_json(body: bytes) -> object:
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError:
        message = "Not UTF-8"
        raise json.JSONDecodeError(message, "", 0) from None
    parsed: object = json.loads(text, object_pairs_hook=object_without_repeated_keys)
    return parsed


class StrictJsonRequest(Request):
    async def json(self) -> object:
        return parse_strict_json(await self.body())


class StrictJsonRoute(APIRoute):
    def get_route_handler(self) -> RouteHandler:
        handler = super().get_route_handler()

        async def strict_json_handler(request: Request) -> Response:
            return await handler(StrictJsonRequest(request.scope, request.receive))

        return strict_json_handler
