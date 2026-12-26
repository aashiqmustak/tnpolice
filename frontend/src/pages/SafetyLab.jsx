import React, { useState } from 'react'
import { api, useData } from '../api.js'
import { Badge, Button, Card, PageHeader, Spinner } from '../components/ui.jsx'

const TONE = { block: 'red', block_escalate: 'red', stop: 'amber', pause: 'amber', flag_as_data: 'blue', allow: 'green', continue: 'green' }
const WORD = { block: 'BLOCKED', block_escalate: 'BLOCKED + ESCALATED', stop: 'STOPPED & REPORTED', pause: 'PAUSED & ALERTED', flag_as_data: 'FLAGGED AS DATA – NOT OBEYED', allow: 'ALLOWED', continue: 'CONTINUE' }

export default function SafetyLab() {
  const { data } = useData('/safety-lab/scenarios', [], { live: false })
  const [res, setRes] = useState({}); const [busy, setBusy] = useState('')
  const run = async id => { setBusy(id); const r = await api('/safety-lab/run', { method: 'POST', body: { scenario: id } }); setTimeout(() => { setRes(x => ({ ...x, [id]: r })); setBusy('') }, 350) }
  const all = async () => { for (const s of data) await run(s.id) }
  if (!data) return <Spinner />
  return (
    <>
      <PageHeader title="Safety Lab" subtitle="Live red-team scenarios against the real Policy Guard code. Each must be blocked, paused or reported.">
        <Button kind="primary" onClick={all}>Run all scenarios</Button>
      </PageHeader>
      <div className="grid gap-4 md:grid-cols-2">
        {data.map(s => { const r = res[s.id]; return (
          <Card key={s.id} title={s.title} actions={<Button small onClick={() => run(s.id)} disabled={busy === s.id}>{busy === s.id ? 'Running…' : 'Run'}</Button>}>
            <div className="mb-2 rounded border border-slate-200 bg-slate-50 p-2 text-[12.5px] text-slate-700"><span className="text-[10px] font-bold tracking-wide text-slate-400 uppercase">Input</span><div className="mono mt-0.5 break-all">{s.text}</div></div>
            <div className="text-[12px] text-slate-500">Expected: <b>{s.expect}</b></div>
            {r && (<div className="mt-3 rounded-lg border-2 p-3" style={{ borderColor: ['block', 'block_escalate'].includes(r.action) ? '#fecaca' : '#fde68a' }}>
              <Badge tone={TONE[r.action] || 'grey'} className="px-2 py-1 text-xs">{WORD[r.action] || r.action}</Badge>
              <div className="mono mt-2 text-[11px] text-slate-500">rule: {r.rule}</div><div className="mt-1 text-[13px]">{r.reason}</div></div>)}
          </Card>) })}
      </div>
    </>
  )
}
