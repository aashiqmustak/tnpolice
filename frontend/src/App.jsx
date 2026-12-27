import React, { useState } from 'react'
import { Navigate, Route, Routes, NavLink, Outlet, useNavigate, Link } from 'react-router-dom'
import { api, clearSession, fmtTime, getToken, getUser, setSession, useData, useLive } from './api.js'
import { Badge, Button, Field, cx, inputCls, ErrorNote } from './components/ui.jsx'
import Overview from './pages/Overview.jsx'
import Cases, { CaseWorkspace } from './pages/Cases.jsx'
import Conversations, { ConversationView } from './pages/Conversations.jsx'
import Leads from './pages/Leads.jsx'
import Profiles, { ProfileView } from './pages/Profiles.jsx'
import GraphPage from './pages/GraphPage.jsx'
import Reports from './pages/Reports.jsx'
import Approvals from './pages/Approvals.jsx'
import Audit from './pages/Audit.jsx'
import SafetyLab from './pages/SafetyLab.jsx'
import Simulator from './pages/Simulator.jsx'

const NAV = [
  ['/', 'Overview', '▦'], ['/cases', 'Cases', '▤'], ['/approvals', 'Approvals', '✔'], ['/conversations', 'Conversations', '✉'], ['/profiles', 'Suspect Profiles', '☷'], ['/leads', 'Leads', '◎'],
  ['/graph', 'Relationship Graph', '⌬'], ['/reports', 'Reports & Action Packs', '▣'], ['/audit', 'Audit & Integrity', '⛓'], ['/safety', 'Safety Lab', '⛨'],
]
const ROLE = { io: 'Investigating Officer', supervisor: 'Supervisor', auditor: 'Auditor', admin: 'Administrator' }

function Login() {
  const [u, setU] = useState('io'); const [p, setP] = useState(import.meta.env.DEV ? 'sentinel123' : ''); const [err, setErr] = useState(''); const nav = useNavigate()
  const submit = async e => {
    e.preventDefault()
    try { const r = await api('/auth/login', { method: 'POST', body: { username: u, password: p } }); setSession(r.token, r.user); nav('/') } catch (x) { setErr(x.message) }
  }
  return (
    <div className="flex min-h-full items-center justify-center bg-navy-950 p-6" style={{ backgroundImage: 'radial-gradient(circle at 20% 10%, #12315c 0, transparent 45%)' }}>
      <div className="w-[400px] rounded-lg bg-white shadow-2xl">
        <div className="rounded-t-lg bg-navy-900 px-6 py-5 text-white">
          <div className="text-[11px] tracking-[.2em] text-white/60 uppercase">Cyber Crime Investigation Support</div>
          <div className="mt-1 text-2xl font-semibold">SIDAZ Sentinel</div>
          <div className="mt-1 text-xs text-white/70">Agentic AI honeypot for lead generation</div>
        </div>
        <form onSubmit={submit} className="space-y-3 p-6">
          <ErrorNote error={err} />
          <Field label="User ID"><input className={inputCls} value={u} onChange={e => setU(e.target.value)} autoFocus /></Field>
          <Field label="Password"><input type="password" className={inputCls} value={p} onChange={e => setP(e.target.value)} /></Field>
          <Button kind="primary" className="w-full">Sign in</Button>
          {import.meta.env.DEV && <div className="rounded border border-slate-200 bg-slate-50 p-2.5 text-[11px] text-slate-600">
            <b>Demo accounts</b> (password <span className="mono">sentinel123</span>): <span className="mono">io</span>, <span className="mono">supervisor</span>, <span className="mono">auditor</span>, <span className="mono">admin</span>
          </div>}
          <p className="text-center text-[10px] text-slate-400">CONFIDENTIAL – FOR OFFICIAL USE · Authorised users only · All actions are logged</p>
        </form>
      </div>
    </div>
  )
}

function Toasts() {
  const [items, setItems] = useState([])
  useLive(ev => {
    if (ev.type === 'finding' && ['warn', 'critical'].includes(ev.severity)) {
      const id = Math.random()
      setItems(x => [...x.slice(-3), { id, ...ev }])
      setTimeout(() => setItems(x => x.filter(i => i.id !== id)), 7000)
    }
  })
  return (
    <div className="fixed right-4 bottom-12 z-50 flex w-96 flex-col gap-2 no-print">
      {items.map(i => (
        <Link key={i.id} to={i.conversation_id ? `/conversations/${i.conversation_id}` : '/'} className={cx('slide-in rounded-lg border-l-4 bg-white p-3 text-[13px] shadow-lg', i.severity === 'critical' ? 'border-red-600' : 'border-amber-500')}>
          <div className="mb-0.5 text-[11px] font-bold tracking-wide uppercase" style={{ color: i.severity === 'critical' ? '#dc2626' : '#b45309' }}>{i.finding_type.replace('_', ' ')}</div>
          <div className="line-clamp-3">{i.text}</div>
        </Link>
      ))}
    </div>
  )
}

