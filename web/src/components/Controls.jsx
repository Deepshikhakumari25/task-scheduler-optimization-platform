import { OBJECTIVES } from '../api.js'

export default function Controls({ cfg, setCfg, onSolve, onWhatIf, busy, datasets }) {
  return (
    <div className="panel">
      <h2>Scheduler Controls</h2>
      <div className="controls">
        <label>Dataset
          <select value={cfg.dataset} onChange={e => setCfg({ ...cfg, dataset: e.target.value })}>
            {(datasets || ['sample', 'csv_sample']).map(d => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <label>Engine
          <select value={cfg.engine} onChange={e => setCfg({ ...cfg, engine: e.target.value })}>
            <option value="greedy">Greedy (heuristic)</option>
            <option value="cpsat">CP-SAT (optimizer)</option>
          </select>
        </label>
        <label>Objective
          <select value={cfg.objective} onChange={e => setCfg({ ...cfg, objective: e.target.value })}>
            {OBJECTIVES.map(o => <option key={o} value={o}>{o.replace('_', ' ')}</option>)}
          </select>
        </label>
        <label>Time limit (s)
          <input type="number" min="1" max="300" style={{ width: 70 }}
            value={cfg.time_limit_seconds}
            onChange={e => setCfg({ ...cfg, time_limit_seconds: +e.target.value })} />
        </label>
        <label>Workers
          <input type="number" min="1" max="16" style={{ width: 60 }}
            value={cfg.workers}
            onChange={e => setCfg({ ...cfg, workers: +e.target.value })} />
        </label>
        <label>Late weight
          <input type="number" step="0.5" min="0" style={{ width: 70 }}
            value={cfg.late_weight}
            onChange={e => setCfg({ ...cfg, late_weight: +e.target.value })} />
        </label>
        <label>Makespan weight
          <input type="number" step="0.5" min="0" style={{ width: 80 }}
            value={cfg.makespan_weight}
            onChange={e => setCfg({ ...cfg, makespan_weight: +e.target.value })} />
        </label>
        <label style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <input type="checkbox" checked={cfg.warm_start}
            onChange={e => setCfg({ ...cfg, warm_start: e.target.checked })} />
          Warm start
        </label>
        <button onClick={onSolve} disabled={busy}>
          {busy ? 'Solving…' : 'Solve'}
        </button>
        <button className="secondary" onClick={onWhatIf} disabled={busy}>
          What-If Scenario
        </button>
      </div>
    </div>
  )
}
