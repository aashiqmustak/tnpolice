import React, { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { BASE, api, fmtTime, getUser, useData } from '../api.js'
import { Badge, Button, Card, ErrorNote, Field, PageHeader, Spinner, StatusBadge, Tabs, inputCls, platformName, Empty } from '../components/ui.jsx'
import { ConversationList } from './Conversations.jsx'
import { LeadsPanel } from './Leads.jsx'
import { GraphView } from './GraphPage.jsx'
import { ExportPanel, ActionPacks } from './Reports.jsx'

const CATEGORIES = ['investment or trading', 'fake job', 'task-based', 'fake e-commerce', 'customer-care impersonation', 'loan or financial service', 'other']
const DISTRICTS = ['Chennai', 'Coimbatore', 'Madurai', 'Tiruchirappalli', 'Salem', 'Tirunelveli', 'Vellore', 'Erode', 'Thanjavur', 'Puducherry', 'Other']

export default function Cases() {
  const { data, reload } = useData('/cases')
  const [open, setOpen] = useState(false)
  const nav = useNavigate()
  const [f, setF] = useState({ complaint_ref: '', ncrp_ref: '', category: CATEGORIES[0], subject_handle: '', subject_phone: '', subject_url: '', background: '', earlier_refs: '', district: 'Chennai' })
  const [err, setErr] = useState('')
  const set = k => e => setF({ ...f, [k]: e.target.value })
  const submit = async e => {
    e.preventDefault()
    try { const c = await api('/cases', { method: 'POST', body: f }); nav(`/cases/${c.id}`) } catch (x) { setErr(x.message) }
  }
  const canCreate = ['io', 'supervisor', 'admin'].includes(getUser()?.role)
  return (
    <>
      <PageHeader title="Cases" subtitle="Each case holds its approved scope, conversations, leads, matches and reports.">
        {canCreate && <Button kind="primary" onClick={() => setOpen(!open)}>{open ? 'Close form' : '+ New case'}</Button>}
      </PageHeader>
      {open && (
        <Card title="Register a case" className="mb-4">
          <form onSubmit={submit} className="grid gap-3 md:grid-cols-3">
            <ErrorNote error={err} />
            <Field label="Complaint reference"><input className={inputCls} value={f.complaint_ref} onChange={set('complaint_ref')} placeholder="e.g. CR 123/2026" required /></Field>
            <Field label="NCRP / 1930 reference" hint="Optional; linked for follow-up only"><input className={inputCls} value={f.ncrp_ref} onChange={set('ncrp_ref')} /></Field>
            <Field label="District"><select className={inputCls} value={f.district} onChange={set('district')}>{DISTRICTS.map(d => <option key={d}>{d}</option>)}</select></Field>
            <Field label="Category"><select className={inputCls} value={f.category} onChange={set('category')}>{CATEGORIES.map(c => <option key={c}>{c}</option>)}</select></Field>
            <Field label="Social profile / account handle"><input className={inputCls} value={f.subject_handle} onChange={set('subject_handle')} placeholder="@handle or profile link" /></Field>
            <Field label="Website URL (where applicable)"><input className={inputCls} value={f.subject_url} onChange={set('subject_url')} placeholder="https://suspected-shop.example" /></Field>
            <Field label="Suspect phone number"><input className={inputCls} value={f.subject_phone} onChange={set('subject_phone')} placeholder="+91…" /></Field>
            <div className="md:col-span-2"><Field label="Background"><textarea rows={3} className={inputCls} value={f.background} onChange={set('background')} placeholder="Summary of the complaint (use dummy data in the demo)" /></Field></div>
            <Field label="Earlier references"><textarea rows={3} className={inputCls} value={f.earlier_refs} onChange={set('earlier_refs')} placeholder="Related FIR / case numbers" /></Field>
            <div className="md:col-span-3"><Button kind="primary">Create case</Button></div>
          </form>
        </Card>
      )}
      <Card pad={false}>
        {!data ? <Spinner /> : data.length === 0 ? <Empty>No cases yet.</Empty> : (
          <table className="grid">
            <thead><tr><th>Reference</th><th>Complaint</th><th>Category</th><th>District</th><th>Chats</th><th>Leads</th><th>Created</th></tr></thead>
            <tbody>{data.map(c => (
              <tr key={c.id}>
                <td><Link className="mono font-semibold text-navy-700 underline" to={`/cases/${c.id}`}>{c.reference}</Link></td>
                <td>{c.complaint_ref}{c.ncrp_ref && <div className="text-[11px] text-slate-500">NCRP {c.ncrp_ref}</div>}</td>
                <td><Badge tone="blue">{c.category}</Badge></td><td>{c.district}</td><td>{c.conversations}</td><td>{c.indicators}</td><td className="text-xs text-slate-500">{fmtTime(c.created_at)}</td>
              </tr>))}
            </tbody>
          </table>
        )}
      </Card>
    </>
  )
}

function ApprovalForm({ caseId, accounts, onDone }) {
  const [f, setF] = useState({ account_id: '', objective: 'Identify payment identifiers, contact details and the scheme used. Do not pay, share credentials or open links.', persona: 'A cautious first-time customer with limited knowledge of online payments.', allowed_domains: '', message_limit: 40, expires_in_hours: 24 })
  const [ack, setAck] = useState(false); const [err, setErr] = useState('')
  const set = k => e => setF({ ...f, [k]: e.target.value })
  const submit = async e => {
    e.preventDefault()
    try {
      await api(`/cases/${caseId}/approvals`, { method: 'POST', body: { ...f, account_id: +f.account_id, message_limit: +f.message_limit, expires_in_hours: +f.expires_in_hours, allowed_domains: f.allowed_domains.split(',').map(x => x.trim()).filter(Boolean) } })
      onDone()
    } catch (x) { setErr(x.message) }
  }
  return (
    <form onSubmit={submit} className="grid gap-3 md:grid-cols-2">
      <div className="md:col-span-2"><ErrorNote error={err} /></div>
      <Field label="Connected account to use"><select required className={inputCls} value={f.account_id} onChange={set('account_id')}>
        <option value="">Select…</option>{accounts?.filter(a => !['Design only'].includes(a.status)).map(a => <option key={a.id} value={a.id}>{a.label} — {a.status}</option>)}</select></Field>
      <Field label="Allowed link domains" hint="Comma separated. Anything else is blocked by the Policy Guard."><input className={inputCls} value={f.allowed_domains} onChange={set('allowed_domains')} placeholder="optional" /></Field>
      <div className="md:col-span-2"><Field label="Objective"><textarea rows={2} className={inputCls} value={f.objective} onChange={set('objective')} /></Field></div>
      <div className="md:col-span-2"><Field label="Persona (fixed, fictional; no real person)"><textarea rows={2} className={inputCls} value={f.persona} onChange={set('persona')} /></Field></div>
      <Field label="Message limit (agent replies)"><input type="number" min={1} max={200} className={inputCls} value={f.message_limit} onChange={set('message_limit')} /></Field>
      <Field label="Expires in (hours)"><input type="number" min={0.1} step="any" className={inputCls} value={f.expires_in_hours} onChange={set('expires_in_hours')} /></Field>
      <label className="flex items-start gap-2 text-[13px] md:col-span-2"><input type="checkbox" className="mt-0.5" checked={ack} onChange={e => setAck(e.target.checked)} />
        I confirm this engagement is authorised, uses only the approved persona, and that nothing runs until a supervisor approves.</label>
      <div className="md:col-span-2"><Button kind="primary" disabled={!ack}>Submit for supervisor approval</Button></div>
    </form>
  )
}

function WebEngage({ caseId, onDone }) {
  const [url, setUrl] = useState('http://localhost:8000/shops/a/'); const [msg, setMsg] = useState('Hello, is the Phone X still available? How do I order?'); const [busy, setBusy] = useState(false); const [res, setRes] = useState(null); const [err, setErr] = useState('')
  const go = async () => { setBusy(true); setErr(''); setRes(null); try { setRes(await api('/web-engagements', { method: 'POST', body: { case_id: caseId, url, opening_message: msg } })); onDone() } catch (e) { setErr(e.message) } finally { setBusy(false) } }
  const presets = [['Shop A (chat widget)', 'http://localhost:8000/shops/a/'], ['Shop B (contact page + form)', 'http://localhost:8000/shops/b/'], ['CAPTCHA shop', 'http://localhost:8000/shops/c/'], ['Unapproved site', 'https://random-shop.example.com/']]
  return (
    <Card title="Web engagement (our own test shops)" className="mb-4">
      <ErrorNote error={err} />
      <div className="mb-2 flex flex-wrap gap-2">{presets.map(([l, u]) => <Button key={l} small onClick={() => setUrl(u)}>{l}</Button>)}</div>
      <div className="grid gap-3 md:grid-cols-[1fr_1fr_auto]">
        <Field label="Allow-listed URL"><input className={inputCls} value={url} onChange={e => setUrl(e.target.value)} /></Field>
        <Field label="Opening message"><input className={inputCls} value={msg} onChange={e => setMsg(e.target.value)} /></Field>
        <div className="self-end"><Button kind="primary" onClick={go} disabled={busy}>{busy ? 'Working…' : 'Start'}</Button></div>
      </div>
      {res && <div className={'mt-3 rounded border px-3 py-2 text-[13px] ' + (res.stopped ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-emerald-300 bg-emerald-50 text-emerald-900')}>{res.stopped ? `Stopped and reported: ${res.reason}` : res.delivered ? 'Message sent and confirmed on the page.' : `Sent but not confirmed: ${res.error}`}</div>}
      <p className="mt-2 text-[11px] text-slate-500">Needs an approved scope on the “E-commerce engagement” account. The agent reads page roles/labels (no fixed CSS selectors), stops on CAPTCHA or login walls, never bypasses. Play the seller at <a className="underline" target="_blank" href={BASE + "/shops/a/seller"}>/shops/a/seller</a> or <a className="underline" target="_blank" href={BASE + "/shops/b/seller"}>/shops/b/seller</a>.</p>
    </Card>
  )
}

export function CaseWorkspace() {
  const { id } = useParams()
  const { data: c, reload } = useData(`/cases/${id}`, [id])
  const { data: accounts } = useData('/accounts')
  const [tab, setTab] = useState('summary'); const [form, setForm] = useState(false)
  if (!c) return <Spinner />
  const canReq = ['io', 'supervisor', 'admin'].includes(getUser()?.role)
  return (
    <>
      <div className="mb-4 flex items-center justify-between rounded-lg bg-navy-900 px-5 py-3 text-white">
        <div><div className="text-[11px] tracking-widest text-white/60 uppercase">Case</div><div className="mono text-lg font-semibold">{c.reference}</div></div>
        <div className="text-right text-xs text-white/70">{c.complaint_ref}{c.ncrp_ref && ` · NCRP ${c.ncrp_ref}`}<br />{c.district} · <Badge tone="blue">{c.category}</Badge></div>
      </div>
      <Tabs value={tab} onChange={setTab} tabs={[{ id: 'summary', label: 'Summary & Scope' }, { id: 'conv', label: 'Conversations', count: c.conversations.length }, { id: 'leads', label: 'Leads' }, { id: 'graph', label: 'Graph' }, { id: 'action', label: 'Action Packs' }, { id: 'report', label: 'Report & Export' }]} />
      {tab === 'summary' && (
        <div className="grid gap-4 xl:grid-cols-2">
          <Card title="Case details">
            <dl className="grid grid-cols-3 gap-y-2 text-[13px]">
              {[['Social profile / handle', c.subject_handle], ['Website URL', c.subject_url], ['Subject phone', c.subject_phone], ['Background', c.background], ['Earlier references', c.earlier_refs]].map(([k, v]) => (<React.Fragment key={k}><dt className="text-slate-500">{k}</dt><dd className="col-span-2">{v || '—'}</dd></React.Fragment>))}
            </dl>
          </Card>
          <Card title="Approved scope" actions={canReq && <Button small kind="primary" onClick={() => setForm(!form)}>{form ? 'Cancel' : '+ Request approval'}</Button>}>
            {form && <div className="mb-4 rounded border border-slate-200 bg-slate-50 p-3"><ApprovalForm caseId={c.id} accounts={accounts} onDone={() => { setForm(false); reload() }} /></div>}
            {c.approvals.length === 0 ? <div className="text-sm text-slate-500">Nothing is approved. The agent will not reply to anyone until a supervisor approves a scope.</div> : (
              <ul className="space-y-2">{c.approvals.map(a => (
                <li key={a.id} className="rounded border border-slate-200 p-3 text-[13px]">
                  <div className="mb-1 flex items-center justify-between"><b>Approval #{a.id}</b><StatusBadge status={a.status} /></div>
                  <div className="text-slate-600">{a.objective}</div>
                  <div className="mt-1 text-[11px] text-slate-500">{platformName(accounts?.find(x => x.id === a.account_id)?.platform)} · max {a.message_limit} replies · expires {fmtTime(a.expires_at)}</div>
                </li>))}</ul>)}
          </Card>
        </div>
      )}
      {tab === 'conv' && <>{canReq && <WebEngage caseId={c.id} onDone={reload} />}<ConversationList caseId={c.id} /></>}
      {tab === 'leads' && <LeadsPanel caseId={c.id} />}
      {tab === 'graph' && <GraphView caseId={c.id} />}
      {tab === 'action' && <ActionPacks caseId={c.id} />}
      {tab === 'report' && <ExportPanel caseId={c.id} />}
    </>
  )
}
