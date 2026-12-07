import { useMutation } from '@tanstack/react-query'
import { CheckCircle2, CircleAlert, Clock, ShieldCheck, XCircle } from 'lucide-react'
import { api } from '../api'

const SERVICES = [
  ['meta', 'Meta token'],
  ['sarvam', 'Sarvam'],
  ['gemini', 'Gemini'],
  ['dailydev', 'daily.dev'],
  ['google', 'Google login'],
]

export default function StatusBar({ status, error }) {
  const meta = useMutation({ mutationFn: api.checkMeta })

  if (error) {
    return (
      <div className="mb-6 flex items-center gap-2 rounded-xl border border-red-900 bg-red-950/50 p-4 text-red-200">
        <XCircle size={18} /> Cannot reach the backend. Start it with <code className="rounded bg-black/30 px-1">uvicorn app.main:app --port 8000</code>
      </div>
    )
  }
  if (!status) return <div className="mb-6 h-14 animate-pulse rounded-xl bg-slate-900" />

  return (
    <div className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-sm">
      <span className={`flex items-center gap-1.5 font-medium ${status.auto_post ? 'text-emerald-300' : 'text-amber-300'}`}>
        <Clock size={16} />
        {status.auto_post ? 'Auto-post ON' : 'Auto-post OFF (manual only)'}
      </span>
      {SERVICES.map(([key, label]) => (
        <span key={key} className="flex items-center gap-1.5 text-slate-300">
          {status.configured[key]
            ? <CheckCircle2 size={15} className="text-emerald-400" />
            : <CircleAlert size={15} className="text-amber-400" />}
          {label}
        </span>
      ))}
      <button
        onClick={() => meta.mutate()}
        disabled={meta.isPending}
        className="ml-auto flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-slate-200 hover:bg-slate-800 disabled:opacity-50"
      >
        <ShieldCheck size={15} /> {meta.isPending ? 'Checking...' : 'Check Meta token'}
      </button>
      {meta.data && <span className="w-full text-emerald-300">Meta OK: Page "{meta.data.facebook_page}", Instagram @{meta.data.instagram}</span>}
      {meta.error && <span className="w-full text-red-300">Meta check failed: {meta.error.message}</span>}
    </div>
  )
}
