import { useCallback, useEffect, useState } from 'react'
import { api } from './api.js'
import Controls from './components/Controls.jsx'
import KpiCards from './components/KpiCards.jsx'
import Gantt from './components/Gantt.jsx'
import ResourceAnalytics from './components/ResourceAnalytics.jsx'
import WhatIfPanel from './components/WhatIfPanel.jsx'
import CompareView, { AssignmentsTable, UnscheduledTable, EngineCompare } from './components/CompareView.jsx'
import RunsTable from './components/RunsTable.jsx'

const DEFAULT_CFG = {
  dataset: 'sample',
  engine: 'greedy',
  objective: 'hybrid',
  time_limit_seconds: 10,
  workers: 4,
  late_weight: 1,
  makespan_weight: 1,
  warm_start: true,
}

export default function App() {
  const [cfg, setCfg] = useState(DEFAULT_CFG)
  const [datasets, setDatasets] = useState([])
  const [result, setResult] = useState(null)
  const [compare, setCompare] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [runsKey, setRunsKey] = useState(0)

  useEffect(() => {
    api.datasets().then(d => setDatasets(d.datasets.map(x => x.name))).catch(() => {})
    // deep-linkable demo states: ?engine=cpsat&objective=min_makespan&dataset=sample&solve=1&ops=<json>
    const q = new URLSearchParams(window.location.search)
    if (q.get('solve') === '1') {
      const init = { ...DEFAULT_CFG }
      for (const k of ['dataset', 'engine', 'objective']) {
        if (q.get(k)) init[k] = q.get(k)
      }
      for (const k of ['time_limit_seconds', 'workers', 'late_weight',
                       'makespan_weight']) {
        if (q.get(k)) init[k] = +q.get(k)
      }
      if (q.get('warm_start') === '0') init.warm_start = false
      setCfg(init)
      const ops = q.get('ops') ? JSON.parse(q.get('ops')) : null
      setBusy(true)
      const body = { ...init, ...(ops ? { ops } : {}) }
      const call = ops ? api.whatif(body) : api.solve(body)
      call.then(r => { setResult(r); setRunsKey(k => k + 1) })
        .catch(e => setErr(e.message))
        .finally(() => setBusy(false))
      if (q.get('compare') === '1') {
        Promise.all([
          api.solve({ ...init, engine: 'greedy' }),
          api.solve({ ...init, engine: 'cpsat', objective: 'hybrid' }),
        ]).then(([g, c]) => setCompare({ greedy: g, cpsat: c }))
          .catch(() => {})
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const solve = useCallback(async (extra = {}) => {
    setBusy(true); setErr(null)
    try {
      const body = { ...cfg, ...extra }
      delete body.dataset_name
      const r = extra.ops ? await api.whatif(body) : await api.solve(body)
      setResult(r)
      setRunsKey(k => k + 1)
    } catch (e) {
      setErr(e.message)
    } finally {
      setBusy(false)
    }
  }, [cfg])

  const payload = (ops) => ({ ...cfg, ops })

  const runCompare = useCallback(async () => {
    setBusy(true); setErr(null)
    try {
      const [g, c] = await Promise.all([
        api.solve({ ...cfg, engine: 'greedy' }),
        api.solve({ ...cfg, engine: 'cpsat', objective: 'hybrid' }),
      ])
      setCompare({ greedy: g, cpsat: c })
      setRunsKey(k => k + 1)
    } catch (e) { setErr(e.message) } finally { setBusy(false) }
  }, [cfg])

  return (
    <>
      <header>
        <h1>Task Scheduler Optimization Platform</h1>
        <span className="sub">Greedy heuristics · Google OR-Tools CP-SAT · constraint-aware scheduling</span>
      </header>
      <main>
        <div className="grid" style={{ gap: 16 }}>
          <Controls cfg={cfg} setCfg={setCfg} datasets={datasets}
            busy={busy} onSolve={() => solve()} onWhatIf={() => {}} />
          <div>
            <button className="secondary" onClick={runCompare} disabled={busy}>
              Compare Greedy vs CP-SAT
            </button>
          </div>
          {err && <div className="error">{err}</div>}

          {result && (
            <>
              <KpiCards kpis={result.kpis} />
              <Gantt problem={result.problem} assignments={result.assignments}
                kpis={result.kpis} />
              <div className="cols">
                <ResourceAnalytics kpis={result.kpis} problem={result.problem} />
                <WhatIfPanel busy={busy}
                  onRun={(ops) => solve(payload(ops))} />
              </div>
              <CompareView result={result} />
              <AssignmentsTable assignments={result.assignments} />
              <UnscheduledTable unscheduled={result.unscheduled} />
            </>
          )}

          <EngineCompare greedy={compare?.greedy} cpsat={compare?.cpsat} />
          <RunsTable refreshKey={runsKey} />
        </div>
      </main>
    </>
  )
}
