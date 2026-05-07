import Database from 'better-sqlite3';
const db = new Database('server/db/leads.db');

db.exec(`
CREATE TABLE IF NOT EXISTS leads (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  place_id TEXT UNIQUE,
  business_name TEXT NOT NULL,
  address TEXT,
  phone TEXT,
  website TEXT,
  rating REAL,
  industry TEXT,
  submarket TEXT,
  era_fit_score INTEGER,
  verdict TEXT,
  status TEXT DEFAULT 'New',
  notes TEXT DEFAULT '',
  date_added TEXT DEFAULT CURRENT_TIMESTAMP
);
`);

const count = db.prepare('SELECT COUNT(*) as c FROM leads').get().c;
if (count === 0) {
  const seed = db.prepare(`INSERT INTO leads
  (place_id,business_name,address,phone,website,rating,industry,submarket,era_fit_score,verdict,status,notes)
  VALUES (@place_id,@business_name,@address,@phone,@website,@rating,@industry,@submarket,@era_fit_score,@verdict,@status,@notes)`);
  [
    { place_id:'seed1', business_name:'Plano Precision HVAC', address:'Plano, TX', phone:'(972) 555-0101', website:'https://example.com', rating:4.3, industry:'HVAC', submarket:'Plano', era_fit_score:84, verdict:'Hot', status:'New', notes:'Missed call complaints in reviews' },
    { place_id:'seed2', business_name:'Frisco Family Dental', address:'Frisco, TX', phone:'(214) 555-0188', website:'https://example.org', rating:4.0, industry:'Dental', submarket:'Frisco', era_fit_score:69, verdict:'Warm', status:'Contacted', notes:'' },
    { place_id:'seed3', business_name:'Arlington Auto Clinic', address:'Arlington, TX', phone:'(817) 555-0137', website:'', rating:3.8, industry:'Auto Repair', submarket:'Arlington', era_fit_score:58, verdict:'Warm', status:'Replied', notes:'Owner asked for demo' }
  ].forEach((x)=>seed.run(x));
}

export default db;
