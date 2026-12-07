import { useState } from 'react'
import { format } from 'date-fns'
import { Check, Copy, ExternalLink, Loader2, XCircle } from 'lucide-react'
import StatusBadge from './StatusBadge'

const TOPIC_COLORS = { AI: '#A78BFA', Security: '#F87171', Apps: '#38BDF8', Hardware: '#FBBF24', Science: '#34D399' }

export default function RunDetail({ run }) {
  return (
    <section className="flex min-w-0 flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold capitalize">{run.mode} run</h2>
        <StatusBadge status={run.status} />
        <span className="text-sm text-slate-400">{format(new Date(run.started_at), 'd MMM yyyy, h:mm a')}</span>
      </div>

      {run.error && (
        <div className="flex gap-2 rounded-xl border border-red-900 bg-red-950/40 p-4 text-sm text-red-200">
          <XCircle size={18} className="shrink-0" />
          <div><b>Stopped {run.failed_step}:</b> {run.error}</div>
        </div>
      )}

      {run.result && (
        <div className="flex flex-wrap gap-3 text-sm">
          {[['Instagram', run.result.ig_permalink], ['Facebook', run.result.fb_permalink]].map(([name, url]) => url && (
            <a key={name} href={url} target="_blank" rel="noreferrer"
              className="flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 hover:bg-slate-800">
              {name} post <ExternalLink size={14} />
            </a>
          ))}
          {!run.result.sheet_logged && <span className="text-amber-300">Not logged to the Google Sheet</span>}
        </div>
      )}

      <Steps run={run} />
      {run.slides.length > 0 && <Slides urls={run.slides} />}
      {run.caption && <Caption text={run.caption} />}
      {run.stories.length > 0 && <Stories stories={run.stories} />}
    </section>
  )
}

function Steps({ run }) {
  return (
    <ol className="flex flex-col gap-2 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
      {run.steps.map((s, i) => (
        <li key={i} className="flex gap-3 text-sm">
          {s.detail.startsWith('FAILED')
            ? <XCircle size={16} className="mt-0.5 shrink-0 text-red-400" />
            : <Check size={16} className="mt-0.5 shrink-0 text-emerald-400" />}
          <span className="font-medium">{s.name}</span>
          <span className="truncate text-slate-400">{s.detail}</span>
        </li>
      ))}
      {run.status === 'running' && (
        <li className="flex gap-3 text-sm text-sky-300"><Loader2 size={16} className="animate-spin" /> Working...</li>
      )}
    </ol>
  )
}

function Slides({ urls }) {
  const [open, setOpen] = useState(null)
  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">Slides ({urls.length})</h3>
      <div className="flex gap-3 overflow-x-auto pb-2">
        {urls.map((url, i) => (
          <button key={url} onClick={() => setOpen(url)} className="shrink-0">
            <img src={url} alt={`Slide ${i + 1}`} loading="lazy"
              className="h-72 w-[230px] rounded-lg border border-slate-800 bg-slate-900 object-cover hover:border-violet-500" />
          </button>
        ))}
      </div>
      {open && (
        <div className="fixed inset-0 z-10 flex items-center justify-center bg-black/80 p-4" onClick={() => setOpen(null)}>
          <img src={open} alt="Slide" className="max-h-full max-w-full rounded-lg" />
        </div>
      )}
    </div>
  )
}

function Caption({ text }) {
  const [copied, setCopied] = useState(false)
  const copy = async () => {
    await navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }
  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-400">Caption</h3>
        <button onClick={copy} className="flex items-center gap-1.5 text-sm text-slate-300 hover:text-white">
          {copied ? <Check size={14} /> : <Copy size={14} />} {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre className="whitespace-pre-wrap rounded-xl border border-slate-800 bg-slate-900/60 p-4 font-sans text-sm text-slate-200">{text}</pre>
    </div>
  )
}

function Stories({ stories }) {
  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">Stories</h3>
      <div className="grid gap-3 md:grid-cols-2">
        {stories.map(s => (
          <article key={s.link} className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-sm">
            <div className="mb-2 flex items-center gap-2">
              <span className="rounded-full px-2 py-0.5 text-xs font-semibold text-slate-950"
                style={{ background: TOPIC_COLORS[s.topic] || TOPIC_COLORS.Apps }}>
                {s.topic || 'Tech'}
              </span>
              <span className="text-xs text-slate-400">{s.slide_number}. {s.source}</span>
            </div>
            <h4 className="mb-2 font-semibold">{s.headline}</h4>
            <p className="mb-2 text-slate-300">{s.what}</p>
            <p className="mb-1 text-slate-400"><b className="text-slate-300">How:</b> {s.how}</p>
            <p className="mb-3 text-slate-400"><b className="text-slate-300">Why:</b> {s.why}</p>
            <a href={s.link} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-violet-300 hover:underline">
              Original article <ExternalLink size={12} />
            </a>
          </article>
        ))}
      </div>
    </div>
  )
}
