import { Router } from 'express';
import db from '../db/database.js';
import { findPlaces } from '../services/googlePlaces.js';
const r = Router();

r.get('/find', async (req, res) => {
  try {
    const { industry, submarket, limit = 10 } = req.query;
    const leads = await findPlaces({ industry, city: submarket, limit: Number(limit), apiKey: process.env.GOOGLE_PLACES_API_KEY });
    res.json(leads);
  } catch (e) { res.status(500).json({ error: e.message }); }
});

r.get('/', (req, res) => res.json(db.prepare('SELECT * FROM leads ORDER BY date_added DESC').all()));
r.post('/', (req, res) => {
  const b = req.body;
  const stmt = db.prepare(`INSERT OR IGNORE INTO leads (place_id,business_name,address,phone,website,rating,industry,submarket,era_fit_score,verdict,status,notes)
  VALUES (@place_id,@business_name,@address,@phone,@website,@rating,@industry,@submarket,@era_fit_score,@verdict,@status,@notes)`);
  stmt.run({ ...b, status: b.status || 'New', notes: b.notes || '' });
  res.json({ ok: true });
});
r.patch('/:id', (req, res) => {
  db.prepare('UPDATE leads SET status=@status, notes=@notes WHERE id=@id').run({ id: req.params.id, status: req.body.status, notes: req.body.notes || '' });
  res.json({ ok: true });
});
export default r;
