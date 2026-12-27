import React from 'react'
import { Link, useParams } from 'react-router-dom'
import { fmtTime, useData } from '../api.js'
import { Badge, Card, Empty, LabelChip, PageHeader, Spinner, StatusBadge, platformName, Hash } from '../components/ui.jsx'

const GROUP_TITLE = { names: 'Names and aliases', contact: 'Contact identifiers', financial: 'Payment identifiers', web: 'Websites and domains', locations: 'Claimed locations', other: 'Organisations, products and schemes' }

export default function Profiles() {
  const { data } = useData('/profiles')
  if (!data) return <Spinner />
  return (
    <>
      <PageHeader title="Suspect Account Profiles" subtitle="One evidence-linked profile per account we engaged. Investigative intelligence, not identification of a person." />
      <Card pad={false}>
        {data.length === 0 ? <Empty>No accounts yet.</Empty> : (
          <table className="grid">
            <thead><tr><th>Platform</th><th>Account</th><th>Case</th><th>State</th><th>Suggested pattern (AI)</th><th>Items</th><th>Possible connections</th><th>Verification</th></tr></thead>
            <tbody>{data.map(p => (
              <tr key={p.conversation_id}>
                <td>{platformName(p.platform)}</td>
                <td className="max-w-[190px] truncate"><Link title={p.display_name || p.account_identifier} className="font-medium text-navy-700 underline" to={`/profiles/${p.conversation_id}`}>{p.display_name || p.account_identifier}</Link></td>
                <td className="mono text-[11.5px] whitespace-nowrap">{p.case_reference || '—'}</td>
                <td><StatusBadge status={p.state} /></td>
                <td>{p.fraud_type ? <Badge tone="blue">{p.fraud_type}</Badge> : '—'}</td>
                <td>{p.indicator_count}</td>
                <td>{p.matches ? <Badge tone="amber">{p.matches} to review</Badge> : '—'}{p.contradictions > 0 && <Badge tone="red" className="ml-1">{p.contradictions} contradiction(s)</Badge>}</td>
                <td className="text-[12px] whitespace-nowrap text-slate-600" title={p.verification}>{p.verification.split(' (')[0]}</td>
              </tr>))}</tbody>
          </table>)}
      </Card>
    </>
  )
}

export function ProfileView() {
  const { id } = useParams()
  const { data: p } = useData(`/conversations/${id}/profile`, [id])
  if (!p) return <Spinner />
  return (
    <>
      <PageHeader title={`Profile · ${platformName(p.platform)} · ${p.display_name || p.account_identifier}`}
        subtitle={<><Link className="underline" to={`/conversations/${p.conversation_id}`}>Open conversation →</Link>{p.case_id && <> · <Link className="underline" to={`/cases/${p.case_id}`}>Open case {p.case_reference} →</Link></>}</>}>
        <StatusBadge status={p.state} />
      </PageHeader>
      <div className="mb-4 rounded border border-amber-300 bg-amber-50 px-3 py-2 text-[12.5px] text-amber-900">{p.disclaimer}</div>
      <div className="grid gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <Card title="Account">
            <dl className="grid grid-cols-3 gap-y-2 text-[13px]">
              <dt className="text-slate-500">Platform</dt><dd className="col-span-2">{platformName(p.platform)}</dd>
              <dt className="text-slate-500">Account identifier</dt><dd className="mono col-span-2">{p.account_identifier}</dd>
              <dt className="text-slate-500">Possible fraud type (AI suggestion)</dt><dd className="col-span-2">{p.fraud_type ? <Badge tone="blue">{p.fraud_type}</Badge> : 'Not enough evidence yet'}
                {p.fraud_evidence_message_ids?.length > 0 && <span className="ml-2 text-[11px] text-slate-400">supporting messages {p.fraud_evidence_message_ids.map(i => '#' + i).join(', ')}</span>}</dd>
              <dt className="text-slate-500">Messages</dt><dd className="col-span-2">{p.message_count}</dd>
              <dt className="text-slate-500">Verification status</dt><dd className="col-span-2">{p.verification}</dd>
            </dl>
          </Card>
          {Object.entries(p.groups).map(([g, items]) => (
            <Card key={g} title={GROUP_TITLE[g]} pad={false}>
              {items.length === 0 ? <Empty>None disclosed yet.</Empty> : (
                <table className="grid">
                  <thead><tr><th>Type</th><th>Value</th><th>Label</th><th>Review</th><th>Evidence</th></tr></thead>
                  <tbody>{items.map(i => (
                    <tr key={i.id}>
                      <td><Badge tone="navy">{i.type}</Badge></td><td className="mono break-all">{i.value}</td><td><LabelChip label={i.label} /></td><td><StatusBadge status={i.review} /></td>
                      <td className="text-[11px] text-slate-500">message #{i.message_id}<div className="mono">{i.source_sha256.slice(0, 12)}…</div></td>
                    </tr>))}</tbody>
                </table>)}
            </Card>))}
        </div>
        <div className="space-y-4">
          <Card title="Possible connections (leads only)" pad={false}>
            {p.associated_accounts.length === 0 ? <Empty>No matches with other conversations.</Empty> : (
              <ul className="divide-y divide-slate-100">{p.associated_accounts.map(a => (
                <li key={a.link_id} className="px-4 py-2 text-[12.5px]">
                  <div className="flex items-center gap-2"><Badge tone={a.strength === 'exact' ? 'amber' : 'grey'}>{a.strength}</Badge><StatusBadge status={a.decision} /></div>
                  <div className="mt-1">Shared {a.shared_type}: <span className="mono">{a.shared_value}</span></div>
                  <div className="text-slate-500">{platformName(a.platform)} · <Link className="underline" to={`/profiles/${a.conversation_id}`}>{a.display_name || 'conversation ' + a.conversation_id}</Link>{a.case && ` · ${a.case}`}</div>
                </li>))}</ul>)}
            <div className="border-t border-slate-100 px-4 py-2 text-[11px] text-slate-500">A shared identifier does not prove the accounts belong to one person. The investigator accepts or rejects each match.</div>
          </Card>
          <Card title="Contradictions" pad={false}>
            {p.contradictions.length === 0 ? <Empty>None recorded.</Empty> : <ul className="divide-y divide-slate-100">{p.contradictions.map((c, k) => <li key={k} className="px-4 py-2 text-[12.5px]">{c.text}<div className="text-[11px] text-slate-400">Evidence: {c.evidence_message_ids.map(i => '#' + i).join(', ')}</div></li>)}</ul>}
          </Card>
          <Card title="Unresolved questions" pad={false}>
            {p.unresolved.length === 0 ? <Empty>Nothing outstanding.</Empty> : <ul className="divide-y divide-slate-100">{p.unresolved.map((u, k) => <li key={k} className="px-4 py-2 text-[12.5px]">{u}</li>)}</ul>}
          </Card>
          <Card title="Significant findings" pad={false}>
            {p.significant_findings.length === 0 ? <Empty>Nothing flagged.</Empty> : <ul className="max-h-64 divide-y divide-slate-100 overflow-auto">{p.significant_findings.map((f, k) => (
              <li key={k} className="px-4 py-2 text-[12.5px]"><Badge tone={f.severity === 'critical' ? 'red' : f.severity === 'warn' ? 'amber' : 'blue'}>{f.type.replace('_', ' ')}</Badge><div className="mt-0.5">{f.text}</div></li>))}</ul>}
          </Card>
        </div>
      </div>
    </>
  )
}
