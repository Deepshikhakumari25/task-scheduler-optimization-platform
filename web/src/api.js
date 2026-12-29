async function req(path, opts) {
  const r = await fetch(path, {
    headers: { 'Content-Type': 'application/json' },
    ...opts,
  })
  if (!r.ok) {
    let detail = r.statusText
    try { detail = (await r.json()).detail || detail } catch {}
    throw new Error(`${r.status}: ${detail}`)
  }
  return r.json()
}

export const api = {
  health: () => req('/health'),
  datasets: () => req('/datasets'),
  solve: (body) => req('/solve', { method: 'POST', body: JSON.stringify(body) }),
  whatif: (body) => req('/whatif', { method: 'POST', body: JSON.stringify(body) }),
  runs: () => req('/runs'),
  run: (id) => req(`/runs/${id}`),
}

export const OBJECTIVES = ['min_lateness', 'min_makespan', 'hybrid']
