"""Tracks daily send counts per account and enforces warmup ramp limits."""
import json
import logging
import os
from datetime import date, datetime, timezone

import portalocker

from config.settings import (
    DATA_DIR,
    WARMUP_WEEK1_LIMIT,
    WARMUP_WEEK2_LIMIT,
    WARMUP_WEEK3_LIMIT,
)

logger = logging.getLogger(__name__)
WARMUP_STATE_FILE = os.path.join(DATA_DIR, "warmup_state.json")


def _load_state() -> dict:
    try:
        with open(WARMUP_STATE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_state(state: dict) -> None:
    with portalocker.Lock(WARMUP_STATE_FILE, "w", timeout=10) as f:
        json.dump(state, f, indent=2)


def get_daily_limit(email: str) -> int:
    """
    Return the current daily send limit for an account based on warmup week.

    Week 1 (days 1-7): 20/day
    Week 2 (days 8-14): 35/day
    Week 3+ (day 15+): 50/day
    """
    state = _load_state()
    account = state.get(email, {})
    first_send_str = account.get("first_send_date")

    if not first_send_str:
        return WARMUP_WEEK1_LIMIT

    first_send = date.fromisoformat(first_send_str)
    days_since = (date.today() - first_send).days

    if days_since < 7:
        return WARMUP_WEEK1_LIMIT
    elif days_since < 14:
        return WARMUP_WEEK2_LIMIT
    else:
        return WARMUP_WEEK3_LIMIT


def get_sends_today(email: str) -> int:
    """Return how many emails have been sent today from this account."""
    state = _load_state()
    account = state.get(email, {})
    today = date.today().isoformat()
    if account.get("last_send_date") != today:
        return 0
    return account.get("sends_today", 0)


def can_send(email: str) -> bool:
    """Return True if this account can still send today within warmup limits."""
    return get_sends_today(email) < get_daily_limit(email)


def record_send(email: str) -> None:
    """Increment the daily send counter for an account."""
    state = _load_state()
    today = date.today().isoformat()

    if email not in state:
        state[email] = {}

    account = state[email]

    if not account.get("first_send_date"):
        account["first_send_date"] = today

    if account.get("last_send_date") != today:
        account["sends_today"] = 0
        account["last_send_date"] = today

    account["sends_today"] = account.get("sends_today", 0) + 1
    account["last_updated"] = datetime.now(timezone.utc).isoformat()

    state[email] = account
    _save_state(state)
    logger.debug("Recorded send for %s: %d today (limit %d)", email, account["sends_today"], get_daily_limit(email))
