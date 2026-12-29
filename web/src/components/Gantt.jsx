import { fmtClock } from './KpiCards.jsx'

const DAY = 1440

// Gantt chart: one row per resource, tasks as bars on a shared time axis.
export default function Gantt({ problem, assignments, kpis }) {
  if (!problem || !problem.resources?.length) {
    return <div className="muted">No schedule loaded.</div>
  }
  const horizon = problem.horizon
  const tasks = Object.fromEntries(problem.tasks.map(t => [t.task_id, t]))
  const pct = (m) => `${(m / horizon) * 100}%`

  // day boundary positions
  const days = []
  for (let d = 1; d * DAY < horizon; d++) days.push(d * DAY)

  return (
    <div className="panel" id="gantt-panel">
      <h2>Gantt Chart — Resource Timeline</h2>
      <div className="gantt">
        {problem.resources.map(r => {
          const rows = assignments.filter(a => a.resource_id === r.resource_id)
          return (
            <div className="grow" key={r.resource_id}>
              <div className="rname" title={r.resource_id}>
                {r.name || r.resource_id}
              </div>
              <div className="gtrack">
                {days.map(d => (
                  <div key={d} className="dayline" style={{ left: pct(d) }} />
                ))}
                {/* shift window shading per day */}
                {Array.from({ length: Math.ceil(horizon / DAY) }, (_, d) => {
                  const ws = d * DAY + r.shift_start
                  const we = Math.min(d * DAY + r.shift_end, horizon)
                  if (we <= ws || (r.days_off || []).includes(d)) return null
                  return (
                    <div key={'w' + d}
                      style={{
                        position: 'absolute', top: 0, bottom: 0,
                        left: pct(ws), width: pct(we - ws),
                        background: 'rgba(79,140,255,.05)',
                      }} />
                  )
                })}
                {/* availability blocks */}
                {(r.availability || []).map(([s, e], i) => (
                  <div key={'a' + i} className="avail"
                    style={{ left: pct(s), width: pct(Math.min(e, horizon) - s) }} />
                ))}
                {rows.map(a => {
                  const t = tasks[a.task_id]
                  const late = t?.deadline != null && a.end > t.deadline
                  const w = Math.max(pct(a.end - a.start), 0.4)
                  return (
                    <div key={a.task_id + a.resource_id}
                      className={`taskbar ${late ? 'late' : ''}`}
                      style={{ left: pct(a.start), width: w }}
                      title={`${a.task_id} → ${r.resource_id}\n${fmtClock(a.start)} – ${fmtClock(a.end)}${t?.deadline != null ? `\ndeadline ${fmtClock(t.deadline)}` : ''}${late ? '\nLATE' : ''}`}>
                      {a.task_id}
                    </div>
                  )
                })}
              </div>
            </div>
          )
        })}
      </div>
      <div className="legend">
        <span className="lg-task">Scheduled</span>
        <span className="lg-late">Late (past deadline)</span>
        <span className="lg-avail">Unavailable</span>
        <span className="muted">axis: {fmtClock(0)} → {fmtClock(horizon)}</span>
      </div>
    </div>
  )
}
