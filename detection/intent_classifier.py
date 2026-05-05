"""Claude-powered reply intent classification for dental practice outreach."""
import json
import logging
import time
from typing import Any

import anthropic

from config.settings import ANTHROPIC_API_KEY, CLAUDE_MODEL, RETRY_ATTEMPTS, RETRY_BACKOFF_BASE

logger = logging.getLogger(__name__)
_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

INTENT_OPTIONS = ["interested", "not_now", "not_interested", "auto_reply"]


def classify_intent(reply_body: str, practice_name: str) -> dict[str, Any]:
    """
    Classify the intent of a reply email and optionally generate a suggested response.

    Returns: {"intent": str, "suggested_response": str}
    """
    prompt = (
        "You are classifying email replies to cold outreach for ERA Solutions, "
        "which sells AI front-desk systems to dental practices.\n\n"
        f"Practice name: {practice_name}\n\n"
        f"Reply:\n{reply_body[:1500]}\n\n"
        "Classify the reply intent as exactly one of:\n"
        "- 'interested': wants to learn more, asks questions, requests a call, positive engagement\n"
        "- 'not_now': timing isn't right, not a hard no, might be interested later\n"
        "- 'not_interested': clear no, unsubscribe request, not a fit\n"
        "- 'auto_reply': out-of-office, automated response, vacation reply\n\n"
        "If intent is 'interested', also write a suggested_response: a 2-sentence human reply "
        "draft for the ERA Solutions team to send. Sound warm, professional, and not pushy. "
        "Offer a specific time for a call.\n\n"
        "Return ONLY a JSON object with keys 'intent' and 'suggested_response' "
        "(empty string if not interested). No markdown, no explanation."
    )

    for attempt in range(RETRY_ATTEMPTS):
        try:
            message = _client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=256,
                messages=[{"role": "user", "content": prompt}],
            )
            raw = message.content[0].text.strip()

            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]

            result = json.loads(raw.strip())
            intent = result.get("intent", "auto_reply")
            if intent not in INTENT_OPTIONS:
                intent = "auto_reply"

            return {
                "intent": intent,
                "suggested_response": result.get("suggested_response", ""),
            }
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Intent classification error (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)

    return {"intent": "auto_reply", "suggested_response": ""}
