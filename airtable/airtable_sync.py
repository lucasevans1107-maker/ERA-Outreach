"""Upsert lead records to Airtable — never duplicates, matches on Email field."""
import json
import logging
import os
import time
from typing import Any

import portalocker
from pyairtable import Api

from airtable.schema import EMAIL, lead_to_airtable
from config.settings import (
    AIRTABLE_API_KEY,
    AIRTABLE_BASE_ID,
    AIRTABLE_TABLE_NAME,
    DATA_DIR,
    EMAIL_QUEUE_FILE,
    ENRICHED_LEADS_FILE,
    RETRY_ATTEMPTS,
    RETRY_BACKOFF_BASE,
    SCRAPED_LEADS_FILE,
)

logger = logging.getLogger(__name__)

AIRTABLE_IDS_FILE = os.path.join(DATA_DIR, "airtable_ids.json")


def _load_json(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _load_airtable_ids() -> dict[str, str]:
    """Load local cache of email → Airtable record ID."""
    try:
        with open(AIRTABLE_IDS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_airtable_ids(ids: dict[str, str]) -> None:
    with portalocker.Lock(AIRTABLE_IDS_FILE, "w", timeout=10) as f:
        json.dump(ids, f, indent=2)


def _get_table():
    """Return an authenticated Airtable table object."""
    api = Api(AIRTABLE_API_KEY)
    return api.table(AIRTABLE_BASE_ID, AIRTABLE_TABLE_NAME)


def _upsert_lead(table, lead: dict, id_cache: dict[str, str]) -> bool:
    """
    Upsert a single lead to Airtable.

    Returns True on success.
    """
    email = lead.get("contact_email", lead.get("email", "")).lower()
    fields = lead_to_airtable(lead)

    if not fields.get(EMAIL):
        return False

    for attempt in range(RETRY_ATTEMPTS):
        try:
            record_id = id_cache.get(email)
            if record_id:
                table.update(record_id, fields)
            else:
                # Search for existing record by email
                existing = table.all(formula=f'LOWER({{{EMAIL}}}) = "{email}"')
                if existing:
                    record_id = existing[0]["id"]
                    table.update(record_id, fields)
                else:
                    result = table.create(fields)
                    record_id = result["id"]
                id_cache[email] = record_id
            return True
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Airtable upsert error (attempt %d): %s — retry in %ds", attempt + 1, exc, wait)
            time.sleep(wait)

    logger.error("Airtable upsert failed for: %s", lead.get("name", email))
    return False


def sync_lead(lead: dict) -> bool:
    """Sync a single lead immediately (used on status changes)."""
    if not AIRTABLE_API_KEY or not AIRTABLE_BASE_ID:
        logger.warning("Airtable not configured — skipping sync")
        return False
    try:
        table = _get_table()
        id_cache = _load_airtable_ids()
        result = _upsert_lead(table, lead, id_cache)
        _save_airtable_ids(id_cache)
        return result
    except Exception as exc:
        logger.error("Airtable single-lead sync failed: %s", exc)
        return False


def run_full_sync() -> tuple[int, int]:
    """
    Full sync of all leads (scraped + enriched + queue) to Airtable.

    Returns (synced, failed) counts.
    """
    if not AIRTABLE_API_KEY or not AIRTABLE_BASE_ID:
        logger.warning("Airtable not configured — skipping full sync")
        return 0, 0

    # Merge all lead states, deduped by place_id (queue has most recent state)
    all_leads: dict[str, dict] = {}
    for path in (SCRAPED_LEADS_FILE, ENRICHED_LEADS_FILE, EMAIL_QUEUE_FILE):
        for lead in _load_json(path):
            pid = lead.get("place_id", "")
            if pid:
                all_leads[pid] = lead

    leads = list(all_leads.values())
    logger.info("Airtable full sync: %d leads to sync", len(leads))

    try:
        table = _get_table()
    except Exception as exc:
        logger.error("Airtable table connection failed: %s", exc)
        return 0, len(leads)

    id_cache = _load_airtable_ids()
    synced = 0
    failed = 0

    for lead in leads:
        if _upsert_lead(table, lead, id_cache):
            synced += 1
        else:
            failed += 1
        time.sleep(0.2)  # Stay under Airtable API rate limit (5 req/s)

    _save_airtable_ids(id_cache)
    logger.info("Airtable sync complete: %d synced, %d failed", synced, failed)
    return synced, failed


def verify_base() -> bool:
    """Check that the Airtable base and Leads table are accessible."""
    if not AIRTABLE_API_KEY or not AIRTABLE_BASE_ID:
        logger.error("AIRTABLE_API_KEY or AIRTABLE_BASE_ID not set")
        return False
    try:
        table = _get_table()
        records = table.all(max_records=1)
        logger.info("Airtable base verified. Table '%s' is accessible.", AIRTABLE_TABLE_NAME)
        return True
    except Exception as exc:
        logger.error("Airtable base verification failed: %s", exc)
        return False
