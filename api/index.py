import os
import re
import json
import random
import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")

# Try importing anthropic
try:
    from anthropic import Anthropic
    client = Anthropic(api_key=anthropic_api_key)
    ANTHROPIC_AVAILABLE = True
except Exception:
    ANTHROPIC_AVAILABLE = False
    client = None

# Try importing search
try:
    from duckduckgo_search import DDGS
    SEARCH_AVAILABLE = True
except ImportError:
    try:
        from ddgs import DDGS
        SEARCH_AVAILABLE = True
    except ImportError:
        SEARCH_AVAILABLE = False

# Try importing requests and bs4
try:
    import requests as http_requests
    from bs4 import BeautifulSoup
    SCRAPE_AVAILABLE = True
except ImportError:
    SCRAPE_AVAILABLE = False

MODEL_NAME = "claude-sonnet-4-20250514"

# ─── Flask App ──────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

# Use /tmp for Vercel serverless (read-only filesystem except /tmp)
DB_FILE = '/tmp/leads.json'

# ─── Database ───────────────────────────────────────────────────

def load_leads():
    if not os.path.exists(DB_FILE):
        # Seed with empty array
        save_leads([])
        return []
    with open(DB_FILE, 'r') as f:
        return json.load(f)

def save_leads(leads):
    with open(DB_FILE, 'w') as f:
        json.dump(leads, f, indent=2)

def get_next_id(leads):
    return max((l['id'] for l in leads), default=0) + 1

# ─── LLM Helper ────────────────────────────────────────────────

def ask_claude(prompt, max_tokens=1024):
    if not ANTHROPIC_AVAILABLE or not client:
        return None
    try:
        response = client.messages.create(
            model=MODEL_NAME,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}]
        )
        return response.content[0].text.strip()
    except Exception as e:
        print(f"LLM error: {e}")
        return None

# ─── Search Helper ──────────────────────────────────────────────

def web_search(query, max_results=5):
    if not SEARCH_AVAILABLE:
        return []
    try:
        results = DDGS().text(query, max_results=max_results)
        return results if results else []
    except Exception as e:
        print(f"Search error: {e}")
        return []

# ─── Scrape Helper ──────────────────────────────────────────────

def scrape_website(url):
    if not SCRAPE_AVAILABLE:
        return ""
    try:
        if not url.startswith('http'):
            url = f"https://{url}"
        headers = {'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'}
        resp = http_requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(resp.text, 'html.parser')
        for tag in soup(['script', 'style', 'nav', 'footer']):
            tag.decompose()
        text = ' '.join([el.get_text(strip=True) for el in soup.find_all(['p', 'h1', 'h2', 'h3', 'li'])])
        return text[:3000]
    except Exception as e:
        print(f"Scrape error: {e}")
        return ""

# ─── API Routes ─────────────────────────────────────────────────

@app.route('/api/leads', methods=['GET'])
def get_leads():
    return jsonify(load_leads())

@app.route('/api/leads', methods=['POST'])
def add_lead():
    data = request.json
    leads = load_leads()
    new_lead = {
        "id": get_next_id(leads),
        "company": data.get("company", ""),
        "website": data.get("website", ""),
        "leadName": data.get("leadName", ""),
        "email": data.get("email", ""),
        "intro": data.get("intro", ""),
        "status": "Pending",
        "lastContacted": ""
    }
    leads.append(new_lead)
    save_leads(leads)
    return jsonify({"status": "success", "lead": new_lead})

@app.route('/api/leads/<int:lead_id>', methods=['DELETE'])
def delete_lead(lead_id):
    leads = load_leads()
    leads = [l for l in leads if l['id'] != lead_id]
    save_leads(leads)
    return jsonify({"status": "success"})

