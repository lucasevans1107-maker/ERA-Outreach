"""Google Maps Places API scraper for dental clinic leads."""
import json
import logging
import time
from typing import Any

import google.generativeai as genai
import requests

from config.settings import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GOOGLE_MAPS_API_KEY,
    MIN_GEMINI_SCRAPE_SCORE,
    PLACES_API_DETAILS_URL,
    PLACES_API_TEXT_SEARCH_URL,
    RETRY_ATTEMPTS,
    RETRY_BACKOFF_BASE,
    SCRAPED_LEADS_FILE,
)
from scraper.deduplicator import Deduplicator

logger = logging.getLogger(__name__)
genai.configure(api_key=GEMINI_API_KEY)
_gemini = genai.GenerativeModel(GEMINI_MODEL)


def _retry_get(url: str, params: dict, attempt: int = 0) -> dict:
    """GET with exponential backoff retry."""
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception as exc:
        if attempt < RETRY_ATTEMPTS:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Places API error (attempt %d): %s — retrying in %ds", attempt + 1, exc, wait)
            time.sleep(wait)
            return _retry_get(url, params, attempt + 1)
        raise


def _gemini_score(name: str, category: str, rating: float, review_count: int) -> int:
    """Ask Gemini to score lead quality 1–10 for ERA Solutions outreach."""
    prompt = (
        f"You are scoring dental practices as leads for ERA Solutions, an AI outreach company.\n"
        f"Practice: {name}\nCategory: {category}\nRating: {rating}\nReviews: {review_count}\n\n"
        "Score this lead 1–10 for outreach fit. Higher if: owner-operated, 15–200 reviews, "
        "family/cosmetic/ortho/pediatric dentist, rating 3.8+. Lower if: DSO chain (Aspen, "
        "Heartland, Pacific Dental, Bright Now), <15 reviews, rating <3.5.\n"
        "Respond with ONLY a single integer between 1 and 10."
    )
    for attempt in range(RETRY_ATTEMPTS):
        try:
            response = _gemini.generate_content(prompt)
            score = int(response.text.strip())
            return max(1, min(10, score))
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Gemini score error (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)
    return 5  # neutral fallback


def _fetch_place_details(place_id: str) -> dict:
    """Fetch detailed fields for a place."""
    fields = (
        "place_id,name,formatted_address,formatted_phone_number,"
        "website,rating,user_ratings_total,business_status,"
        "price_level,opening_hours,types"
    )
    data = _retry_get(
        PLACES_API_DETAILS_URL,
        {"place_id": place_id, "fields": fields, "key": GOOGLE_MAPS_API_KEY},
    )
    return data.get("result", {})


def _text_search(query: str, location: str, page_token: str | None = None) -> dict:
    """Run one page of a Places text search."""
    params: dict[str, Any] = {
        "query": f"{query} in {location}",
        "key": GOOGLE_MAPS_API_KEY,
    }
    if page_token:
        params["pagetoken"] = page_token
    return _retry_get(PLACES_API_TEXT_SEARCH_URL, params)


def _load_existing(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save(leads: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(leads, f, indent=2, ensure_ascii=False)


def run_scraper(campaign: dict, dry_run: bool = False) -> tuple[int, int]:
    """
    Scrape leads for a single campaign.

    Returns (scraped, qualified) counts.
    """
    dedup = Deduplicator()
    existing = _load_existing(SCRAPED_LEADS_FILE)
    seen_ids = {lead["place_id"] for lead in existing}

    new_leads: list[dict] = []
    scraped = 0
    daily_limit = campaign.get("daily_scrape_limit", 50)

    for query in campaign["search_queries"]:
        if scraped >= daily_limit:
            break
        for location in campaign["locations"]:
            if scraped >= daily_limit:
                break

            page_token: str | None = None
            while scraped < daily_limit:
                data = _text_search(query, location, page_token)
                results = data.get("results", [])

                for place in results:
                    if scraped >= daily_limit:
                        break

                    pid = place.get("place_id", "")
                    if not pid or pid in seen_ids:
                        continue
                    if place.get("business_status") != "OPERATIONAL":
                        continue

                    # Quick filter on rating/review count before fetching details
                    rating = float(place.get("rating", 0))
                    review_count = int(place.get("user_ratings_total", 0))
                    if rating < campaign.get("min_rating", 3.8):
                        continue
                    if review_count < campaign.get("min_reviews", 15):
                        continue

                    # Fetch full details
                    try:
                        detail = _fetch_place_details(pid)
                    except Exception as exc:
                        logger.error("Details fetch failed for %s: %s", pid, exc)
                        continue

                    if not detail.get("website"):
                        continue

                    if dedup.is_duplicate(pid):
                        seen_ids.add(pid)
                        continue

                    category = ", ".join(detail.get("types", [])[:3])
                    score = _gemini_score(
                        detail.get("name", ""),
                        category,
                        float(detail.get("rating", rating)),
                        int(detail.get("user_ratings_total", review_count)),
                    )

                    if score < MIN_GEMINI_SCRAPE_SCORE:
                        logger.debug("Low Gemini score (%d) — skipping %s", score, detail.get("name"))
                        continue

                    lead: dict = {
                        "place_id": pid,
                        "campaign_id": campaign["id"],
                        "name": detail.get("name", ""),
                        "address": detail.get("formatted_address", ""),
                        "phone": detail.get("formatted_phone_number", ""),
                        "website": detail.get("website", ""),
                        "category": category,
                        "rating": float(detail.get("rating", rating)),
                        "review_count": int(detail.get("user_ratings_total", review_count)),
                        "business_status": detail.get("business_status", "OPERATIONAL"),
                        "price_level": detail.get("price_level"),
                        "opening_hours": detail.get("opening_hours", {}).get("weekday_text", []),
                        "city": location,
                        "gemini_scrape_score": score,
                        "status": "scraped",
                        "enriched": False,
                    }

                    new_leads.append(lead)
                    seen_ids.add(pid)
                    dedup.register(pid)
                    scraped += 1
                    logger.debug("Scraped: %s (score=%d)", lead["name"], score)

                next_token = data.get("next_page_token")
                if not next_token:
                    break
                page_token = next_token
                time.sleep(2)  # required delay before next_page_token is valid

    qualified = len(new_leads)
    if not dry_run:
        all_leads = existing + new_leads
        _save(all_leads, SCRAPED_LEADS_FILE)

    logger.info(
        "%s | Scraped %d leads | %d qualified (score>=%d)",
        campaign["name"], scraped, qualified, MIN_GEMINI_SCRAPE_SCORE,
    )
    return scraped, qualified
