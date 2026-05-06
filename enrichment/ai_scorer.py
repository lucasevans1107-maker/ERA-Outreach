"""Gemini-powered fit scoring and pain point generation for dental leads."""
import json
import logging
import time
from typing import Any

import google.generativeai as genai

from config.settings import GEMINI_API_KEY, GEMINI_MODEL, RETRY_ATTEMPTS, RETRY_BACKOFF_BASE

logger = logging.getLogger(__name__)
genai.configure(api_key=GEMINI_API_KEY)
_gemini = genai.GenerativeModel(GEMINI_MODEL)

PAIN_POINT_OPTIONS = [
    "Missing new patient calls after hours and on weekends",
    "No-shows leaving gaps in the schedule with no automatic fill system",
    "Consultation leads going cold with no consistent follow-up",
    "Front desk overwhelmed during peak hours, calls going unanswered",
    "Patients not returning for hygiene appointments without reminders",
    "New patient inquiries from Google taking hours to get a callback",
]

ANGLE_OPTIONS = [
    "after_hours_coverage",
    "no_show_reduction",
    "consultation_followup",
    "new_patient_intake",
]

DSO_CHAINS = [
    "aspen dental", "heartland dental", "pacific dental", "bright now",
    "western dental", "gentle dental", "affordable dentures",
]


def _is_dso(name: str) -> bool:
    name_lower = name.lower()
    return any(chain in name_lower for chain in DSO_CHAINS)


def score_lead(lead: dict[str, Any], enrichment: dict[str, Any]) -> dict[str, Any]:
    """
    Use Gemini to generate fit_score, pain_points, personalization_hook,
    and recommended_angle for a fully enriched lead.

    Returns a dict with those four keys.
    """
    # Fast-fail DSO chains
    if _is_dso(lead.get("name", "")):
        return {
            "fit_score": 2,
            "pain_points": [],
            "personalization_hook": "",
            "recommended_angle": "",
        }

    prompt = (
        "You are evaluating a dental practice as a lead for ERA Solutions, which installs "
        "AI-powered front-desk systems that handle after-hours calls, appointment follow-up, "
        "and new patient intake.\n\n"
        f"Practice name: {lead.get('name', '')}\n"
        f"Category: {lead.get('category', '')}\n"
        f"City: {lead.get('city', '')}\n"
        f"Rating: {lead.get('rating', '')}\n"
        f"Review count: {lead.get('review_count', '')}\n"
        f"Has online booking: {enrichment.get('has_online_booking', False)}\n"
        f"Booking software detected: {enrichment.get('booking_software', [])}\n"
        f"Communication tools: {enrichment.get('communication_tools', [])}\n"
        f"Top complaints: {enrichment.get('top_complaints', [])}\n"
        f"Top compliments: {enrichment.get('top_compliments', [])}\n"
        f"Review summary: {enrichment.get('review_summary', '')}\n"
        f"Services: {enrichment.get('services', [])}\n\n"
        f"Available pain points:\n" + "\n".join(f"- {p}" for p in PAIN_POINT_OPTIONS) + "\n\n"
        f"Available angles: {ANGLE_OPTIONS}\n\n"
        "Return a JSON object with:\n"
        "- fit_score: integer 1-10. Increase if: reviews mention 'hard to reach', 'voicemail', "
        "'no-show', 'wait time', 'never called back'; no online booking; owner-operated 1-3 "
        "locations; family/cosmetic/ortho/pediatric dentist; review count 50+. "
        "Decrease if: DSO chain, rating <3.5, fewer than 15 reviews, already has robust live "
        "chat and booking.\n"
        "- pain_points: array of 2-3 strings chosen from the options above (most relevant)\n"
        "- personalization_hook: one sentence referencing something unique about this practice "
        "(use review insights, services, or location)\n"
        "- recommended_angle: one string from the available angles above\n\n"
        "Respond with ONLY valid JSON, no markdown, no explanation."
    )

    for attempt in range(RETRY_ATTEMPTS):
        try:
            response = _gemini.generate_content(prompt)
            raw = response.text.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            result = json.loads(raw.strip())
            return {
                "fit_score": max(1, min(10, int(result.get("fit_score", 5)))),
                "pain_points": result.get("pain_points", []),
                "personalization_hook": result.get("personalization_hook", ""),
                "recommended_angle": result.get("recommended_angle", "after_hours_coverage"),
            }
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Gemini scoring error (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)

    return {
        "fit_score": 5,
        "pain_points": [],
        "personalization_hook": "",
        "recommended_angle": "after_hours_coverage",
    }
