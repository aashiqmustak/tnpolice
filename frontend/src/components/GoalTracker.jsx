import React from 'react'
import { useData } from '../api.js'
import { Badge, Card, cx } from './ui.jsx'

export default function GoalTracker({ convId, version }) {
  const { data } = useData(`/conversations/${convId}/goals`, [convId, version])
  if (!data) return null
  return (
    <Card title="Intelligence goals" actions={<Badge tone={data.completeness >= 80 ? 'green' : data.completeness >= 40 ? 'amber' : 'grey'}>{data.completeness}% complete</Badge>}>
      <div className="mb-3 h-2 overflow-hidden rounded bg-slate-100"><div className={cx('h-full', data.completeness >= 80 ? 'bg-green-600' : 'bg-navy-700')} style={{ width: `${data.completeness}%` }} /></div>
      <ul className="space-y-1.5 text-[13px]">
        {data.items.map(i => (
          <li key={i.key} className="flex items-start gap-2">
            <span className={cx('mt-0.5 text-sm', i.collected ? 'text-green-700' : 'text-slate-300')}>{i.collected ? '✔' : '○'}</span>
            <div><div className={i.collected ? 'text-slate-800' : 'text-slate-500'}>{i.label}</div>
              {i.collected && <div className="mono text-[11px] text-slate-500">{i.values.join(' · ')}{!i.verified_by_observation && ' (claim only)'}</div>}</div>
          </li>))}
      </ul>
      {data.notes.map(n => <div key={n} className="mt-2 text-[12px] text-amber-700">{n}</div>)}
      {data.next_targets.length > 0 && <div className="mt-3 border-t border-slate-100 pt-2 text-[12px] text-slate-500">The agent is steering toward: {data.next_targets[0]}.</div>}
    </Card>
  )
}
