import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { fmtMin } from './KpiCards.jsx'

export default function RunsTable({ refreshKey }) {
  const [runs, setRuns] = useState([])
  const [sel, setSel] = useState(null)

  useEffect(() => {
    api.runs().then(r => setRuns(r.runs || [])).catch(() => {})
  }, [refreshKey])

  const open = async (id) => {
    const d = await api.run(id)
    setSel(d)
  }

  return (
    <div className="panel" id="runs-panel">
      <h2>Recent Runs</h2>
      <table>
        <thead><tr>
          <th>#</th><th>Engine</th><th>Objective</th><th>Status</th>
          <th>Runtime</th><th>Scheduled</th><th>On-time</th><th>Dataset</th><th>When</th>
        </tr></thead>
        <tbody>
          {runs.map(r => (
            <tr key={r.id} style={{ cursor: 'pointer' }} onClick={() => open(r.id)}>
              <td>{r.id}</td>
              <td>{r.engine}</td>
              <td className="muted">{r.objective || '—'}</td>
              <td><span className={`tag ${r.solver_status === 'OPTIMAL' || r.solver_status === 'HEURISTIC' ? 'ok' : r.solver_status === 'FEASIBLE' ? '' : 'bad'}`}>
                {r.solver_status}</span></td>
              <td>{r.runtime_seconds ? (r.runtime_seconds * 1000).toFixed(0) + 'ms' : '—'}</td>
              <td>{r.kpis?.scheduled_tasks ?? '—'}</td>
              <td>{r.kpis?.on_time_pct != null ? r.kpis.on_time_pct.toFixed(1) + '%' : '—'}</td>
              <td className="muted">{r.dataset}</td>
              <td className="muted">{r.created_at?.slice(0, 19).replace('T', ' ')}</td>
            </tr>
          ))}
          {runs.length === 0 && <tr><td colSpan={9} className="muted">No runs yet.</td></tr>}
        </tbody>
      </table>
      {sel && (
        <div style={{ marginTop: 14 }}>
          <h2>Run #{sel.id} detail</h2>
          <div className="muted" style={{ fontSize: 12, marginBottom: 8 }}>
            {sel.engine} · {sel.objective || '—'} · {sel.solver_status} ·{' '}
            {sel.kpis?.scheduled_tasks}/{sel.kpis?.total_tasks} scheduled ·{' '}
            makespan {fmtMin(sel.kpis?.makespan)}
          </div>
          <table>
            <thead><tr><th>Task</th><th>Resource</th><th>Start</th><th>End</th></tr></thead>
            <tbody>
              {sel.assignments.map((a, i) => (
                <tr key={i}><td>{a.task_id}</td><td>{a.resource_id}</td>
                  <td>{a.start}</td><td>{a.end}</td></tr>
              ))}
            </tbody>
          </table>
          {sel.unscheduled?.length > 0 && (
            <div className="muted" style={{ marginTop: 8, fontSize: 12 }}>
              Unscheduled: {sel.unscheduled.map(u => `${u.task_id} (${u.reason})`).join('; ')}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
