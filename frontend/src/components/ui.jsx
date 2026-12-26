import React from 'react'

export const cx = (...a) => a.filter(Boolean).join(' ')

const TONES = {
  green: 'bg-emerald-50 text-emerald-800 border-emerald-200', amber: 'bg-amber-50 text-amber-800 border-amber-200', red: 'bg-red-50 text-red-800 border-red-200',
  grey: 'bg-slate-100 text-slate-600 border-slate-200', blue: 'bg-blue-50 text-blue-800 border-blue-200', violet: 'bg-violet-50 text-violet-800 border-violet-200',
  navy: 'bg-navy-900 text-white border-navy-900',
}
export const Badge = ({ tone = 'grey', children, className }) => (
  <span className={cx('inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-semibold leading-4 whitespace-nowrap', TONES[tone], className)}>{children}</span>
)

export const statusTone = s => ({ Connected: 'green', Active: 'green', Accepted: 'green', Approved: 'green', Completed: 'blue', Simulator: 'violet', Pending: 'amber', 'Pending Approval': 'amber', Requested: 'amber',
  Paused: 'amber', Error: 'red', Failed: 'red', Rejected: 'red', Revoked: 'red', 'Design only': 'grey', Restricted: 'grey', Expired: 'grey' }[s] || 'grey')
export const StatusBadge = ({ status }) => <Badge tone={statusTone(status)}>{status}</Badge>

export const labelTone = l => ({ observed: 'green', claim: 'amber', inference: 'violet' }[l] || 'grey')
export const LabelChip = ({ label }) => (
  <Badge tone={labelTone(label)}>{{ observed: 'Observed', claim: 'Unverified claim', inference: 'AI inference' }[label] || label}</Badge>
)

export const Card = ({ title, actions, children, className, pad = true }) => (
  <section className={cx('rounded-lg border border-slate-200 bg-white shadow-[0_1px_2px_rgba(16,24,40,.04)]', className)}>
    {(title || actions) && (
      <header className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5">
        <h3 className="text-[13px] font-semibold tracking-wide text-navy-900 uppercase">{title}</h3>
        <div className="flex items-center gap-2">{actions}</div>
      </header>
    )}
    <div className={pad ? 'p-4' : ''}>{children}</div>
  </section>
)

const BTN = {
  primary: 'bg-navy-900 text-white hover:bg-navy-800 border-navy-900', ghost: 'bg-white text-ink hover:bg-slate-50 border-slate-300',
  danger: 'bg-red-600 text-white hover:bg-red-700 border-red-600', ok: 'bg-emerald-600 text-white hover:bg-emerald-700 border-emerald-600', warn: 'bg-amber-500 text-white hover:bg-amber-600 border-amber-500',
}
export const Button = ({ kind = 'ghost', small, className, ...p }) => (
  <button {...p} className={cx('inline-flex items-center justify-center gap-1.5 rounded border font-medium transition disabled:opacity-50 disabled:cursor-not-allowed', small ? 'px-2.5 py-1 text-xs' : 'px-3.5 py-1.5 text-[13px]', BTN[kind], className)} />
)

export const Field = ({ label, hint, children }) => (
  <label className="block">
    <span className="mb-1 block text-xs font-semibold text-slate-600">{label}</span>
    {children}
    {hint && <span className="mt-1 block text-[11px] text-slate-500">{hint}</span>}
  </label>
)
export const inputCls = 'w-full rounded border border-slate-300 bg-white px-2.5 py-1.5 text-[13px] outline-none focus:border-navy-700 focus:ring-2 focus:ring-navy-700/15'

export const Empty = ({ children }) => <div className="px-4 py-10 text-center text-sm text-slate-500">{children}</div>
export const Spinner = () => <div className="p-8 text-center text-sm text-slate-500">Loading…</div>

export const PageHeader = ({ title, subtitle, children }) => (
  <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
    <div>
      <h1 className="text-xl font-semibold text-navy-900">{title}</h1>
      {subtitle && <p className="mt-0.5 text-[13px] text-slate-500">{subtitle}</p>}
    </div>
    <div className="flex items-center gap-2">{children}</div>
  </div>
)

export const Stat = ({ label, value, sub, tone }) => (
  <div className="rounded-lg border border-slate-200 bg-white px-4 py-3">
    <div className="text-[11px] font-semibold tracking-wide text-slate-500 uppercase">{label}</div>
    <div className={cx('mt-1 text-2xl font-semibold', tone === 'red' ? 'text-red-600' : tone === 'amber' ? 'text-amber-600' : 'text-navy-900')}>{value}</div>
    {sub && <div className="text-[11px] text-slate-500">{sub}</div>}
  </div>
)

export const Tabs = ({ tabs, value, onChange }) => (
  <div className="mb-4 flex gap-1 border-b border-slate-300">
    {tabs.map(t => (
      <button key={t.id} onClick={() => onChange(t.id)} className={cx('-mb-px border-b-2 px-3.5 py-2 text-[13px] font-medium', value === t.id ? 'border-navy-900 text-navy-900' : 'border-transparent text-slate-500 hover:text-ink')}>
        {t.label}{t.count != null && <span className="ml-1.5 rounded bg-slate-200 px-1.5 text-[11px]">{t.count}</span>}
      </button>
    ))}
  </div>
)

export const Drawer = ({ open, onClose, title, children, width = 'w-[460px]' }) => open ? (
  <div className="fixed inset-0 z-40 no-print">
    <div className="absolute inset-0 bg-slate-900/30" onClick={onClose} />
    <aside className={cx('slide-in absolute top-0 right-0 flex h-full max-w-full flex-col bg-white shadow-2xl', width)}>
      <header className="flex items-center justify-between border-b border-slate-200 bg-navy-900 px-4 py-3 text-white">
        <h3 className="text-sm font-semibold">{title}</h3>
        <button onClick={onClose} className="text-xl leading-none text-white/70 hover:text-white">×</button>
      </header>
      <div className="scroll-thin flex-1 overflow-auto p-4">{children}</div>
    </aside>
  </div>
) : null

export const ErrorNote = ({ error }) => error ? <div className="mb-3 rounded border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-800">{error}</div> : null

export const Hash = ({ value, n = 16 }) => <span className="mono text-slate-500" title={value}>{value?.slice(0, n)}…</span>
export const platformName = p => ({ telegram: 'Telegram', messenger: 'Messenger', webchat: 'Web Chat (Sim)', web: 'Web shop', instagram: 'Instagram', whatsapp: 'WhatsApp', x: 'X' }[p] || p)
