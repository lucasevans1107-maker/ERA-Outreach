import Database from 'better-sqlite3';
const db = new Database('server/db/leads.db');

db.exec(`
CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  place_id TEXT UNIQUE,
  business_name TEXT NOT NULL,
  address TEXT,
  phone TEXT,
  website TEXT,
  rating REAL,
  industry TEXT,
  submarket TEXT,
  era_fit_score INTEGER,
  verdict TEXT,
  status TEXT DEFAULT 'New',
  notes TEXT DEFAULT '',
  date_added TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS clients (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  industry TEXT,
  phone TEXT,
  email TEXT,
  location TEXT,
  status TEXT DEFAULT 'Active',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS activities (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER,
  type TEXT,
  description TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS onboarding_tasks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER,
  task_name TEXT NOT NULL,
  status TEXT DEFAULT 'Pending',
  due_date TEXT,
  completed_at TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS support_issues (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER,
  title TEXT NOT NULL,
  description TEXT,
  priority TEXT DEFAULT 'Medium',
  status TEXT DEFAULT 'Open',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS client_reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  client_id INTEGER NOT NULL,
  period_label TEXT,
  period_start TEXT,
  period_end TEXT,
  calls_answered INTEGER DEFAULT 0,
  missed_calls_recovered INTEGER DEFAULT 0,
  leads_captured INTEGER DEFAULT 0,
  qualified_leads INTEGER DEFAULT 0,
  appointments_booked INTEGER DEFAULT 0,
  bad_leads_filtered INTEGER DEFAULT 0,
  after_hours_calls INTEGER DEFAULT 0,
  estimated_revenue_protected REAL DEFAULT 0,
  notes TEXT DEFAULT '',
  status TEXT DEFAULT 'Draft',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS sop_documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  category TEXT,
  slug TEXT UNIQUE,
  content TEXT,
  version TEXT DEFAULT '1.0',
  status TEXT DEFAULT 'Active',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
`);

// ── Seed leads ──────────────────────────────────────────────────────────────
const leadCount = db.prepare('SELECT COUNT(*) as c FROM leads').get().c;
if (leadCount === 0) {
  const seed = db.prepare(`INSERT INTO leads
  (place_id,business_name,address,phone,website,rating,industry,submarket,era_fit_score,verdict,status,notes)
  VALUES (@place_id,@business_name,@address,@phone,@website,@rating,@industry,@submarket,@era_fit_score,@verdict,@status,@notes)`);
  [
    { place_id:'seed1', business_name:'Plano Precision HVAC', address:'Plano, TX', phone:'(972) 555-0101', website:'https://example.com', rating:4.3, industry:'HVAC', submarket:'Plano', era_fit_score:84, verdict:'Hot', status:'New', notes:'Missed call complaints in reviews' },
    { place_id:'seed2', business_name:'Frisco Family Dental', address:'Frisco, TX', phone:'(214) 555-0188', website:'https://example.org', rating:4.0, industry:'Dental', submarket:'Frisco', era_fit_score:69, verdict:'Warm', status:'Contacted', notes:'' },
    { place_id:'seed3', business_name:'Arlington Auto Clinic', address:'Arlington, TX', phone:'(817) 555-0137', website:'', rating:3.8, industry:'Auto Repair', submarket:'Arlington', era_fit_score:58, verdict:'Warm', status:'Replied', notes:'Owner asked for demo' }
  ].forEach((x) => seed.run(x));
}

