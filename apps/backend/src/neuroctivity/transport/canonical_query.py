from collections.abc import Sequence
from http import HTTPStatus

from fastapi import Request, Response

from neuroctivity.transport.forwarded_path import API_PREFIX

LOCATION_HEADER = "Location"
QUERY_START = "?"
PAIR_SEPARATOR = "&"
VALUE_SEPARATOR = "="
REDIRECT_STATUS = HTTPStatus.PERMANENT_REDIRECT


class NonCanonicalQueryError(Exception):
    def __init__(self, location: str) -> None:
        super().__init__(location)
        self.location = location


def canonical_query(parameters: Sequence[tuple[str, str]]) -> str:
    return PAIR_SEPARATOR.join(f"{name}{VALUE_SEPARATOR}{value}" for name, value in parameters)


def canonical_location(path: str, query: str) -> str:
    return f"{API_PREFIX}{path}{QUERY_START}{query}" if query else f"{API_PREFIX}{path}"


def require_canonical_query(request: Request, path: str, query: str) -> None:
    if request.scope["query_string"] != query.encode():
        raise NonCanonicalQueryError(canonical_location(path, query))


def redirect_to_canonical(_request: Request, error: Exception) -> Response:
    if not isinstance(error, NonCanonicalQueryError):
        raise error
    return Response(status_code=REDIRECT_STATUS, headers={LOCATION_HEADER: error.location})


def redirect_responses() -> dict[int | str, dict[str, object]]:
    location: dict[str, object] = {
        "description": "The same request in its one canonical query form",
        "required": True,
        "schema": {"type": "string"},
    }
    return {
        int(REDIRECT_STATUS): {
            "description": "permanent_redirect",
            "headers": {LOCATION_HEADER: location},
        }
    }
