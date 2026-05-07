import { Router } from 'express';
import { askClaude } from '../services/claude.js';
const r = Router();
r.post('/', async (req, res) => {
  try {
    const prompt = `Generate a personalized cold email from Lucas, founder & CEO of ERA. No buzzwords, lead with pain, soft CTA. Return ONLY JSON with keys: subject, body. Data: ${JSON.stringify(req.body)}`;
    res.json(await askClaude(prompt, process.env.ANTHROPIC_API_KEY));
  } catch { res.status(500).json({ error: 'Email generation failed.' }); }
});
export default r;
