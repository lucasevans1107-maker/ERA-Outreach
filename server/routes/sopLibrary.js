import express from 'express';
import db from '../db/database.js';

const router = express.Router();

// GET /api/sop — list all SOPs (without full content for performance)
router.get('/', (req, res) => {
  const sops = db.prepare(`
    SELECT id, title, category, slug, version, status, created_at, updated_at
    FROM sop_documents
    ORDER BY category, title
  `).all();
  res.json(sops);
});

// GET /api/sop/:slug — get full SOP with content
router.get('/:slug', (req, res) => {
  const sop = db.prepare('SELECT * FROM sop_documents WHERE slug = ?').get(req.params.slug);
  if (!sop) return res.status(404).json({ error: 'SOP not found' });
  res.json(sop);
});

export default router;
