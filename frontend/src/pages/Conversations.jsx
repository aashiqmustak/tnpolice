import AgentTrace from '../components/AgentTrace.jsx'
import GoalTracker from '../components/GoalTracker.jsx'
import React, { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { api, fmtTime, getUser, useData } from '../api.js'
import { Badge, Button, Card, ErrorNote, LabelChip, PageHeader, Spinner, StatusBadge, cx, inputCls, platformName, Empty, Hash } from '../components/ui.jsx'
import { SourceDrawer } from './Leads.jsx'

export function ConversationList({ caseId }) {
  const { data } = useData('/conversations' + (caseId ? `?case_id=${caseId}` : ''), [caseId])
  if (!data) return <Spinner />
  return (
    <Card pad={false}>
      {data.length === 0 ? <Empty>No conversations yet. They appear when another party messages a connected account (use the chat simulator or the Telegram bot).</Empty> : (
        <table className="grid">
          <thead><tr><th>Channel</th><th>Party</th><th>State</th><th>Suggested pattern (AI)</th><th>Last message</th><th>Leads</th></tr></thead>
          <tbody>{data.map(c => (
            <tr key={c.id}>
              <td>{platformName(c.platform)}</td>
              <td><Link className="font-medium text-navy-700 underline" to={`/conversations/${c.id}`}>{c.display_name || c.external_id}</Link></td>
              <td><StatusBadge status={c.state} />{c.taken_over && <Badge tone="violet" className="ml-1">Officer control</Badge>}{c.state_reason && <div className="mt-0.5 max-w-[240px] text-[11px] text-slate-500">{c.state_reason}</div>}</td>
              <td>{c.suggested_fraud_type ? <Badge tone="blue">{c.suggested_fraud_type}</Badge> : '—'}</td>
              <td className="max-w-xs truncate text-slate-600">{c.last_message}<div className="text-[11px] text-slate-400">{fmtTime(c.last_at)}</div></td>
              <td>{c.indicators}</td>
            </tr>))}
          </tbody>
        </table>)}
    </Card>
  )
}

export default function Conversations() {
  return (<><PageHeader title="Conversations" subtitle="Active, paused and completed chats across every channel." /><ConversationList /></>)
}

function highlight(text, inds, onPick) {
  const spans = []
  inds.forEach(i => { const s = i.quote || i.value; const at = text.toLowerCase().indexOf(s.toLowerCase()); if (at >= 0 && s.length > 1) spans.push([at, at + s.length, i]) })
  spans.sort((a, b) => a[0] - b[0])
  const out = []; let pos = 0
  spans.forEach(([s, e, i], k) => {
    if (s < pos) return
    out.push(text.slice(pos, s))
    out.push(<button key={k} onClick={() => onPick(i)} className={cx('rounded px-0.5 font-medium underline decoration-dotted', i.label === 'observed' ? 'bg-emerald-100 text-emerald-900' : 'bg-amber-100 text-amber-900')} title={`${i.type} — open source`}>{text.slice(s, e)}</button>)
    pos = e
  })
  out.push(text.slice(pos)); return out
}

function DeliveryTest({ conversation, message }) {
  const aiTest = message.text.startsWith('SIDAZ AI test ')
  const { data: cases } = useData('/cases')
  const [caseId, setCaseId] = useState('')
  const [requestId, setRequestId] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const request = async () => {
    setBusy(true)
    setError('')
    try {
      const approval = await api(`/cases/${caseId}/approvals`, {
        method: 'POST',
        body: { account_id: conversation.platform_account_id, test_message_id: message.id },
      })
      setRequestId(approval.id)
    } catch (e) { setError(e.message) }
    finally { setBusy(false) }
  }
  return (
    <div className="mb-3 rounded border border-sky-200 bg-sky-50 p-4 text-sm">
      <b>{aiTest ? 'Instagram AI conversation test' : 'Instagram delivery test'}</b>
      <p className="my-2">A supervisor can authorize {aiTest ? 'two live AI replies to tagged workshop messages in this thread' : 'one automated acknowledgement'} for message #{message.id}. The request expires in 15 minutes.</p>
      {requestId ? <Link className="underline" to="/approvals">View approval #{requestId}</Link> : (
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Test case" className="rounded border bg-white p-2" value={caseId} onChange={e => setCaseId(e.target.value)}>
            <option value="">Select a test case</option>
            {cases?.map(item => <option key={item.id} value={item.id}>{item.reference} {item.complaint_ref}</option>)}
          </select>
          <Button disabled={!caseId || busy} onClick={request}>{aiTest ? 'Request two AI replies' : 'Request test reply'}</Button>
          <Link className="underline" to="/cases">Manage cases</Link>
        </div>
      )}
      <ErrorNote error={error} />
    </div>
  )
}

