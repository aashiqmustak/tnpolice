import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtTime, getUser, useData } from '../api.js'
import { Button, Card, ErrorNote, PageHeader, Spinner, StatusBadge, platformName, Empty } from '../components/ui.jsx'

export default function Approvals() {
  const { data, reload } = useData('/approvals')
  const { data: accounts } = useData('/accounts')
  const [err, setErr] = useState('')
  const role = getUser()?.role
  const can = ['supervisor', 'admin'].includes(role)
  const decide = async (id, decision) => { try { await api(`/approvals/${id}/decision`, { method: 'POST', body: { decision } }); setErr(''); reload() } catch (e) { setErr(e.message) } }
  if (!data) return <Spinner />
  return (
    <>
      <PageHeader title="Approvals" subtitle="Nothing runs before a supervisor approves the scope. The requester cannot approve their own request." />
      <ErrorNote error={err} />
      {!can && <div className="mb-3 rounded border border-amber-200 bg-amber-50 px-3 py-2 text-[13px] text-amber-900">You are signed in as {role}. Sign in as <b>supervisor</b> to approve or reject.</div>}
      <Card pad={false}>
        {data.length === 0 ? <Empty>No approval requests.</Empty> : (
          <table className="grid">
            <thead><tr><th>#</th><th>Case</th><th>Channel</th><th>Objective & limits</th><th>Expires</th><th>Status</th><th /></tr></thead>
            <tbody>{data.map(a => (
              <tr key={a.id}>
                <td>#{a.id}</td><td><Link className="mono text-navy-700 underline" to={`/cases/${a.case_id}`}>Case {a.case_id}</Link></td>
                <td>{platformName(accounts?.find(x => x.id === a.account_id)?.platform)}</td>
                <td className="max-w-md"><div>{a.objective}</div><div className="mt-1 text-[11px] text-slate-500">Persona: {a.persona || '—'} · max {a.message_limit} replies{a.allowed_domains.length ? ` · links: ${a.allowed_domains.join(', ')}` : ' · no links allowed'}</div></td>
                <td className="text-xs">{fmtTime(a.expires_at)}</td><td><StatusBadge status={a.status} /></td>
                <td className="whitespace-nowrap">
                  {can && a.status === 'Requested' && (<><Button small kind="ok" onClick={() => decide(a.id, 'approve')}>Approve</Button> <Button small kind="danger" onClick={() => decide(a.id, 'reject')}>Reject</Button></>)}
                  {can && a.status === 'Approved' && <Button small kind="danger" onClick={() => decide(a.id, 'revoke')}>Revoke</Button>}
                </td>
              </tr>))}
            </tbody>
          </table>)}
      </Card>
    </>
  )
}
