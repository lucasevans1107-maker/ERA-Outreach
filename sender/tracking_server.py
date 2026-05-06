"""Flask pixel tracking server — logs email opens via 1x1 transparent GIF."""
import base64
import json
import logging
import threading
from datetime import datetime, timezone
from typing import Any

import portalocker
from flask import Flask, Response

from config.settings import TRACKING_LOG_FILE, TRACKING_PORT

logger = logging.getLogger(__name__)

# 1×1 transparent GIF
TRANSPARENT_GIF = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)

app = Flask(__name__)
app.logger.disabled = True
log = logging.getLogger("werkzeug")
log.setLevel(logging.ERROR)


def _load_log() -> list[dict]:
    try:
        with open(TRACKING_LOG_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _append_event(event: dict[str, Any]) -> None:
    with portalocker.Lock(TRACKING_LOG_FILE, "a+", timeout=10) as f:
        f.seek(0)
        try:
            events = json.load(f)
        except (json.JSONDecodeError, Exception):
            events = []
        events.append(event)
        f.seek(0)
        f.truncate()
        json.dump(events, f, indent=2)


@app.route("/p/<lead_id>/<email_type>")
def track_open(lead_id: str, email_type: str):
    """Log an open event and return a 1×1 transparent GIF."""
    from flask import request

    event: dict[str, Any] = {
        "lead_id": lead_id,
        "email_type": email_type,
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "ip": request.remote_addr,
    }
    try:
        _append_event(event)
        logger.info("Open tracked: lead=%s type=%s", lead_id, email_type)
    except Exception as exc:
        logger.error("Failed to log open event: %s", exc)

    return Response(TRANSPARENT_GIF, mimetype="image/gif")


@app.route("/health")
def health():
    return {"status": "ok"}


def start_tracking_server() -> threading.Thread:
    """Start the tracking server in a daemon background thread."""
    thread = threading.Thread(
        target=lambda: app.run(host="0.0.0.0", port=TRACKING_PORT, debug=False, use_reloader=False),
        daemon=True,
        name="tracking-server",
    )
    thread.start()
    logger.info("Tracking server started on port %d", TRACKING_PORT)
    return thread