// ── Seed clients ─────────────────────────────────────────────────────────────
const clientCount = db.prepare('SELECT COUNT(*) as c FROM clients').get().c;
if (clientCount === 0) {
  const seedClient = db.prepare(`INSERT INTO clients (name,industry,phone,email,location,status) VALUES (@name,@industry,@phone,@email,@location,@status)`);
  [
    { name:'Plano Precision HVAC', industry:'HVAC', phone:'(972) 555-0101', email:'owner@planohvac.com', location:'Plano, TX', status:'Active' },
    { name:'Frisco Family Dental', industry:'Dental', phone:'(214) 555-0188', email:'office@friscofamilydental.com', location:'Frisco, TX', status:'Active' },
    { name:'Arlington Auto Clinic', industry:'Auto Repair', phone:'(817) 555-0137', email:'info@arlingtonauto.com', location:'Arlington, TX', status:'Active' }
  ].forEach((x) => seedClient.run(x));

  // ── Seed client_reports ──────────────────────────────────────────────────
  const seedReport = db.prepare(`INSERT INTO client_reports
    (client_id,period_label,period_start,period_end,calls_answered,missed_calls_recovered,leads_captured,qualified_leads,appointments_booked,bad_leads_filtered,after_hours_calls,estimated_revenue_protected,notes,status)
    VALUES (@client_id,@period_label,@period_start,@period_end,@calls_answered,@missed_calls_recovered,@leads_captured,@qualified_leads,@appointments_booked,@bad_leads_filtered,@after_hours_calls,@estimated_revenue_protected,@notes,@status)`);

  const clients = db.prepare('SELECT id FROM clients ORDER BY id').all();
  const [c1, c2, c3] = clients;

  [
    { client_id:c1.id, period_label:'Week of Apr 28 – May 4', period_start:'2025-04-28', period_end:'2025-05-04', calls_answered:47, missed_calls_recovered:12, leads_captured:19, qualified_leads:11, appointments_booked:8, bad_leads_filtered:8, after_hours_calls:14, estimated_revenue_protected:4800, notes:'Strong after-hours volume. Follow up on 3 warm leads from Thursday.', status:'Final' },
    { client_id:c2.id, period_label:'Week of Apr 28 – May 4', period_start:'2025-04-28', period_end:'2025-05-04', calls_answered:31, missed_calls_recovered:7, leads_captured:13, qualified_leads:9, appointments_booked:6, bad_leads_filtered:4, after_hours_calls:9, estimated_revenue_protected:3200, notes:'High qualification rate this week. Consider upsell for night coverage.', status:'Final' },
    { client_id:c3.id, period_label:'Week of Apr 28 – May 4', period_start:'2025-04-28', period_end:'2025-05-04', calls_answered:22, missed_calls_recovered:5, leads_captured:9, qualified_leads:5, appointments_booked:3, bad_leads_filtered:4, after_hours_calls:6, estimated_revenue_protected:1800, notes:'Below average booking rate. Recommend script review.', status:'Final' }
  ].forEach((x) => seedReport.run(x));
}

