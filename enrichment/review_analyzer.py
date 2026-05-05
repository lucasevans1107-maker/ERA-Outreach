"""Pull Google reviews and extract sentiment/complaint signals via Gemini."""
import logging
import time
from typing import Any

import google.generativeai as genai
import requests

from config.settings import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GOOGLE_MAPS_API_KEY,
    PLACES_API_DETAILS_URL,
    RETRY_ATTEMPTS,
    RETRY_BACKOFF_BASE,
)

logger = logging.getLogger(__name__)
genai.configure(api_key=GEMINI_API_KEY)
_gemini = genai.GenerativeModel(GEMINI_MODEL)


def _fetch_reviews(place_id: str) -> list[dict]:
    """Fetch top 10 Google reviews for a place."""
    params = {
        "place_id": place_id,
        "fields": "reviews",
        "key": GOOGLE_MAPS_API_KEY,
    }
    for attempt in range(RETRY_ATTEMPTS):
        try:
            resp = requests.get(PLACES_API_DETAILS_URL, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            return data.get("result", {}).get("reviews", [])[:10]
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Reviews fetch error (attempt %d): %s — retrying in %ds", attempt + 1, exc, wait)
            time.sleep(wait)
    return []


def analyze_reviews(place_id: str) -> dict[str, Any]:
    """
    Pull reviews and use Gemini to extract sentiment, complaints, and compliments.

    Returns: sentiment_score, top_complaints, top_compliments, review_summary.
    """
    reviews = _fetch_reviews(place_id)
    if not reviews:
        return {
            "sentiment_score": None,
            "top_complaints": [],
            "top_compliments": [],
            "review_summary": "No reviews available.",
        }

    review_text = "\n---\n".join(
        f"Rating: {r.get('rating', '?')}/5\n{r.get('text', '')}"
        for r in reviews
        if r.get("text")
    )

    prompt = (
        "Analyze these dental practice Google reviews and return a JSON object with:\n"
        "- sentiment_score: integer 1-10 (10 = very positive)\n"
        "- top_complaints: array of up to 3 short recurring complaint phrases "
        "(e.g. 'hard to reach', 'long hold times', 'no-show issues', 'slow callbacks')\n"
        "- top_compliments: array of up to 3 short recurring compliment phrases\n"
        "- review_summary: one sentence summary of the practice\n\n"
        f"Reviews:\n{review_text}\n\n"
        "Respond with ONLY valid JSON, no markdown, no explanation."
    )

    for attempt in range(RETRY_ATTEMPTS):
        try:
            response = _gemini.generate_content(prompt)
            raw = response.text.strip()
            # Strip markdown fences if present
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            import json
            result = json.loads(raw.strip())
            return {
                "sentiment_score": result.get("sentiment_score"),
                "top_complaints": result.get("top_complaints", []),
                "top_compliments": result.get("top_compliments", []),
                "review_summary": result.get("review_summary", ""),
            }
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Gemini review analysis error (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)

    return {
        "sentiment_score": None,
        "top_complaints": [],
        "top_compliments": [],
        "review_summary": "Analysis unavailable.",
    }
