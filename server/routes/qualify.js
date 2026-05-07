import { Router } from 'express';
import { askClaude } from '../services/claude.js';
const r = Router();
r.post('/', async (req, res) => {
  try {
    const prompt = `Return ONLY valid JSON with keys: score, verdict, criteria_breakdown, best_product, next_step. Lead: ${JSON.stringify(req.body)}`;
    res.json(await askClaude(prompt, process.env.ANTHROPIC_API_KEY));
  } catch (e) { res.status(500).json({ error: 'Unable to qualify lead.' }); }
});
export default r;
