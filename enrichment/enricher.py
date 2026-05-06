"""Orchestrates the enrichment pipeline: website → reviews → AI scoring."""
import json
import logging
import os
import time
from typing import Any

import portalocker

from config.settings import (
    EMAIL_QUEUE_FILE,
    ENRICHED_LEADS_FILE,
    MIN_FIT_SCORE,
    RETRY_BACKOFF_BASE,
    SCRAPED_LEADS_FILE,
)
from enrichment.ai_scorer import score_lead
from enrichment.review_analyzer import analyze_reviews
from enrichment.website_scraper import scrape_website

logger = logging.getLogger(__name__)


def _load_json(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_json(data: list[dict], path: str) -> None:
    with portalocker.Lock(path, "w", timeout=10) as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def run_enricher(dry_run: bool = False) -> tuple[int, int]:
    """
    Process all unenriched leads from scraped_leads.json.

    Returns (processed, qualified) counts where qualified means fit_score >= MIN_FIT_SCORE.
    """
    scraped = _load_json(SCRAPED_LEADS_FILE)
    enriched_existing = _load_json(ENRICHED_LEADS_FILE)
    enriched_ids = {lead["place_id"] for lead in enriched_existing}
    queue = _load_json(EMAIL_QUEUE_FILE)
    queue_ids = {lead["place_id"] for lead in queue}

    unenriched = [
        lead for lead in scraped
        if not lead.get("enriched") and lead["place_id"] not in enriched_ids
    ]

    logger.info("Enrichment: %d leads to process", len(unenriched))
    processed = 0
    qualified = 0

    for lead in unenriched:
        pid = lead["place_id"]
        logger.info("Enriching: %s", lead.get("name", pid))

        # Website scraping
        website_data: dict[str, Any] = {}
        if lead.get("website"):
            website_data = scrape_website(lead["website"])
            time.sleep(1)

        # Review analysis
        review_data = analyze_reviews(pid)
        time.sleep(1)

        # Merge enrichment signals
        enrichment = {**website_data, **review_data}

        # AI scoring
        scoring = score_lead(lead, enrichment)

        enriched_lead = {
            **lead,
            **enrichment,
            **scoring,
            "enriched": True,
            "status": "enriched",
        }

        processed += 1

        if not dry_run:
            enriched_existing.append(enriched_lead)
            _save_json(enriched_existing, ENRICHED_LEADS_FILE)

            # Mark source lead as enriched
            for src in scraped:
                if src["place_id"] == pid:
                    src["enriched"] = True
            _save_json(scraped, SCRAPED_LEADS_FILE)

        if enriched_lead["fit_score"] >= MIN_FIT_SCORE:
            qualified += 1
            if not dry_run and pid not in queue_ids:
                queue.append({**enriched_lead, "status": "queued", "email_generated": False})
                _save_json(queue, EMAIL_QUEUE_FILE)
                queue_ids.add(pid)
                logger.info(
                    "Qualified lead queued: %s (fit_score=%d)",
                    lead.get("name"), enriched_lead["fit_score"],
                )
        else:
            logger.info(
                "Lead below fit threshold: %s (fit_score=%d < %d)",
                lead.get("name"), enriched_lead["fit_score"], MIN_FIT_SCORE,
            )

    logger.info("Enrichment complete: %d processed, %d qualified (>=%d)", processed, qualified, MIN_FIT_SCORE)
    return processed, qualified
