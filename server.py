import os
import re
import json
import random
import datetime
import traceback
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
import requests as http_requests
from bs4 import BeautifulSoup

# Load environment variables
load_dotenv()
anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")

# Try importing anthropic
try:
    from anthropic import Anthropic
    client = Anthropic(api_key=anthropic_api_key)
    ANTHROPIC_AVAILABLE = True
    print("✅ Anthropic client initialized")
except Exception as e:
    ANTHROPIC_AVAILABLE = False
    client = None
    print(f"⚠️  Anthropic unavailable: {e}")

# Try importing search
try:
    from duckduckgo_search import DDGS
    SEARCH_AVAILABLE = True
    print("✅ DuckDuckGo Search available")
except ImportError:
    try:
        from ddgs import DDGS
        SEARCH_AVAILABLE = True
        print("✅ DDGS Search available")
    except ImportError:
        SEARCH_AVAILABLE = False
        print("⚠️  No search library available")

# Model to use - updated for 2026
MODEL_NAME = "claude-sonnet-4-20250514"

# Initialize Flask - serve static files from current directory
app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'leads.json')

# ─── Database helpers ───────────────────────────────────────────

def load_leads():
    if not os.path.exists(DB_FILE):
        save_leads([])
        return []
    with open(DB_FILE, 'r') as f:
        return json.load(f)

def save_leads(leads):
    with open(DB_FILE, 'w') as f:
        json.dump(leads, f, indent=4)

def get_next_id(leads):
    return max((l['id'] for l in leads), default=0) + 1

# ─── LLM helper ────────────────────────────────────────────────

def ask_claude(prompt, max_tokens=1024):
    """Call Anthropic API with error handling."""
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

# ─── Search helper ──────────────────────────────────────────────

def web_search(query, max_results=5):
    """Search using DuckDuckGo."""
    if not SEARCH_AVAILABLE:
        return []
    try:
        results = DDGS().text(query, max_results=max_results)
        return results if results else []
    except Exception as e:
        print(f"Search error: {e}")
        return []

# ─── Scrape helper ──────────────────────────────────────────────

def scrape_website(url):
    """Scrape text content from a website."""
    try:
        if not url.startswith('http'):
            url = f"https://{url}"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        resp = http_requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(resp.text, 'html.parser')
        # Remove script and style
        for tag in soup(['script', 'style', 'nav', 'footer']):
            tag.decompose()
        text = ' '.join([el.get_text(strip=True) for el in soup.find_all(['p', 'h1', 'h2', 'h3', 'li'])])
        return text[:3000]
    except Exception as e:
        print(f"Scrape error for {url}: {e}")
        return ""

# ─── Static file routes ────────────────────────────────────────

@app.route('/')
def index():
    return app.send_static_file('index.html')

# ─── API Routes ─────────────────────────────────────────────────

@app.route('/api/leads', methods=['GET'])
def get_leads():
    return jsonify(load_leads())

@app.route('/api/leads', methods=['POST'])
def add_lead():
    """Add a new lead manually."""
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

# ─── Prospect Agent ─────────────────────────────────────────────

@app.route('/api/prospect', methods=['POST'])
def prospect():
    """
    Scrape the internet for owner-operated service businesses
    that rely on phone calls and have no visible automation.
    """
    data = request.json or {}
    location = data.get("location", "")
    industry = data.get("industry", "")

    # Build targeted search queries for owner-operated service businesses
    queries = [
        f"{industry} owner operated small business {location} phone call contact",
        f"{industry} local service company {location} owner founder",
        f"small {industry} business {location} call for quote",
    ]

    found_businesses = []
    
    for query in queries:
        print(f"🔍 Searching: {query}")
        results = web_search(query, max_results=5)
        for r in results:
            title = r.get('title', '')
            body = r.get('body', '')
            href = r.get('href', '')
            
            # Skip major platforms/directories
            skip_domains = ['yelp.com', 'yellowpages', 'facebook.com', 'linkedin.com', 
                          'indeed.com', 'glassdoor', 'bbb.org', 'angi.com', 'thumbtack']
            if any(d in href for d in skip_domains):
                continue
                
            if href and title:
                found_businesses.append({
                    "title": title,
                    "url": href,
                    "snippet": body
                })

    # Deduplicate by URL domain
    seen_domains = set()
    unique = []
    for b in found_businesses:
        domain = b['url'].split('/')[2] if len(b['url'].split('/')) > 2 else b['url']
        if domain not in seen_domains:
            seen_domains.add(domain)
            unique.append(b)

    # If we have Claude, use it to filter and extract structured data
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