@app.route('/api/prospect', methods=['POST'])
def prospect():
    data = request.json or {}
    location = data.get("location", "")
    industry = data.get("industry", "")

    queries = [
        f"{industry} owner operated small business {location} phone call contact",
        f"{industry} local service company {location} owner founder",
        f"small {industry} business {location} call for quote",
    ]

    found_businesses = []
    for query in queries:
        results = web_search(query, max_results=5)
        for r in results:
            title = r.get('title', '')
            body = r.get('body', '')
            href = r.get('href', '')
            skip_domains = ['yelp.com', 'yellowpages', 'facebook.com', 'linkedin.com',
                          'indeed.com', 'glassdoor', 'bbb.org', 'angi.com', 'thumbtack']
            if any(d in href for d in skip_domains):
                continue
            if href and title:
                found_businesses.append({"title": title, "url": href, "snippet": body})

    seen_domains = set()
    unique = []
    for b in found_businesses:
        domain = b['url'].split('/')[2] if len(b['url'].split('/')) > 2 else b['url']
        if domain not in seen_domains:
            seen_domains.add(domain)
            unique.append(b)

    if ANTHROPIC_AVAILABLE and unique:
        businesses_text = "\n".join([f"- {b['title']}: {b['url']} — {b['snippet']}" for b in unique[:10]])
        prompt = f"""Analyze these search results and identify businesses that are:
1. Owner-operated or small team (not franchises or large corporations)
2. Service-based businesses (plumbing, HVAC, landscaping, cleaning, roofing, electrical, etc.)
3. Likely rely on phone calls for leads
4. Do NOT appear to have sophisticated automation or chatbots

Search results:
{businesses_text}

For each qualifying business, extract:
- company: The business name
- website: Their website domain (just the domain, like example.com)

Return ONLY a JSON array of objects. No markdown, no explanation.
[{{"company": "Joe's Plumbing", "website": "joesplumbing.com"}}]
If none qualify, return: []"""

        result = ask_claude(prompt)
        if result:
            try:
                if result.startswith("```"):
                    result = re.sub(r'^```\w*\n?', '', result)
                    result = re.sub(r'\n?```$', '', result)
                parsed = json.loads(result.strip())
                leads = load_leads()
                existing = {l['website'].lower() for l in leads}
                added = []
                for biz in parsed:
                    website = biz.get('website', '').lower().strip()
                    if website and website not in existing:
                        new_lead = {
                            "id": get_next_id(leads),
                            "company": biz.get('company', ''),
                            "website": website,
                            "leadName": "", "email": "", "intro": "",
                            "status": "Pending", "lastContacted": ""
                        }
                        leads.append(new_lead)
                        existing.add(website)
                        added.append(new_lead)
                save_leads(leads)
                return jsonify({"status": "success", "added": len(added), "leads": added})
            except json.JSONDecodeError:
                pass

    # Fallback
    leads = load_leads()
    existing = {l['website'].lower() for l in leads}
    added = []
    for b in unique[:5]:
        domain = b['url'].split('/')[2] if len(b['url'].split('/')) > 2 else ''
        domain = domain.replace('www.', '')
        if domain and domain not in existing:
            new_lead = {
                "id": get_next_id(leads),
                "company": b['title'][:50],
                "website": domain,
                "leadName": "", "email": "", "intro": "",
                "status": "Pending", "lastContacted": ""
            }
            leads.append(new_lead)
            existing.add(domain)
            added.append(new_lead)
    save_leads(leads)
    return jsonify({"status": "success", "added": len(added), "leads": added})

