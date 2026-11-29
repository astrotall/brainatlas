import pytest
from fastapi.testclient import TestClient

from neuroctivity.config import Settings
from neuroctivity.main import create_app
from tests.fakes import CLIENT_ADDRESS, Harness

SETTINGS_VARIABLES = (
    "API_DOCS_ENABLED",
    "VERCEL",
    "VERCEL_ENV",
    "STORAGE_BACKEND",
    "UPSTASH_REDIS_REST_URL",
    "UPSTASH_REDIS_REST_TOKEN",
    "REDIS_KEY_PREFIX",
    "TURNSTILE_SECRET_KEY",
    "TURNSTILE_HOSTNAMES",
    "TURNSTILE_REPLAY_GUARD",
    "CLIENT_HASH_SECRET",
    "CLIENT_IP_SOURCE",
    "REVIEW_LIMIT_PER_HOUR",
    "REVIEW_LIMIT_PER_DAY",
    "REVIEW_GLOBAL_LIMIT_PER_DAY",
    "VISIT_REQUEST_LIMIT_PER_HOUR",
    "VISIT_VISITOR_LIMIT_PER_HOUR",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_WEBHOOK_SECRET",
    "TELEGRAM_MODERATION_CHAT_ID",
    "TELEGRAM_MODERATOR_IDS",
)
CLIENT_HEADERS = {"x-vercel-forwarded-for": CLIENT_ADDRESS}


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in SETTINGS_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def harness() -> Harness:
    return Harness()


@pytest.fixture
def client(harness: Harness) -> TestClient:
    app = create_app(Settings(), harness.endpoints(), visit_endpoints=harness.visits())
    return TestClient(app, headers=CLIENT_HEADERS, follow_redirects=False)
