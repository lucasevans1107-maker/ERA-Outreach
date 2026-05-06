"""
ERA Outreach — master entrypoint.

Usage:
  python run.py --start                        Start full scheduler
  python run.py --step scrape                  Run scraper once
  python run.py --step enrich                  Run enricher once
  python run.py --step email                   Run email writer once
  python run.py --step send                    Run sender once
  python run.py --step sync                    Run Airtable sync once
  python run.py --step replies                 Run reply detector once
  python run.py --dry-run                      Full pipeline, no sends/writes
  python run.py --campaign dental-dallas --step scrape
  python run.py --status                       Print queue stats
  python run.py --auth-gmail                   Run Gmail OAuth flow
"""
import argparse
import json
import logging
import os
import signal
import sys
import time

# Ensure repo root is on the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config.settings import CAMPAIGNS_FILE, LOG_ERRORS, LOG_SENDS, LOG_SYSTEM, LOGS_DIR


def _setup_logging() -> None:
    os.makedirs(LOGS_DIR, exist_ok=True)
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # Console
    ch = logging.StreamHandler()
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter(fmt))
    root.addHandler(ch)

    # system.log — everything
    fh = logging.FileHandler(LOG_SYSTEM)
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(fmt))
    root.addHandler(fh)

    # errors.log — errors only
    eh = logging.FileHandler(LOG_ERRORS)
    eh.setLevel(logging.ERROR)
    eh.setFormatter(logging.Formatter(fmt))
    root.addHandler(eh)

    # sends.log — INFO messages from sender/detection modules
    sh = logging.FileHandler(LOG_SENDS)
    sh.setLevel(logging.INFO)
    sh.setFormatter(logging.Formatter(fmt))
    sh.addFilter(lambda r: any(mod in r.name for mod in ("sender", "detection", "cron")))
    root.addHandler(sh)


def _load_campaigns(campaign_id: str | None = None) -> list[dict]:
    try:
        with open(CAMPAIGNS_FILE, encoding="utf-8") as f:
            data = json.load(f)
        campaigns = [c for c in data.get("campaigns", []) if c.get("active")]
        if campaign_id:
            campaigns = [c for c in campaigns if c["id"] == campaign_id]
        return campaigns
    except Exception as exc:
        logging.error("Failed to load campaigns: %s", exc)
        return []


def _print_status() -> None:
    from scheduler.cron import _print_status
    _print_status()


def _run_step(step: str, campaign_id: str | None, dry_run: bool) -> None:
    logger = logging.getLogger("run")

    if step == "scrape":
        from scraper.maps_scraper import run_scraper
        for campaign in _load_campaigns(campaign_id):
            scraped, qualified = run_scraper(campaign, dry_run=dry_run)
            logger.info("Scrape complete: %d scraped, %d qualified", scraped, qualified)

    elif step == "enrich":
        from enrichment.enricher import run_enricher
        processed, qualified = run_enricher(dry_run=dry_run)
        logger.info("Enrich complete: %d processed, %d qualified", processed, qualified)

    elif step == "email":
        from email.email_writer import run_email_writer
        written = run_email_writer(dry_run=dry_run)
        logger.info("Email writer complete: %d emails generated", written)

    elif step == "send":
        from sender.gmail_sender import run_sender
        sent = run_sender(campaign_id=campaign_id, dry_run=dry_run)
        logger.info("Send complete: %d sent", sent)

    elif step == "sync":
        from airtable.airtable_sync import run_full_sync
        synced, failed = run_full_sync()
        logger.info("Airtable sync complete: %d synced, %d failed", synced, failed)

    elif step == "replies":
        from detection.reply_detector import run_reply_detector
        found = run_reply_detector()
        logger.info("Reply detector: %d new replies", found)

    else:
        logger.error("Unknown step: %s", step)
        sys.exit(1)


def _run_dry_run() -> None:
    """Run full pipeline without sending emails or writing to Airtable."""
    logger = logging.getLogger("run")
    logger.info("DRY RUN — full pipeline (no sends, no Airtable writes)")

    for campaign in _load_campaigns():
        from scraper.maps_scraper import run_scraper
        run_scraper(campaign, dry_run=True)

    from enrichment.enricher import run_enricher
    run_enricher(dry_run=True)

    from email.email_writer import run_email_writer
    run_email_writer(dry_run=True)

    from sender.gmail_sender import run_sender
    run_sender(dry_run=True)

    logger.info("DRY RUN complete — review /data before going live")


def main() -> None:
    parser = argparse.ArgumentParser(description="ERA Outreach system entrypoint")
    parser.add_argument("--start", action="store_true", help="Start full scheduler")
    parser.add_argument("--step", choices=["scrape", "enrich", "email", "send", "sync", "replies"])
    parser.add_argument("--campaign", help="Limit to a specific campaign ID")
    parser.add_argument("--dry-run", action="store_true", help="Full pipeline, no sends or writes")
    parser.add_argument("--status", action="store_true", help="Print current queue stats")
    parser.add_argument("--auth-gmail", action="store_true", help="Run Gmail OAuth2 flow")
    args = parser.parse_args()

    _setup_logging()
    logger = logging.getLogger("run")

    if args.auth_gmail:
        from sender.gmail_sender import auth_gmail
        auth_gmail()
        return

    if args.status:
        _print_status()
        return

    if args.dry_run:
        _run_dry_run()
        return

    if args.step:
        _run_step(args.step, args.campaign, dry_run=False)
        return

    if args.start:
        from scheduler.cron import start_scheduler
        logger.info("Starting ERA Outreach full scheduler...")
        scheduler = start_scheduler()

        def _shutdown(signum, frame):
            logger.info("Shutting down scheduler...")
            scheduler.shutdown(wait=False)
            sys.exit(0)

        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)

        logger.info("ERA Outreach is running. Press Ctrl+C to stop.")
        while True:
            time.sleep(60)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