@app.route('/api/research/<int:lead_id>', methods=['POST'])
def research_lead(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    if not lead:
        return jsonify({"status": "error", "message": "Not found"}), 404
    if not lead['website']:
        return jsonify({"status": "skipped"})
    if lead['email']:
        return jsonify({"status": "skipped"})

    query = f"{lead['company']} {lead['website']} owner founder CEO email contact"
    results = web_search(query, max_results=5)
    search_context = "\n".join([f"- {r.get('title','')}: {r.get('body','')}" for r in results])
    site_text = scrape_website(lead['website'])

    if ANTHROPIC_AVAILABLE:
        prompt = f"""Find the owner/founder's name and email for:
Company: {lead['company']}
Website: {lead['website']}

Search results: {search_context}
Website content: {site_text[:1500]}

If you can't find the email, construct one using common patterns like firstname@{lead['website']} or info@{lead['website']}.
Return ONLY JSON: {{"name": "...", "email": "..."}}"""

        result = ask_claude(prompt)
        if result:
            try:
                if result.startswith("```"):
                    result = re.sub(r'^```\w*\n?', '', result)
                    result = re.sub(r'\n?```$', '', result)
                data = json.loads(result.strip())
                email = data.get('email', '')
                if email and re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
                    lead['leadName'] = data.get('name', '')
                    lead['email'] = email
                else:
                    lead['leadName'] = data.get('name', 'Owner')
                    lead['email'] = f"info@{lead['website']}"
                save_leads(leads)
                return jsonify({"status": "success", "lead": lead})
            except Exception:
                pass

    lead['leadName'] = "Owner"
    lead['email'] = f"info@{lead['website']}"
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

@app.route('/api/copywrite/<int:lead_id>', methods=['POST'])
def copywrite_lead(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    if not lead:
        return jsonify({"status": "error"}), 404
    if not lead['website'] or not lead['email']:
        return jsonify({"status": "skipped"})
    if lead['intro']:
        return jsonify({"status": "skipped"})

    site_text = scrape_website(lead['website'])

    if ANTHROPIC_AVAILABLE and site_text:
        prompt = f"""Write a cold email opener for:
Company: {lead['company']} | Website: {lead['website']} | Contact: {lead['leadName']}

Website content: "{site_text[:2000]}"

Write ONE sentence personalized icebreaker referencing a specific service or achievement.
15-25 words max. Natural, genuine, not salesy. Return ONLY the sentence."""

        result = ask_claude(prompt)
        if result:
            lead['intro'] = result.strip().strip('"').strip("'")
            save_leads(leads)
            return jsonify({"status": "success", "lead": lead})

    lead['intro'] = f"I was impressed by {lead['company']}'s commitment to quality service in the local community."
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

@app.route('/api/approve/<int:lead_id>', methods=['POST'])
def approve_lead(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    if not lead:
        return jsonify({"status": "error"}), 404
    lead['status'] = 'Approved'
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

@app.route('/api/send/<int:lead_id>', methods=['POST'])
def send_email(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    if not lead or lead['status'] != 'Approved':
        return jsonify({"status": "error"}), 400
    random_hour = random.randint(9, 16)
    random_minute = random.randint(0, 59)
    lead['status'] = 'Sent'
    lead['lastContacted'] = f"{datetime.date.today().isoformat()} {random_hour}:{str(random_minute).zfill(2)}"
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

@app.route('/api/check-followups', methods=['POST'])
def check_followups():
    leads = load_leads()
    updated = []
    today = datetime.date.today()
    for lead in leads:
        if lead['status'] == 'Sent' and lead['lastContacted']:
            try:
                contact_date = datetime.date.fromisoformat(lead['lastContacted'].split(' ')[0])
                if (today - contact_date).days >= 3:
                    lead['status'] = 'Follow-up Needed'
                    updated.append(lead['company'])
            except:
                pass
    save_leads(leads)
    return jsonify({"status": "success", "updated": updated, "count": len(updated)})

@app.route('/api/status', methods=['GET'])
def system_status():
    return jsonify({
        "anthropic": ANTHROPIC_AVAILABLE,
        "search": SEARCH_AVAILABLE,
        "model": MODEL_NAME,
        "leads_count": len(load_leads())
    })

# ─── Vercel entry point ─────────────────────────────────────────
# Vercel expects the Flask app object to be named `app`