Return ONLY a JSON array of objects. No markdown, no explanation. Example:
[{{"company": "Joe's Plumbing", "website": "joesplumbing.com"}}]

If no businesses qualify, return an empty array: []"""

        result = ask_claude(prompt)
        if result:
            try:
                if result.startswith("```"):
                    result = re.sub(r'^```\w*\n?', '', result)
                    result = re.sub(r'\n?```$', '', result)
                parsed = json.loads(result.strip())
                
                leads = load_leads()
                existing_websites = {l['website'].lower() for l in leads}
                added = []
                
                for biz in parsed:
                    website = biz.get('website', '').lower().strip()
                    if website and website not in existing_websites:
                        new_lead = {
                            "id": get_next_id(leads),
                            "company": biz.get('company', ''),
                            "website": website,
                            "leadName": "",
                            "email": "",
                            "intro": "",
                            "status": "Pending",
                            "lastContacted": ""
                        }
                        leads.append(new_lead)
                        existing_websites.add(website)
                        added.append(new_lead)
                
                save_leads(leads)
                return jsonify({"status": "success", "added": len(added), "leads": added})
            except json.JSONDecodeError as e:
                print(f"JSON parse error: {e}\nRaw: {result}")
    
    # Fallback: add raw results without LLM filtering
    leads = load_leads()
    existing_websites = {l['website'].lower() for l in leads}
    added = []
    
    for b in unique[:5]:
        domain = b['url'].split('/')[2] if len(b['url'].split('/')) > 2 else ''
        domain = domain.replace('www.', '')
        if domain and domain not in existing_websites:
            new_lead = {
                "id": get_next_id(leads),
                "company": b['title'][:50],
                "website": domain,
                "leadName": "",
                "email": "",
                "intro": "",
                "status": "Pending",
                "lastContacted": ""
            }
            leads.append(new_lead)
            existing_websites.add(domain)
            added.append(new_lead)
    
    save_leads(leads)
    return jsonify({"status": "success", "added": len(added), "leads": added})

# ─── Research Agent ──────────────────────────────────────────────

@app.route('/api/research/<int:lead_id>', methods=['POST'])
def research_lead(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    
    if not lead:
        return jsonify({"status": "error", "message": "Lead not found"}), 404
    if not lead['website']:
        return jsonify({"status": "skipped", "message": "No website"})
    if lead['email']:
        return jsonify({"status": "skipped", "message": "Already has email"})
    
    print(f"🔬 Researching: {lead['company']}")
    
    # Search for owner/founder contact info
    query = f"{lead['company']} {lead['website']} owner founder CEO email contact"
    results = web_search(query, max_results=5)
    search_context = "\n".join([f"- {r.get('title','')}: {r.get('body','')}" for r in results])
    
    # Also try to scrape their website for contact info
    site_text = scrape_website(lead['website'])
    
    if ANTHROPIC_AVAILABLE:
        prompt = f"""I need to find the owner/founder's name and email for this business:
Company: {lead['company']}
Website: {lead['website']}

Search results about this company:
{search_context}

Content from their website:
{site_text[:1500]}

Extract the owner/founder/CEO's name and their email address.
If you can find the name but not the email, construct a likely email using common patterns:
- firstname@{lead['website']}
- first.last@{lead['website']}
- info@{lead['website']}

Also verify the email syntax is valid (has @ and a domain).

Return ONLY a JSON object with 'name' and 'email' fields. No markdown.
Example: {{"name": "John Smith", "email": "john@example.com"}}"""

        result = ask_claude(prompt)
        if result:
            try:
                if result.startswith("```"):
                    result = re.sub(r'^```\w*\n?', '', result)
                    result = re.sub(r'\n?```$', '', result)
                data = json.loads(result.strip())
                
                email = data.get('email', '')
                # Validate email syntax
                if email and re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
                    lead['leadName'] = data.get('name', '')
                    lead['email'] = email
                    save_leads(leads)
                    return jsonify({"status": "success", "lead": lead})
                else:
                    # Use fallback email
                    lead['leadName'] = data.get('name', 'Owner')
                    lead['email'] = f"info@{lead['website']}"
                    save_leads(leads)
                    return jsonify({"status": "success", "lead": lead})
            except Exception as e:
                print(f"Parse error: {e}")
    
    # Fallback without LLM
    lead['leadName'] = "Owner"
    lead['email'] = f"info@{lead['website']}"
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

# ─── Copywriter Agent ───────────────────────────────────────────

@app.route('/api/copywrite/<int:lead_id>', methods=['POST'])
def copywrite_lead(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    
    if not lead:
        return jsonify({"status": "error"}), 404
    if not lead['website'] or not lead['email']:
        return jsonify({"status": "skipped", "message": "Need website and email first"})
    if lead['intro']:
        return jsonify({"status": "skipped", "message": "Already has intro"})
    
    print(f"✍️  Writing intro for: {lead['company']}")
    
    site_text = scrape_website(lead['website'])
    
    if ANTHROPIC_AVAILABLE and site_text:
        prompt = f"""You are writing a cold email opener for a sales outreach.

