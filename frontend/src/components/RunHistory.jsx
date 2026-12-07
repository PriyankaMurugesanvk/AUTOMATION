import { formatDistanceToNow } from 'date-fns'
import StatusBadge from './StatusBadge'

export default function RunHistory({ runs, selectedId, onSelect, loading }) {
  if (loading) return <div className="h-64 animate-pulse rounded-xl bg-slate-900" />

  return (
    <aside className="flex flex-col gap-2">
      <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-400">History</h2>
      {runs.length === 0 && <p className="text-sm text-slate-500">Nothing yet.</p>}
      {runs.map(run => (
        <button
          key={run.id}
          onClick={() => onSelect(run.id)}
          className={`rounded-xl border p-3 text-left transition ${run.id === selectedId ? 'border-violet-500 bg-violet-500/10' : 'border-slate-800 bg-slate-900/60 hover:border-slate-700'}`}
        >
          <div className="mb-1 flex items-center justify-between gap-2">
            <span className="text-sm font-medium capitalize">{run.mode} · {run.time_slot}</span>
            <StatusBadge status={run.status} />
          </div>
          <p className="text-xs text-slate-400">
            {run.date} · {run.trigger} · {formatDistanceToNow(new Date(run.started_at), { addSuffix: true })}
          </p>
        </button>
      ))}
    </aside>
  )
}
