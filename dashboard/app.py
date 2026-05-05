"""Flask dashboard for ERA Outreach — local only, no auth required."""
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any

from flask import Flask, jsonify, render_template_string

from config.settings import (
    DASHBOARD_PORT,
    EMAIL_QUEUE_FILE,
    ENRICHED_LEADS_FILE,
    HOT_LEADS_FILE,
    REPLIES_FILE,
    SCRAPED_LEADS_FILE,
    TRACKING_LOG_FILE,
)

logger = logging.getLogger(__name__)
app = Flask(__name__)
app.logger.disabled = True
logging.getLogger("werkzeug").setLevel(logging.ERROR)

# ── HTML template ─────────────────────────────────────────────────────────────
BASE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ERA Outreach Dashboard</title>
<meta http-equiv="refresh" content="60">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         background: #0f0f0f; color: #e0e0e0; font-size: 14px; }
  .nav { background: #1a1a1a; padding: 12px 24px; display: flex; gap: 24px;
         align-items: center; border-bottom: 1px solid #2a2a2a; }
  .nav a { color: #888; text-decoration: none; }
  .nav a:hover, .nav a.active { color: #fff; }
  .nav .logo { color: #fff; font-weight: 700; margin-right: 16px; }
  .container { max-width: 1200px; margin: 0 auto; padding: 24px; }
  .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
           gap: 12px; margin-bottom: 24px; }
  .stat { background: #1a1a1a; border: 1px solid #2a2a2a; border-radius: 8px;
          padding: 16px; text-align: center; }
  .stat .num { font-size: 32px; font-weight: 700; color: #fff; }
  .stat .label { color: #666; font-size: 12px; margin-top: 4px; }
  table { width: 100%; border-collapse: collapse; background: #1a1a1a;
          border-radius: 8px; overflow: hidden; }
  th { background: #222; padding: 10px 14px; text-align: left; color: #888;
       font-size: 12px; text-transform: uppercase; letter-spacing: 0.05em; }
  td { padding: 10px 14px; border-bottom: 1px solid #222; vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  tr:hover td { background: #1f1f1f; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 4px;
           font-size: 11px; font-weight: 600; }
  .badge-scraped    { background: #2a2a2a; color: #888; }
  .badge-enriched   { background: #1a3040; color: #4da6d6; }
  .badge-queued     { background: #2a2a1a; color: #c8b800; }
  .badge-sent       { background: #1a2a40; color: #4d86d6; }
  .badge-opened     { background: #1a3a2a; color: #4dc87a; }
  .badge-replied    { background: #2a1a40; color: #c84dd6; }
  .badge-interested { background: #1a3a1a; color: #4dff4d; }
  .badge-not_now    { background: #2a2a1a; color: #c8c84d; }
  .badge-not_interested { background: #3a1a1a; color: #d64d4d; }
  .badge-unsubscribed   { background: #2a1a1a; color: #d64d4d; }
  .hot-card { background: #1a1a1a; border: 1px solid #2a2a2a; border-left: 3px solid #4dff4d;
              border-radius: 8px; padding: 16px; margin-bottom: 12px; }
  .hot-card h3 { color: #fff; margin-bottom: 8px; }
  .hot-card .reply { color: #aaa; font-style: italic; margin-bottom: 10px; font-size: 13px; }
  .hot-card .suggested { background: #0f2010; border-radius: 4px; padding: 10px;
                         color: #7af07a; font-size: 13px; }
  .section-title { font-size: 18px; font-weight: 600; color: #fff; margin-bottom: 16px; }
  .filter-bar { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
  .filter-btn { padding: 4px 12px; border: 1px solid #333; background: #1a1a1a;
                color: #888; border-radius: 4px; cursor: pointer; font-size: 12px;
                text-decoration: none; }
  .filter-btn:hover, .filter-btn.active { background: #333; color: #fff; }
  .event { padding: 8px 0; border-bottom: 1px solid #1f1f1f; font-size: 13px; color: #aaa; }
  .event .time { color: #555; margin-right: 8px; font-size: 11px; }
  .campaign-card { background: #1a1a1a; border: 1px solid #2a2a2a; border-radius: 8px;
                   padding: 16px; margin-bottom: 12px; }
  .timestamp { color: #555; font-size: 11px; }
  h2 { color: #fff; }
</style>
</head>
<body>
<nav class="nav">
  <span class="logo">ERA Outreach</span>
  <a href="/" class="{{ 'active' if page == 'home' else '' }}">Overview</a>
  <a href="/leads" class="{{ 'active' if page == 'leads' else '' }}">Leads</a>
  <a href="/hot" class="{{ 'active' if page == 'hot' else '' }}">Hot Leads</a>
  <a href="/activity" class="{{ 'active' if page == 'activity' else '' }}">Activity</a>
  <a href="/campaigns" class="{{ 'active' if page == 'campaigns' else '' }}">Campaigns</a>
</nav>
<div class="container">
{{ content }}
</div>
</body>
</html>"""


def _load_json(path: str) -> list[dict]:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def _get_stats() -> dict[str, int]:
    scraped = _load_json(SCRAPED_LEADS_FILE)
    enriched = _load_json(ENRICHED_LEADS_FILE)
    queue = _load_json(EMAIL_QUEUE_FILE)
    hot = _load_json(HOT_LEADS_FILE)

    sent = sum(1 for l in queue if l.get("status") in ("sent", "opened", "replied", "booked"))
    opened = sum(1 for l in queue if l.get("status") in ("opened", "replied", "booked"))
    replied = sum(1 for l in queue if l.get("status") in ("replied", "booked"))
    booked = sum(1 for l in queue if l.get("status") == "booked")

    return {
        "scraped": len(scraped),
        "enriched": len(enriched),
        "queued": len(queue),
        "sent": sent,
        "opened": opened,
        "replied": replied,
        "booked": booked,
        "hot": len(hot),
    }


def _render(page: str, content: str) -> str:
    return render_template_string(
        BASE_HTML.replace("{{ content }}", content),
        page=page,
    )


def _status_badge(status: str) -> str:
    s = status.lower()
    return f'<span class="badge badge-{s}">{status}</span>'


@app.route("/")
def home():
    stats = _get_stats()
    stat_items = [
        ("Scraped", stats["scraped"]),
        ("Enriched", stats["enriched"]),
        ("Queued", stats["queued"]),
        ("Sent", stats["sent"]),
        ("Opened", stats["opened"]),
        ("Replied", stats["replied"]),
        ("Booked", stats["booked"]),
        ("Hot Leads", stats["hot"]),
    ]
    stat_html = "".join(
        f'<div class="stat"><div class="num">{v}</div><div class="label">{k}</div></div>'
        for k, v in stat_items
    )

    content = f"""
<h2 style="margin-bottom:16px;">Overview</h2>
<div class="stats">{stat_html}</div>
<p style="color:#555;font-size:12px;">Auto-refreshes every 60 seconds · {datetime.now().strftime("%b %d %Y %H:%M:%S")}</p>
"""
    return _render("home", content)


@app.route("/leads")
def leads():
    from flask import request
    status_filter = request.args.get("status", "all")
    queue = _load_json(EMAIL_QUEUE_FILE)

    statuses = ["all", "queued", "sent", "opened", "replied", "unsubscribed"]
    filter_html = "".join(
        f'<a href="/leads?status={s}" class="filter-btn {"active" if status_filter == s else ""}">{s.capitalize()}</a>'
        for s in statuses
    )

    rows = ""
    for lead in queue:
        if status_filter != "all" and lead.get("status", "").lower() != status_filter:
            continue
        name = lead.get("name", "—")
        city = lead.get("city", "—")
        email = lead.get("contact_email", "—")
        score = lead.get("fit_score", "—")
        status = lead.get("status", "scraped")
        sent_at = lead.get("sent_at", "")[:10] if lead.get("sent_at") else "—"
        opens = lead.get("open_count", 0)
        intent = lead.get("reply_intent", "")

        intent_html = f' <span class="badge badge-{intent}">{intent}</span>' if intent else ""

        rows += f"""<tr>
          <td>{name}</td>
          <td>{city}</td>
          <td style="color:#666;font-size:12px;">{email}</td>
          <td>{score}</td>
          <td>{_status_badge(status)}{intent_html}</td>
          <td class="timestamp">{sent_at}</td>
          <td style="color:#4dc87a;">{opens if opens else "—"}</td>
        </tr>"""

    content = f"""
<div class="section-title">All Leads</div>
<div class="filter-bar">{filter_html}</div>
<table>
  <thead>
    <tr>
      <th>Business</th><th>City</th><th>Email</th>
      <th>Score</th><th>Status</th><th>Sent</th><th>Opens</th>
    </tr>
  </thead>
  <tbody>{rows or '<tr><td colspan="7" style="color:#555;text-align:center;padding:24px;">No leads found</td></tr>'}</tbody>
</table>"""
    return _render("leads", content)


@app.route("/hot")
def hot():
    hot_leads = _load_json(HOT_LEADS_FILE)

    cards = ""
    for lead in reversed(hot_leads):
        name = lead.get("name", "Unknown")
        email = lead.get("contact_email", "")
        body = lead.get("reply_body", "")[:300].replace("\n", " ")
        suggested = lead.get("suggested_response", "No draft available.")
        replied_at = lead.get("replied_at", "")[:16].replace("T", " ") if lead.get("replied_at") else ""

        cards += f"""
<div class="hot-card">
  <h3>{name} <span style="color:#555;font-weight:400;font-size:13px;">· {email}</span></h3>
  <div class="timestamp">{replied_at}</div>
  <div class="reply" style="margin-top:8px;">"{body}…"</div>
  <div style="color:#888;font-size:12px;margin-bottom:6px;">Suggested reply:</div>
  <div class="suggested">{suggested}</div>
</div>"""

    content = f"""
<div class="section-title">Hot Leads ({len(hot_leads)} interested)</div>
{cards or '<p style="color:#555;">No hot leads yet.</p>'}"""
    return _render("hot", content)


@app.route("/activity")
def activity():
    tracking = _load_json(TRACKING_LOG_FILE)
    replies = _load_json(REPLIES_FILE)
    queue = _load_json(EMAIL_QUEUE_FILE)

    events: list[dict] = []

    for e in tracking:
        events.append({
            "time": e.get("opened_at", ""),
            "text": f"📬 Open tracked — lead {e.get('lead_id', '?')} ({e.get('email_type', '')})",
        })

    for r in replies:
        events.append({
            "time": r.get("replied_at", ""),
            "text": f"💬 Reply from {r.get('name', '?')} — intent: {r.get('reply_intent', '?')}",
        })

    for lead in queue:
        if lead.get("sent_at"):
            events.append({
                "time": lead["sent_at"],
                "text": f"✉️  Sent to {lead.get('name', '?')} ({lead.get('contact_email', '?')})",
            })

    events.sort(key=lambda e: e["time"], reverse=True)
    events = events[:100]

    rows = ""
    for e in events:
        t = e["time"][:16].replace("T", " ") if e["time"] else "—"
        rows += f'<div class="event"><span class="time">{t}</span>{e["text"]}</div>'

    content = f"""
<div class="section-title">Recent Activity</div>
{rows or '<p style="color:#555;">No activity yet.</p>'}"""
    return _render("activity", content)


@app.route("/campaigns")
def campaigns():
    try:
        with open("config/campaigns.json", encoding="utf-8") as f:
            data = json.load(f)
        campaign_list = data.get("campaigns", [])
    except Exception:
        campaign_list = []

    queue = _load_json(EMAIL_QUEUE_FILE)

    cards = ""
    for c in campaign_list:
        cid = c.get("id", "")
        name = c.get("name", "")
        active = c.get("active", False)
        limit = c.get("daily_send_limit", 0)
        sent_today = sum(
            1 for l in queue
            if l.get("campaign_id") == cid
            and l.get("sent_at", "")[:10] == datetime.now().strftime("%Y-%m-%d")
        )
        total_sent = sum(1 for l in queue if l.get("campaign_id") == cid and l.get("status") in ("sent", "opened", "replied"))
        status_color = "#4dff4d" if active else "#666"

        cards += f"""
<div class="campaign-card">
  <h3 style="color:{status_color};margin-bottom:8px;">{name}</h3>
  <div style="color:#666;font-size:12px;margin-bottom:8px;">ID: {cid} · Status: {"Active" if active else "Paused"}</div>
  <div>Daily limit: {limit} · Sent today: {sent_today} · Total sent: {total_sent}</div>
</div>"""

    content = f"""
<div class="section-title">Campaigns</div>
{cards or '<p style="color:#555;">No campaigns configured.</p>'}"""
    return _render("campaigns", content)


@app.route("/api/stats")
def api_stats():
    return jsonify(_get_stats())


def run_dashboard() -> None:
    """Start the dashboard server."""
    logger.info("Dashboard starting at http://localhost:%d", DASHBOARD_PORT)
    app.run(host="0.0.0.0", port=DASHBOARD_PORT, debug=False, use_reloader=False)
