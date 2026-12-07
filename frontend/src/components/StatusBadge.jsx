const STYLES = {
  running: ['Running', 'bg-sky-500/15 text-sky-300'],
  preview_ready: ['Preview ready', 'bg-slate-500/20 text-slate-200'],
  published: ['Published', 'bg-emerald-500/15 text-emerald-300'],
  failed: ['Failed', 'bg-red-500/15 text-red-300'],
}

export default function StatusBadge({ status }) {
  const [label, cls] = STYLES[status] || [status, 'bg-slate-700 text-slate-200']
  return <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}>{label}</span>
}
