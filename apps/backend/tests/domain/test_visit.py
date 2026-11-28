from datetime import UTC, datetime, timedelta, timezone

import pytest

from neuroctivity.domain.client import InvalidClientAddressError, client_key
from neuroctivity.domain.visit import (
    MAX_USER_AGENT_LENGTH,
    VISITOR_HASH_HEX_LENGTH,
    SkipReason,
    daily_salt,
    next_visit_day,
    screen_visit,
    visit_day,
    visitor_hash,
)

SECRET = b"s" * 32
SALT = daily_salt(SECRET, "2026-11-28")
BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0"


@pytest.mark.parametrize("fetch_site", [None, "same-origin", "SAME-ORIGIN", " same-origin "])
def test_a_browser_on_the_same_origin_is_admitted_with_its_user_agent(fetch_site: str | None) -> None:
    assert screen_visit(f"  {BROWSER} ", fetch_site) == BROWSER


@pytest.mark.parametrize("fetch_site", ["same-site", "cross-site", "none", "", "same-origin, cross-site"])
def test_a_request_that_a_browser_marks_as_not_same_origin_is_skipped(fetch_site: str) -> None:
    assert screen_visit(BROWSER, fetch_site) is SkipReason.CROSS_SITE


def test_the_cross_site_rule_wins_over_a_missing_user_agent() -> None:
    assert screen_visit(None, "cross-site") is SkipReason.CROSS_SITE


@pytest.mark.parametrize("user_agent", [None, "", " ", "\t"])
def test_a_missing_or_blank_user_agent_is_skipped(user_agent: str | None) -> None:
    assert screen_visit(user_agent, None) is SkipReason.NO_USER_AGENT


@pytest.mark.parametrize(
    "user_agent",
    [
        "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
        "Mozilla/5.0 (compatible; YandexBot/3.0)",
        "Mozilla/5.0 (compatible; Baiduspider/2.0)",
        "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/131.0",
        "Mozilla/5.0 Chrome/131.0 Safari/537.36 Chrome-Lighthouse",
        "Yahoo! Slurp",
        "SomeCrawler/1.0",
        "Slackbot-LinkExpanding 1.0 (+https://api.slack.com/robots)",
        "Mozilla/5.0 (compatible; GPTBot/1.0; +https://openai.com/gptbot)",
        "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot",
    ],
)
def test_a_bot_user_agent_is_skipped(user_agent: str) -> None:
    assert screen_visit(user_agent, "same-origin") is SkipReason.BOT


def test_the_user_agent_is_cut_at_its_maximum_length() -> None:
    prefix = "M" * (MAX_USER_AGENT_LENGTH - 1)

    assert screen_visit(prefix + "ab", None) == screen_visit(prefix + "ac", None)
    assert screen_visit(prefix + "a", None) != screen_visit(prefix + "b", None)
    assert len(str(screen_visit("M" * 10_000, None))) == MAX_USER_AGENT_LENGTH


@pytest.mark.parametrize(
    ("moment", "day"),
    [
        (datetime(2026, 11, 28, 23, 59, 59, 999_999, tzinfo=UTC), "2026-11-28"),
        (datetime(2026, 11, 29, 0, 0, tzinfo=UTC), "2026-11-29"),
        (datetime(2026, 11, 29, 2, 30, tzinfo=timezone(timedelta(hours=3))), "2026-11-28"),
        (datetime(2026, 11, 28, 21, 0, tzinfo=timezone(timedelta(hours=-3))), "2026-11-29"),
    ],
)
def test_the_visit_day_is_the_utc_date(moment: datetime, day: str) -> None:
    assert visit_day(moment) == day


def test_the_daily_salt_changes_with_the_day_and_the_secret_and_is_never_the_secret() -> None:
    salts = {
        daily_salt(SECRET, "2026-11-28"),
        daily_salt(SECRET, "2026-11-29"),
        daily_salt(b"t" * 32, "2026-11-28"),
    }

    assert len(salts) == 3
    assert daily_salt(SECRET, "2026-11-28") == SALT
    assert SECRET not in salts


def test_the_visitor_hash_changes_with_the_salt_the_address_and_the_user_agent() -> None:
    hashes = {
        visitor_hash("203.0.113.7", BROWSER, SALT),
        visitor_hash("203.0.113.7", BROWSER, daily_salt(SECRET, "2026-11-29")),
        visitor_hash("203.0.113.8", BROWSER, SALT),
        visitor_hash("203.0.113.7", BROWSER + " Edg/131.0", SALT),
    }

    assert len(hashes) == 4
    assert all(len(value) == VISITOR_HASH_HEX_LENGTH and int(value, 16) >= 0 for value in hashes)


def test_one_ipv6_network_is_one_visitor_and_a_mapped_ipv4_is_the_ipv4() -> None:
    assert visitor_hash("2001:db8:1:2::1", BROWSER, SALT) == visitor_hash(
        "2001:db8:1:2:ffff::9", BROWSER, SALT
    )
    assert visitor_hash("2001:db8:1:2::1", BROWSER, SALT) != visitor_hash("2001:db8:1:3::1", BROWSER, SALT)
    assert visitor_hash("::ffff:203.0.113.7", BROWSER, SALT) == visitor_hash("203.0.113.7", BROWSER, SALT)


def test_the_visitor_hash_is_not_the_rate_limit_key_and_holds_no_raw_input() -> None:
    value = visitor_hash("203.0.113.7", BROWSER, SALT)

    assert value != client_key("203.0.113.7", SECRET)
    assert "203.0.113.7" not in value
    assert "Mozilla" not in value


def test_an_address_that_is_not_an_ip_is_refused() -> None:
    with pytest.raises(InvalidClientAddressError):
        visitor_hash("not-an-ip", BROWSER, SALT)


@pytest.mark.parametrize(
    ("day", "following"),
    [
        ("2026-11-28", "2026-11-29"),
        ("2026-11-30", "2026-12-01"),
        ("2026-12-31", "2027-01-01"),
        ("2028-02-28", "2028-02-29"),
    ],
)
def test_the_next_visit_day_crosses_months_years_and_leap_days(day: str, following: str) -> None:
    assert next_visit_day(day) == following


@pytest.mark.parametrize(
    "user_agent",
    [
        "Mozilla/5.0 (Linux; Android 11; CUBOT P50) AppleWebKit/537.36 Chrome/131.0 Mobile Safari/537.36",
        "Mozilla/5.0 (Linux; Android 9; CUBOT_P30 Build/PPR1.180610.011) Chrome/131.0 Mobile",
        "Mozilla/5.0 (Windows NT 10.0) Firefox/133.0 Robotics-Lab-Kiosk",
    ],
)
def test_a_phone_or_browser_whose_name_merely_contains_bot_is_counted(user_agent: str) -> None:
    assert screen_visit(user_agent, "same-origin") == user_agent
