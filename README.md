# ERA Outreach — Autonomous Lead Generation System
*Built by ERA Solutions*

---

## What This Is

ERA Outreach is a self-running outreach engine that targets dental clinics
in the Dallas-Fort Worth area. It scrapes leads from Google Maps, enriches
them with AI, writes personalized cold emails, sends them via Gmail with
open tracking, detects replies, and logs everything to Airtable —
automatically, around the clock.

No human in the loop until a prospect replies.

---

## How It Works
Google Maps → Enrich + Score → Write Email → Send + Track → Detect Reply → Airtable

Every 6 hours: new leads are scraped and enriched
Every hour: queued emails go out, Airtable syncs
Every 15 minutes: inbox checked for replies and opens

---

## Prerequisites

Before running anything, you need accounts and API keys for:

| Service | What It's Used For | Where To Get It |
|---|---|---|
| Google Cloud | Maps scraping + Gmail sending | console.cloud.google.com |
| Google Gemini | Lead scoring + enrichment | aistudio.google.com |
| Anthropic | Email writing + reply classification | console.anthropic.com |
| Airtable | Lead database and logging | airtable.com |
| Railway (optional) | Hosting the tracking server | railway.app |

---

## Setup — Step by Step

### 1. Clone the repo

```bash
git clone https://github.com/[your-username]/ERA-Outreach.git
cd ERA-Outreach
```

### 2. Create a virtual environment

```bash
python -m venv venv
source venv/bin/activate        # Mac/Linux
venv\Scripts\activate           # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up your environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in every value:

```
GOOGLE_MAPS_API_KEY=        # From Google Cloud Console
GEMINI_API_KEY=             # From Google AI Studio
ANTHROPIC_API_KEY=          # From Anthropic Console
GMAIL_CLIENT_ID=            # From Google Cloud OAuth credentials
GMAIL_CLIENT_SECRET=        # From Google Cloud OAuth credentials
GMAIL_REFRESH_TOKEN=        # Generated during Gmail auth step below
SENDER_EMAIL=               # The Gmail address you're sending from
SENDER_NAME=                # Your first name
AIRTABLE_API_KEY=           # From airtable.com/account
AIRTABLE_BASE_ID=           # From your Airtable base URL (appXXXXXXXX)
TRACKING_BASE_URL=          # http://localhost:5001 or your Railway URL
PORT=5001
```

---

### 5. Google Cloud Setup

1. Go to console.cloud.google.com and create a new project called
   `ERA-Outreach`

2. Enable these two APIs:
   - Places API (for Google Maps scraping)
   - Gmail API (for sending emails)

3. Create an API key:
   - Go to Credentials → Create Credentials → API Key
   - Restrict it to Places API only
   - Copy it to `GOOGLE_MAPS_API_KEY` in your `.env`

4. Create OAuth 2.0 credentials:
   - Go to Credentials → Create Credentials → OAuth Client ID
   - Application type: Desktop App
   - Download the `credentials.json` file
   - Move it to `credentials/credentials.json`

---

### 6. Gmail Authentication

Run the auth flow once to generate your refresh token:

```bash
python run.py --auth-gmail
```

This opens a browser window. Sign in with your sending Gmail account and
grant permissions. Your `credentials/token.json` is saved automatically
and `GMAIL_REFRESH_TOKEN` is printed to the console — copy it to your
`.env`.

**Important:** Use a real Gmail account, not a Google Workspace free tier.
For best deliverability, use an account at least 3 months old with some
send history.

---

### 7. Airtable Setup

1. Go to airtable.com and create a new base called `ERA Outreach`
2. Create one table inside it called `Leads` — leave it empty, the
   system creates all fields on first run
3. Copy your Base ID from the URL:
   `https://airtable.com/appXXXXXXXX/...` → `appXXXXXXXX`
4. Go to airtable.com/account → API section → generate a personal
   access token with `data.records:read` and `data.records:write` scopes
5. Paste both into your `.env`

---

### 8. Tracking Server (Optional but Recommended)

The tracking server logs email opens via a pixel. For it to work, it
needs a public URL — localhost only works if the recipient is on your
machine.

**Easiest option — Railway.app (free):**

```bash
npm install -g @railway/cli
railway login
railway init
railway up
```

Copy the generated URL (e.g. `https://era-outreach.up.railway.app`) and
set it as `TRACKING_BASE_URL` in your `.env`.

If you skip this step, email sends still work — you just won't see open
tracking data.

---

## Running the System

### Test everything first (no emails sent)

```bash
python run.py --dry-run
```

This runs the full pipeline — scraping, enriching, writing emails — but
nothing gets sent and nothing gets written to Airtable. Review the output
in `/data` before going live.

### Run individual steps manually

```bash
python run.py --step scrape     # Find new leads
python run.py --step enrich     # Enrich scraped leads
python run.py --step email      # Write emails for qualified leads
python run.py --step send       # Send queued emails
python run.py --step replies    # Check inbox for replies
python run.py --step sync       # Sync everything to Airtable
```

### Check current queue status

```bash
python run.py --status
```

Prints: leads scraped, enriched, queued, sent, opened, replied, booked.

### Start the full automated scheduler

```bash
python run.py --start
```

This starts everything. The system now runs on its own:
- Every 6 hours: scrape + enrich + write
- Every hour: send + sync
- Every 15 minutes: replies + opens

Leave this running. Use a tool like `screen` or `pm2` to keep it alive
if you close your terminal:

