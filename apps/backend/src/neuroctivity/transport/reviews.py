from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    model_validator,
)
from pydantic.json_schema import SkipJsonSchema, WithJsonSchema
from pydantic_core import PydanticCustomError

from neuroctivity.application.errors import Dependency, DependencyUnavailableError
from neuroctivity.application.reviews import ListReviews, SubmitReview
from neuroctivity.domain.links import contains_link
from neuroctivity.domain.review import (
    MAX_NAME_LENGTH,
    MAX_RATING,
    MAX_TEXT_LENGTH,
    MIN_RATING,
    MIN_TEXT_LENGTH,
    REVIEW_PAGE_SIZE,
    Language,
    PublishedReview,
    ReviewPosition,
    ReviewStatus,
    ReviewSubmission,
    normalize_author_name,
    normalize_review_text,
)
from neuroctivity.transport.canonical_query import (
    canonical_query,
    redirect_responses,
    require_canonical_url,
)
from neuroctivity.transport.errors import ErrorCode, FieldReason, error_responses
from neuroctivity.transport.head import answers_head, head_answer
from neuroctivity.transport.review_cursor import CURSOR_PATTERN, InvalidCursorError, ReviewCursors
from neuroctivity.transport.strict_json import StrictJsonRoute
from neuroctivity.transport.tags import Tag

REVIEWS_PATH = "/reviews"
REVIEW_ENDPOINTS_STATE = "review_endpoints"
MIN_TOKEN_LENGTH = 1
MAX_TOKEN_LENGTH = 2048
FIRST_PAGE_CACHE_CONTROL = "public, s-maxage=900, stale-while-revalidate=900, stale-if-error=604800"
LATER_PAGE_CACHE_CONTROL = "public, s-maxage=86400, stale-while-revalidate=86400, stale-if-error=604800"
CURSOR_FIELD = "cursor"
CURSOR_DESCRIPTION = (
    "Opaque, signed by the server: the nextCursor of the previous page, sent back unchanged. "
    "Valid in both languages. Absent for the first page."
)
NEXT_CURSOR_DESCRIPTION = "Cursor of the next page, or null when nothing follows this page"
VERCEL_FORWARDED_FOR = "x-vercel-forwarded-for"
TEXT_DESCRIPTION = (
    "Counted in Unicode code points after normalization: trimmed, NFC, control and invisible "
    "format characters removed (the emoji joiner is kept). Links are rejected."
)
NAME_FIELD = "name"
NAME_DESCRIPTION = (
    "Required author name, shown as written in both languages, never translated. Normalized like "
    "text, then every run of whitespace becomes one space; counted in code points after that. "
    "Omitted, null, or empty after normalization is rejected with reason required. Links are rejected."
)
PUBLISHED_NAME_DESCRIPTION = "Author name, the same in both languages; absent when the visitor gave none"

router = APIRouter(route_class=StrictJsonRoute)

ClientAddressReader = Callable[[Request], str | None]


def vercel_client_address(request: Request) -> str | None:
    values = request.headers.getlist(VERCEL_FORWARDED_FOR)
    if not values:
        return None
    return values[-1].split(",")[-1].strip() or None


def peer_client_address(request: Request) -> str | None:
    return request.client.host if request.client else None


@dataclass(frozen=True, slots=True)
class ReviewListing:
    read: ListReviews
    cursors: ReviewCursors


@dataclass(frozen=True, slots=True)
class ReviewEndpoints:
    listing: ReviewListing | None
    submit: SubmitReview | None
    read_client_address: ClientAddressReader


def normalize_text_input(value: object) -> object:
    return normalize_review_text(value) if isinstance(value, str) else value


def blank_name_error() -> PydanticCustomError:
    return PydanticCustomError(FieldReason.REQUIRED.value, "This field must not be blank")


def normalize_name_input(value: object) -> object:
    if value is None:
        raise blank_name_error()
    if not isinstance(value, str):
        return value
    name = normalize_author_name(value)
    if not name:
        raise blank_name_error()
    return name


def with_absent_name_as_null(data: object) -> object:
    if isinstance(data, dict) and NAME_FIELD not in data:
        return {**data, NAME_FIELD: None}
    return data


def is_absent(value: object) -> bool:
    return value is None


def reject_links(value: str) -> str:
    if contains_link(value):
        raise PydanticCustomError(FieldReason.LINKS_NOT_ALLOWED.value, "Links are not allowed")
    return value


Rating = Annotated[int, Field(strict=True, ge=MIN_RATING, le=MAX_RATING)]
VisitorText = Annotated[
    str,
    BeforeValidator(normalize_text_input),
    Field(min_length=MIN_TEXT_LENGTH, max_length=MAX_TEXT_LENGTH, description=TEXT_DESCRIPTION),
    AfterValidator(reject_links),
]
TurnstileToken = Annotated[
    str, Field(alias="turnstileToken", min_length=MIN_TOKEN_LENGTH, max_length=MAX_TOKEN_LENGTH)
]
AuthorName = Annotated[
    str,
    BeforeValidator(normalize_name_input),
    Field(min_length=1, max_length=MAX_NAME_LENGTH, description=NAME_DESCRIPTION),
    AfterValidator(reject_links),
]
PublishedName = Annotated[str, Field(min_length=1, max_length=MAX_NAME_LENGTH)]
CursorText = Annotated[str, Field(pattern=CURSOR_PATTERN)]


class CreateReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    rating: Rating
    text: VisitorText
    lang: Annotated[
        Language, Field(description="Declared language of the text: the UI language at submit time")
    ]
    turnstile_token: TurnstileToken
    name: AuthorName

    @model_validator(mode="before")
    @classmethod
    def absent_name_is_blank(cls, data: object) -> object:
        return with_absent_name_as_null(data)


