// ─── State ──────────────────────────────────────────────────────
let leads = [];
let emailsSent = 0;
const MAX_EMAILS = 30;
const API = '/api';

// ─── Init ───────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
    await fetchLeads();
    await checkSystemStatus();
});

// ─── API Helpers ────────────────────────────────────────────────
async function apiGet(path) {
    const res = await fetch(`${API}${path}`);
    return res.json();
}

async function apiPost(path, body = {}) {
    const res = await fetch(`${API}${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body)
    });
    return res.json();
}

async function apiDelete(path) {
    const res = await fetch(`${API}${path}`, { method: 'DELETE' });
    return res.json();
}

// ─── Toast Notifications ────────────────────────────────────────
function showToast(message, type = 'info') {
    const existing = document.querySelector('.toast');
    if (existing) existing.remove();

    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 4000);
}

// ─── System Status ──────────────────────────────────────────────
async function checkSystemStatus() {
    try {
        const status = await apiGet('/status');
        const el = document.getElementById('system-status');
        const dot = el.querySelector('.status-dot');
        
        if (status.anthropic && status.search) {
            dot.className = 'status-dot online';
            el.querySelector('span').textContent = 'All systems online';
        } else if (status.anthropic || status.search) {
            dot.className = 'status-dot';
            el.querySelector('span').textContent = 'Partial connectivity';
        } else {
            dot.className = 'status-dot offline';
            el.querySelector('span').textContent = 'Offline mode';
        }
    } catch {
        const el = document.getElementById('system-status');
        el.querySelector('.status-dot').className = 'status-dot offline';
        el.querySelector('span').textContent = 'Server unreachable';
    }
}

// ─── Fetch & Render ─────────────────────────────────────────────
async function fetchLeads() {
    try {
        leads = await apiGet('/leads');
        renderTable();
        updateStats();
    } catch (e) {
        console.error('Failed to fetch leads:', e);
        showToast('Failed to connect to server', 'error');
    }
}

function updateStats() {
    const total = leads.length;
    const pending = leads.filter(l => !l.email || !l.intro).length;
    const approved = leads.filter(l => l.status === 'Approved').length;
    const followup = leads.filter(l => l.status === 'Follow-up Needed').length;
    
    animateNumber('stat-total', total);
    animateNumber('stat-pending', pending);
    animateNumber('stat-approved', approved);
    animateNumber('stat-followup', followup);
    
    // Count sent today
    const today = new Date().toISOString().split('T')[0];
    emailsSent = leads.filter(l => l.lastContacted && l.lastContacted.startsWith(today)).length;
    updateProgress();
}

function animateNumber(id, target) {
    const el = document.getElementById(id);
    const current = parseInt(el.textContent) || 0;
    if (current === target) return;
    el.textContent = target;
}

function updateProgress() {
    document.getElementById('sent-count').textContent = `${emailsSent}/${MAX_EMAILS}`;
    document.getElementById('sent-progress').style.width = `${(emailsSent / MAX_EMAILS) * 100}%`;
}

function renderTable() {
    const tbody = document.getElementById('leads-body');
    const emptyState = document.getElementById('empty-state');
    tbody.innerHTML = '';

    if (leads.length === 0) {
        emptyState.style.display = 'block';
        lucide.createIcons();
        return;
    }
    emptyState.style.display = 'none';

    leads.forEach(lead => {
        const tr = document.createElement('tr');
        const statusClass = lead.status.split(' ')[0];
        const canApprove = lead.status === 'Pending' && lead.email && lead.intro;

        tr.innerHTML = `
            <td><strong>${esc(lead.company)}</strong></td>
            <td><a href="https://${esc(lead.website)}" class="website-link" target="_blank">${esc(lead.website)}</a></td>
            <td id="name-${lead.id}">${lead.leadName ? esc(lead.leadName) : '<span class="empty-cell">—</span>'}</td>
            <td id="email-${lead.id}">${lead.email ? esc(lead.email) : '<span class="empty-cell">—</span>'}</td>
            <td class="intro-cell" id="intro-${lead.id}" title="${esc(lead.intro || '')}">${lead.intro ? esc(lead.intro) : '<span class="empty-cell">—</span>'}</td>
            <td><span class="status-badge status-${statusClass}" id="status-${lead.id}">${esc(lead.status)}</span></td>
            <td id="date-${lead.id}">${lead.lastContacted || '<span class="empty-cell">—</span>'}</td>
            <td>
                <div class="action-buttons">
                    ${canApprove ? `<button class="action-approve" onclick="approveLead(${lead.id})">Approve</button>` : ''}
                    <button class="action-delete" onclick="deleteLead(${lead.id})" title="Remove lead">
                        <i data-lucide="trash-2" style="width:14px;height:14px;"></i>
                    </button>
                </div>
            </td>
        `;
        tbody.appendChild(tr);
    });
    lucide.createIcons();
}

function esc(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ─── Lead Actions ───────────────────────────────────────────────
async function approveLead(id) {
    await apiPost(`/approve/${id}`);
    showToast('Lead approved! Ready for outreach.', 'success');
    await fetchLeads();
}

async function deleteLead(id) {
    await apiDelete(`/leads/${id}`);
    showToast('Lead removed.', 'info');
    await fetchLeads();
}

// ─── Run All Agents ─────────────────────────────────────────────
async function runAutomations() {
    const btn = document.getElementById('btn-run');
    btn.innerHTML = '<i data-lucide="loader" class="rotating"></i> Running Agents...';
    btn.disabled = true;
    lucide.createIcons();
    
    let researchCount = 0, copyCount = 0, sentCount = 0;

    for (const lead of leads) {
        // 1. Research Agent — find email if missing
        if (lead.website && !lead.email) {
            setCell(`email-${lead.id}`, 'Researching', 'var(--accent-primary)');
            try {
                await apiPost(`/research/${lead.id}`);
                researchCount++;
            } catch (e) { console.error(e); }
            await fetchLeads();
        }
    }

    // Re-fetch to get updated data
    leads = await apiGet('/leads');

    for (const lead of leads) {
        // 2. Copywriter Agent — write intro if missing
        if (lead.email && !lead.intro) {
            setCell(`intro-${lead.id}`, 'Writing', 'var(--accent-secondary)');
            try {
                await apiPost(`/copywrite/${lead.id}`);
                copyCount++;
            } catch (e) { console.error(e); }
            await fetchLeads();
        }
    }

    // Re-fetch again
    leads = await apiGet('/leads');

    for (const lead of leads) {
        // 3. Outreach Agent — send if approved
        if (lead.status === 'Approved' && emailsSent < MAX_EMAILS) {
            setCell(`status-${lead.id}`, 'Scheduling', 'var(--status-sent-text)');
            try {
                await apiPost(`/send/${lead.id}`);
                sentCount++;
                emailsSent++;
            } catch (e) { console.error(e); }
            await fetchLeads();
        }
    }

    btn.innerHTML = '<i data-lucide="play"></i> Run All Agents';
    btn.disabled = false;
    lucide.createIcons();

    showToast(`Done! Researched: ${researchCount}, Intros: ${copyCount}, Sent: ${sentCount}`, 'success');
}

function setCell(id, text, color) {
    const el = document.getElementById(id);
    if (el) {
        el.innerHTML = `<span class="typing-indicator" style="color:${color}">${text}</span>`;
    }
}

// ─── Follow-up Check ────────────────────────────────────────────
async function checkFollowups() {
    const btn = document.getElementById('btn-followups');
    btn.innerHTML = '<i data-lucide="loader" class="rotating"></i> Checking...';
    btn.disabled = true;
    lucide.createIcons();

    try {
        const result = await apiPost('/check-followups');
        if (result.count > 0) {
            showToast(`${result.count} lead(s) moved to Follow-up Needed`, 'info');
        } else {
            showToast('No follow-ups needed right now', 'success');
        }
    } catch (e) {
        showToast('Failed to check follow-ups', 'error');
    }

    await fetchLeads();
    btn.innerHTML = '<i data-lucide="clock"></i> Check Follow-ups';
    btn.disabled = false;
    lucide.createIcons();
}

// ─── Prospect Modal ─────────────────────────────────────────────
function openProspectModal() {
    document.getElementById('prospect-modal').style.display = 'flex';
    lucide.createIcons();
}

async function runProspect() {
    const industry = document.getElementById('prospect-industry').value.trim();
    const location = document.getElementById('prospect-location').value.trim();

    if (!industry) {
        showToast('Please enter an industry/service type', 'error');
        return;
    }

    const btn = document.getElementById('btn-prospect');
    btn.innerHTML = '<i data-lucide="loader" class="rotating"></i> Searching...';
    btn.disabled = true;
    lucide.createIcons();

    try {
        const result = await apiPost('/prospect', { industry, location });
        closeModals();
        await fetchLeads();
        
        if (result.added > 0) {
            showToast(`Found ${result.added} new leads!`, 'success');
        } else {
            showToast('No new leads found. Try different search terms.', 'info');
        }
    } catch (e) {
        showToast('Search failed. Check your internet connection.', 'error');
    }

    btn.innerHTML = '<i data-lucide="search"></i> Find Leads';
    btn.disabled = false;
    lucide.createIcons();
}

// ─── Add Lead Modal ─────────────────────────────────────────────
function openAddModal() {
    document.getElementById('add-modal').style.display = 'flex';
    lucide.createIcons();
}

async function addLead() {
    const company = document.getElementById('add-company').value.trim();
    const website = document.getElementById('add-website').value.trim();

    if (!company || !website) {
        showToast('Please fill in both fields', 'error');
        return;
    }

    await apiPost('/leads', { company, website });
    closeModals();
    await fetchLeads();
    showToast(`Added ${company} to leads!`, 'success');

    document.getElementById('add-company').value = '';
    document.getElementById('add-website').value = '';
}

// ─── Gmail Modal ────────────────────────────────────────────────
function openGmailModal() {
    document.getElementById('gmail-modal').style.display = 'flex';
    lucide.createIcons();
}

// ─── Close Modals ───────────────────────────────────────────────
function closeModals() {
    document.querySelectorAll('.modal-overlay').forEach(m => m.style.display = 'none');
}

// Close modal on backdrop click
document.addEventListener('click', (e) => {
    if (e.target.classList.contains('modal-overlay')) {
        closeModals();
    }
});

// Close modal on Escape
document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModals();
});