Company: {lead['company']}
Website: {lead['website']}
Contact: {lead['leadName']}

Content from their website:
"{site_text[:2000]}"

Write a single-sentence personalized "icebreaker" that:
1. References a SPECIFIC service they offer or achievement they mention on their site
2. Feels natural and genuine, not salesy
3. Shows you actually looked at their business
4. Is 15-25 words max

Return ONLY the sentence. No quotes, no explanation."""

        result = ask_claude(prompt)
        if result:
            lead['intro'] = result.strip().strip('"').strip("'")
            save_leads(leads)
            return jsonify({"status": "success", "lead": lead})
    
    # Fallback
    lead['intro'] = f"I was impressed by {lead['company']}'s commitment to quality service in the local community."
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

# ─── Status Updates ──────────────────────────────────────────────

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
    """Simulate sending an email (schedules between 9AM-5PM)."""
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    
    if not lead or lead['status'] != 'Approved':
        return jsonify({"status": "error", "message": "Lead not approved"}), 400
    
    # Random time between 9 AM and 5 PM
    random_hour = random.randint(9, 16)
    random_minute = random.randint(0, 59)
    
    lead['status'] = 'Sent'
    lead['lastContacted'] = f"{datetime.date.today().isoformat()} {random_hour}:{str(random_minute).zfill(2)}"
    save_leads(leads)
    
    print(f"📧 Email scheduled for {lead['email']} at {random_hour}:{str(random_minute).zfill(2)}")
    return jsonify({"status": "success", "lead": lead})

@app.route('/api/followup/<int:lead_id>', methods=['POST'])
def mark_followup(lead_id):
    leads = load_leads()
    lead = next((l for l in leads if l['id'] == lead_id), None)
    if not lead:
        return jsonify({"status": "error"}), 404
    lead['status'] = 'Follow-up Needed'
    save_leads(leads)
    return jsonify({"status": "success", "lead": lead})

@app.route('/api/check-followups', methods=['POST'])
def check_followups():
    """Check all 'Sent' leads and mark as follow-up if >3 days old."""
    leads = load_leads()
    updated = []
    today = datetime.date.today()
    
    for lead in leads:
        if lead['status'] == 'Sent' and lead['lastContacted']:
            try:
                contact_date = datetime.date.fromisoformat(lead['lastContacted'].split(' ')[0])
                days_since = (today - contact_date).days
                if days_since >= 3:
                    lead['status'] = 'Follow-up Needed'
                    updated.append(lead['company'])
            except:
                pass
    
    save_leads(leads)
    return jsonify({"status": "success", "updated": updated, "count": len(updated)})

# ─── System Status ───────────────────────────────────────────────

@app.route('/api/status', methods=['GET'])
def system_status():
    return jsonify({
        "anthropic": ANTHROPIC_AVAILABLE,
        "search": SEARCH_AVAILABLE,
        "model": MODEL_NAME,
        "leads_count": len(load_leads())
    })

# ─── Start Server ───────────────────────────────────────────────

if __name__ == '__main__':
    print("\n" + "="*60)
    print("  ERA OUTREACH — Lead Management System")
    print("="*60)
    print(f"  Anthropic API: {'✅ Connected' if ANTHROPIC_AVAILABLE else '❌ Not available'}")
    print(f"  Web Search:    {'✅ Available' if SEARCH_AVAILABLE else '❌ Not available'}")
    print(f"  Model:         {MODEL_NAME}")
    print(f"  Database:      {DB_FILE}")
    print("="*60)
    print("  Open http://127.0.0.1:5050 in your browser")
    print("="*60 + "\n")
    app.run(host='127.0.0.1', port=5050, debug=False)