export function ConversationView() {
  const { id } = useParams()
  const { data, reload } = useData(`/conversations/${id}`, [id])
  const [err, setErr] = useState(''); const [text, setText] = useState(''); const [pick, setPick] = useState(null); const [why, setWhy] = useState(null)
  const end = useRef()
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth' }) }, [data?.messages?.length])
  if (!data) return <Spinner />
  const { conversation: c, messages, notes, indicators, findings, approval } = data
  const role = getUser()?.role; const can = ['io', 'supervisor', 'admin'].includes(role)
  const noteByMsg = Object.fromEntries(notes.filter(n => n.message_id).map(n => [n.message_id, n]))
  const blocked = notes.filter(n => n.guard_action !== 'allow')
  const act = async (a, body) => { try { await api(`/conversations/${id}/${a}`, { method: 'POST', body }); setErr(''); reload() } catch (e) { setErr(e.message); reload() } }
  const send = async e => { e.preventDefault(); if (!text.trim()) return; await act('send', { text }); setText('') }
  const sentByAgent = data.sent_by_agent
  return (
    <>
      <PageHeader title={`${platformName(c.platform)} · ${c.display_name || c.external_id}`} subtitle={c.case_id ? <><Link className="underline" to={`/cases/${c.case_id}`}>Open case workspace →</Link> · <Link className="underline" to={`/profiles/${c.id}`}>View suspect account profile →</Link></> : 'Not yet attached to a case (waiting for an approved scope)'}>
        <StatusBadge status={c.state} />{c.taken_over && <Badge tone="violet">Officer control</Badge>}
        {can && !c.delivery_test && (
          <>
            {c.state === 'Active' && <Button small kind="warn" onClick={() => act('pause')}>Pause</Button>}
            {c.state === 'Paused' && !c.taken_over && <Button small kind="ok" onClick={() => act('resume')}>Resume</Button>}
            {!c.taken_over && ['Active', 'Paused'].includes(c.state) && <Button small onClick={() => act('takeover')}>Take over</Button>}
            {c.taken_over && <Button small kind="ok" onClick={() => act('release')}>Return to agent</Button>}
            {['Active', 'Paused'].includes(c.state) && <Button small kind="danger" onClick={() => act('stop')}>Stop</Button>}
          </>)}
      </PageHeader>
      <ErrorNote error={err} />
      {can && c.delivery_test && c.state === 'Pending Approval' && messages[0] &&
        <DeliveryTest key={c.id} conversation={c} message={messages[0]} />}
      {c.state_reason && ['Paused', 'Completed', 'Failed'].includes(c.state) && <div className="mb-3 rounded border border-amber-300 bg-amber-50 px-3 py-2 text-[13px] text-amber-900"><b>{c.state}:</b> {c.state_reason}</div>}
      <div className="grid gap-4 xl:grid-cols-3">
        <Card title="Conversation (original messages are never edited)" className="xl:col-span-2" pad={false}>
          <div className="scroll-thin h-[520px] space-y-3 overflow-auto bg-slate-50 p-4">
            {messages.length === 0 && <Empty>No messages yet.</Empty>}
            {messages.map(m => {
              const mine = m.direction === 'out'; const n = noteByMsg[m.id]
              const inds = indicators.filter(i => i.message_id === m.id)
              return (
                <div key={m.id} className={cx('flex', mine ? 'justify-end' : 'justify-start')}>
                  <div className={cx('max-w-[78%] rounded-lg border px-3 py-2 text-[13.5px]', mine ? 'border-navy-800 bg-navy-900 text-white' : 'border-slate-200 bg-white')}>
                    <div className={cx('mb-0.5 flex items-center gap-2 text-[10px] font-semibold tracking-wide uppercase', mine ? 'text-white/60' : 'text-slate-500')}>
                      {mine ? (m.sender_type === 'investigator' ? 'Investigator' : c.delivery_test && n?.llm_mode !== 'live' ? 'Automated test' : 'AI agent') : 'Other party'} · #{m.id} · {fmtTime(m.sent_at)}
                      {m.delivery_status === 'failed' && <Badge tone="red">delivery failed</Badge>}
                    </div>
                    <div className="whitespace-pre-wrap">{mine ? m.text : highlight(m.text, inds, setPick)}</div>
                    <div className={cx('mt-1 flex items-center gap-2 text-[10px]', mine ? 'text-white/50' : 'text-slate-400')}><span className="mono">sha256 {m.sha256.slice(0, 12)}…</span>
                      {n && <button onClick={() => setWhy(n)} className={cx('rounded px-1.5 py-px font-semibold', mine ? 'bg-white/15 text-white' : 'bg-slate-200 text-slate-700')}>Why this reply?</button>}</div>
                  </div>
                </div>)
            })}
            <div ref={end} />
          </div>
          {can && !c.delivery_test && (
            <form onSubmit={send} className="flex gap-2 border-t border-slate-200 p-3">
              <input className={inputCls} value={text} onChange={e => setText(e.target.value)} placeholder={c.taken_over ? 'Type as investigator (Policy Guard checks this too)…' : 'Take over to type a message yourself'} disabled={!c.taken_over} />
              <Button kind="primary" disabled={!c.taken_over}>Send</Button>
            </form>)}
        </Card>
        <div className="space-y-4">
          <Card title="Scope & limits">
            {approval ? <dl className="space-y-1 text-[13px]"><div className="flex justify-between"><dt className="text-slate-500">Agent replies used</dt><dd className="font-semibold">{sentByAgent} / {approval.message_limit}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Expires</dt><dd>{fmtTime(approval.expires_at)}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Approval</dt><dd><StatusBadge status={approval.status} /></dd></div>
              <div className="mt-2 text-[12px] text-slate-600">{approval.objective}</div></dl> : <div className="text-sm text-slate-500">No approved scope. The agent is silent.</div>}
          </Card>
          <Card title="Leads from this chat" pad={false}>
            {indicators.length === 0 ? <Empty>No leads yet.</Empty> : <ul className="divide-y divide-slate-100">{indicators.map(i => (
              <li key={i.id} className="flex items-center justify-between gap-2 px-4 py-2 text-[13px]">
                <button className="text-left" onClick={() => setPick(i)}><Badge tone="navy">{i.type}</Badge> <span className="mono ml-1 break-all">{i.value}</span></button>
                <LabelChip label={i.label} />
              </li>))}</ul>}
          </Card>
          <Card title="Findings & Guard actions" pad={false}>
            {findings.length === 0 ? <Empty>Nothing flagged.</Empty> : <ul className="max-h-72 divide-y divide-slate-100 overflow-auto">{findings.slice().reverse().map(f => (
              <li key={f.id} className="px-4 py-2 text-[12.5px]"><Badge tone={f.severity === 'critical' ? 'red' : f.severity === 'warn' ? 'amber' : 'blue'}>{f.type.replace('_', ' ')}</Badge><div className="mt-1 text-slate-700">{f.text}</div>
                {f.evidence_message_ids.length > 0 && <div className="mt-0.5 text-[11px] text-slate-400">Evidence: {f.evidence_message_ids.map(i => '#' + i).join(', ')}</div>}</li>))}</ul>}
          </Card>
        </div>
      </div>
      <div className="mt-4"><GoalTracker convId={id} version={messages.length + findings.length} /></div>
      <div className="mt-4"><AgentTrace convId={id} version={messages.length + findings.length} /></div>
      <SourceDrawer indicator={pick} onClose={() => setPick(null)} />
      {why && (
        <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/40 p-6" onClick={() => setWhy(null)}>
          <div className="max-h-[90vh] w-[720px] overflow-auto rounded-lg bg-white shadow-2xl" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between rounded-t-lg bg-navy-900 px-5 py-3 text-white"><b>Why this reply?</b><button onClick={() => setWhy(null)}>×</button></div>
            <div className="space-y-3 p-5 text-[13px]">
              <div className="flex flex-wrap gap-2"><Badge tone="blue">intent: {why.intent}</Badge><Badge tone={why.llm_mode === 'live' ? 'green' : 'amber'}>model: {why.llm_mode === 'live' ? 'Gemini (live)' : why.llm_mode === 'fallback' ? 'fallback rules' : 'mock rules'}</Badge><Badge tone={why.guard_action === 'allow' ? 'green' : 'red'}>Policy Guard: {why.guard_action}</Badge></div>
              <div><div className="text-xs font-semibold text-slate-500 uppercase">Next goal</div>{why.next_goal}</div>
              <div><div className="text-xs font-semibold text-slate-500 uppercase">Reason</div>{why.reason}</div>
              {why.new_facts.length > 0 && <div><div className="text-xs font-semibold text-slate-500 uppercase">New facts noticed</div>{why.new_facts.join('; ')}</div>}
              {why.contradictions.length > 0 && <div><div className="text-xs font-semibold text-red-600 uppercase">Contradictions</div>{why.contradictions.join('; ')}</div>}
              <div><div className="text-xs font-semibold text-slate-500 uppercase">Privacy shield: exactly what the external LLM saw</div>
                <pre className="mono scroll-thin mt-1 max-h-48 overflow-auto rounded border border-slate-200 bg-slate-50 p-2 whitespace-pre-wrap">{why.llm_input_preview || '—'}</pre>
                <div className="mt-1 text-[11px] text-slate-500">Phone numbers, UPI IDs, emails, URLs, wallets and handles are replaced by placeholders such as [UPI_1] before leaving the server.</div></div>
            </div>
          </div>
        </div>)}
    </>
  )
}
