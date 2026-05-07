import React, { useState, useEffect, useCallback } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';

const API = 'http://localhost:3001/api';

const TABS = [
  'Find Leads',
  'Qualify',
  'Research',
  'Write Email',
  'Saved Leads',
  'Client Reports',
  'SOP Library',
];

// ── Shared UI primitives ─────────────────────────────────────────────────────

function Badge({ children, variant = 'default' }) {
  const styles = {
    default: 'bg-slate-800 text-slate-300',
    active:  'bg-white text-slate-900',
    hot:     'bg-white text-slate-900',
    warm:    'bg-slate-700 text-slate-200',
    cold:    'bg-slate-800 text-slate-400',
    draft:   'bg-slate-800 text-slate-400',
    final:   'bg-white text-slate-900',
    outreach:'bg-slate-700 text-slate-200',
    sales:   'bg-slate-700 text-slate-200',
    ops:     'bg-slate-700 text-slate-200',
    tech:    'bg-slate-700 text-slate-200',
    lead:    'bg-slate-700 text-slate-200',
  };
  const cls = styles[variant] || styles.default;
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${cls}`}>
      {children}
    </span>
  );
}

function StatCard({ label, value, sub }) {
  return (
    <div className="card flex flex-col gap-1">
      <div className="text-3xl font-bold text-white">{value}</div>
      <div className="text-sm font-medium text-slate-300">{label}</div>
      {sub && <div className="text-xs text-slate-500">{sub}</div>}
    </div>
  );
}

function SectionHeader({ title, subtitle }) {
  return (
    <div className="mb-6">
      <h2 className="text-xl font-bold text-white">{title}</h2>
      {subtitle && <p className="text-sm text-slate-400 mt-0.5">{subtitle}</p>}
    </div>
  );
}

// ── Find Leads Tab ───────────────────────────────────────────────────────────

function FindLeadsTab({ onSave, notify }) {
  const [form, setForm] = useState({ industry: 'HVAC', submarket: 'Plano', limit: 10 });
  const [leads, setLeads] = useState([]);
  const [loading, setLoading] = useState(false);

  const findLeads = async () => {
    setLoading(true);
    const q = new URLSearchParams(form).toString();
    const data = await fetch(`${API}/leads/find?${q}`).then(r => r.json());
    setLeads(data);
    setLoading(false);
  };

  return (
    <div>
      <SectionHeader title="Find Leads" subtitle="Search for qualified service businesses in your target market." />
      <div className="flex flex-wrap gap-2 mb-4">
        <input
          className="bg-slate-800 border border-slate-700 text-white p-2 rounded-lg text-sm w-36"
          placeholder="Industry"
          value={form.industry}
          onChange={e => setForm({ ...form, industry: e.target.value })}
        />
        <input
          className="bg-slate-800 border border-slate-700 text-white p-2 rounded-lg text-sm w-36"
          placeholder="Submarket"
          value={form.submarket}
          onChange={e => setForm({ ...form, submarket: e.target.value })}
        />
        <input
          type="number"
          max="20"
          className="bg-slate-800 border border-slate-700 text-white p-2 rounded-lg text-sm w-20"
          value={form.limit}
          onChange={e => setForm({ ...form, limit: e.target.value })}
        />
        <button
          onClick={findLeads}
          className="bg-white text-slate-900 font-semibold px-4 py-2 rounded-lg text-sm hover:bg-slate-200 transition-colors"
        >
          Find Leads
        </button>
      </div>

      {loading && <p className="text-slate-400 text-sm">Searching...</p>}

      {!loading && leads.length > 0 && (
        <div className="grid md:grid-cols-2 gap-3">
          {leads.map((l, i) => (
            <div key={i} className="card">
              <div className="font-semibold text-white mb-1">{l.business_name}</div>
              <div className="text-sm text-slate-400 mb-0.5">{l.address}</div>
              <div className="text-sm text-slate-400 mb-0.5">{l.phone}</div>
              <div className="text-sm text-slate-400 mb-2">★ {l.rating} ({l.user_ratings_total} reviews) · {l.hours_status}</div>
              <button
                onClick={() => onSave(l, form)}
                className="text-sm bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white px-3 py-1.5 rounded-lg transition-colors"
              >
                Save Lead
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

// ── Saved Leads Tab ──────────────────────────────────────────────────────────

function SavedLeadsTab({ saved }) {
  return (
    <div>
      <SectionHeader title="Saved Leads" subtitle="All leads saved to your pipeline." />
      <div className="flex justify-between items-center mb-4">
        <span className="text-sm text-slate-400">{saved.length} leads</span>
        <a
          href={`${API}/export/csv`}
          className="text-sm bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white px-3 py-1.5 rounded-lg transition-colors"
        >
          Export CSV
        </a>
      </div>
      {saved.length === 0 ? (
        <p className="text-slate-500 text-sm">No leads saved yet. Use Find Leads to get started.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-800">
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Business</th>
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Industry</th>
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Submarket</th>
                <th className="text-left py-2 pr-4 text-slate-400 font-medium">Score</th>
                <th className="text-left py-2 text-slate-400 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {saved.map(r => (
                <tr key={r.id} className="border-b border-slate-800/50 hover:bg-slate-800/30">
                  <td className="py-2 pr-4 text-white">{r.business_name}</td>
                  <td className="py-2 pr-4 text-slate-300">{r.industry}</td>
                  <td className="py-2 pr-4 text-slate-300">{r.submarket}</td>
                  <td className="py-2 pr-4">
                    {r.era_fit_score ? (
                      <Badge variant={r.era_fit_score >= 80 ? 'hot' : 'warm'}>{r.era_fit_score}</Badge>
                    ) : '—'}
                  </td>
                  <td className="py-2">
                    <Badge>{r.status}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// ── Placeholder Tab ──────────────────────────────────────────────────────────

function PlaceholderTab({ name }) {
  const endpoints = { Qualify: '/api/qualify', Research: '/api/research', 'Write Email': '/api/email' };
  return (
    <div>
      <SectionHeader title={name} />
      <div className="card text-slate-400 text-sm">
        <p>This tab connects to <code className="text-slate-300 bg-slate-800 px-1 rounded">{endpoints[name]}</code></p>
        <p className="mt-2">Use this endpoint with a POST request containing lead data to get AI-powered {name.toLowerCase()} results.</p>
      </div>
    </div>
  );
}

// ── Client Reports Tab ───────────────────────────────────────────────────────

const METRIC_DEFS = [
  { key: 'calls_answered',            label: 'Calls Answered',           sub: 'Total inbound handled' },
  { key: 'missed_calls_recovered',    label: 'Missed Calls Recovered',   sub: 'Calls that would have been lost' },
  { key: 'leads_captured',            label: 'Leads Captured',           sub: 'New prospects identified' },
  { key: 'qualified_leads',           label: 'Qualified Leads',          sub: 'Fit for ERA services' },
  { key: 'appointments_booked',       label: 'Appointments Booked',      sub: 'Confirmed bookings' },
  { key: 'bad_leads_filtered',        label: 'Bad Leads Filtered',       sub: 'Non-fits removed' },
  { key: 'after_hours_calls',         label: 'After-Hours Calls',        sub: 'Outside business hours' },
  { key: 'estimated_revenue_protected', label: 'Revenue Protected',      sub: 'Est. $ at risk without ERA', isMoney: true },
];

function deriveInsight(report) {
  if (!report) return 'no data available yet';
  const { calls_answered, leads_captured, appointments_booked, missed_calls_recovered, after_hours_calls } = report;

  if (calls_answered > 0) {
    const bookingRate = appointments_booked / leads_captured;
    const afterHoursRate = after_hours_calls / calls_answered;

    if (bookingRate >= 0.5) return 'exceptional appointment conversion — over 50% of leads booked';
    if (afterHoursRate >= 0.3) return 'high after-hours volume — night coverage is driving real value';
    if (missed_calls_recovered >= 10) return `recovering missed calls — ${missed_calls_recovered} jobs saved this week`;
    if (leads_captured >= 15) return 'strong lead capture rate — pipeline is healthy';
  }
  return 'consistent call handling performance across the week';
}

function generateReportText(client, report) {
  if (!report) return 'No report data available for this client.';
  const insight = deriveInsight(report);
  return `This week, ERA answered ${report.calls_answered} calls, captured ${report.leads_captured} leads, booked ${report.appointments_booked} appointments, and recovered ${report.missed_calls_recovered} missed calls for ${client.name}. The biggest opportunity was ${insight}.`;
}

function ClientReportsTab() {
  const [clients, setClients] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [report, setReport] = useState(null);
  const [generatedText, setGeneratedText] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/client-reports`)
      .then(r => r.json())
      .then(data => {
        setClients(data);
        if (data.length > 0) {
          setSelectedId(data[0].id);
          setReport(data[0].latest_report);
        }
        setLoading(false);
      });
  }, []);

  const handleClientChange = (id) => {
    const numId = parseInt(id, 10);
    setSelectedId(numId);
    setGeneratedText('');
    const client = clients.find(c => c.id === numId);
    setReport(client?.latest_report || null);
  };

  const selectedClient = clients.find(c => c.id === selectedId);

  const handleGenerate = () => {
    if (!selectedClient) return;
    setGeneratedText(generateReportText(selectedClient, report));
  };

  if (loading) return <p className="text-slate-400 text-sm">Loading...</p>;

  return (
    <div>
      <SectionHeader
        title="Client Performance Reports"
        subtitle="Weekly performance metrics for each ERA client."
      />

      {/* Controls */}
      <div className="flex flex-wrap gap-3 mb-6">
        <select
          value={selectedId || ''}
          onChange={e => handleClientChange(e.target.value)}
          className="bg-slate-800 border border-slate-700 text-white text-sm px-3 py-2 rounded-lg"
        >
          {clients.map(c => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>

        {report && (
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-400">{report.period_label}</span>
            <Badge variant={report.status === 'Final' ? 'final' : 'draft'}>{report.status}</Badge>
          </div>
        )}

        <button
          onClick={handleGenerate}
          className="ml-auto bg-white text-slate-900 font-semibold text-sm px-4 py-2 rounded-lg hover:bg-slate-200 transition-colors"
        >
          Generate Weekly Report
        </button>
      </div>

      {/* Metrics Grid */}
      {report ? (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
          {METRIC_DEFS.map(({ key, label, sub, isMoney }) => (
            <StatCard
              key={key}
              label={label}
              sub={sub}
              value={isMoney ? `$${Number(report[key]).toLocaleString()}` : report[key]}
            />
          ))}
        </div>
      ) : (
        <div className="card text-slate-500 text-sm mb-6">
          No report data found for this client.
        </div>
      )}

      {/* Notes */}
      {report?.notes && (
        <div className="card mb-6">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide mb-1">Notes</div>
          <p className="text-sm text-slate-300">{report.notes}</p>
        </div>
      )}

      {/* Generated Report */}
      {generatedText && (
        <div className="card border-slate-600">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide mb-2">Generated Weekly Report</div>
          <blockquote className="text-sm text-white leading-relaxed border-l-2 border-slate-500 pl-4">
            "{generatedText}"
          </blockquote>
          <button
            onClick={() => navigator.clipboard.writeText(generatedText)}
            className="mt-3 text-xs text-slate-400 hover:text-white border border-slate-700 px-2 py-1 rounded transition-colors"
          >
            Copy to clipboard
          </button>
        </div>
      )}

      {/* Client summary */}
      {selectedClient && (
        <div className="mt-6 border-t border-slate-800 pt-4">
          <div className="text-xs font-medium text-slate-500 uppercase tracking-wide mb-2">Client Info</div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <div className="text-slate-500 text-xs">Industry</div>
              <div className="text-slate-200">{selectedClient.industry}</div>
            </div>
            <div>
              <div className="text-slate-500 text-xs">Location</div>
              <div className="text-slate-200">{selectedClient.location}</div>
            </div>
            <div>
              <div className="text-slate-500 text-xs">Phone</div>
              <div className="text-slate-200">{selectedClient.phone}</div>
            </div>
            <div>
              <div className="text-slate-500 text-xs">Status</div>
              <Badge variant="active">{selectedClient.status}</Badge>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── SOP Library Tab ──────────────────────────────────────────────────────────

const CATEGORY_COLORS = {
  'Outreach':       'outreach',
  'Lead Management':'lead',
  'Sales':          'sales',
  'Tech Setup':     'tech',
  'Operations':     'ops',
};

const ALL_CATEGORIES = ['All', 'Outreach', 'Lead Management', 'Sales', 'Tech Setup', 'Operations'];

function SOPCard({ sop, onView, isOpen }) {
  const catVariant = CATEGORY_COLORS[sop.category] || 'default';
  return (
    <div className={`card flex flex-col gap-2 ${isOpen ? 'border-slate-500' : ''}`}>
      <div className="flex items-start justify-between gap-2">
        <div className="font-semibold text-white text-sm leading-snug">{sop.title}</div>
        <Badge variant={catVariant}>{sop.category}</Badge>
      </div>
      <div className="flex items-center gap-2 text-xs text-slate-500">
        <span>v{sop.version}</span>
        <span>·</span>
        <Badge variant={sop.status === 'Active' ? 'active' : 'draft'}>{sop.status}</Badge>
      </div>
      <button
        onClick={() => onView(sop.slug)}
        className="mt-auto text-xs border border-slate-700 hover:border-slate-500 text-slate-300 hover:text-white px-3 py-1.5 rounded-lg transition-colors text-left"
      >
        {isOpen ? 'Close SOP ↑' : 'View SOP →'}
      </button>
    </div>
  );
}

function SOPContent({ sop }) {
  const lines = sop.content.split('\n');
  return (
    <div className="card mt-1 mb-4">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-lg font-bold text-white">{sop.title}</h3>
          <div className="flex items-center gap-2 mt-1">
            <Badge variant={CATEGORY_COLORS[sop.category] || 'default'}>{sop.category}</Badge>
            <span className="text-xs text-slate-500">v{sop.version}</span>
          </div>
        </div>
        <Badge variant={sop.status === 'Active' ? 'active' : 'draft'}>{sop.status}</Badge>
      </div>
      <div className="text-sm text-slate-300 space-y-1.5 font-mono whitespace-pre-wrap leading-relaxed max-h-[60vh] overflow-y-auto">
        {lines.map((line, i) => {
          if (line.startsWith('# ')) return <div key={i} className="text-white font-bold text-base mt-2">{line.slice(2)}</div>;
          if (line.startsWith('## ')) return <div key={i} className="text-white font-semibold mt-3">{line.slice(3)}</div>;
          if (line.startsWith('### ')) return <div key={i} className="text-slate-200 font-medium mt-2">{line.slice(4)}</div>;
          if (line.startsWith('- ') || line.startsWith('* ')) return <div key={i} className="pl-3 text-slate-300">• {line.slice(2)}</div>;
          if (line.startsWith('| ')) return <div key={i} className="text-slate-400 text-xs">{line}</div>;
          if (line === '') return <div key={i} className="h-1" />;
          return <div key={i} className="text-slate-300">{line}</div>;
        })}
      </div>
    </div>
  );
}

function SOPLibraryTab() {
  const [sops, setSops] = useState([]);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');
  const [openSlug, setOpenSlug] = useState(null);
  const [openContent, setOpenContent] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/sop`)
      .then(r => r.json())
      .then(data => { setSops(data); setLoading(false); });
  }, []);

  const handleView = useCallback(async (slug) => {
    if (openSlug === slug) {
      setOpenSlug(null);
      setOpenContent(null);
      return;
    }
    const data = await fetch(`${API}/sop/${slug}`).then(r => r.json());
    setOpenContent(data);
    setOpenSlug(slug);
  }, [openSlug]);

  const filtered = sops.filter(s => {
    const matchesSearch = s.title.toLowerCase().includes(search.toLowerCase());
    const matchesCat = category === 'All' || s.category === category;
    return matchesSearch && matchesCat;
  });

  if (loading) return <p className="text-slate-400 text-sm">Loading SOPs...</p>;

  return (
    <div>
      <SectionHeader
        title="SOP Library"
        subtitle="Standard operating procedures for every ERA workflow."
      />

      {/* Filters */}
      <div className="flex flex-wrap gap-3 mb-5">
        <input
          type="text"
          placeholder="Search SOPs..."
          value={search}
          onChange={e => setSearch(e.target.value)}
          className="bg-slate-800 border border-slate-700 text-white text-sm px-3 py-2 rounded-lg w-48"
        />
        <div className="flex flex-wrap gap-1.5">
          {ALL_CATEGORIES.map(cat => (
            <button
              key={cat}
              onClick={() => setCategory(cat)}
              className={`text-xs px-3 py-1.5 rounded-lg border transition-colors ${
                category === cat
                  ? 'bg-white text-slate-900 border-white font-medium'
                  : 'bg-transparent text-slate-400 border-slate-700 hover:border-slate-500 hover:text-slate-200'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
        <span className="ml-auto text-xs text-slate-500 self-center">{filtered.length} SOPs</span>
      </div>

      {/* SOP Grid + inline detail */}
      {filtered.length === 0 ? (
        <p className="text-slate-500 text-sm">No SOPs match your search.</p>
      ) : (
        <div className="space-y-3">
          <div className="grid md:grid-cols-3 gap-3">
            {filtered.map(sop => (
              <SOPCard
                key={sop.id}
                sop={sop}
                onView={handleView}
                isOpen={openSlug === sop.slug}
              />
            ))}
          </div>
          {openContent && openSlug && filtered.some(s => s.slug === openSlug) && (
            <SOPContent sop={openContent} />
          )}
        </div>
      )}
    </div>
  );
}

// ── App Shell ────────────────────────────────────────────────────────────────

function App() {
  const [tab, setTab] = useState(TABS[0]);
  const [saved, setSaved] = useState([]);
  const [toast, setToast] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    fetch(`${API}/leads`).then(r => r.json()).then(setSaved);
  }, []);

  const notify = (msg) => { setToast(msg); setTimeout(() => setToast(''), 2000); };

  const saveLead = async (lead, form) => {
    await fetch(`${API}/leads`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...lead, industry: form.industry, submarket: form.submarket }),
    });
    notify('Lead saved');
    setSaved(await fetch(`${API}/leads`).then(r => r.json()));
  };

  const navTo = (t) => { setTab(t); setSidebarOpen(false); };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 md:flex">
      {/* Mobile header */}
      <div className="md:hidden flex items-center justify-between p-4 border-b border-slate-800">
        <span className="font-bold text-white tracking-tight">ERA</span>
        <button onClick={() => setSidebarOpen(!sidebarOpen)} className="text-slate-400 hover:text-white text-xl">☰</button>
      </div>

      {/* Sidebar */}
      <aside className={`
        ${sidebarOpen ? 'block' : 'hidden'} md:block
        w-full md:w-56 border-b md:border-b-0 md:border-r border-slate-800
        bg-slate-950 p-4 md:min-h-screen flex-shrink-0
      `}>
        <div className="hidden md:block mb-6">
          <div className="font-bold text-white text-lg tracking-tight">ERA</div>
          <div className="text-xs text-slate-500">Internal Dashboard</div>
        </div>
        <nav className="space-y-0.5">
          {TABS.map(t => (
            <button
              key={t}
              onClick={() => navTo(t)}
              className={`block w-full text-left px-3 py-2 rounded-lg text-sm transition-colors ${
                tab === t
                  ? 'bg-white text-slate-900 font-medium'
                  : 'text-slate-400 hover:text-white hover:bg-slate-800'
              }`}
            >
              {t}
            </button>
          ))}
        </nav>
      </aside>

      {/* Main content */}
      <main className="flex-1 p-4 md:p-8 max-w-6xl">
        {tab === 'Find Leads'     && <FindLeadsTab onSave={saveLead} notify={notify} />}
        {tab === 'Saved Leads'    && <SavedLeadsTab saved={saved} />}
        {tab === 'Client Reports' && <ClientReportsTab />}
        {tab === 'SOP Library'    && <SOPLibraryTab />}
        {['Qualify', 'Research', 'Write Email'].includes(tab) && <PlaceholderTab name={tab} />}
      </main>

      {/* Toast */}
      {toast && (
        <div className="fixed bottom-4 right-4 bg-slate-800 border border-slate-700 text-white text-sm px-4 py-2 rounded-lg shadow-lg">
          {toast}
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById('root')).render(<App />);
