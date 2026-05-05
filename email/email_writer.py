"""Claude-powered email generation using the Hormozi framework and ERA voice."""
import json
import logging
import os
import time
from typing import Any

import anthropic
import portalocker

from config.settings import (
    ANTHROPIC_API_KEY,
    CLAUDE_MODEL,
    EMAIL_QUEUE_FILE,
    RETRY_ATTEMPTS,
    RETRY_BACKOFF_BASE,
    SENDER_NAME,
)

logger = logging.getLogger(__name__)
_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SAMPLES_FILE = os.path.join(os.path.dirname(__file__), "templates", "samples.txt")

WORD_BLACKLIST = [
    "automation", "automate", "automated",
    "bot", "chatbot", "virtual assistant",
    "workflow", "streamline", "optimize",
    "cutting-edge", "innovative", "game-changing",
    "reach out", "touch base", "circle back", "synergy",
    "I hope this finds you well",
    "software", "platform", "tool", "solution",
]


def _load_samples() -> str:
    try:
        with open(SAMPLES_FILE, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


def _load_queue() -> list[dict]:
    try:
        with open(EMAIL_QUEUE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_queue(queue: list[dict]) -> None:
    with portalocker.Lock(EMAIL_QUEUE_FILE, "w", timeout=10) as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)


def _call_claude(prompt: str) -> str:
    """Call Claude with retry."""
    for attempt in range(RETRY_ATTEMPTS):
        try:
            message = _client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=1024,
                messages=[{"role": "user", "content": prompt}],
            )
            return message.content[0].text.strip()
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Claude API error (attempt %d): %s — retrying in %ds", attempt + 1, exc, wait)
            time.sleep(wait)
    raise RuntimeError("Claude API failed after all retries")


def _build_email_prompt(lead: dict[str, Any], samples: str) -> str:
    name = lead.get("name", "the practice")
    city = lead.get("city", "DFW")
    angle = lead.get("recommended_angle", "after_hours_coverage")
    pain_points = lead.get("pain_points", [])
    hook = lead.get("personalization_hook", "")
    category = lead.get("category", "dental practice")

    blacklist_str = "\n".join(f"- {w}" for w in WORD_BLACKLIST)

    return (
        f"You write cold emails for ERA Solutions in a specific voice. "
        f"Study these samples carefully and match the voice, length, and tone exactly:\n\n"
        f"{samples}\n\n"
        "─────────────────────────────────────\n"
        f"Now write a cold email for this dental practice:\n"
        f"Practice: {name}\n"
        f"City: {city}\n"
        f"Category: {category}\n"
        f"Recommended angle: {angle}\n"
        f"Top pain points: {', '.join(pain_points)}\n"
        f"Personalization hook: {hook}\n"
        f"Sender name: {SENDER_NAME}\n\n"
        "REQUIREMENTS:\n"
        "- 80-120 words total in the email body\n"
        "- Use the Hormozi framework: HOOK (1 sentence calling out their #1 pain) → "
        "BRIDGE (1 sentence connecting to ERA Solutions framed as 'a system we built', not software) → "
        "PROOF (1 sentence with a humble result from a similar practice) → "
        "CTA (15-minute call ask only, nothing else)\n"
        "- Signature: just the sender name and 'ERA Solutions' on separate lines\n"
        "- Use the personalization hook naturally in the hook or bridge\n"
        f"- NEVER use any of these words or phrases:\n{blacklist_str}\n"
        "- Say 'AI' at most once total if needed\n"
        "- Frame ERA's work as: 'a system we built', 'a team member who's always on', "
        "'someone handling that around the clock', 'the way we set it up'\n\n"
        "Return a JSON object with these keys:\n"
        "- email_body: the full email body text (no subject line)\n"
        "- subject_a: curiosity-based subject line\n"
        "- subject_b: result-based subject line referencing a similar practice outcome\n"
        "- subject_c: direct and simple subject line\n"
        "- follow_up_1: day 3 follow-up (same thread, soft bump, one new sentence of value, "
        "under 40 words, no signature needed)\n"
        "- follow_up_2: day 7 follow-up (same thread, final touch, different angle, under 50 words, "
        "include full signature)\n\n"
        "Respond with ONLY valid JSON, no markdown fences, no explanation."
    )


def generate_email(lead: dict[str, Any], samples: str) -> dict[str, str]:
    """Generate all email variants for one lead. Returns dict of email fields."""
    prompt = _build_email_prompt(lead, samples)
    raw = _call_claude(prompt)

    # Strip markdown fences if Claude wraps in them
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]

    result = json.loads(raw.strip())
    return {
        "email_body": result.get("email_body", ""),
        "subject_a": result.get("subject_a", ""),
        "subject_b": result.get("subject_b", ""),
        "subject_c": result.get("subject_c", ""),
        "follow_up_1": result.get("follow_up_1", ""),
        "follow_up_2": result.get("follow_up_2", ""),
    }


def run_email_writer(dry_run: bool = False) -> int:
    """
    Generate emails for all queued leads that don't have one yet.

    Returns count of emails written.
    """
    samples = _load_samples()
    queue = _load_queue()
    written = 0

    for i, lead in enumerate(queue):
        if lead.get("email_generated"):
            continue

        logger.info("Writing email for: %s", lead.get("name", lead.get("place_id")))
        try:
            emails = generate_email(lead, samples)
        except Exception as exc:
            logger.error("Email generation failed for %s: %s", lead.get("name"), exc)
            continue

        # Choose active subject based on campaign config
        variant = lead.get("subject_variant", "A").upper()
        subject_map = {"A": "subject_a", "B": "subject_b", "C": "subject_c"}
        active_subject_key = subject_map.get(variant, "subject_a")

        queue[i].update({
            **emails,
            "active_subject": emails.get(active_subject_key, emails.get("subject_a", "")),
            "email_generated": True,
            "status": "queued",
        })

        written += 1
        time.sleep(0.5)

    if not dry_run and written > 0:
        _save_queue(queue)

    logger.info("Email writer: %d emails generated", written)
    return written
