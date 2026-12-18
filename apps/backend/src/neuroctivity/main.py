from fastapi import FastAPI
from fastapi.routing import APIRoute

from neuroctivity.application.health import CheckHealth
from neuroctivity.config import Settings
from neuroctivity.infrastructure.logs import configure_logging
from neuroctivity.transport import health, questions, reviews, telegram, visits
from neuroctivity.transport.error_handlers import register_error_handlers
from neuroctivity.transport.health import CHECK_HEALTH_STATE
from neuroctivity.transport.middleware import register_middleware
from neuroctivity.transport.paths import API_PREFIX
from neuroctivity.transport.questions import QUESTION_ENDPOINTS_STATE, QuestionEndpoints
from neuroctivity.transport.reviews import REVIEW_ENDPOINTS_STATE, ReviewEndpoints
from neuroctivity.transport.telegram import TELEGRAM_ENDPOINTS_STATE, TelegramEndpoints
from neuroctivity.transport.visits import VISIT_ENDPOINTS_STATE, VisitEndpoints
from neuroctivity.wiring import build_endpoints, client_address_reader

SERVICE_TITLE = "Neuroctivity API"
SERVICE_VERSION = "0.1.0"
DOCS_URL = f"{API_PREFIX}/docs"
OPENAPI_URL = f"{API_PREFIX}/openapi.json"


def operation_id(route: APIRoute) -> str:
    return route.name


def create_app(
    settings: Settings | None = None,
    review_endpoints: ReviewEndpoints | None = None,
    telegram_endpoints: TelegramEndpoints | None = None,
    visit_endpoints: VisitEndpoints | None = None,
) -> FastAPI:
    settings = settings or Settings()
    configure_logging(settings.log_level.value)
    app = FastAPI(
        title=SERVICE_TITLE,
        version=SERVICE_VERSION,
        docs_url=DOCS_URL if settings.serves_api_docs else None,
        openapi_url=OPENAPI_URL,
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
        redirect_slashes=False,
        generate_unique_id_function=operation_id,
    )
    question_endpoints = QuestionEndpoints(submit=None, stats=None)
    if review_endpoints is None:
        built = build_endpoints(settings)
        review_endpoints, telegram_endpoints = built.reviews, telegram_endpoints or built.telegram
        visit_endpoints = visit_endpoints or built.visits
        question_endpoints = built.questions
    disabled_visits = VisitEndpoints(
        record=None, stats=None, read_client_address=client_address_reader(settings)
    )
    setattr(app.state, CHECK_HEALTH_STATE, CheckHealth())
    setattr(app.state, REVIEW_ENDPOINTS_STATE, review_endpoints)
    setattr(app.state, TELEGRAM_ENDPOINTS_STATE, telegram_endpoints or TelegramEndpoints(moderate=None))
    setattr(app.state, VISIT_ENDPOINTS_STATE, visit_endpoints or disabled_visits)
    setattr(app.state, QUESTION_ENDPOINTS_STATE, question_endpoints)
    for router in (health.router, reviews.router, visits.router, questions.router, telegram.router):
        app.include_router(router, prefix=API_PREFIX)
    register_error_handlers(app)
    register_middleware(app)
    return app
