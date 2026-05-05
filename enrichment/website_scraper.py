"""Scrape practice websites to extract signals relevant to ERA outreach."""
import logging
import re
from typing import Any

import requests
from bs4 import BeautifulSoup

from config.settings import WEBSITE_TIMEOUT, WEBSITE_USER_AGENT

logger = logging.getLogger(__name__)

BOOKING_SIGNALS: dict[str, list[str]] = {
    "Dentrix": ["dentrix"],
    "Eaglesoft": ["eaglesoft"],
    "Open Dental": ["opendental", "open dental"],
    "Calendly": ["calendly.com"],
    "ZocDoc": ["zocdoc.com"],
    "LocalMed": ["localmed"],
    "Carestream": ["carestream"],
    "NexHealth": ["nexhealth"],
    "Weave": ["getweave", "weave.com"],
    "Birdeye": ["birdeye"],
}

COMMUNICATION_SIGNALS: list[str] = [
    "live chat", "text us", "text message", "sms", "chat with us",
    "online messaging", "patient portal", "send a message",
]


def scrape_website(url: str) -> dict[str, Any]:
    """
    Fetch a practice website and extract booking/communication signals.

    Returns a dict with keys: services, booking_software, has_online_booking,
    communication_tools, team_size_signal, raw_text_snippet, website_unreachable.
    """
    headers = {"User-Agent": WEBSITE_USER_AGENT}
    result: dict[str, Any] = {
        "services": [],
        "booking_software": [],
        "has_online_booking": False,
        "communication_tools": [],
        "team_size_signal": None,
        "raw_text_snippet": "",
        "website_unreachable": False,
    }

    try:
        resp = requests.get(url, headers=headers, timeout=WEBSITE_TIMEOUT, allow_redirects=True)
        resp.raise_for_status()
        html = resp.text
    except Exception as exc:
        logger.warning("Website unreachable: %s — %s", url, exc)
        result["website_unreachable"] = True
        return result

    soup = BeautifulSoup(html, "lxml")
    text = soup.get_text(separator=" ", strip=True).lower()
    result["raw_text_snippet"] = text[:500]

    # Detect booking software
    for name, patterns in BOOKING_SIGNALS.items():
        if any(p in text or p in html.lower() for p in patterns):
            result["booking_software"].append(name)
            result["has_online_booking"] = True

    # Basic online booking keywords even without a named platform
    if any(kw in text for kw in ["book online", "schedule online", "book an appointment", "request appointment"]):
        result["has_online_booking"] = True

    # Communication tools
    for signal in COMMUNICATION_SIGNALS:
        if signal in text:
            result["communication_tools"].append(signal)

    # Services — look for common dental service keywords
    dental_services = [
        "teeth whitening", "invisalign", "braces", "implants", "veneers",
        "crowns", "root canal", "extraction", "cleaning", "x-ray", "pediatric",
        "orthodontic", "cosmetic", "emergency", "sedation", "dentures",
    ]
    result["services"] = [svc for svc in dental_services if svc in text]

    # Team size signal — look for staff count mentions
    match = re.search(r"(\d+)\s*(?:dentist|doctor|provider|hygienist|staff|team member)", text)
    if match:
        result["team_size_signal"] = int(match.group(1))

    return result
