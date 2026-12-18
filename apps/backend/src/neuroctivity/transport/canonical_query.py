from collections.abc import Callable, Sequence
from http import HTTPStatus

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError

from neuroctivity.transport.paths import API_PREFIX

LOCATION_HEADER = "Location"
QUERY_START = "?"
PAIR_SEPARATOR = "&"
VALUE_SEPARATOR = "="
REDIRECT_STATUS = HTTPStatus.PERMANENT_REDIRECT
PERCENT_ENCODED_MARK = b"%"


class NonCanonicalQueryError(Exception):
    def __init__(self, location: str) -> None:
        super().__init__(location)
        self.location = location


def canonical_query(parameters: Sequence[tuple[str, str]]) -> str:
    return PAIR_SEPARATOR.join(f"{name}{VALUE_SEPARATOR}{value}" for name, value in parameters)


def canonical_location(path: str, query: str) -> str:
    return f"{API_PREFIX}{path}{QUERY_START}{query}" if query else f"{API_PREFIX}{path}"


def has_percent_encoded_path(request: Request) -> bool:
    raw_path: bytes = request.scope.get("raw_path", b"")
    return PERCENT_ENCODED_MARK in raw_path


def require_canonical_url(request: Request, path: str, query: str) -> None:
    if has_percent_encoded_path(request) or request.scope["query_string"] != query.encode():
        raise NonCanonicalQueryError(canonical_location(path, query))


def refuse_query(path: str) -> Callable[[Request], None]:
    def check(request: Request) -> None:
        names = dict.fromkeys(name for name, _ in request.query_params.multi_items())
        if names:
            raise RequestValidationError(
                [{"type": "extra_forbidden", "loc": ("query", name)} for name in names]
            )
        require_canonical_url(request, path, "")

    return check


def redirect_to_canonical(_request: Request, error: Exception) -> Response:
    if not isinstance(error, NonCanonicalQueryError):
        raise error
    return Response(status_code=REDIRECT_STATUS, headers={LOCATION_HEADER: error.location})


def redirect_responses() -> dict[int | str, dict[str, object]]:
    location: dict[str, object] = {
        "description": "The same request in its one canonical path and query form",
        "required": True,
        "schema": {"type": "string"},
    }
    return {
        int(REDIRECT_STATUS): {
            "description": "permanent_redirect",
            "headers": {LOCATION_HEADER: location},
        }
    }
