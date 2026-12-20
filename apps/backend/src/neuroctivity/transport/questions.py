from dataclasses import dataclass
from enum import StrEnum
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field
from pydantic_core import PydanticCustomError

from neuroctivity.application.errors import Dependency, DependencyUnavailableError
from neuroctivity.application.questions import ReadQuestionStats, SubmitQuestion
from neuroctivity.domain.question import MAX_CONTACT_LENGTH, contact_violation, normalize_contact
from neuroctivity.domain.review import MAX_NAME_LENGTH, normalize_author_name
from neuroctivity.transport.canonical_query import redirect_responses, refuse_query
from neuroctivity.transport.errors import ErrorCode, error_responses
from neuroctivity.transport.head import answers_head, head_answer
from neuroctivity.transport.reviews import TurnstileToken, VisitorText, reject_links
from neuroctivity.transport.strict_json import StrictJsonRoute
from neuroctivity.transport.tags import Tag
from neuroctivity.transport.visits import STATS_CACHE_CONTROL

QUESTIONS_PATH = "/questions"
QUESTION_STATS_PATH = "/questions/stats"
QUESTION_ENDPOINTS_STATE = "question_endpoints"
NAME_DESCRIPTION = (
    "Optional name, normalized like the name of a review and counted in code points after that. "
    "Omitted, null, or empty after normalization means an anonymous question, never an error. "
    "Links are rejected."
)
CONTACT_DESCRIPTION = (
    "Optional way to reply: a Telegram handle (@ and 5 to 32 ASCII letters, digits or underscores) or "
    f"an ASCII email address of at most {MAX_CONTACT_LENGTH} characters. Phone numbers and links are "
    "rejected. Normalized like the name; omitted, null, or empty after normalization means no contact, "
    "never an error. Sent to the team with the question, never stored or logged."
)

router = APIRouter(route_class=StrictJsonRoute)


@dataclass(frozen=True, slots=True)
class QuestionEndpoints:
    submit: SubmitQuestion | None
    stats: ReadQuestionStats | None


class DeliveryStatus(StrEnum):
    DELIVERED = "delivered"


def normalize_given_name(value: object) -> object:
    return normalize_author_name(value) if isinstance(value, str) else value


GivenName = Annotated[str, Field(max_length=MAX_NAME_LENGTH), AfterValidator(reject_links)]


def normalize_given_contact(value: object) -> object:
    return normalize_contact(value) if isinstance(value, str) else value


def require_contact_format(value: str) -> str:
    violation = contact_violation(value)
    if violation is not None:
        raise PydanticCustomError(violation.value, "Not a Telegram handle or an email address")
    return value


GivenContact = Annotated[str, Field(max_length=MAX_CONTACT_LENGTH), AfterValidator(require_contact_format)]


class CreateQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    text: VisitorText
    turnstile_token: TurnstileToken
    name: Annotated[
        GivenName | None, BeforeValidator(normalize_given_name), Field(description=NAME_DESCRIPTION)
    ] = None
    contact: Annotated[
        GivenContact | None,
        BeforeValidator(normalize_given_contact),
        Field(description=CONTACT_DESCRIPTION),
    ] = None


class QuestionAccepted(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Annotated[
        Literal[DeliveryStatus.DELIVERED], Field(description="Telegram has accepted the message")
    ]


class QuestionStats(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    total: Annotated[int, Field(ge=0, description="Questions delivered since the counter started")]


def question_endpoints(request: Request) -> QuestionEndpoints:
    endpoints: object = getattr(request.app.state, QUESTION_ENDPOINTS_STATE, None)
    if not isinstance(endpoints, QuestionEndpoints):
        message = f"{QUESTION_ENDPOINTS_STATE} is not wired into the application state"
        raise TypeError(message)
    return endpoints


Endpoints = Annotated[QuestionEndpoints, Depends(question_endpoints)]


@router.post(
    QUESTIONS_PATH,
    status_code=202,
    tags=[Tag.QUESTIONS],
    responses=error_responses(
        ErrorCode.TURNSTILE_FAILED,
        ErrorCode.VALIDATION_FAILED,
        ErrorCode.RATE_LIMITED,
        ErrorCode.SERVICE_UNAVAILABLE,
    ),
)
async def create_question(body: CreateQuestionRequest, endpoints: Endpoints) -> QuestionAccepted:
    if endpoints.submit is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    await endpoints.submit(body.text, body.name, body.turnstile_token, body.contact)
    return QuestionAccepted(status=DeliveryStatus.DELIVERED)


@router.get(
    QUESTION_STATS_PATH,
    response_model=QuestionStats,
    tags=[Tag.QUESTIONS],
    dependencies=[Depends(refuse_query(QUESTION_STATS_PATH))],
    responses={
        **redirect_responses(),
        **error_responses(ErrorCode.VALIDATION_FAILED, ErrorCode.SERVICE_UNAVAILABLE),
    },
)
async def read_question_stats(
    endpoints: Endpoints, request: Request, response: Response
) -> QuestionStats | Response:
    if endpoints.stats is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    if answers_head(request):
        return head_answer(STATS_CACHE_CONTROL)
    total = await endpoints.stats()
    response.headers["Cache-Control"] = STATS_CACHE_CONTROL
    return QuestionStats(total=total)
