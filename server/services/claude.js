const SYSTEM = `You are a sales intelligence assistant for ERA, an AI company founded by Lucas in DFW, Texas. ERA's MVP is a 24/7 AI phone answering agent that answers calls, qualifies leads, and books appointments automatically for small service businesses (HVAC, plumbing, dental, auto repair, roofing, landscaping, etc.). ERA also offers: SMS missed-call follow-up, internal RAG systems, custom AI systems, and website audits. Target customer: 1–50 employee service businesses in the DFW metroplex that are likely missing calls, losing leads to competitors, or have no after-hours coverage.`;

export async function askClaude(prompt, apiKey) {
  const res = await fetch('https://api.anthropic.com/v1/messages', {
    method: 'POST',
    headers: {
      'x-api-key': apiKey,
      'anthropic-version': '2023-06-01',
      'content-type': 'application/json'
    },
    body: JSON.stringify({ model: 'claude-sonnet-4-20250514', max_tokens: 1000, system: SYSTEM, messages: [{ role: 'user', content: prompt }] })
  });
  const data = await res.json();
  return JSON.parse(data.content?.[0]?.text || '{}');
}
