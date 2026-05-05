# ERA Outreach — Lead Management & AI Outreach System

AI-powered lead prospecting, research, and email outreach automation for service businesses.

## Features
- **Prospect Agent** — Scrapes the web for owner-operated service businesses that rely on phone calls and have no visible automation
- **Research Agent** — Uses DuckDuckGo + Claude AI to find CEO/Founder names and emails, with syntax verification
- **Copywriter Agent** — Scrapes lead websites and generates personalized 1-sentence icebreakers
- **Outreach Flow** — Approves leads and schedules emails with a 30/day cap, randomized 9AM–5PM send times
- **Follow-up Monitor** — Automatically flags leads with no reply after 3 days

## Tech Stack
- **Frontend**: Vanilla HTML/CSS/JS with dark glassmorphism UI
- **Backend**: Python Flask
- **AI**: Anthropic Claude API
- **Search**: DuckDuckGo Search
- **Deployment**: Vercel (Serverless Python + Static)

## Local Development

```bash
# Create venv
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your API key

# Run
python server.py
# Open http://127.0.0.1:5050
```

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes | Your Anthropic API key for Claude |
| `GMAIL_ADDRESS` | No | Gmail address for real email sending |
| `GMAIL_APP_PASSWORD` | No | Gmail App Password (16-char) |

## Gmail Setup (Optional)
1. Enable 2-Factor Authentication on your Google Account
2. Go to [App Passwords](https://myaccount.google.com/apppasswords)
3. Generate a password for "Mail"
4. Add `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` to your `.env`

## Deployment

### Vercel
```bash
vercel --prod
```
Set `ANTHROPIC_API_KEY` in your Vercel project environment variables.

## License
MIT
