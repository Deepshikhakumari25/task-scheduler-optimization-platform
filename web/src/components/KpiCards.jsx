export default function KpiCards({ kpis }) {
  if (!kpis) return null
  const cards = [
    { label: 'Total Tasks', v: kpis.total_tasks },
    { label: 'Scheduled', v: kpis.scheduled_tasks, cls: 'good' },
    { label: 'Unscheduled', v: kpis.unscheduled_tasks,
      cls: kpis.unscheduled_tasks ? 'warn' : '' },
    { label: 'On-Time %', v: kpis.on_time_pct.toFixed(1) + '%',
      cls: kpis.on_time_pct >= 80 ? 'good' : 'bad' },
    { label: 'Total Lateness', v: fmtMin(kpis.total_lateness) + 'm',
      cls: kpis.total_lateness ? 'bad' : 'good' },
    { label: 'Makespan', v: fmtMin(kpis.makespan) },
    { label: 'Utilization', v: kpis.utilization_pct.toFixed(1) + '%' },
    { label: 'Cost', v: kpis.cost_total != null ? kpis.cost_total : '—' },
  ]
  return (
    <div className="kpis">
      {cards.map(c => (
        <div className={`kpi ${c.cls || ''}`} key={c.label}>
          <div className="v">{c.v}</div>
          <div className="l">{c.label}</div>
        </div>
      ))}
    </div>
  )
}

export function fmtMin(m) {
  if (m == null) return '—'
  const d = Math.floor(m / 1440)
  const r = m % 1440
  return d > 0 ? `d${d} ${String(Math.floor(r / 60)).padStart(2, '0')}:${String(r % 60).padStart(2, '0')}`
               : `${Math.floor(r / 60)}h${String(r % 60).padStart(2, '0')}m`
}

export function fmtClock(m) {
  const d = Math.floor(m / 1440)
  const r = m % 1440
  return `d${d} ${String(Math.floor(r / 60)).padStart(2, '0')}:${String(r % 60).padStart(2, '0')}`
}
