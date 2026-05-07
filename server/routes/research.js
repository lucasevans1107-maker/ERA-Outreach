import { Router } from 'express';
import { askClaude } from '../services/claude.js';
const r = Router();
r.post('/', async (req, res) => {
  try {
    const prompt = `Return ONLY valid JSON with keys: pain_point_summary, likely_owner_title, outreach_angle, recommended_product. Input: ${JSON.stringify(req.body)}`;
    res.json(await askClaude(prompt, process.env.ANTHROPIC_API_KEY));
  } catch { res.status(500).json({ error: 'Research failed.' }); }
});
export default r;
