from fastapi import Request, Response
from fastapi.responses import JSONResponse

HEAD_REQUEST_STATE = "answers_head"
CONTENT_LENGTH_HEADER = "content-length"


def answers_head(request: Request) -> bool:
    flag: object = getattr(request.state, HEAD_REQUEST_STATE, False)
    return flag is True


def head_answer(cache_control: str) -> Response:
    response = Response(media_type=JSONResponse.media_type, headers={"Cache-Control": cache_control})
    del response.headers[CONTENT_LENGTH_HEADER]
    return response
