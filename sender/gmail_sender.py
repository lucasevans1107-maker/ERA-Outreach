"""Gmail API sender with OAuth2, HTML emails, pixel tracking, and thread management."""
import base64
import email as email_lib
import json
import logging
import os
import random
import time
from datetime import datetime, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any

import portalocker
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config.settings import (
    CREDENTIALS_FILE,
    EMAIL_QUEUE_FILE,
    GMAIL_CLIENT_ID,
    GMAIL_CLIENT_SECRET,
    GMAIL_REFRESH_TOKEN,
    RETRY_ATTEMPTS,
    RETRY_BACKOFF_BASE,
    SEND_DAYS,
    SEND_HOUR_END,
    SEND_HOUR_START,
    SEND_MAX_DELAY_S,
    SEND_MIN_DELAY_S,
    SENDER_EMAIL,
    SENDER_EMAILS,
    SENDER_NAME,
    TOKEN_FILE,
    TRACKING_BASE_URL,
)
from sender.warmup_manager import can_send, record_send

logger = logging.getLogger(__name__)
SCOPES = ["https://www.googleapis.com/auth/gmail.send", "https://www.googleapis.com/auth/gmail.readonly"]


def get_gmail_service(sender_email: str | None = None):
    """Build and return an authenticated Gmail API service."""
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        elif GMAIL_REFRESH_TOKEN:
            creds = Credentials(
                token=None,
                refresh_token=GMAIL_REFRESH_TOKEN,
                client_id=GMAIL_CLIENT_ID,
                client_secret=GMAIL_CLIENT_SECRET,
                token_uri="https://oauth2.googleapis.com/token",
                scopes=SCOPES,
            )
            creds.refresh(Request())
        elif os.path.exists(CREDENTIALS_FILE):
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        else:
            raise RuntimeError("No Gmail credentials available. Run: python run.py --auth-gmail")

        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def auth_gmail() -> None:
    """Run OAuth2 flow and save token + print refresh token."""
    if not os.path.exists(CREDENTIALS_FILE):
        raise FileNotFoundError(
            f"credentials.json not found at {CREDENTIALS_FILE}. "
            "Download it from Google Cloud Console → OAuth 2.0 Client IDs."
        )
    flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
    creds = flow.run_local_server(port=0)

    os.makedirs(os.path.dirname(TOKEN_FILE), exist_ok=True)
    with open(TOKEN_FILE, "w") as f:
        f.write(creds.to_json())

    print(f"\nGmail authentication successful!")
    print(f"GMAIL_REFRESH_TOKEN={creds.refresh_token}")
    print(f"Add this to your .env file.\n")


def _is_send_window() -> bool:
    """Return True if current time is within Mon-Fri 8am-5pm Central."""
    import pytz
    central = pytz.timezone("America/Chicago")
    now = datetime.now(central)
    if now.weekday() not in SEND_DAYS:
        return False
    return SEND_HOUR_START <= now.hour < SEND_HOUR_END


def _build_html_email(
    lead: dict[str, Any],
    body_text: str,
    subject: str,
    sender_email: str,
    email_type: str = "initial",
    thread_id: str | None = None,
    message_id: str | None = None,
) -> MIMEMultipart:
    """Build a MIME email with HTML body and tracking pixel."""
    lead_id = lead.get("place_id", "unknown")
    pixel_url = f"{TRACKING_BASE_URL}/p/{lead_id}/{email_type}"
    pixel = f'<img src="{pixel_url}" width="1" height="1" style="display:none" alt="">'

    # Convert plain text to minimal HTML
    html_paragraphs = "".join(
        f"<p style='margin:0 0 12px 0;'>{line}</p>" if line.strip() else "<br>"
        for line in body_text.splitlines()
    )
    html_body = (
        f"<html><body style='font-family:Arial,sans-serif;font-size:14px;color:#333;'>"
        f"{html_paragraphs}{pixel}</body></html>"
    )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{SENDER_NAME} <{sender_email}>"
    msg["To"] = lead.get("contact_email", lead.get("email", ""))
    msg["Date"] = email_lib.utils.formatdate(localtime=True)

    if thread_id and message_id:
        msg["In-Reply-To"] = message_id
        msg["References"] = message_id

    msg.attach(MIMEText(body_text, "plain"))
    msg.attach(MIMEText(html_body, "html"))
    return msg


def _send_message(service, raw_msg: bytes, thread_id: str | None = None) -> dict:
    """Send a raw MIME message via Gmail API."""
    body: dict[str, Any] = {"raw": base64.urlsafe_b64encode(raw_msg).decode()}
    if thread_id:
        body["threadId"] = thread_id

    for attempt in range(RETRY_ATTEMPTS):
        try:
            result = service.users().messages().send(userId="me", body=body).execute()
            return result
        except Exception as exc:
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("Gmail send error (attempt %d): %s — retry in %ds", attempt + 1, exc, wait)
            time.sleep(wait)
    raise RuntimeError("Gmail send failed after all retries")


