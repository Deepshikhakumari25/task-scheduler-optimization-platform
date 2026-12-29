import { fmtMin } from './KpiCards.jsx'

// Resource utilization bars + workload distribution + bottleneck flag.
export default function ResourceAnalytics({ kpis, problem }) {
  if (!kpis || !problem) return null
  const names = Object.fromEntries(
    problem.resources.map(r => [r.resource_id, r.name || r.resource_id]))
  const entries = Object.entries(kpis.per_resource_utilization || {})
    .map(([rid, util]) => ({
      rid, util,
      load: kpis.per_resource_workload_minutes?.[rid] || 0,
    }))
    .sort((a, b) => b.util - a.util)
  const maxUtil = Math.max(...entries.map(e => e.util), 1)

  return (
    <div className="panel" id="resource-analytics">
      <h2>Resource Analytics</h2>
      {entries.map(e => {
        const cls = e.util >= 90 ? 'crit' : e.util >= 70 ? 'hot' : ''
        return (
          <div className="bar-row" key={e.rid}>
            <div className="name" title={e.rid}>{names[e.rid] || e.rid}</div>
            <div className="bar-track">
              <div className="bar-fill"
                style={{ width: `${Math.min(100, (e.util / maxUtil) * 100)}%` }} />
            </div>
            <div style={{ width: 90, fontSize: 12 }} className={e.util >= 90 ? 'diff-del' : ''}>
              {e.util.toFixed(1)}% · {fmtMin(e.load)}
            </div>
          </div>
        )
      })}
      <div className="muted" style={{ marginTop: 8, fontSize: 12 }}>
        Utilization = booked minutes (incl. setup) ÷ available working
        minutes (shifts − availability − days off − daily caps).
        {entries[0] && entries[0].util >= 90 &&
          ` Bottleneck: ${names[entries[0].rid] || entries[0].rid}.`}
      </div>
    </div>
  )
}
