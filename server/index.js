import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import leads from './routes/leads.js';
import qualify from './routes/qualify.js';
import research from './routes/research.js';
import email from './routes/email.js';
import clientReports from './routes/clientReports.js';
import sopLibrary from './routes/sopLibrary.js';
import db from './db/database.js';

dotenv.config({ path: '../.env' });
const app = express(); app.use(cors()); app.use(express.json());
app.use('/api/leads', leads);
app.use('/api/qualify', qualify);
app.use('/api/research', research);
app.use('/api/email', email);
app.use('/api/client-reports', clientReports);
app.use('/api/sop', sopLibrary);
app.get('/api/export/csv', (req, res) => {
  const rows = db.prepare('SELECT * FROM leads').all();
  const header = Object.keys(rows[0] || {}).join(',');
  const body = rows.map(r => Object.values(r).map(v => `"${String(v ?? '').replace(/"/g, '""')}"`).join(',')).join('\n');
  res.setHeader('Content-Type', 'text/csv');
  res.send(`${header}\n${body}`);
});
app.listen(process.env.PORT || 3001, () => console.log('server running'));