def _load_queue() -> list[dict]:
    try:
        with open(EMAIL_QUEUE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _save_queue(queue: list[dict]) -> None:
    with portalocker.Lock(EMAIL_QUEUE_FILE, "w", timeout=10) as f:
        json.dump(queue, f, indent=2, ensure_ascii=False)


def run_sender(campaign_id: str | None = None, dry_run: bool = False) -> int:
    """
    Send queued emails respecting warmup limits and business hours.

    Returns count of emails sent.
    """
    if not _is_send_window() and not dry_run:
        logger.info("Outside send window — skipping send job")
        return 0

    queue = _load_queue()
    sent_count = 0

    # Rotate through sender accounts
    sender_pool = SENDER_EMAILS if SENDER_EMAILS else [SENDER_EMAIL]
    sender_idx = 0

    try:
        service = get_gmail_service()
    except Exception as exc:
        logger.error("Gmail auth failed: %s", exc)
        return 0

    for i, lead in enumerate(queue):
        if campaign_id and lead.get("campaign_id") != campaign_id:
            continue

        # Only send leads that are queued with an email generated
        if lead.get("status") not in ("queued",) or not lead.get("email_generated"):
            continue

        # Skip if already has a sent_at (initial email already sent)
        if lead.get("sent_at") and not _should_send_followup(lead):
            continue

        sender_email = sender_pool[sender_idx % len(sender_pool)]
        if not can_send(sender_email):
            logger.info("Daily limit reached for %s — stopping send job", sender_email)
            break

        if dry_run:
            logger.info("[DRY RUN] Would send to: %s | %s", lead.get("name"), lead.get("contact_email", "no-email"))
            sent_count += 1
            continue

        email_type, body, subject = _pick_email_to_send(lead)
        if not body or not lead.get("contact_email"):
            continue

        msg = _build_html_email(
            lead=lead,
            body_text=body,
            subject=subject,
            sender_email=sender_email,
            email_type=email_type,
            thread_id=lead.get("thread_id"),
            message_id=lead.get("gmail_message_id"),
        )

        try:
            result = _send_message(service, msg.as_bytes(), lead.get("thread_id"))
            record_send(sender_email)

            now = datetime.now(timezone.utc).isoformat()
            queue[i]["status"] = "sent"
            queue[i]["thread_id"] = result.get("threadId")
            queue[i]["gmail_message_id"] = result.get("id")
            queue[i]["subject_used"] = subject
            queue[i]["sender_account"] = sender_email

            if email_type == "initial":
                queue[i]["sent_at"] = now
            elif email_type == "followup1":
                queue[i]["follow_up_1_sent"] = now
            elif email_type == "followup2":
                queue[i]["follow_up_2_sent"] = now

            sent_count += 1
            sender_idx += 1
            logger.info("Sent [%s] to %s (%s)", email_type, lead.get("name"), sender_email)

            delay = random.randint(SEND_MIN_DELAY_S, SEND_MAX_DELAY_S)
            time.sleep(delay)

        except Exception as exc:
            logger.error("Send failed for %s: %s", lead.get("name"), exc)
            queue[i]["status"] = "send_failed"
            queue[i]["send_error"] = str(exc)

    _save_queue(queue)
    logger.info("Send job complete: %d emails sent", sent_count)
    return sent_count


def _should_send_followup(lead: dict) -> bool:
    """Return True if a follow-up is due and not yet sent."""
    from datetime import date, timedelta

    sent_at_str = lead.get("sent_at")
    if not sent_at_str:
        return False

    sent_date = datetime.fromisoformat(sent_at_str).date()
    today = date.today()
    days_since = (today - sent_date).days

    follow_up_days = lead.get("follow_up_days", [3, 7])

    if days_since >= follow_up_days[1] if len(follow_up_days) > 1 else 7:
        return not lead.get("follow_up_2_sent")
    if days_since >= follow_up_days[0] if follow_up_days else 3:
        return not lead.get("follow_up_1_sent")

    return False


def _pick_email_to_send(lead: dict) -> tuple[str, str, str]:
    """Choose which email to send (initial, followup1, followup2) and return type, body, subject."""
    from datetime import date, datetime, timedelta

    sent_at_str = lead.get("sent_at")

    if not sent_at_str:
        return "initial", lead.get("email_body", ""), lead.get("active_subject", lead.get("subject_a", ""))

    sent_date = datetime.fromisoformat(sent_at_str).date()
    days_since = (date.today() - sent_date).days
    follow_up_days = lead.get("follow_up_days", [3, 7])
    day3 = follow_up_days[0] if follow_up_days else 3
    day7 = follow_up_days[1] if len(follow_up_days) > 1 else 7

    if days_since >= day7 and not lead.get("follow_up_2_sent"):
        body = lead.get("follow_up_2", "").replace("[First Name]", lead.get("contact_name", "there"))
        body = body.replace("[Business Name]", lead.get("name", "your practice"))
        return "followup2", body, f"Re: {lead.get('active_subject', '')}"

    if days_since >= day3 and not lead.get("follow_up_1_sent"):
        body = lead.get("follow_up_1", "").replace("[First Name]", lead.get("contact_name", "there"))
        body = body.replace("[Business Name]", lead.get("name", "your practice"))
        return "followup1", body, f"Re: {lead.get('active_subject', '')}"

    return "", "", ""
