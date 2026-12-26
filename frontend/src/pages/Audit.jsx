import React, { useState } from 'react'
import { api, fmtTime, getUser, useData } from '../api.js'
import { Badge, Button, Card, Empty, ErrorNote, PageHeader, Spinner } from '../components/ui.jsx'

export default function Audit() {
  const { data, reload } = useData('/audit?limit=300')
  const [ver, setVer] = useState(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('')
  const role = getUser()?.role
  const verify = async () => { setBusy(true); await new Promise(r => setTimeout(r, 500)); setVer(await api('/audit/verify')); setBusy(false) }
  const tamper = async () => { try { const r = await api('/audit/demo-tamper', { method: 'POST', body: {} }); setErr(`Demo: row #${r.tampered_row} was edited directly in the database. Run the verifier.`); setVer(null); reload() } catch (e) { setErr(e.message) } }
  const repair = async () => { await api('/audit/demo-repair', { method: 'POST' }); setErr(''); setVer(null); reload() }
  if (!data) return role === 'io' ? <Empty>Audit log is visible to auditors, supervisors and administrators.</Empty> : <Spinner />
  return (
    <>
      <PageHeader title="Audit & Integrity" subtitle="Every action is chained: each row's hash covers the one before it, so a later edit is detectable." />
      <Card className="mb-4">
        <div className="flex flex-wrap items-center gap-3">
          <Button kind="primary" onClick={verify} disabled={busy}>{busy ? 'Verifying…' : 'Verify audit chain'}</Button>
          {ver && (ver.ok ? <Badge tone="green" className="px-3 py-1 text-[13px]">✔ Chain intact · {ver.checked} entries checked</Badge> : <Badge tone="red" className="px-3 py-1 text-[13px]">✘ TAMPERING DETECTED at entry #{ver.broken_at}: {ver.reason}</Badge>)}
          {ver?.head && <span className="mono text-[11px] text-slate-500">head {ver.head.slice(0, 24)}…</span>}
          {['admin', 'auditor'].includes(role) && <div className="ml-auto flex gap-2"><Button small kind="warn" onClick={tamper}>Demo: tamper with a row</Button><Button small onClick={repair}>Restore</Button></div>}
        </div>
        {err && <div className="mt-3"><ErrorNote error={err} /></div>}
      </Card>
      <Card title={`Audit log (${data.total} entries, newest first)`} pad={false}>
        <div className="sticky-head max-h-[560px] overflow-auto">
          <table className="grid"><thead><tr><th>#</th><th>Time (IST)</th><th>Actor</th><th>Action</th><th>Target</th><th>Details</th><th>Hash</th></tr></thead>
            <tbody>{data.rows.map(r => (<tr key={r.id} className={ver && !ver.ok && ver.broken_at === r.id ? 'bg-red-50' : ''}><td>{r.id}</td><td className="text-xs whitespace-nowrap">{fmtTime(r.time)}</td><td>{r.actor}</td><td className="mono">{r.action}</td><td className="mono text-xs">{r.target}</td>
              <td className="mono max-w-sm truncate text-[11px] text-slate-500" title={JSON.stringify(r.details)}>{JSON.stringify(r.details)}</td><td className="mono text-[11px] text-slate-400">{r.hash.slice(0, 12)}…</td></tr>))}</tbody></table>
        </div>
      </Card>
    </>
  )
}
