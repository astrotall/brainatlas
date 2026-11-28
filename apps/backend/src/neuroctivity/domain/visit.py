import hashlib
import hmac
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum

from neuroctivity.domain.client import address_group
from neuroctivity.domain.rate_limit import SECONDS_PER_HOUR

VISITOR_HASH_HEX_LENGTH = 32
MAX_USER_AGENT_LENGTH = 512
VISIT_WINDOW_SECONDS = SECONDS_PER_HOUR
SALT_LABEL = b"visit-day:"
FIELD_SEPARATOR = b"\x00"
SAME_ORIGIN = "same-origin"
BOT_USER_AGENT = re.compile(r"bot[/;-]|bot$|crawl|spider|slurp|headless|lighthouse", re.IGNORECASE)


class SkipReason(StrEnum):
    NO_USER_AGENT = "no_user_agent"
    BOT = "bot"
    CROSS_SITE = "cross_site"


@dataclass(frozen=True, slots=True)
class VisitRequest:
    client_address: str
    user_agent: str | None
    fetch_site: str | None


@dataclass(frozen=True, slots=True)
class VisitLimits:
    requests_per_hour: int
    visitors_per_hour: int


def screen_visit(user_agent: str | None, fetch_site: str | None) -> str | SkipReason:
    if fetch_site is not None and fetch_site.strip().lower() != SAME_ORIGIN:
        return SkipReason.CROSS_SITE
    agent = (user_agent or "").strip()[:MAX_USER_AGENT_LENGTH]
    if not agent:
        return SkipReason.NO_USER_AGENT
    if BOT_USER_AGENT.search(agent):
        return SkipReason.BOT
    return agent


def visit_day(now: datetime) -> str:
    return now.astimezone(UTC).date().isoformat()


def next_visit_day(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def daily_salt(secret: bytes, day: str) -> bytes:
    return hmac.new(secret, SALT_LABEL + day.encode(), hashlib.sha256).digest()


def visitor_hash(raw_address: str, user_agent: str, salt: bytes) -> str:
    identity = address_group(raw_address).encode() + FIELD_SEPARATOR + user_agent.encode()
    return hmac.new(salt, identity, hashlib.sha256).hexdigest()[:VISITOR_HASH_HEX_LENGTH]
