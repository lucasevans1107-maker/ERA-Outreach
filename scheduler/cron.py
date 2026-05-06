"""APScheduler job definitions for the ERA Outreach autonomous pipeline."""
import json
import logging
import os

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from config.settings import CAMPAIGNS_FILE

logger = logging.getLogger(__name__)


def _load_campaigns() -> list[dict]:
    try:
        with open(CAMPAIGNS_FILE, encoding="utf-8") as f:
            data = json.load(f)
            return [c for c in data.get("campaigns", []) if c.get("active")]
    except Exception as exc:
        logger.error("Failed to load campaigns: %s", exc)
        return []


def _job_scrape():
    """Scrape new dental leads for all active campaigns."""
    from scraper.maps_scraper import run_scraper
    campaigns = _load_campaigns()
    for campaign in campaigns:
        try:
            scraped, qualified = run_scraper(campaign)
            logger.info("[CRON] Scrape: %s → %d scraped, %d qualified", campaign["name"], scraped, qualified)
        except Exception as exc:
            logger.error("[CRON] Scrape error for %s: %s", campaign["name"], exc)


def _job_enrich():
    """Enrich all unenriched leads."""
    from enrichment.enricher import run_enricher
    try:
        processed, qualified = run_enricher()
        logger.info("[CRON] Enrich: %d processed, %d qualified", processed, qualified)
    except Exception as exc:
        logger.error("[CRON] Enrich error: %s", exc)


def _job_write_emails():
    """Generate emails for all newly queued leads."""
    from email.email_writer import run_email_writer
    try:
        written = run_email_writer()
        logger.info("[CRON] Email writer: %d emails generated", written)
    except Exception as exc:
        logger.error("[CRON] Email writer error: %s", exc)


def _job_send():
    """Send queued emails within warmup limits and business hours."""
    from sender.gmail_sender import run_sender
    try:
        sent = run_sender()
        logger.info("[CRON] Sender: %d emails sent", sent)
    except Exception as exc:
        logger.error("[CRON] Sender error: %s", exc)


def _job_sync():
    """Full Airtable sync."""
    from airtable.airtable_sync import run_full_sync
    try:
        synced, failed = run_full_sync()
        logger.info("[CRON] Airtable sync: %d synced, %d failed", synced, failed)
    except Exception as exc:
        logger.error("[CRON] Airtable sync error: %s", exc)


def _job_replies():
    """Poll inbox for new replies."""
    from detection.reply_detector import run_reply_detector
    try:
        found = run_reply_detector()
        logger.info("[CRON] Reply detector: %d new replies", found)
    except Exception as exc:
        logger.error("[CRON] Reply detector error: %s", exc)


def _job_process_opens():
    """Process open events from tracking_log and update lead records."""
    import json
    import portalocker
    from config.settings import EMAIL_QUEUE_FILE, TRACKING_LOG_FILE
    from datetime import datetime, timezone

    try:
        with open(TRACKING_LOG_FILE, encoding="utf-8") as f:
            events = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return

    try:
        with open(EMAIL_QUEUE_FILE, encoding="utf-8") as f:
            queue = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return

    idx_map = {lead["place_id"]: i for i, lead in enumerate(queue)}
    updated = 0

    for event in events:
        pid = event.get("lead_id")
        if pid not in idx_map:
            continue
        i = idx_map[pid]
        queue[i]["open_count"] = queue[i].get("open_count", 0) + 1
        queue[i]["last_opened_at"] = event.get("opened_at")
        if queue[i].get("status") == "sent":
            queue[i]["status"] = "opened"
        updated += 1

    if updated:
        with portalocker.Lock(EMAIL_QUEUE_FILE, "w", timeout=10) as f:
            json.dump(queue, f, indent=2, ensure_ascii=False)
        logger.info("[CRON] Processed %d open events", updated)


def build_scheduler() -> BackgroundScheduler:
    """Create and configure the APScheduler with all ERA Outreach jobs."""
    scheduler = BackgroundScheduler(timezone="America/Chicago")

    # Every 6 hours: scrape + enrich + write emails
    scheduler.add_job(_job_scrape, IntervalTrigger(hours=6), id="scrape", name="Scrape leads")
    scheduler.add_job(_job_enrich, IntervalTrigger(hours=6, minutes=10), id="enrich", name="Enrich leads")
    scheduler.add_job(_job_write_emails, IntervalTrigger(hours=6, minutes=20), id="write_emails", name="Write emails")

    # Every hour: send + Airtable sync
    scheduler.add_job(_job_send, IntervalTrigger(hours=1), id="send", name="Send emails")
    scheduler.add_job(_job_sync, IntervalTrigger(hours=1, minutes=5), id="sync", name="Airtable sync")

    # Every 15 minutes: reply detection + open processing
    scheduler.add_job(_job_replies, IntervalTrigger(minutes=15), id="replies", name="Detect replies")
    scheduler.add_job(_job_process_opens, IntervalTrigger(minutes=15), id="opens", name="Process opens")

    return scheduler


def start_scheduler() -> BackgroundScheduler:
    """Start the scheduler and run immediate startup jobs."""
    from airtable.airtable_sync import run_full_sync, verify_base
    from sender.tracking_server import start_tracking_server

    # Start tracking server as background thread
    start_tracking_server()

    # Print system status
    _print_status()

    # Immediate Airtable sync on startup
    verify_base()
    run_full_sync()

    scheduler = build_scheduler()
    scheduler.start()
    logger.info("ERA Outreach scheduler started. All jobs active.")
    return scheduler


def _print_status() -> None:
    """Print a human-readable status summary."""
    import json
    from config.settings import EMAIL_QUEUE_FILE, ENRICHED_LEADS_FILE, HOT_LEADS_FILE, REPLIES_FILE, SCRAPED_LEADS_FILE

    def count(path: str) -> int:
        try:
            with open(path) as f:
                return len(json.load(f))
        except Exception:
            return 0

    queue = []
    try:
        with open(EMAIL_QUEUE_FILE) as f:
            queue = json.load(f)
    except Exception:
        pass

    sent = sum(1 for l in queue if l.get("status") in ("sent", "opened", "replied"))
    opened = sum(1 for l in queue if l.get("status") in ("opened", "replied"))
    replied = sum(1 for l in queue if l.get("status") == "replied")

    print("\n" + "═" * 50)
    print("  ERA OUTREACH — System Status")
    print("═" * 50)
    print(f"  Scraped:   {count(SCRAPED_LEADS_FILE)}")
    print(f"  Enriched:  {count(ENRICHED_LEADS_FILE)}")
    print(f"  Queued:    {len(queue)}")
    print(f"  Sent:      {sent}")
    print(f"  Opened:    {opened}")
    print(f"  Replied:   {replied}")
    print(f"  Hot leads: {count(HOT_LEADS_FILE)}")
    print("═" * 50 + "\n")
