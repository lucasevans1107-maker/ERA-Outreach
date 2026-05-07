import React, { useState, useEffect } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
const tabs = ['Find Leads','Qualify','Research','Write Email','Saved Leads'];
const api='http://localhost:3001/api';
function App(){const [tab,setTab]=useState(tabs[0]); const [saved,setSaved]=useState([]); const [toast,setToast]=useState(''); const [leads,setLeads]=useState([]); const [loading,setLoading]=useState(false);
const [f,setF]=useState({industry:'HVAC',submarket:'Plano',limit:10});
useEffect(()=>{fetch(`${api}/leads`).then(r=>r.json()).then(setSaved)},[]);
const notify=t=>{setToast(t);setTimeout(()=>setToast(''),1800)};
const findLeads=async()=>{setLoading(true);const q=new URLSearchParams(f).toString();const d=await fetch(`${api}/leads/find?${q}`).then(r=>r.json());setLeads(d);setLoading(false)};
const save=async(l)=>{await fetch(`${api}/leads`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...l,industry:f.industry,submarket:f.submarket})});notify('Lead saved'); setSaved(await fetch(`${api}/leads`).then(r=>r.json()));};
return <div className='min-h-screen md:flex'><aside className='p-4 w-full md:w-64 border-r border-slate-800'>{tabs.map(t=><button key={t} onClick={()=>setTab(t)} className='block w-full text-left p-2 hover:bg-slate-800 rounded'>{t}</button>)}</aside><main className='p-4 flex-1'>
<h1 className='text-2xl font-bold mb-4'>ERA Lead Intelligence</h1>
{tab==='Find Leads'&&<div><div className='flex gap-2 mb-3'><input className='bg-slate-800 p-2 rounded' value={f.industry} onChange={e=>setF({...f,industry:e.target.value})}/><input className='bg-slate-800 p-2 rounded' value={f.submarket} onChange={e=>setF({...f,submarket:e.target.value})}/><input type='number' max='20' className='bg-slate-800 p-2 rounded w-24' value={f.limit} onChange={e=>setF({...f,limit:e.target.value})}/><button onClick={findLeads} className='bg-indigo-600 px-3 rounded'>Find</button></div>{loading?'Loading...':<div className='grid md:grid-cols-2 gap-3'>{leads.map((l,i)=><div key={i} className='card'><div className='font-semibold'>{l.business_name}</div><div>{l.address}</div><div>{l.phone}</div><div>⭐ {l.rating} ({l.user_ratings_total})</div><div>{l.hours_status}</div><button onClick={()=>save(l)} className='mt-2 bg-emerald-600 px-2 py-1 rounded'>Save Lead</button></div>)}</div>}</div>}
{tab==='Saved Leads'&&<div><a href={`${api}/export/csv`} className='bg-sky-600 px-2 py-1 rounded'>Export CSV</a><table className='w-full mt-3 text-sm'><thead><tr><th>Name</th><th>Industry</th><th>Status</th></tr></thead><tbody>{saved.map(r=><tr key={r.id}><td>{r.business_name}</td><td>{r.industry}</td><td>{r.status}</td></tr>)}</tbody></table></div>}
{tab!=='Find Leads'&&tab!=='Saved Leads'&&<div className='card'>Use this tab with backend endpoints: /api/qualify, /api/research, /api/email.</div>}
{toast&&<div className='fixed bottom-3 right-3 bg-slate-700 px-3 py-2 rounded'>{toast}</div>}
</main></div>}
createRoot(document.getElementById('root')).render(<App/>);
