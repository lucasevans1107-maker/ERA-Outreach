# ERA Lead Intelligence

Full-stack lead intelligence app for Lucas (ERA, DFW) to discover, qualify, research, and outreach to SMB leads.

## Stack
- Frontend: React + Tailwind (Vite)
- Backend: Node.js + Express
- DB: SQLite via better-sqlite3
- APIs: Google Places + Anthropic Claude (`claude-sonnet-4-20250514`)

## Project Structure
- `client/` React app
- `server/` Express API
  - `routes/leads.js`, `routes/qualify.js`, `routes/research.js`, `routes/email.js`
  - `db/database.js`
  - `services/googlePlaces.js`, `services/claude.js`
- `.env` (from `.env.example`)

## Prerequisites
- Node.js 20+
- npm 10+
- Google Cloud billing-enabled project (Places API)
- Anthropic account/API key

## Environment Setup
Create `.env` in repo root:

```env
GOOGLE_PLACES_API_KEY=your_key_here
ANTHROPIC_API_KEY=your_key_here
PORT=3001
```

## How to get API keys
### Google Places API key
1. Go to https://console.cloud.google.com/
2. Create/select a project.
3. Enable **Places API**.
4. Enable billing (Google provides a $200/month free credit).
5. Create Credentials → API key.
6. (Recommended) Restrict key to Places API.

### Anthropic API key
1. Go to https://console.anthropic.com/
2. Create/sign in to your account.
3. Generate an API key.
4. Put it in `.env` as `ANTHROPIC_API_KEY`.

## Run
```bash
npm install
npm install --prefix server
npm install --prefix client
npm run dev
```

- Frontend runs on Vite default (`http://localhost:5173`)
- Backend runs on `http://localhost:3001`

## Features delivered
- Lead Finder (Google Places text search + place details; supports pagination up to 60 internally)
- AI Lead Qualifier endpoint (Claude JSON output)
- Company Research endpoint (Claude JSON output)
- Outreach Email endpoint (Claude JSON output)
- Lead Tracker with SQLite save/list/update/export CSV
- First-run DB seed with 3 saved leads
- Dark-capable responsive layout + sidebar + toasts/loading states

## Notes
- API keys are loaded from `.env`; no hardcoding.
- Claude calls enforce “JSON-only” prompt instructions and are wrapped in try/catch on routes.
