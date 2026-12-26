import React, { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, fmtTime, getUser, useData } from '../api.js'
import { Badge, Button, Card, Drawer, Empty, LabelChip, PageHeader, Spinner, StatusBadge, cx, inputCls, Hash } from '../components/ui.jsx'

export function SourceDrawer({ indicator, onClose }) {
  const { data } = useData(indicator ? `/indicators/${indicator.id}/source` : '/health', [indicator?.id], { live: false })
  if (!indicator) return null
  return (
    <Drawer open onClose={onClose} title={`Source of ${indicator.type.toUpperCase()}: ${indicator.value}`}>
      {!data?.message ? <Spinner /> : (
        <div className="space-y-4 text-[13px]">
          <div className="flex flex-wrap items-center gap-2"><LabelChip label={data.indicator.label} /><StatusBadge status={data.indicator.review_status} /><span className="text-slate-500">confidence {Math.round(data.indicator.confidence * 100)}%</span></div>
          <div>
            <div className="mb-1 text-xs font-semibold tracking-wide text-slate-500 uppercase">Original message #{data.message.id} · {fmtTime(data.message.sent_at)}</div>
            <div className="rounded border-l-4 border-navy-800 bg-slate-50 p-3 whitespace-pre-wrap">
              {(() => { const t = data.message.text; const s = data.indicator.quote || data.indicator.value; const at = t.toLowerCase().indexOf(s.toLowerCase()); return at < 0 ? t : <>{t.slice(0, at)}<mark className="rounded bg-yellow-200 px-0.5">{t.slice(at, at + s.length)}</mark>{t.slice(at + s.length)}</> })()}
            </div>
            <div className="mono mt-1 text-[11px] text-slate-500">SHA-256 {data.message.sha256}</div>
          </div>
          <div>
            <div className="mb-1 text-xs font-semibold tracking-wide text-slate-500 uppercase">Context</div>
            <ul className="space-y-1">{data.context.map(m => (<li key={m.id} className={cx('rounded px-2 py-1 text-[12.5px]', m.id === data.message.id ? 'bg-yellow-50' : 'bg-slate-50 text-slate-600')}><b>{m.direction === 'in' ? 'Other' : 'Agent'}:</b> {m.text}</li>))}</ul>
          </div>
          {Object.keys(data.indicator.enrichment || {}).length > 0 && (
            <div><div className="mb-1 text-xs font-semibold tracking-wide text-slate-500 uppercase">Enrichment (not an observed fact about the suspect)</div>
              <dl className="rounded border border-slate-200 text-[12.5px]">{Object.entries(data.indicator.enrichment).map(([k, v]) => (<div key={k} className="flex border-b border-slate-100 px-2 py-1 last:border-0"><dt className="w-28 shrink-0 text-slate-500">{k}</dt><dd>{Array.isArray(v) ? (v.join('; ') || '—') : String(v)}</dd></div>))}</dl></div>)}
        </div>)}
    </Drawer>
  )
}

export function LeadsPanel({ caseId, initialQ = '' }) {
  const { data, reload } = useData('/indicators' + (caseId ? `?case_id=${caseId}` : ''), [caseId])
  const [type, setType] = useState(''); const [lab, setLab] = useState(''); const [q, setQ] = useState(initialQ); const [pick, setPick] = useState(null); const [edit, setEdit] = useState(null)
  const can = ['io', 'supervisor', 'admin'].includes(getUser()?.role)
  const rows = useMemo(() => (data || []).filter(i => (!type || i.type === type) && (!lab || i.label === lab) && (!q || (i.value + i.normalised + i.type).toLowerCase().includes(q.toLowerCase()))), [data, type, lab, q])
  const set = async (i, review_status) => { await api(`/indicators/${i.id}`, { method: 'PATCH', body: { review_status } }); reload() }
  const save = async () => { await api(`/indicators/${edit.id}`, { method: 'PATCH', body: { value: edit.value } }); setEdit(null); reload() }
  if (!data) return <Spinner />
  const types = [...new Set(data.map(i => i.type))]
  return (
    <>
      <div className="mb-3 flex flex-wrap gap-2">
        <input className={cx(inputCls, 'max-w-xs')} placeholder="Filter by value…" value={q} onChange={e => setQ(e.target.value)} />
        <select className={cx(inputCls, 'w-40')} value={type} onChange={e => setType(e.target.value)}><option value="">All types</option>{types.map(t => <option key={t}>{t}</option>)}</select>
        <select className={cx(inputCls, 'w-44')} value={lab} onChange={e => setLab(e.target.value)}><option value="">All labels</option><option value="observed">Observed</option><option value="claim">Unverified claim</option></select>
        <div className="ml-auto self-center text-xs text-slate-500">{rows.length} of {data.length} · click a value to open its source message</div>
      </div>
      <Card pad={false}>
        {rows.length === 0 ? <Empty>No leads match.</Empty> : (
          <table className="grid">
            <thead><tr><th>Type</th><th>Value</th><th>Label</th><th>Source</th><th>Review</th><th /></tr></thead>
            <tbody>{rows.map(i => (
              <tr key={i.id}>
                <td><Badge tone="navy">{i.type}</Badge></td>
                <td>{edit?.id === i.id ? <input className={inputCls} value={edit.value} onChange={e => setEdit({ ...edit, value: e.target.value })} /> : <button className="mono text-left font-semibold break-all text-navy-700 underline decoration-dotted" onClick={() => setPick(i)}>{i.value}</button>}
                  {i.enrichment?.region && <div className="text-[11px] text-slate-500">{i.enrichment.region}{i.enrichment.carrier && i.enrichment.carrier !== 'unknown' ? ` · ${i.enrichment.carrier}` : ''}</div>}
                  {i.enrichment?.bank && <div className="text-[11px] text-slate-500">{i.enrichment.bank}</div>}
                  {i.enrichment?.psp_or_bank && <div className="text-[11px] text-slate-500">{i.enrichment.psp_or_bank}</div>}
                </td>
                <td><LabelChip label={i.label} /></td>
                <td className="text-xs text-slate-500">Msg #{i.message_id}<br />Chat {i.conversation_id}</td>
                <td><StatusBadge status={i.review_status} /></td>
                <td className="whitespace-nowrap">{can && (edit?.id === i.id ? <><Button small kind="primary" onClick={save}>Save</Button> <Button small onClick={() => setEdit(null)}>Cancel</Button></> : <>
                  <Button small kind="ok" onClick={() => set(i, 'Accepted')} disabled={i.review_status === 'Accepted'}>Accept</Button>{' '}
                  <Button small kind="danger" onClick={() => set(i, 'Rejected')} disabled={i.review_status === 'Rejected'}>Reject</Button>{' '}
                  <Button small onClick={() => setEdit({ id: i.id, value: i.value })}>Correct</Button></>)}</td>
              </tr>))}</tbody>
          </table>)}
      </Card>
      <SourceDrawer indicator={pick} onClose={() => setPick(null)} />
    </>
  )
}

export default function Leads() {
  const [sp] = useSearchParams()
  return (<><PageHeader title="Leads" subtitle="Every identifier and claim, each opening the exact message it came from. All are leads for verification, not proof." /><LeadsPanel initialQ={sp.get('q') || ''} key={sp.get('q')} /></>)
}
