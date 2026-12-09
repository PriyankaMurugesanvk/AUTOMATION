async function request(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.detail || `Request failed (${res.status})`)
  return body
}

export const api = {
  status: () => request('/status'),
  runs: () => request('/runs'),
  posts: () => request('/posts'),
  stats: () => request('/stats'),
  checkMeta: () => request('/checks/meta'),
  startRun: (mode, confirm = false) =>
    request('/runs', { method: 'POST', body: JSON.stringify({ mode, confirm }) }),
}