class ReviewAccepted(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal[ReviewStatus.PENDING]


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, serialize_by_alias=True, validate_by_name=True)

    id: UUID
    rating: Rating
    text: str
    lang: Annotated[Language, Field(description="Language of the returned text")]
    translated: Annotated[bool, Field(description="True when the text is a translation of the original")]
    created_at: Annotated[AwareDatetime, Field(alias="createdAt")]
    name: Annotated[
        PublishedName | SkipJsonSchema[None],
        Field(exclude_if=is_absent, description=PUBLISHED_NAME_DESCRIPTION),
    ] = None

    @classmethod
    def of(cls, review: PublishedReview) -> "Review":
        return cls(
            id=review.id,
            rating=review.rating,
            text=review.text,
            lang=review.lang,
            translated=review.translated,
            created_at=review.created_at,
            name=review.name,
        )


class ReviewList(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, serialize_by_alias=True, validate_by_name=True)

    items: Annotated[
        list[Review],
        Field(
            max_length=REVIEW_PAGE_SIZE,
            description=f"Approved reviews only, newest first, at most {REVIEW_PAGE_SIZE}",
        ),
    ]
    next_cursor: Annotated[CursorText | None, Field(alias="nextCursor", description=NEXT_CURSOR_DESCRIPTION)]


class ReviewListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    cursor: Annotated[
        CursorText | None,
        WithJsonSchema({"type": "string", "pattern": CURSOR_PATTERN}),
        Field(description=CURSOR_DESCRIPTION),
    ] = None
    lang: Language


@dataclass(frozen=True, slots=True)
class ListRequest:
    listing: ReviewListing
    lang: Language
    after: ReviewPosition | None


def reject_repeated_query_parameters(request: Request) -> None:
    counts = Counter(name for name, _ in request.query_params.multi_items())
    repeated = [
        {"type": "repeated_parameter", "loc": ("query", name)} for name, count in counts.items() if count > 1
    ]
    if repeated:
        raise RequestValidationError(repeated)


def canonical_list_query(query: ReviewListQuery) -> str:
    cursor = [] if query.cursor is None else [(CURSOR_FIELD, query.cursor)]
    return canonical_query([*cursor, ("lang", query.lang.value)])


def review_endpoints(request: Request) -> ReviewEndpoints:
    endpoints: object = getattr(request.app.state, REVIEW_ENDPOINTS_STATE, None)
    if not isinstance(endpoints, ReviewEndpoints):
        message = f"{REVIEW_ENDPOINTS_STATE} is not wired into the application state"
        raise TypeError(message)
    return endpoints


Endpoints = Annotated[ReviewEndpoints, Depends(review_endpoints)]


def configured(listing: ReviewListing | None) -> ReviewListing:
    if listing is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    return listing


def verified_position(listing: ReviewListing | None, cursor: str | None) -> ReviewPosition | None:
    if cursor is None:
        return None
    try:
        return configured(listing).cursors.decode(cursor)
    except InvalidCursorError as error:
        issue = {"type": FieldReason.INVALID.value, "loc": ("query", CURSOR_FIELD)}
        raise RequestValidationError([issue]) from error


def canonical_review_list_request(
    query: Annotated[ReviewListQuery, Query()], endpoints: Endpoints, request: Request
) -> ListRequest:
    after = verified_position(endpoints.listing, query.cursor)
    require_canonical_url(request, REVIEWS_PATH, canonical_list_query(query))
    return ListRequest(listing=configured(endpoints.listing), lang=query.lang, after=after)


@router.get(
    REVIEWS_PATH,
    response_model=ReviewList,
    tags=[Tag.REVIEWS],
    dependencies=[Depends(reject_repeated_query_parameters)],
    responses={
        **redirect_responses(),
        **error_responses(ErrorCode.VALIDATION_FAILED, ErrorCode.SERVICE_UNAVAILABLE),
    },
)
async def list_reviews(
    query: Annotated[ListRequest, Depends(canonical_review_list_request)],
    request: Request,
    response: Response,
) -> ReviewList | Response:
    cache_control = FIRST_PAGE_CACHE_CONTROL if query.after is None else LATER_PAGE_CACHE_CONTROL
    if answers_head(request):
        return head_answer(cache_control)
    page = await query.listing.read(query.lang, query.after)
    response.headers["Cache-Control"] = cache_control
    next_cursor = None if page.next is None else query.listing.cursors.encode(page.next)
    return ReviewList(items=[Review.of(review) for review in page.reviews], next_cursor=next_cursor)


@router.post(
    REVIEWS_PATH,
    status_code=202,
    tags=[Tag.REVIEWS],
    responses=error_responses(
        ErrorCode.TURNSTILE_FAILED,
        ErrorCode.VALIDATION_FAILED,
        ErrorCode.RATE_LIMITED,
        ErrorCode.SERVICE_UNAVAILABLE,
    ),
)
async def create_review(body: CreateReviewRequest, endpoints: Endpoints, request: Request) -> ReviewAccepted:
    if endpoints.submit is None:
        raise DependencyUnavailableError(Dependency.CONFIGURATION)
    client_address = endpoints.read_client_address(request)
    if client_address is None:
        raise DependencyUnavailableError(Dependency.CLIENT_ADDRESS)
    submission = ReviewSubmission(rating=body.rating, text=body.text, lang=body.lang, name=body.name)
    await endpoints.submit(submission, body.turnstile_token, client_address)
    return ReviewAccepted(status=ReviewStatus.PENDING)
