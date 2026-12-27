import React, { useEffect, useState } from 'react'
import { BASE, api, fmtTime, getToken, useData } from '../api.js'
import { Badge, Button, Card, Empty, ErrorNote, PageHeader, Spinner, cx, inputCls } from '../components/ui.jsx'

async function download(ex) {
  const r = await api(`/exports/${ex.id}/download`, { raw: true })
  const blob = await r.blob(); const a = document.createElement('a')
  a.href = URL.createObjectURL(blob); a.download = ex.filename; a.click()
}

export function ExportPanel({ caseId }) {
  const { data: list, reload } = useData(`/cases/${caseId}/exports`, [caseId])
  const [busy, setBusy] = useState(''); const [err, setErr] = useState(''); const [ver, setVer] = useState({})
  const make = async fmt => { setBusy(fmt); setErr(''); try { const ex = await api(`/cases/${caseId}/export?format=${fmt}`, { method: 'POST' }); reload(); if (fmt === 'html') window.open(`${BASE}/cases/${caseId}/report-preview?token=${getToken()}`, '_blank') } catch (e) { setErr(e.message) } finally { setBusy('') } }
  const verify = async ex => { const r = await api(`/exports/${ex.id}/verify`); setVer(v => ({ ...v, [ex.id]: r })) }
  return (
    <div className="grid gap-4 xl:grid-cols-3">
      <Card title="Generate" className="xl:col-span-1">
        <ErrorNote error={err} />
        <div className="space-y-2">
          {[['pdf', 'PDF investigation report', 'Case, accounts, timeline, identifiers, matches, fraud suggestion, unverified items, follow-up, BSA s.63 annex'], ['xlsx', 'XLSX intelligence workbook', 'Indicators, links, timeline, findings'], ['csv', 'CSV of indicators', 'Structured records'], ['html', 'HTML report (preview)', 'Opens in a new tab']].map(([f, t, d]) => (
            <div key={f} className="flex items-center justify-between gap-3 rounded border border-slate-200 p-2.5"><div><div className="text-[13px] font-semibold">{t}</div><div className="text-[11px] text-slate-500">{d}</div></div>
              <Button small kind="primary" disabled={!!busy} onClick={() => make(f)}>{busy === f ? '…' : 'Export'}</Button></div>))}
        </div>
        <p className="mt-3 text-[11px] text-slate-500">Each file gets a SHA-256 hash recorded in the audit chain. The annex helps prepare the Section 63 BSA certificate; it does not by itself make evidence admissible.</p>
      </Card>
      <Card title="Export register (integrity-checked)" className="xl:col-span-2" pad={false}>
        {!list ? <Spinner /> : list.length === 0 ? <Empty>No exports yet.</Empty> : (
          <table className="grid"><thead><tr><th>File</th><th>SHA-256</th><th>By / when</th><th /></tr></thead>
            <tbody>{list.map(ex => (
              <tr key={ex.id}><td className="font-medium">{ex.filename}</td>
                <td><span className="mono break-all text-[11px]">{ex.sha256}</span>{ver[ex.id] && <div className="mt-1"><Badge tone={ver[ex.id].match ? 'green' : 'red'}>{ver[ex.id].match ? 'File on disk matches recorded hash' : 'HASH MISMATCH – file altered'}</Badge></div>}</td>
                <td className="text-xs text-slate-500">{ex.exported_by}<br />{fmtTime(ex.exported_at)}</td>
                <td className="whitespace-nowrap"><Button small onClick={() => download(ex)}>Download</Button> <Button small onClick={() => verify(ex)}>Verify</Button></td></tr>))}</tbody></table>)}
      </Card>
    </div>
  )
}

export function ActionPacks({ caseId }) {
  const { data } = useData(`/cases/${caseId}/action-pack`, [caseId], { live: false })
  const [tab, setTab] = useState('bank_freeze'); const [txt, setTxt] = useState({})
  if (!data) return <Spinner />
  const tabs = [['bank_freeze', 'Bank / UPI freeze request'], ['telecom_request', 'Telecom subscriber request'], ['platform_takedown', 'Platform preservation request']]
  const cur = txt[tab] ?? data[tab]
  return (
    <Card title="Action Packs – editable drafts for the officer" pad={false}>
      <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-[12px] text-amber-900">{data.disclaimer}</div>
      <div className="flex gap-1 border-b border-slate-200 px-3 pt-2">{tabs.map(([k, l]) => <button key={k} onClick={() => setTab(k)} className={cx('rounded-t border border-b-0 px-3 py-1.5 text-[13px]', tab === k ? 'border-slate-300 bg-white font-semibold text-navy-900' : 'border-transparent text-slate-500')}>{l}</button>)}</div>
      <div className="p-4">
        <textarea className={cx(inputCls, 'mono h-[380px]')} value={cur} onChange={e => setTxt({ ...txt, [tab]: e.target.value })} />
        <div className="mt-2 flex gap-2"><Button kind="primary" onClick={() => navigator.clipboard.writeText(cur)}>Copy to clipboard</Button><Button onClick={() => setTxt({ ...txt, [tab]: undefined })}>Reset</Button></div>
      </div>
    </Card>
  )
}

export default function Reports() {
  const { data: cases } = useData('/cases')
  const [id, setId] = useState(''); const [view, setView] = useState('export')
  useEffect(() => { if (cases?.length && !id) setId(String(cases[0].id)) }, [cases])
  return (
    <>
      <PageHeader title="Reports & Action Packs" subtitle="Hash-stamped exports and ready-to-edit requests to banks, telecom providers and platforms.">
        <select className={cx(inputCls, 'w-64')} value={id} onChange={e => setId(e.target.value)}>{cases?.map(c => <option key={c.id} value={c.id}>{c.reference}</option>)}</select>
        <Button kind={view === 'export' ? 'primary' : 'ghost'} onClick={() => setView('export')}>Exports</Button><Button kind={view === 'action' ? 'primary' : 'ghost'} onClick={() => setView('action')}>Action Packs</Button>
      </PageHeader>
      {!id ? <Empty>Create a case first.</Empty> : view === 'export' ? <ExportPanel caseId={id} key={id} /> : <ActionPacks caseId={id} key={id} />}
    </>
  )
}
