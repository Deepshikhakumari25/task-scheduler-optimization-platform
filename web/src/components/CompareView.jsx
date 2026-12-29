import { fmtClock, fmtMin } from './KpiCards.jsx'

function DiffView({ diff }) {
  if (!diff) return null
  const kd = diff.kpi_delta || {}
  const interesting = ['scheduled_tasks', 'unscheduled_tasks', 'on_time_pct',
    'total_lateness', 'makespan', 'utilization_pct']
  return (
    <div className="panel" id="diff-panel" style={{ marginTop: 16 }}>
      <h2>Scenario Comparison (base → scenario)</h2>
      <table>
        <thead><tr><th>KPI</th><th>Δ</th></tr></thead>
        <tbody>
          {interesting.filter(k => kd[k] != null).map(k => (
            <tr key={k}>
              <td>{k.replace(/_/g, ' ')}</td>
              <td className={kd[k] > 0 ? 'diff-add' : kd[k] < 0 ? 'diff-del' : ''}>
                {kd[k] > 0 ? '+' : ''}{typeof kd[k] === 'number' && Math.abs(kd[k]) < 10
                  ? kd[k].toFixed(2) : kd[k]}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {diff.changed_assignments?.length > 0 && (
        <table style={{ marginTop: 10 }}>
          <thead><tr><th>Task</th><th>Resource</th><th>Change</th><th>Detail</th></tr></thead>
          <tbody>
            {diff.changed_assignments.map((c, i) => (
              <tr key={i}>
                <td>{c.task_id}</td><td>{c.resource_id}</td>
                <td className={`diff-${c.change === 'added' ? 'add' : c.change === 'removed' ? 'del' : 'move'}`}>
                  {c.change}
                </td>
                <td className="muted">
                  {c.change === 'moved'
                    ? `${fmtClock(c.from[0])}–${fmtClock(c.from[1])} → ${fmtClock(c.to[0])}–${fmtClock(c.to[1])}`
                    : c.change === 'added' ? `${fmtClock(c.start)}–${fmtClock(c.end)}`
                    : `${fmtClock(c.from[0])}–${fmtClock(c.from[1])}`}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {diff.newly_unscheduled?.length > 0 && (
        <div className="error" style={{ marginTop: 10 }}>
          Newly unscheduled: {diff.newly_unscheduled.join(', ')}
        </div>
      )}
    </div>
  )
}

export default function CompareView({ result, busyEngines }) {
  if (!result) return null
  const meta = result.meta || {}
  return (
    <>
      <div className="panel" id="solver-status">
        <h2>Solver Status & Run Details</h2>
        <div style={{ display: 'flex', gap: 18, flexWrap: 'wrap', fontSize: 13 }}>
          <span>Engine: <b>{meta.engine || 'greedy'}</b></span>
          <span>Objective: <b>{meta.objective || '—'}</b></span>
          <span>Status: <span className={`tag ${meta.solver_status === 'OPTIMAL' || meta.solver_status === 'HEURISTIC' ? 'ok' : meta.solver_status === 'FEASIBLE' ? '' : 'bad'}`}>
            {meta.solver_status || '—'}</span></span>
          {meta.runtime_seconds != null &&
            <span>Runtime: <b>{(meta.runtime_seconds * 1000).toFixed(0)} ms</b></span>}
          {meta.wall_runtime_seconds != null &&
            <span>Wall: <b>{(meta.wall_runtime_seconds * 1000).toFixed(0)} ms</b></span>}
          {meta.objective_value != null &&
            <span>Objective: <b>{meta.objective_value.toFixed(1)}</b></span>}
          {meta.best_bound != null &&
            <span>Best bound: <b>{meta.best_bound.toFixed(1)}</b></span>}
          {meta.travel_warning &&
            <span className="muted">⚠ {meta.travel_warning}</span>}
          {meta.team_tasks_unsupported?.length > 0 &&
            <span className="muted">team tasks: {meta.team_tasks_unsupported.join(', ')}</span>}
        </div>
        {result.validation && !result.validation.ok && (
          <div className="error">
            Independent validation FAILED:
            <ul>{result.validation.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
          </div>
        )}
        {result.validation?.ok && (
          <div className="muted" style={{ marginTop: 8 }}>
            Independent schedule validation: <span className="tag ok">PASS</span>
          </div>
        )}
      </div>
      <DiffView diff={result.diff_vs_base} />
    </>
  )
}

export function EngineCompare({ greedy, cpsat }) {
  if (!greedy || !cpsat) return null
  const rows = [
    ['Runtime (ms)', (greedy.meta?.wall_runtime_seconds * 1000 || 0).toFixed(0),
     (cpsat.meta?.wall_runtime_seconds * 1000 || 0).toFixed(0)],
    ['Scheduled', greedy.kpis.scheduled_tasks, cpsat.kpis.scheduled_tasks],
    ['Unscheduled', greedy.kpis.unscheduled_tasks, cpsat.kpis.unscheduled_tasks],
    ['On-time %', greedy.kpis.on_time_pct.toFixed(1), cpsat.kpis.on_time_pct.toFixed(1)],
    ['Total lateness', greedy.kpis.total_lateness, cpsat.kpis.total_lateness],
    ['Makespan', fmtMin(greedy.kpis.makespan), fmtMin(cpsat.kpis.makespan)],
    ['Utilization %', greedy.kpis.utilization_pct.toFixed(1), cpsat.kpis.utilization_pct.toFixed(1)],
    ['Solver status', greedy.meta?.solver_status || 'HEURISTIC', cpsat.meta?.solver_status],
    ['Objective value', '—', cpsat.meta?.objective_value?.toFixed(1) ?? '—'],
    ['Best bound', '—', cpsat.meta?.best_bound?.toFixed(1) ?? '—'],
  ]
  return (
    <div className="panel" id="engine-compare" style={{ marginTop: 16 }}>
      <h2>Greedy vs CP-SAT — same input, same constraints</h2>
      <table>
        <thead><tr><th>Metric</th><th>Greedy (heuristic)</th><th>CP-SAT ({cpsat.meta?.objective})</th></tr></thead>
        <tbody>
          {rows.map(([k, g, c]) => (
            <tr key={k}><td>{k}</td><td>{g}</td><td>{c}</td></tr>
          ))}
        </tbody>
      </table>
      <div className="muted" style={{ marginTop: 8, fontSize: 12 }}>
        Heuristic and optimizer may differ in quality and runtime; CP-SAT
        reports OPTIMAL only with solver evidence, FEASIBLE otherwise.
      </div>
    </div>
  )
}

export function UnscheduledTable({ unscheduled }) {
  if (!unscheduled?.length) return null
  return (
    <div className="panel" id="unscheduled-panel" style={{ marginTop: 16 }}>
      <h2>Unscheduled Tasks ({unscheduled.length})</h2>
      <table>
        <thead><tr><th>Task</th><th>Reason</th></tr></thead>
        <tbody>
          {unscheduled.map(u => (
            <tr key={u.task_id}><td>{u.task_id}</td><td className="muted">{u.reason}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function AssignmentsTable({ assignments }) {
  if (!assignments?.length) return null
  return (
    <div className="panel" id="assignments-panel" style={{ marginTop: 16 }}>
      <h2>Assignments ({assignments.length})</h2>
      <table>
        <thead><tr><th>Task</th><th>Resource</th><th>Start</th><th>End</th><th>Dur</th></tr></thead>
        <tbody>
          {assignments.slice().sort((a, b) => a.start - b.start).map((a, i) => (
            <tr key={i}>
              <td>{a.task_id}</td><td>{a.resource_id}</td>
              <td>{fmtClock(a.start)}</td><td>{fmtClock(a.end)}</td>
              <td>{fmtMin(a.end - a.start)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
