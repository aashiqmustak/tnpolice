import React, { useEffect, useRef, useState } from 'react'
import cytoscape from 'cytoscape'
import { api, getUser, useData } from '../api.js'
import { Badge, Button, Card, Empty, PageHeader, Spinner, StatusBadge, cx, inputCls, platformName } from '../components/ui.jsx'
import { SourceDrawer } from './Leads.jsx'

const PLAT = { telegram: '#229ed9', messenger: '#0a7cff', webchat: '#7c3aed', web: '#0f766e', instagram: '#c13584', whatsapp: '#25d366', x: '#111827' }

export function GraphView({ caseId }) {
  const { data, reload } = useData(`/cases/${caseId}/graph`, [caseId])
  const { data: links, reload: reloadLinks } = useData(`/links?case_id=${caseId}`, [caseId])
  const box = useRef(); const cy = useRef(); const [pick, setPick] = useState(null); const [showWeak, setShowWeak] = useState(true)
  const can = ['io', 'supervisor', 'admin'].includes(getUser()?.role)

  useEffect(() => {
    if (!data || !box.current) return
    const els = [
      ...data.nodes.map(n => ({ data: { ...n, color: n.kind === 'account' ? PLAT[n.platform] || '#475569' : n.mule_cluster ? '#dc2626' : n.shared ? '#f59e0b' : '#64748b' } })),
      ...data.edges.map(e => ({ data: { id: e.id, source: e.source, target: e.target, kind: 'has' } })),
      ...data.links.filter(l => l.decision !== 'Rejected' && (showWeak || l.strength === 'exact')).map(l => ({ data: { id: 'l' + l.id, source: l.source, target: l.target, kind: 'link', strength: l.strength, decision: l.decision, label: `${l.strength}${l.decision === 'Accepted' ? ' ✔' : ''}` } })),
    ]
    cy.current?.destroy()
    cy.current = cytoscape({
      container: box.current, elements: els, layout: { name: 'cose', animate: false, padding: 50, nodeRepulsion: 40000, idealEdgeLength: 170, nodeOverlap: 40, fit: true }, maxZoom: 1.15, minZoom: 0.35,
      style: [
        { selector: 'node', style: { 'background-color': 'data(color)', label: 'data(label)', color: '#1b2430', 'font-size': 10, 'text-valign': 'bottom', 'text-margin-y': 4, 'text-wrap': 'ellipsis', 'text-max-width': 130, 'border-width': 2, 'border-color': '#fff' } },
        { selector: 'node[kind="account"]', style: { shape: 'round-rectangle', width: 46, height: 30, color: '#0b2545', 'font-weight': 600 } },
        { selector: 'node[kind="account"][?other_case]', style: { 'border-style': 'dashed', 'border-color': '#0b2545', 'background-opacity': 0.55 } },
        { selector: 'node[kind="indicator"]', style: { shape: 'ellipse', width: 22, height: 22 } },
        { selector: 'node[?shared]', style: { width: 32, height: 32, 'border-color': '#fecaca', 'border-width': 5 } },
        { selector: 'node[?mule_cluster]', style: { width: 40, height: 40 } },
        { selector: 'edge[kind="has"]', style: { width: 1.5, 'line-color': '#b6c0cf', 'curve-style': 'bezier' } },
        { selector: 'edge[kind="link"]', style: { width: 3, 'curve-style': 'unbundled-bezier', 'control-point-distances': [40], 'control-point-weights': [0.5], label: 'data(label)', 'font-size': 9, color: '#7f1d1d', 'text-background-color': '#fff', 'text-background-opacity': 1, 'text-background-padding': 2 } },
        { selector: 'edge[strength="exact"]', style: { 'line-color': '#dc2626' } },
        { selector: 'edge[strength="weak"]', style: { 'line-color': '#f59e0b', 'line-style': 'dashed', color: '#92400e' } },
        { selector: 'edge[decision="Accepted"]', style: { 'line-color': '#059669', color: '#065f46' } },
      ],
    })
    cy.current.on('tap', 'node[kind="indicator"]', ev => setPick({ id: ev.target.data('indicator_id'), type: ev.target.data('itype'), value: ev.target.data('label') }))
    return () => cy.current?.destroy()
  }, [data, showWeak])

  const decide = async (id, decision) => { await api(`/links/${id}/decision`, { method: 'POST', body: { decision } }); reload(); reloadLinks() }
  if (!data) return <Spinner />
  return (
    <>
      <div className="mb-2 flex flex-wrap items-center gap-3 text-[12px] text-slate-600">
        <Badge tone="blue">▭ account</Badge><Badge tone="grey">● identifier</Badge><Badge tone="amber">● shared by 2+ chats</Badge><Badge tone="red">● shared payment ID (possible mule account)</Badge>
        <label className="ml-auto flex items-center gap-1.5"><input type="checkbox" checked={showWeak} onChange={e => setShowWeak(e.target.checked)} /> show weak matches</label>
      </div>
      <div className="grid gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2" pad={false}>
          {data.nodes.length === 0 ? <Empty>No conversations or identifiers in this case yet.</Empty> : <div ref={box} className="h-[540px] w-full rounded-lg bg-white" />}
          <div className="border-t border-slate-200 bg-slate-50 px-4 py-2 text-[11px] text-slate-500">A shared indicator never merges accounts or says they are one person. The investigator accepts or rejects each match. Click an identifier to open its source message.</div>
        </Card>
        <Card title="Matches to review" pad={false}>
          {!links || links.length === 0 ? <Empty>No matches yet.</Empty> : (
            <ul className="max-h-[540px] divide-y divide-slate-100 overflow-auto">{links.map(l => (
              <li key={l.id} className="p-3 text-[13px]">
                <div className="mb-1 flex items-center justify-between"><Badge tone={l.strength === 'exact' ? 'red' : 'amber'}>{l.strength}{l.strength === 'weak' ? ` · ${l.score}` : ''}</Badge><StatusBadge status={l.decision} /></div>
                <div className="text-slate-700">{l.reason}</div>
                <div className="mt-1 text-[11px] text-slate-500">{platformName(l.a.platform)} ⇄ {platformName(l.b.platform)}{l.a.platform !== l.b.platform && <b className="ml-1 text-red-600">cross-platform</b>}</div>
                {can && <div className="mt-2 flex gap-2"><Button small kind="ok" disabled={l.decision === 'Accepted'} onClick={() => decide(l.id, 'Accepted')}>Accept</Button><Button small kind="danger" disabled={l.decision === 'Rejected'} onClick={() => decide(l.id, 'Rejected')}>Reject</Button></div>}
              </li>))}</ul>)}
        </Card>
      </div>
      <SourceDrawer indicator={pick} onClose={() => setPick(null)} />
    </>
  )
}

export default function GraphPage() {
  const { data: cases } = useData('/cases')
  const [id, setId] = useState('')
  useEffect(() => { if (cases?.length && !id) setId(String(cases[0].id)) }, [cases])
  return (
    <>
      <PageHeader title="Relationship Graph" subtitle="Accounts and the identifiers they share, across platforms and cases.">
        <select className={cx(inputCls, 'w-64')} value={id} onChange={e => setId(e.target.value)}>{cases?.map(c => <option key={c.id} value={c.id}>{c.reference} · {c.category}</option>)}</select>
      </PageHeader>
      {id ? <GraphView caseId={id} key={id} /> : <Empty>Create a case first.</Empty>}
    </>
  )
}
