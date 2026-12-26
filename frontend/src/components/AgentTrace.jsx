import React from 'react'
import { fmtTime, useData } from '../api.js'
import { Badge, Card, Empty, Spinner, cx } from './ui.jsx'

const ROLE = {
  'Information Extraction Agent': { short: 'Extraction', blurb: 'Finds identifiers and claims, each tied to its source message', tone: 'green' },
  'Intelligence Correlation Agent': { short: 'Correlation', blurb: 'Compares them with every other conversation and case', tone: 'violet' },
  'Conversation Agent': { short: 'Conversation', blurb: 'Reads context, picks the next question, drafts the reply', tone: 'blue' },
  'Policy Guard': { short: 'Policy Guard', blurb: 'Plain code that can block or pause any reply; not an AI', tone: 'amber' },
  'Profiling and Reporting Agent': { short: 'Profiling & Reporting', blurb: 'Builds the evidence-linked profile and the reports', tone: 'navy' },
}
const ORDER = ['Information Extraction Agent', 'Intelligence Correlation Agent', 'Conversation Agent', 'Policy Guard', 'Profiling and Reporting Agent']

export function AgentStrip() {
  return (
    <div className="flex flex-wrap items-stretch gap-1.5">
      {ORDER.map((a, i) => (
        <React.Fragment key={a}>
          <div className="min-w-[150px] flex-1 rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5">
            <Badge tone={ROLE[a].tone}>{ROLE[a].short}</Badge>
            <div className="mt-1 text-[11px] leading-snug text-slate-600">{ROLE[a].blurb}</div>
          </div>
          {i < ORDER.length - 1 && <div className="flex items-center text-slate-400">→</div>}
        </React.Fragment>))}
    </div>
  )
}

export default function AgentTrace({ convId }) {
  const { data } = useData(`/conversations/${convId}/trace`, [convId])
  if (!data) return <Spinner />
  const groups = []
  data.steps.forEach(s => {
    let g = groups[groups.length - 1]
    if (!g || g.message_id !== s.message_id) { g = { message_id: s.message_id, text: s.message_text, steps: [] }; groups.push(g) }
    g.steps.push(s)
  })
  return (
    <Card title="Agent activity: who did what, and what was handed on">
      <AgentStrip />
      <p className="mt-2 mb-3 text-[11.5px] text-slate-500">Each incoming message passes through the agents in this order. The Policy Guard is deterministic code and has the final say on every outgoing reply.</p>
      {groups.length === 0 ? <Empty>No agent activity recorded for this conversation yet.</Empty> : (
        <div className="scroll-thin max-h-[420px] space-y-3 overflow-auto">
          {groups.map((g, k) => (
            <div key={k} className="rounded border border-slate-200">
              <div className="border-b border-slate-200 bg-slate-50 px-3 py-1.5 text-[12px] text-slate-600">{g.message_id ? <>Incoming message <b>#{g.message_id}</b>: <span className="italic">“{g.text}”</span></> : 'Case-level action'}</div>
              <ol className="divide-y divide-slate-100">
                {g.steps.map(s => (
                  <li key={s.id} className="flex items-start gap-2 px-3 py-1.5 text-[12.5px]">
                    <Badge tone={ROLE[s.agent]?.tone || 'grey'} className="mt-0.5 shrink-0">{ROLE[s.agent]?.short || s.agent}</Badge>
                    <div className="min-w-0 flex-1">
                      <div>{s.action}</div>
                      {s.detail?.reason && <div className="text-[11px] text-slate-500">Reason: {s.detail.reason}</div>}
                      {s.detail?.next_goal && <div className="text-[11px] text-slate-500">Next goal: {s.detail.next_goal}</div>}
                      {s.agent === 'Policy Guard' && s.detail?.reason && <div className="text-[11px] text-slate-500">Rule: {s.detail.rule || 'none triggered'}</div>}
                    </div>
                    {s.handoff_to && <span className={cx('shrink-0 text-[11px] text-slate-400')}>→ {ROLE[s.handoff_to]?.short || s.handoff_to}</span>}
                    <span className="shrink-0 text-[10.5px] text-slate-400">{fmtTime(s.at)}</span>
                  </li>))}
              </ol>
            </div>))}
        </div>)}
    </Card>
  )
}
