from urllib.parse import quote, unquote

from starlette.types import ASGIApp, Receive, Scope, Send

API_PREFIX = "/api"
FORWARDED_PATH_PARAM = "__path"
REWRITE_PARAM = "__api_path"
FUNCTION_PATHS = frozenset({"/api/index", "/api/index.py"})
QUERY_SEPARATOR = b"&"
QUERY_ENCODING = "latin-1"
PATH_SEPARATOR = "/"


def decode_segment(segment: bytes) -> tuple[str, str]:
    raw_name, _, raw_value = segment.partition(b"=")
    return unquote(raw_name.decode(QUERY_ENCODING)), unquote(raw_value.decode(QUERY_ENCODING))


def api_path(forwarded: str) -> str:
    return f"{API_PREFIX}{PATH_SEPARATOR}{forwarded}" if forwarded else API_PREFIX


def split_forwarded_path(query: bytes) -> tuple[str | None, bytes]:
    segments = query.split(QUERY_SEPARATOR)
    decoded = [decode_segment(segment) for segment in segments]
    start = next((index for index, (name, _) in enumerate(decoded) if name == FORWARDED_PATH_PARAM), None)
    if start is None:
        return None, query
    forwarded = decoded[start][1]
    per_segment = [(REWRITE_PARAM, part) for part in forwarded.split(PATH_SEPARATOR)] if forwarded else []
    joined = [(REWRITE_PARAM, forwarded)]
    after = start + 1
    added = next(
        (len(form) for form in (per_segment, joined) if decoded[after : after + len(form)] == form), 0
    )
    kept = segments[:start] + segments[after + added :]
    return forwarded, QUERY_SEPARATOR.join(kept)


class RestoreForwardedPath:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            forwarded, query = split_forwarded_path(scope["query_string"])
            if forwarded is not None and scope["path"] in FUNCTION_PATHS:
                path = api_path(forwarded)
                scope = {**scope, "query_string": query, "path": path, "raw_path": quote(path).encode()}
            elif forwarded is not None and scope["path"] == api_path(forwarded):
                scope = {**scope, "query_string": query}
        await self._app(scope, receive, send)
