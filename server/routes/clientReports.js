import express from 'express';
import db from '../db/database.js';

const router = express.Router();

// GET /api/client-reports — all clients with their latest report
router.get('/', (req, res) => {
  const clients = db.prepare('SELECT * FROM clients ORDER BY name').all();
  const latestReport = db.prepare(`
    SELECT * FROM client_reports
    WHERE client_id = ?
    ORDER BY period_start DESC
    LIMIT 1
  `);
  const result = clients.map(client => ({
    ...client,
    latest_report: latestReport.get(client.id) || null
  }));
  res.json(result);
});

// GET /api/client-reports/:clientId — all reports for a client
router.get('/:clientId', (req, res) => {
  const client = db.prepare('SELECT * FROM clients WHERE id = ?').get(req.params.clientId);
  if (!client) return res.status(404).json({ error: 'Client not found' });

  const reports = db.prepare(`
    SELECT * FROM client_reports
    WHERE client_id = ?
    ORDER BY period_start DESC
  `).all(req.params.clientId);

  res.json({ client, reports });
});

// POST /api/client-reports — create a new report
router.post('/', (req, res) => {
  const {
    client_id, period_label, period_start, period_end,
    calls_answered, missed_calls_recovered, leads_captured, qualified_leads,
    appointments_booked, bad_leads_filtered, after_hours_calls,
    estimated_revenue_protected, notes, status
  } = req.body;

  if (!client_id) return res.status(400).json({ error: 'client_id required' });

  const stmt = db.prepare(`
    INSERT INTO client_reports
    (client_id,period_label,period_start,period_end,calls_answered,missed_calls_recovered,
     leads_captured,qualified_leads,appointments_booked,bad_leads_filtered,after_hours_calls,
     estimated_revenue_protected,notes,status)
    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
  `);
  const result = stmt.run(
    client_id, period_label || '', period_start || '', period_end || '',
    calls_answered || 0, missed_calls_recovered || 0, leads_captured || 0,
    qualified_leads || 0, appointments_booked || 0, bad_leads_filtered || 0,
    after_hours_calls || 0, estimated_revenue_protected || 0,
    notes || '', status || 'Draft'
  );
  const created = db.prepare('SELECT * FROM client_reports WHERE id = ?').get(result.lastInsertRowid);
  res.status(201).json(created);
});

export default router;
