"""Global configuration — all tunables live here, never hardcoded elsewhere."""
import os
from dotenv import load_dotenv

load_dotenv()

# ── API keys ──────────────────────────────────────────────────────────────────
GOOGLE_MAPS_API_KEY: str = os.getenv("GOOGLE_MAPS_API_KEY", "")
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")

# ── Gmail / sending ───────────────────────────────────────────────────────────
GMAIL_CLIENT_ID: str = os.getenv("GMAIL_CLIENT_ID", "")
GMAIL_CLIENT_SECRET: str = os.getenv("GMAIL_CLIENT_SECRET", "")
GMAIL_REFRESH_TOKEN: str = os.getenv("GMAIL_REFRESH_TOKEN", "")
SENDER_EMAIL: str = os.getenv("SENDER_EMAIL", "")
SENDER_NAME: str = os.getenv("SENDER_NAME", "")
# Comma-separated list of sending addresses for multi-account rotation
SENDER_EMAILS: list[str] = [
    e.strip() for e in os.getenv("SENDER_EMAILS", SENDER_EMAIL).split(",") if e.strip()
]

# ── Airtable ──────────────────────────────────────────────────────────────────
AIRTABLE_API_KEY: str = os.getenv("AIRTABLE_API_KEY", "")
AIRTABLE_BASE_ID: str = os.getenv("AIRTABLE_BASE_ID", "")
AIRTABLE_TABLE_NAME: str = "Leads"

# ── Tracking server ───────────────────────────────────────────────────────────
TRACKING_BASE_URL: str = os.getenv("TRACKING_BASE_URL", "http://localhost:5001")
TRACKING_PORT: int = int(os.getenv("PORT", "5001"))
DASHBOARD_PORT: int = 5000

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
CREDENTIALS_DIR = os.path.join(BASE_DIR, "credentials")
LOGS_DIR = os.path.join(BASE_DIR, "logs")
CAMPAIGNS_FILE = os.path.join(BASE_DIR, "config", "campaigns.json")

SCRAPED_LEADS_FILE = os.path.join(DATA_DIR, "scraped_leads.json")
ENRICHED_LEADS_FILE = os.path.join(DATA_DIR, "enriched_leads.json")
EMAIL_QUEUE_FILE = os.path.join(DATA_DIR, "email_queue.json")
TRACKING_LOG_FILE = os.path.join(DATA_DIR, "tracking_log.json")
HOT_LEADS_FILE = os.path.join(DATA_DIR, "hot_leads.json")
REPLIES_FILE = os.path.join(DATA_DIR, "replies.json")

TOKEN_FILE = os.path.join(CREDENTIALS_DIR, "token.json")
CREDENTIALS_FILE = os.path.join(CREDENTIALS_DIR, "credentials.json")

# ── Scraper ───────────────────────────────────────────────────────────────────
PLACES_API_TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
PLACES_API_DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"
MIN_GEMINI_SCRAPE_SCORE: int = 6

# ── Enrichment ────────────────────────────────────────────────────────────────
MIN_FIT_SCORE: int = 7
WEBSITE_TIMEOUT: int = 8
WEBSITE_USER_AGENT: str = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)

# ── Sending ───────────────────────────────────────────────────────────────────
SEND_MIN_DELAY_S: int = 45
SEND_MAX_DELAY_S: int = 90
SEND_HOUR_START: int = 8   # Central Time
SEND_HOUR_END: int = 17    # Central Time
SEND_DAYS: list[int] = [0, 1, 2, 3, 4]  # Mon–Fri

# ── Warmup ────────────────────────────────────────────────────────────────────
WARMUP_WEEK1_LIMIT: int = 20
WARMUP_WEEK2_LIMIT: int = 35
WARMUP_WEEK3_LIMIT: int = 50

# ── Retry ────────────────────────────────────────────────────────────────────
RETRY_ATTEMPTS: int = 3
RETRY_BACKOFF_BASE: int = 1  # seconds; doubles each attempt

# ── Logging ───────────────────────────────────────────────────────────────────
LOG_SYSTEM = os.path.join(LOGS_DIR, "system.log")
LOG_ERRORS = os.path.join(LOGS_DIR, "errors.log")
LOG_SENDS = os.path.join(LOGS_DIR, "sends.log")

# ── Claude model ──────────────────────────────────────────────────────────────
CLAUDE_MODEL: str = "claude-sonnet-4-20250514"

# ── Gemini model ──────────────────────────────────────────────────────────────
GEMINI_MODEL: str = "gemini-1.5-flash"

# Ensure runtime directories exist
for _d in (DATA_DIR, CREDENTIALS_DIR, LOGS_DIR):
    os.makedirs(_d, exist_ok=True)