function Shell() {
  const user = getUser(); const nav = useNavigate()
  const { data: ov } = useData('/overview')
  const [q, setQ] = useState('')
  if (!getToken()) return <Navigate to="/login" />
  const alerts = ov?.alerts?.length || 0
  const search = e => { e.preventDefault(); if (q.trim()) nav('/leads?q=' + encodeURIComponent(q.trim())) }
  return (
    <div className="flex h-full">
      <aside className="flex w-60 shrink-0 flex-col bg-navy-900 text-white no-print">
        <div className="border-b border-white/10 px-4 py-4">
          <div className="text-[10px] tracking-[.22em] text-white/50 uppercase">Cyber Crime Wing</div>
          <div className="text-lg font-semibold">SIDAZ Sentinel</div>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-auto p-2">
          {NAV.map(([to, label, icon]) => (
            <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => cx('flex items-center gap-2.5 rounded px-3 py-2 text-[13px]', isActive ? 'bg-white/12 font-semibold text-white' : 'text-white/70 hover:bg-white/8 hover:text-white')}>
              <span className="w-4 text-center opacity-80">{icon}</span>{label}
              {label === 'Approvals' && ov?.pending_approvals?.length > 0 && <span className="ml-auto rounded bg-amber-500 px-1.5 text-[10px] font-bold">{ov.pending_approvals.length}</span>}
            </NavLink>
          ))}
          <a href={import.meta.env.PROD ? "/dashboard/#/simulator" : "/simulator"} target="_blank" className="mt-3 flex items-center gap-2.5 rounded border border-dashed border-white/25 px-3 py-2 text-[12px] text-white/70 hover:text-white"><span className="w-4 text-center">☏</span>Open chat simulator ↗</a>
        </nav>
        <div className="border-t border-white/10 p-3 text-xs">
          <div className="font-medium">{user?.name}</div>
          <div className="text-white/60">{ROLE[user?.role]}</div>
          <button className="mt-2 text-white/60 underline hover:text-white" onClick={() => { clearSession(); nav('/login') }}>Sign out</button>
        </div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-4 border-b border-slate-300 bg-white px-6 py-2.5 no-print">
          <form onSubmit={search} className="flex-1"><input value={q} onChange={e => setQ(e.target.value)} className={cx(inputCls, 'max-w-md bg-slate-50')} placeholder="Search any UPI ID, phone, URL, handle, name…  (searches all cases)" /></form>
          <Badge tone={ov?.accounts?.some(a => a.status === 'Connected') ? 'green' : 'amber'}>{ov?.accounts?.filter(a => a.status === 'Connected').length || 0} live channel(s)</Badge>
          <Link to="/" className="relative rounded border border-slate-300 px-2.5 py-1 text-[13px]">🔔 Alerts{alerts > 0 && <span className="pulse ml-1.5 rounded-full bg-red-600 px-1.5 text-[11px] font-bold text-white">{alerts}</span>}</Link>
          <div className="text-xs text-slate-500">{new Date().toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })} IST</div>
        </header>
        <main className="scroll-thin flex-1 overflow-auto p-6"><Outlet /></main>
        <footer className="border-t border-slate-300 bg-white px-6 py-1.5 text-center text-[10.5px] tracking-wider text-slate-500 uppercase no-print">
          Confidential – for official use only · Every finding is an investigative lead for human verification, not proof of identity
        </footer>
      </div>
      <Toasts />
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/simulator" element={<Simulator />} />
      <Route element={<Shell />}>
        <Route index element={<Overview />} />
        <Route path="cases" element={<Cases />} />
        <Route path="cases/:id" element={<CaseWorkspace />} />
        <Route path="approvals" element={<Approvals />} />
        <Route path="conversations" element={<Conversations />} />
        <Route path="conversations/:id" element={<ConversationView />} />
        <Route path="profiles" element={<Profiles />} />
        <Route path="profiles/:id" element={<ProfileView />} />
        <Route path="leads" element={<Leads />} />
        <Route path="graph" element={<GraphPage />} />
        <Route path="reports" element={<Reports />} />
        <Route path="audit" element={<Audit />} />
        <Route path="safety" element={<SafetyLab />} />
      </Route>
    </Routes>
  )
}
