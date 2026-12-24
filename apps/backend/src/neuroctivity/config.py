import re
from enum import StrEnum
from typing import Annotated

from pydantic import AfterValidator, Field, SecretStr
from pydantic.functional_validators import BeforeValidator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

PRODUCTION = "production"
MIN_HASH_SECRET_LENGTH = 32
KEY_PREFIX_PATTERN = r"^[a-z0-9][a-z0-9:_\-]{0,39}$"
DEFAULT_REVIEWS_PER_HOUR = 3
DEFAULT_REVIEWS_PER_DAY = 10
DEFAULT_GLOBAL_REVIEWS_PER_DAY = 200
DEFAULT_VISIT_REQUESTS_PER_HOUR = 900
DEFAULT_VISITORS_PER_HOUR = 120
MAX_VISIT_LIMIT_PER_HOUR = 1_000_000
DEFAULT_GLOBAL_QUESTIONS_PER_HOUR = 60
MAX_GLOBAL_QUESTIONS_PER_HOUR = 1_200
MAX_VISITS_TOTAL_OFFSET = 10_000_000
ASCII_DIGITS_PATTERN = re.compile(r"[0-9]+")
BOT_TOKEN_PATTERN = re.compile(r"[0-9]{1,20}:[A-Za-z0-9_-]{30,100}")
WEBHOOK_SECRET_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,256}")


class StorageBackend(StrEnum):
    UPSTASH = "upstash"
    MEMORY = "memory"


class ClientIpSource(StrEnum):
    VERCEL = "vercel"
    PEER = "peer"


class LogLevel(StrEnum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


def lowercase(value: object) -> object:
    return value.strip().lower() if isinstance(value, str) else value


def comma_separated(value: object) -> object:
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


def ascii_digits(value: object) -> object:
    if isinstance(value, str) and not ASCII_DIGITS_PATTERN.fullmatch(value.strip()):
        message = "must be written with the digits 0-9 only"
        raise ValueError(message)
    return value


def secret_matching(pattern: re.Pattern[str]) -> AfterValidator:
    def check(value: SecretStr | None) -> SecretStr | None:
        if value is not None and not pattern.fullmatch(value.get_secret_value()):
            message = "does not have the expected format"
            raise ValueError(message)
        return value

    return AfterValidator(check)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_ignore_empty=True, extra="ignore", frozen=True, hide_input_in_errors=True
    )

    api_docs_enabled: bool = False
    log_level: Annotated[LogLevel, BeforeValidator(lowercase)] = LogLevel.WARNING
    vercel: str = ""
    vercel_env: str = ""

    storage_backend: StorageBackend = StorageBackend.UPSTASH
    upstash_redis_rest_url: str | None = None
    upstash_redis_rest_token: SecretStr | None = None
    redis_key_prefix: Annotated[str | None, Field(pattern=KEY_PREFIX_PATTERN)] = None

    turnstile_secret_key: SecretStr | None = None
    turnstile_hostnames: Annotated[list[str], NoDecode, BeforeValidator(comma_separated)] = Field(
        default_factory=list
    )
    turnstile_replay_guard: bool = True

    client_hash_secret: Annotated[SecretStr | None, Field(min_length=MIN_HASH_SECRET_LENGTH)] = None
    client_ip_source: ClientIpSource = ClientIpSource.VERCEL

    review_cursor_secret: Annotated[SecretStr | None, Field(min_length=MIN_HASH_SECRET_LENGTH)] = None
    review_cursor_previous_secret: Annotated[SecretStr | None, Field(min_length=MIN_HASH_SECRET_LENGTH)] = (
        None
    )

    review_limit_per_hour: Annotated[int, Field(ge=1)] = DEFAULT_REVIEWS_PER_HOUR
    review_limit_per_day: Annotated[int, Field(ge=1)] = DEFAULT_REVIEWS_PER_DAY
    review_global_limit_per_day: Annotated[int, Field(ge=1)] = DEFAULT_GLOBAL_REVIEWS_PER_DAY
    visit_request_limit_per_hour: Annotated[int, Field(ge=1, le=MAX_VISIT_LIMIT_PER_HOUR)] = (
        DEFAULT_VISIT_REQUESTS_PER_HOUR
    )
    visit_visitor_limit_per_hour: Annotated[int, Field(ge=1, le=MAX_VISIT_LIMIT_PER_HOUR)] = (
        DEFAULT_VISITORS_PER_HOUR
    )

    visits_total_offset: Annotated[
        int, Field(ge=0, le=MAX_VISITS_TOTAL_OFFSET), BeforeValidator(ascii_digits)
    ] = 0

    question_global_limit_per_hour: Annotated[int, Field(ge=1, le=MAX_GLOBAL_QUESTIONS_PER_HOUR)] = (
        DEFAULT_GLOBAL_QUESTIONS_PER_HOUR
    )

    telegram_bot_token: Annotated[SecretStr | None, secret_matching(BOT_TOKEN_PATTERN)] = None
    telegram_webhook_secret: Annotated[SecretStr | None, secret_matching(WEBHOOK_SECRET_PATTERN)] = None
    telegram_moderation_chat_id: int | None = None
    telegram_moderator_ids: Annotated[
        list[Annotated[int, Field(gt=0)]], NoDecode, BeforeValidator(comma_separated)
    ] = Field(default_factory=list)

    @property
    def serves_api_docs(self) -> bool:
        return self.api_docs_enabled and not self.vercel

    @property
    def is_production(self) -> bool:
        return self.vercel_env == PRODUCTION