// ── Seed sop_documents ────────────────────────────────────────────────────────
const sopCount = db.prepare('SELECT COUNT(*) as c FROM sop_documents').get().c;
if (sopCount === 0) {
  const seedSop = db.prepare(`INSERT INTO sop_documents (title,category,slug,content,version,status) VALUES (@title,@category,@slug,@content,@version,@status)`);
  [
    {
      title: 'Cold Calling SOP',
      category: 'Outreach',
      slug: 'cold-calling',
      version: '1.0',
      status: 'Active',
      content: `# Cold Calling SOP

## Objective
Systematically call qualified leads to introduce ERA's AI phone answering service and book discovery calls.

## Pre-Call Checklist
- Review lead profile (business name, industry, location, ERA fit score)
- Check CRM for any prior contact history
- Have discovery call calendar link ready

## Call Script Outline
1. Introduction: "Hi, is this [Owner Name]? My name is [Your Name] from ERA..."
2. Hook: "We work with [industry] businesses in the DFW area to make sure they never miss a customer call..."
3. Pain point: "A lot of owners we talk to say they're losing jobs because calls go to voicemail..."
4. Ask: "Would it be worth 15 minutes to see how it works?"

## Objection Handling
- "We're too busy": "That's exactly why this helps — it works while you're on the job."
- "We already have someone": "Great — this just backs them up after hours and on busy days."
- "Not interested": Thank them, log as Cold, do not call again for 30 days.

## Post-Call Actions
- Log call outcome in CRM (Answered / Voicemail / Not Interested / Booked)
- If booked: send calendar invite immediately
- If voicemail: schedule follow-up SMS within 2 hours`
    },
    {
      title: 'Lead Scraping SOP',
      category: 'Outreach',
      slug: 'lead-scraping',
      version: '1.0',
      status: 'Active',
      content: `# Lead Scraping SOP

## Objective
Source qualified service business leads in the DFW area using the ERA Lead Intelligence tool.

## Step-by-Step Process
1. Open the ERA dashboard → Find Leads tab
2. Enter target industry (e.g., HVAC, Plumbing, Dental)
3. Enter submarket (e.g., Plano, Frisco, McKinney)
4. Set limit to 20
5. Click Find and review results
6. Save leads with rating ≥ 4.0 and 20+ reviews
7. Export to CSV for batch qualification

## Quality Filters
- Minimum Google rating: 3.8
- Minimum review count: 15
- Must have phone number listed
- Prefer owner-operated (check website for single-location indicators)

## Volume Targets
- 50 new leads scraped per week per submarket
- Rotate submarkets weekly to avoid overlap`
    },
    {
      title: 'Lead Scoring SOP',
      category: 'Lead Management',
      slug: 'lead-scoring',
      version: '1.0',
      status: 'Active',
      content: `# Lead Scoring SOP

## Objective
Consistently score leads so the best prospects get contacted first.

## Scoring Criteria (100 pts total)
| Factor | Max Points |
|--------|-----------|
| Google rating ≥ 4.2 | 20 |
| Review count ≥ 50 | 20 |
| Single location (owner-op) | 25 |
| Mentions missed calls in reviews | 20 |
| Has website (credibility) | 15 |

## Score Thresholds
- 80–100: Hot — contact within 24 hours
- 60–79: Warm — contact within 3 days
- Below 60: Cold — batch for later

## Process
1. Run the Qualify tab in ERA dashboard for AI scoring
2. Review criteria breakdown
3. Update lead status in CRM accordingly`
    },
    {
      title: 'CRM Entry SOP',
      category: 'Lead Management',
      slug: 'crm-entry',
      version: '1.0',
      status: 'Active',
      content: `# CRM Entry SOP

## Objective
Keep the CRM accurate and up-to-date so nothing falls through the cracks.

## Required Fields on Entry
- Business name
- Owner/contact name (if known)
- Phone number
- Industry + submarket
- ERA fit score
- Source (scraped / referral / inbound)
- First contact date

## Status Workflow
New → Contacted → Responded → Demo Scheduled → Client → Cold / Lost

## Update Rules
- Log every touchpoint within 2 hours of contact
- Update status same day as status change
- Add notes for any objections raised
- Tag leads that requested follow-up with specific date`
    },
    {
      title: 'Discovery Call SOP',
      category: 'Sales',
      slug: 'discovery-call',
      version: '1.0',
      status: 'Active',
      content: `# Discovery Call SOP

## Objective
Understand the prospect's pain points and determine if ERA is the right fit.

## Duration
15–20 minutes

## Agenda
1. (2 min) Intro + agenda framing
2. (5 min) Learn about their business — volume, team size, busy seasons
3. (5 min) Pain discovery — missed calls, after-hours, overflow
4. (3 min) ERA overview — how it works, what it does
5. (3 min) Next steps — schedule demo or send info

## Key Questions
- "How many calls do you get in a typical day?"
- "What happens when your team is on a job and the phone rings?"
- "Have you ever lost a job because you couldn't answer in time?"
- "Do you get calls after 5pm or on weekends?"

## Qualification Criteria
- Pain: Must acknowledge missed calls or after-hours gap
- Authority: Speaking to owner or decision maker
- Budget: Service businesses doing $30k+/month typically qualify
- Timeline: Willing to start within 30 days`
    },
    {
      title: 'Demo Setup SOP',
      category: 'Sales',
      slug: 'demo-setup',
      version: '1.0',
      status: 'Active',
      content: `# Demo Setup SOP

## Objective
Run a compelling live demo of ERA's AI phone agent for qualified prospects.

## Pre-Demo Checklist
- [ ] VAPI/Retell demo agent configured with prospect's business name
- [ ] Test call placed and verified working
- [ ] Calendar link ready for post-demo booking
- [ ] Screen share setup (Loom or Zoom)

## Demo Flow (20 min)
1. (2 min) Set the stage — "Let me show you exactly what your customers will hear"
2. (8 min) Live call demo — call the ERA demo number, show the AI handling a lead
3. (5 min) Dashboard walkthrough — show reporting, lead capture, call logs
4. (5 min) Close — "Does this solve the problem we talked about? Ready to get started?"

## Objections During Demo
- "It sounds robotic": Show the natural voice settings, offer to customize greeting
- "My customers won't like it": "Most callers can't tell — here's what they actually say..."
- "What's the cost?": Defer to pricing page, focus on revenue recovered`
    },
    {
      title: 'Client Onboarding SOP',
      category: 'Operations',
      slug: 'client-onboarding',
      version: '1.0',
      status: 'Active',
      content: `# Client Onboarding SOP

## Objective
Get new clients live on ERA within 5 business days of signing.

## Onboarding Checklist
- [ ] Signed agreement received
- [ ] Onboarding call scheduled (within 24h)
- [ ] Business info collected (name, phone, hours, services)
- [ ] VAPI/Retell agent configured
- [ ] Call forwarding set up on client's phone
- [ ] Calendar integration connected
- [ ] SMS notifications set up
- [ ] Test call completed with client
- [ ] Go-live confirmed
- [ ] Welcome email sent with support contact

## Day 1–2: Setup
Configure agent, collect script preferences, set up forwarding.

## Day 3–4: Testing
Run 5+ test scenarios with client. Confirm all edge cases handled.

## Day 5: Launch
Go live. Monitor first 48 hours closely. Check in daily for first week.`
    },
    {
      title: 'VAPI/Retell Setup SOP',
      category: 'Tech Setup',
      slug: 'vapi-retell-setup',
      version: '1.0',
      status: 'Active',
      content: `# VAPI/Retell Setup SOP

## Objective
Configure a working AI phone agent for a new ERA client using VAPI or Retell.

## Platform Selection
- Use VAPI for clients needing custom function calling (CRM integrations)
- Use Retell for simpler setups with faster deployment

## Setup Steps

### VAPI
1. Create new assistant in VAPI dashboard
2. Set system prompt with client business context
3. Configure voice (ElevenLabs recommended)
4. Add tools: appointment booking, lead capture, CRM webhook
5. Assign phone number (purchase or port)
6. Test with inbound call

### Retell
1. Create agent in Retell dashboard
2. Set LLM prompt with client info
3. Select voice model
4. Configure phone number
5. Set webhook for lead notifications
6. Run test calls

## Quality Checklist
- [ ] Agent introduces itself correctly
- [ ] Handles "I want to schedule" flow
- [ ] Handles "just a question" flow
- [ ] Graceful fallback for unknown requests
- [ ] Lead capture fields populated after test call`
    },
    {
      title: 'n8n Workflow Setup SOP',
      category: 'Tech Setup',
      slug: 'n8n-workflow-setup',
      version: '1.0',
      status: 'Active',
      content: `# n8n Workflow Setup SOP

## Objective
Automate lead handoff, notifications, and CRM updates using n8n.

## Common Workflows to Build

### 1. Inbound Call → CRM Lead
Trigger: VAPI/Retell webhook → n8n
Steps: Parse call data → Check CRM for duplicate → Create/update lead → Notify team via Slack/SMS

### 2. Appointment Booked → Confirmation
Trigger: Calendar event created
Steps: Send confirmation SMS to customer → Log activity in CRM → Alert client owner

### 3. Weekly Report Generation
Trigger: Every Monday 8am CT
Steps: Pull prior week call data → Format report → Email to client

## n8n Setup Checklist
- [ ] n8n instance running (self-hosted or cloud)
- [ ] Credentials configured: CRM API, Twilio/SMS, Slack
- [ ] Webhook URL added to VAPI/Retell
- [ ] Workflow activated and tested
- [ ] Error notification workflow set up`
    },
    {
      title: 'Calendar Connection SOP',
      category: 'Tech Setup',
      slug: 'calendar-connection',
      version: '1.0',
      status: 'Active',
      content: `# Calendar Connection SOP

## Objective
Connect client's calendar to ERA's booking system so AI can book appointments in real time.

## Supported Platforms
- Google Calendar (preferred)
- Calendly
- Cal.com
- Acuity Scheduling

## Google Calendar Setup
1. Have client share calendar with ERA service account (or OAuth connect)
2. Configure availability windows in booking tool
3. Set buffer times (15 min before/after)
4. Test booking flow end-to-end

## Calendly / Cal.com Setup
1. Client provides embed link or API key
2. Configure in VAPI tool or n8n step
3. Test with a dummy appointment
4. Confirm confirmation email goes to client

## Checklist
- [ ] Calendar connected and accessible
- [ ] Availability hours correct
- [ ] Time zone set correctly (CT for DFW clients)
- [ ] Test appointment created and confirmed
- [ ] Test appointment deleted after verification`
    },
    {
      title: 'SMS Setup SOP',
      category: 'Tech Setup',
      slug: 'sms-setup',
      version: '1.0',
      status: 'Active',
      content: `# SMS Setup SOP

## Objective
Enable SMS notifications for clients and automated follow-ups for captured leads.

## Platforms
- Twilio (primary)
- OpenPhone (for client-facing numbers)

## Setup Steps

### Twilio
1. Purchase local DFW number for client
2. Configure messaging service
3. Add n8n webhook for inbound SMS handling
4. Set up outbound templates: appointment confirmation, missed call alert, lead notification

### Client Notification Flow
- New lead captured → SMS to client owner within 60 seconds
- After-hours call handled → SMS summary sent at 8am next day
- Appointment booked → SMS to client + customer confirmation

## Compliance Checklist
- [ ] Opt-in language included in all outbound SMS
- [ ] STOP keyword handled (auto-unsubscribe)
- [ ] A2P 10DLC registration completed for Twilio
- [ ] Test message sent and received`
    },
    {
      title: 'Testing SOP',
      category: 'Tech Setup',
      slug: 'testing',
      version: '1.0',
      status: 'Active',
      content: `# Testing SOP

## Objective
Validate every ERA setup before go-live to prevent client-facing failures.

## Testing Scenarios (run all before launch)

### Scenario 1: New Lead Call
Call the ERA number as a potential customer. Verify:
- Agent greets correctly with business name
- Collects name, phone, reason for call
- Offers appointment or callback
- Lead appears in CRM within 2 minutes

### Scenario 2: After-Hours Call
Call outside business hours. Verify:
- Agent acknowledges after-hours correctly
- Captures lead info
- Sends notification to client

### Scenario 3: Appointment Booking
Request to schedule. Verify:
- Agent checks availability
- Books appointment
- Sends confirmation

### Scenario 4: Bad Lead / Non-Fit
Call with irrelevant request (wrong industry, prank). Verify:
- Agent handles gracefully
- Does not book/capture
- Logs as filtered

## Sign-Off
All 4 scenarios must pass before client goes live. Document results with timestamps.`
    },
    {
      title: 'Launch SOP',
      category: 'Operations',
      slug: 'launch',
      version: '1.0',
      status: 'Active',
      content: `# Launch SOP

## Objective
Smoothly transition a client from setup to live operations.

## Pre-Launch (Day Before)
- [ ] All testing scenarios passed
- [ ] Client briefed on what to expect
- [ ] Forwarding confirmed active
- [ ] Team notified of new client going live
- [ ] First 48-hour monitoring assigned

## Launch Day
1. Confirm forwarding is live (make a test call)
2. Notify client: "You're live! Here's what to watch for..."
3. Monitor first 5 real calls in dashboard
4. Address any edge cases immediately

## Post-Launch (First Week)
- Daily check-in with client for 5 days
- Review call logs each morning
- Flag any mishandled calls and tune agent
- Send end-of-week summary report

## Success Criteria
- 0 missed critical calls in first 48 hours
- Client confirms AI is handling calls correctly
- At least 1 lead captured or appointment booked`
    },
    {
      title: 'Weekly Reporting SOP',
      category: 'Operations',
      slug: 'weekly-reporting',
      version: '1.0',
      status: 'Active',
      content: `# Weekly Reporting SOP

## Objective
Deliver a clear, consistent weekly performance summary to every active client.

## Schedule
Every Monday by 10am CT for the prior week (Mon–Sun).

## Data to Pull
From the ERA dashboard → Client Reports tab:
- Calls answered
- Missed calls recovered
- Leads captured
- Qualified leads
- Appointments booked
- Bad leads filtered
- After-hours calls
- Estimated revenue protected

## Report Format
Use the "Generate Weekly Report" button in the Client Reports tab to auto-generate:

> "This week, ERA answered X calls, captured Y leads, booked Z appointments, and recovered A missed calls for [Client Name]. The biggest opportunity was [insight]."

## Delivery
1. Copy generated summary
2. Add any manual notes (edge cases, notable calls)
3. Send via email to client contact
4. Log report as Final in dashboard

## Escalation
If calls_answered < 10 or appointments_booked = 0, flag for account manager review before sending.`
    },
    {
      title: 'Client Support SOP',
      category: 'Operations',
      slug: 'client-support',
      version: '1.0',
      status: 'Active',
      content: `# Client Support SOP

## Objective
Resolve client issues quickly and maintain a high satisfaction rate.

## Support Channels
- Primary: Email (support@era-ai.com)
- Urgent: Text/call account manager directly
- Dashboard: Support issues logged via internal tool

## Response Time SLAs
| Priority | First Response | Resolution |
|----------|---------------|------------|
| High | 1 hour | 4 hours |
| Medium | 4 hours | 24 hours |
| Low | 24 hours | 72 hours |

## Common Issues + Resolutions
- **Agent not answering**: Check call forwarding, verify phone number active
- **Wrong business name in greeting**: Update VAPI/Retell system prompt
- **Leads not appearing in CRM**: Check n8n webhook, verify CRM API key
- **Client wants to change hours**: Update agent availability in platform

## Escalation Path
Support rep → Account manager → Technical lead → CEO

## Post-Resolution
- Log resolution notes in CRM support issue
- Ask client for feedback
- If bug found: create internal ticket, share ETA`
    }
  ].forEach((x) => seedSop.run(x));
}

export default db;
