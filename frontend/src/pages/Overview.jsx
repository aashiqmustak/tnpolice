import React from 'react'
import { Link } from 'react-router-dom'
import { api, fmtTime, useData } from '../api.js'
import { Badge, Button, Card, PageHeader, Spinner, Stat, StatusBadge, platformName } from '../components/ui.jsx'

export default function Overview() {
  const { data, reload } = useData('/overview')
  const { data: health } = useData('/health', [], { live: false })
  if (!data) return <Spinner />
  const m = data.metrics
  const states = data.conversations_by_state
  const ack = async id => { await api(`/findings/${id}/ack`, { method: 'POST' }); reload() }
  const check = async id => { await api(`/accounts/${id}/connect`, { method: 'POST' }); reload() }
  return (
    <>
      <PageHeader title="Operations Overview" subtitle="Connected channels, approvals waiting, alerts needing an officer, and what the system has produced so far.">
        {health && <Badge tone={health.llm === 'live' ? 'green' : 'amber'}>LLM: {health.llm === 'live' ? `Live (${health.model})` : 'Mock mode (no external call)'}</Badge>}
        {health?.orchestrator && <Badge tone={health.orchestrator.mode === 'temporal' ? (health.orchestrator.worker === 'running' ? 'green' : 'amber') : 'grey'} className="ml-2">Orchestration: {health.orchestrator.mode === 'temporal' ? `Temporal (${health.orchestrator.worker})` : 'Inline'}</Badge>}
        {health?.observability && <Badge tone={health.observability.enabled ? 'green' : 'grey'} className="ml-2" title={health.observability.reason || health.observability.host}>Tracing: {health.observability.enabled ? (health.observability.self_hosted ? 'Langfuse (self-hosted)' : 'Langfuse Cloud') : 'Off'}</Badge>}
      </PageHeader>
      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
        <Stat label="Open cases" value={data.cases} />
        <Stat label="Active chats" value={states.Active || 0} />
        <Stat label="Paused – needs officer" value={states.Paused || 0} tone={states.Paused ? 'amber' : undefined} />
        <Stat label="Leads extracted" value={m.indicators} sub={`${m.observed} observed · ${m.accepted} accepted`} />
        <Stat label="Matches to review" value={m.pending_links} sub={`${m.exact_matches} exact`} tone={m.pending_links ? 'amber' : undefined} />
        <Stat label="Policy Guard actions" value={m.guard_blocks + m.injections_flagged} sub={`${m.guard_blocks} blocked · ${m.injections_flagged} injections`} />
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <Card title="Channel status" className="xl:col-span-2" pad={false}>
          <table className="grid">
            <thead><tr><th>Channel</th><th>Status</th><th>Round trip</th><th>Notes</th><th /></tr></thead>
            <tbody>
              {data.accounts.map(a => (
                <tr key={a.id}>
                  <td className="font-medium">{a.label}</td>
                  <td><StatusBadge status={a.integration_status || a.status} />{a.integration_detail && <div className="mt-0.5 max-w-[170px] text-[10.5px] leading-tight text-slate-500">{a.integration_detail}</div>}</td>
                  <td className="text-xs text-slate-500">{['telegram', 'messenger'].includes(a.platform) ? `in ${a.verified_inbound ? '✔' : '–'} · out ${a.verified_outbound ? '✔' : '–'}` : '—'}</td>
                  <td className="max-w-[320px] text-xs text-slate-600">{a.note}{a.capabilities?.reason ? <div className="text-slate-400">{a.capabilities.reason}</div> : null}</td>
                  <td>{!['instagram', 'whatsapp', 'x'].includes(a.platform) && <Button small onClick={() => check(a.id)}>Check</Button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="border-t border-slate-200 bg-slate-50 px-4 py-2 text-[11px] text-slate-500">A channel shows <b>Connected</b> only after a real message has been received and a reply delivered through it. “Simulator” and “Design only” are never counted as live.</div>
        </Card>
        <Card title="Alerts needing attention" pad={false}>
          {data.alerts.length === 0 && <div className="p-6 text-center text-sm text-slate-500">No open alerts.</div>}
          <ul className="divide-y divide-slate-100">
            {data.alerts.map(f => (
              <li key={f.id} className="p-3 text-[13px]">
                <div className="mb-1 flex items-center justify-between"><Badge tone={f.severity === 'critical' ? 'red' : 'amber'}>{f.type.replace('_', ' ')}</Badge><span className="text-[11px] text-slate-400">{fmtTime(f.created_at)}</span></div>
                <div className="text-slate-700">{f.text}</div>
                <div className="mt-1.5 flex gap-2">
                  {f.conversation_id && <Link className="text-xs font-medium text-navy-700 underline" to={`/conversations/${f.conversation_id}`}>Open conversation</Link>}
                  <button className="text-xs text-slate-500 underline" onClick={() => ack(f.id)}>Acknowledge</button>
                </div>
              </li>
            ))}
          </ul>
        </Card>
      </div>
      {data.pending_approvals.length > 0 && (
        <Card title="Approvals waiting for a supervisor" className="mt-4" pad={false}>
          <table className="grid"><tbody>{data.pending_approvals.map(a => (
            <tr key={a.id}><td>Approval #{a.id}</td><td>Case #{a.case_id}</td><td className="max-w-md">{a.objective}</td><td>Limit {a.message_limit} msgs</td><td><Link className="font-medium text-navy-700 underline" to="/approvals">Review</Link></td></tr>
          ))}</tbody></table>
        </Card>
      )}
    </>
  )
}
