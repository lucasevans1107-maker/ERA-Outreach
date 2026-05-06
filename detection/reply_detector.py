"""Poll Gmail inbox for replies to sent leads and update lead records."""
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any

import portalocker

from config.settings import (
    EMAIL_QUEUE_FILE,
    HOT_LEADS_FILE,
    REPLIES_FILE,
    RETRY_ATTEMPTS,
    RETRY_BACKOFF_BASE,
)
from detection.intent_classifier import classify_intent
from sender.gmail_sender import get_gmail_service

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


def _get_message_body(service, message_id: str) -> str:
    """Extract plain-text body from a Gmail message."""
    for attempt in range(RETRY_ATTEMPTS):
        try:
            msg = service.users().messages().get(
                userId="me", id=message_id, format="full"
            ).execute()
            payload = msg.get("payload", {})
            return _extract_text(payload)
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Message fetch error (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)
    return ""


def _extract_text(payload: dict) -> str:
    """Recursively extract plain-text from a Gmail payload."""
    import base64

    mime_type = payload.get("mimeType", "")
    body_data = payload.get("body", {}).get("data", "")

    if mime_type == "text/plain" and body_data:
        return base64.urlsafe_b64decode(body_data + "==").decode("utf-8", errors="replace")

    for part in payload.get("parts", []):
        text = _extract_text(part)
        if text:
            return text
    return ""


def _build_thread_map(queue: list[dict]) -> dict[str, int]:
    """Map thread_id → queue index for fast lookup."""
    return {
        lead["thread_id"]: i
        for i, lead in enumerate(queue)
        if lead.get("thread_id") and lead.get("status") == "sent"
    }


def _build_email_map(queue: list[dict]) -> dict[str, int]:
    """Map contact_email → queue index."""
    return {
        lead["contact_email"].lower(): i
        for i, lead in enumerate(queue)
        if lead.get("contact_email") and lead.get("status") == "sent"
    }


def run_reply_detector() -> int:
    """
    Check Gmail inbox for replies to sent leads.

    Returns count of new replies found.
    """
    queue = _load_json(EMAIL_QUEUE_FILE)
    replies = _load_json(REPLIES_FILE)
    hot_leads = _load_json(HOT_LEADS_FILE)

    replied_ids = {r["place_id"] for r in replies}
    thread_map = _build_thread_map(queue)
    email_map = _build_email_map(queue)

    try:
        service = get_gmail_service()
    except Exception as exc:
        logger.error("Gmail auth failed in reply detector: %s", exc)
        return 0

    new_replies = 0

    # Search for recent messages in inbox that aren't from us
    for attempt in range(RETRY_ATTEMPTS):
        try:
            results = service.users().messages().list(
                userId="me",
                q="in:inbox is:unread",
                maxResults=50,
            ).execute()
            messages = results.get("messages", [])
            break
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Inbox list error (attempt %d): %s", attempt + 1, exc)
            time.sleep(wait)
            messages = []

    for msg_ref in messages:
        msg_id = msg_ref["id"]

        for attempt in range(RETRY_ATTEMPTS):
            try:
                msg = service.users().messages().get(
                    userId="me", id=msg_id, format="metadata",
                    metadataHeaders=["From", "Subject", "Thread-Id"],
                ).execute()
                break
            except Exception as exc:
                wait = RETRY_BACKOFF_BASE * (2 ** attempt)
                time.sleep(wait)
                msg = None

        if not msg:
            continue

        thread_id = msg.get("threadId", "")
        headers = {h["name"]: h["value"] for h in msg.get("payload", {}).get("headers", [])}
        from_header = headers.get("From", "")
        sender_email = from_header.split("<")[-1].rstrip(">").lower() if "<" in from_header else from_header.lower()

        # Match by thread_id first, then by sender email
        lead_idx = thread_map.get(thread_id) or email_map.get(sender_email)
        if lead_idx is None:
            continue

        lead = queue[lead_idx]
        place_id = lead.get("place_id", "")

        if place_id in replied_ids:
            continue

        body = _get_message_body(service, msg_id)
        if not body.strip():
            continue

        # Classify intent
        classification = classify_intent(body, lead.get("name", ""))
        intent = classification.get("intent", "auto_reply")
        suggested = classification.get("suggested_response", "")

        now = datetime.now(timezone.utc).isoformat()

        reply_record: dict[str, Any] = {
            "place_id": place_id,
            "name": lead.get("name", ""),
            "contact_email": sender_email,
            "reply_body": body[:1000],
            "reply_intent": intent,
            "replied_at": now,
            "suggested_response": suggested,
            "gmail_message_id": msg_id,
            "thread_id": thread_id,
        }

        # Update queue lead record
        queue[lead_idx]["reply_intent"] = intent
        queue[lead_idx]["replied_at"] = now
        queue[lead_idx]["suggested_response"] = suggested
        queue[lead_idx]["status"] = (
            "unsubscribed" if intent == "not_interested" else "replied"
        )

        replies.append(reply_record)
        replied_ids.add(place_id)
        new_replies += 1

        if intent == "interested":
            hot_leads.append(reply_record)
            logger.info("HOT LEAD: %s — %s", lead.get("name"), sender_email)
            print(f"\n🔥 HOT LEAD: {lead.get('name')} replied and is INTERESTED!\n")

        elif intent == "not_interested":
            logger.info("Unsubscribed: %s", lead.get("name"))

        logger.info("Reply detected: %s | intent=%s", lead.get("name"), intent)

    _save_json(queue, EMAIL_QUEUE_FILE)
    _save_json(replies, REPLIES_FILE)
    _save_json(hot_leads, HOT_LEADS_FILE)

    logger.info("Reply detector: %d new replies found", new_replies)
    return new_replies
