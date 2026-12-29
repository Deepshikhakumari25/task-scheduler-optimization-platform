import { useState } from 'react'

const OPS = [
  { value: 'set_capacity', label: 'Set resource capacity',
    fields: ['resource_id', 'max_hours_per_day'] },
  { value: 'add_block', label: 'Block resource time (PTO/downtime)',
    fields: ['resource_id', 'start', 'end'] },
  { value: 'add_days_off', label: 'Add resource day off',
    fields: ['resource_id', 'days'] },
  { value: 'set_deadline', label: 'Change task deadline',
    fields: ['task_id', 'deadline'] },
  { value: 'set_priority', label: 'Change task priority',
    fields: ['task_id', 'priority'] },
  { value: 'add_task', label: 'Add task',
    fields: ['task_json'] },
  { value: 'update_task', label: 'Update task',
    fields: ['task_id', 'fields_json'] },
  { value: 'remove_task', label: 'Remove task',
    fields: ['task_id'] },
  { value: 'extend_horizon', label: 'Extend horizon',
    fields: ['horizon'] },
]

function fieldsToOp(op, values) {
  const o = { op }
  for (const [k, v] of Object.entries(values)) {
    if (v === '' || v == null) continue
    if (k === 'days') o[k] = String(v).split(',').map(Number).filter(n => !isNaN(n))
    else if (['max_hours_per_day', 'deadline', 'priority', 'horizon',
              'start', 'end'].includes(k)) o[k] = Number(v)
    else if (k === 'task_json') o.task = JSON.parse(v)
    else if (k === 'fields_json') o.fields = JSON.parse(v)
    else o[k] = v
  }
  return o
}

export default function WhatIfPanel({ onRun, busy }) {
  const [op, setOp] = useState('set_capacity')
  const [values, setValues] = useState({})
  const [ops, setOps] = useState([])
  const [err, setErr] = useState(null)

  const spec = OPS.find(o => o.value === op)
  const add = () => {
    try {
      setOps([...ops, fieldsToOp(op, values)])
      setValues({})
      setErr(null)
    } catch (e) { setErr('Invalid JSON: ' + e.message) }
  }

  return (
    <div className="panel">
      <h2>What-If Scenario Builder</h2>
      <div className="controls" style={{ marginBottom: 10 }}>
        <label>Operation
          <select value={op} onChange={e => { setOp(e.target.value); setValues({}) }}>
            {OPS.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
          </select>
        </label>
        {spec.fields.map(f => (
          <label key={f}>{f}
            <input style={{ width: 110 }} value={values[f] || ''}
              onChange={e => setValues({ ...values, [f]: e.target.value })}
              placeholder={f.includes('json') ? '{"duration":60}' : ''} />
          </label>
        ))}
        <button className="secondary" onClick={add}>+ Add op</button>
      </div>
      {err && <div className="error">{err}</div>}
      {ops.length > 0 && (
        <table style={{ marginBottom: 10 }}>
          <tbody>
            {ops.map((o, i) => (
              <tr key={i}>
                <td><span className="tag">{o.op}</span></td>
                <td className="muted">{JSON.stringify(o)}</td>
                <td>
                  <button className="secondary"
                    onClick={() => setOps(ops.filter((_, j) => j !== i))}>×</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <button disabled={busy || ops.length === 0}
        onClick={() => onRun(ops)}>
        {busy ? 'Running…' : 'Apply & Compare'}
      </button>
      <div className="muted" style={{ marginTop: 8, fontSize: 12 }}>
        Re-solves the scenario and the base dataset with the selected engine
        and shows assignment + KPI differences. Original data is never modified.
      </div>
    </div>
  )
}