```bash
# With screen
screen -S era
python run.py --start
# Press Ctrl+A then D to detach

# With pm2
pm2 start run.py --name era-outreach --interpreter python3
pm2 save
```

---

## Dashboard

While the system is running, open your browser to:
http://localhost:5000

You'll see:
- Live metrics: scraped, sent, opened, replied, booked
- `/leads` — full lead table with status filters
- `/hot` — interested replies with suggested response drafts
- `/activity` — real-time event log
- `/campaigns` — campaign status and daily send counts

Refreshes automatically every 60 seconds.

---

## Managing Campaigns

Campaigns are defined in `config/campaigns.json`. The system picks up
any campaign with `"active": true` automatically.

**To pause a campaign:**
Set `"active": false` — no new leads will be scraped or emailed.

**To add a new location:**
Add a city string to the `"locations"` array. New leads from that city
will be scraped on the next scheduled run.

**To adjust daily send volume:**
Change `"daily_send_limit"`. Never exceed 50/day on a single Gmail account
without a proper warmup period — see the warmup schedule below.

---

## Gmail Warmup Schedule

The system enforces this automatically via `warmup_manager.py`:

| Week | Daily Send Limit |
|---|---|
| Week 1 | 20 emails/day |
| Week 2 | 35 emails/day |
| Week 3+ | 50 emails/day |

Do not override this. Sending too many emails too fast on a new account
triggers Gmail spam filters and can get your account flagged. Let the
warmup run its course before scaling.

---

## Data Files

All data lives in `/data` — gitignored, never committed.

| File | What's In It |
|---|---|
| `scraped_leads.json` | Raw leads from Google Maps |
| `enriched_leads.json` | Leads with website + review + AI data |
| `email_queue.json` | Leads with generated emails ready to send |
| `tracking_log.json` | Email open events with timestamps |
| `hot_leads.json` | Interested replies with suggested responses |
| `replies.json` | All detected replies with intent classification |

---

## Logs

All logs live in `/logs` — gitignored.

| File | What's In It |
|---|---|
| `system.log` | Everything |
| `errors.log` | Errors only |
| `sends.log` | Send, open, and reply events |

---

## Folder Structure

```
ERA-Outreach/
├── config/
│   ├── settings.py          # Rate limits, thresholds, global config
│   └── campaigns.json       # Active campaign definitions
├── scraper/
│   ├── maps_scraper.py      # Google Maps Places API scraper
│   └── deduplicator.py      # Cross-campaign deduplication
├── enrichment/
│   ├── enricher.py          # Orchestrates enrichment pipeline
│   ├── website_scraper.py   # Scrapes practice websites
│   ├── review_analyzer.py   # Pulls and analyzes Google reviews
│   └── ai_scorer.py         # Gemini fit scoring and pain point generation
├── email/
│   ├── email_writer.py      # Claude-powered email generation
│   └── templates/
│       └── samples.txt      # ERA voice and tone samples
├── sender/
│   ├── gmail_sender.py      # Gmail API sending with thread management
│   ├── warmup_manager.py    # Daily send limits and warmup ramp
│   └── tracking_server.py   # Flask pixel tracking server
├── detection/
│   ├── reply_detector.py    # Gmail inbox polling for replies
│   └── intent_classifier.py # Claude reply intent classification
├── airtable/
│   ├── airtable_sync.py     # Upsert sync to Airtable
│   └── schema.py            # Field name constants
├── dashboard/
│   └── app.py               # Flask dashboard at localhost:5000
├── scheduler/
│   └── cron.py              # APScheduler job definitions
├── data/                    # Gitignored — all lead state
├── credentials/             # Gitignored — OAuth tokens
├── logs/                    # Gitignored — system logs
├── .env.example             # Environment variable template
├── requirements.txt         # Pinned dependencies
├── run.py                   # Single entrypoint
└── README.md
```

---

## Troubleshooting

**Emails going to spam**
- Check that TRACKING_BASE_URL is a real public domain, not localhost
- Make sure you completed the Gmail warmup — do not skip Week 1
- Review sends.log for any bounce or rejection codes

**Google Maps returning no results**
- Verify your API key has Places API enabled in Google Cloud Console
- Check that billing is enabled on your Google Cloud project
- Try running `--step scrape` manually and check logs/errors.log

**Airtable sync failing**
- Confirm your personal access token has both read and write scopes
- Verify the Base ID starts with `app` and matches your base URL exactly
- Make sure the table is named exactly `Leads` (case sensitive)

**Reply detector not finding replies**
- Re-run `--auth-gmail` to refresh your OAuth token
- Check that your Gmail account has IMAP enabled in Gmail Settings

**Tracking pixels not logging opens**
- Confirm TRACKING_BASE_URL is publicly accessible
- Test it: curl https://your-url.railway.app/health
- Some email clients block tracking pixels by default — this is normal

---

## Important Notes

- This system sends cold emails. Make sure you comply with CAN-SPAM:
  include your business name, make unsubscribe easy, honor opt-outs
  immediately. The system marks unsubscribes automatically.
- Never commit `.env`, `/data`, `/credentials`, or `/logs` to GitHub.
  They are gitignored by default — keep it that way.
- The system is built for one Gmail sending account to start. If you
  want to scale beyond 50 emails/day, add additional accounts to
  SENDER_EMAILS as a comma-separated list.

---

## Built By

ERA Solutions — AI Systems for Growing Businesses
