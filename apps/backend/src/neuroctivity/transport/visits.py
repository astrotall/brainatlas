from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field

from neuroctivity.application.errors import Dependency, DependencyUnavailableError
from neuroctivity.application.visits import ReadVisitStats, RecordVisit
from neuroctivity.domain.visit import VisitRequest
from neuroctivity.transport.canonical_query import redirect_responses, require_canonical_url
from neuroctivity.transport.errors import ErrorCode, error_responses
from neuroctivity.transport.head import answers_head, head_answer
from neuroctivity.transport.reviews import ClientAddressReader
from neuroctivity.transport.tags import Tag

VISIT_PATH = "/visit"
STATS_PATH = "/stats"
VISIT_ENDPOINTS_STATE = "visit_endpoints"
STATS_CACHE_CONTROL = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=86400"
USER_AGENT_HEADER = "user-agent"
FETCH_SITE_HEADER = "sec-fetch-site"

router = APIRouter()


@dataclass(frozen=True, slots=True)
class VisitEndpoints:
    record: RecordVisit | None
    stats: ReadVisitStats | None
    read_client_address: ClientAddressReader


class VisitStats(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    today: Annotated[int, Field(ge=0, description="Unique visitors today (UTC day)")]
    total: Annotated[
        int, Field(ge=0, description="Sum of daily unique visitors; a returning visitor counts again")
    ]


def visit_endpoints(request: Request) -> VisitEndpoints:
    endpoints: object = getattr(request.app.state, VISIT_ENDPOINTS_STATE, None)
    if not isinstance(endpoints, VisitEndpoints):
        message = f"{VISIT_ENDPOINTS_STATE} is not wired into the application state"
        raise TypeError(message)
    return endpoints


def reject_query_parameters(request: Request) -> None:
    names = dict.fromkeys(name for name, _ in request.query_params.multi_items())
    if names:
        raise RequestValidationError([{"type": "extra_forbidden", "loc": ("query", name)} for name in names])
    require_canonical_url(request, STATS_PATH, "")


Endpoints = Annotated[VisitEndpoints, Depends(visit_endpoints)]


@router.post(
    VISIT_PATH,
    status_code=204,
    response_class=Response,
    tags=[Tag.STATS],
    responses=error_responses(
        ErrorCode.VALIDATION_FAILED, ErrorCode.RATE_LIMITED, ErrorCode.SERVICE_UNAVAILABLE
    ),
)
async def record_visit(endpoints: Endpoints, request: Request) -> None:
    if endpoints.record is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    client_address = endpoints.read_client_address(request)
    if client_address is None:
        raise DependencyUnavailableError(Dependency.CLIENT_ADDRESS)
    visit = VisitRequest(
        client_address=client_address,
        user_agent=request.headers.get(USER_AGENT_HEADER),
        fetch_site=request.headers.get(FETCH_SITE_HEADER),
    )
    await endpoints.record(visit)


@router.get(
    STATS_PATH,
    response_model=VisitStats,
    tags=[Tag.STATS],
    dependencies=[Depends(reject_query_parameters)],
    responses={
        **redirect_responses(),
        **error_responses(ErrorCode.VALIDATION_FAILED, ErrorCode.SERVICE_UNAVAILABLE),
    },
)
async def read_stats(endpoints: Endpoints, request: Request, response: Response) -> VisitStats | Response:
    if endpoints.stats is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    if answers_head(request):
        return head_answer(STATS_CACHE_CONTROL)
    counts = await endpoints.stats()
    response.headers["Cache-Control"] = STATS_CACHE_CONTROL
    return VisitStats(today=counts.today, total=counts.total)
