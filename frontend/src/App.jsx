import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Newspaper } from 'lucide-react'
import { api } from './api'
import StatusBar from './components/StatusBar'
import RunControls from './components/RunControls'
import RunHistory from './components/RunHistory'
import RunDetail from './components/RunDetail'
import PostsTable from './components/PostsTable'
import StatsPanel from './components/StatsPanel'

export default function App() {
  const status = useQuery({ queryKey: ['status'], queryFn: api.status, refetchInterval: 5000 })
  const running = status.data?.running
  // Poll faster while a run is going so the steps appear live
  const runs = useQuery({ queryKey: ['runs'], queryFn: api.runs, refetchInterval: running ? 2000 : 15000 })
  const [selectedId, setSelectedId] = useState(null)
  const [tab, setTab] = useState('runs')

  const list = runs.data || []
  // No selection means "follow the latest run", so a new run shows as soon as it starts
  const selected = list.find(r => r.id === selectedId) || list[0]

  return (
    <div className="mx-auto max-w-7xl px-4 py-6">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-violet-500/20 p-2 text-violet-300"><Newspaper size={24} /></div>
          <div>
            <h1 className="text-xl font-semibold">Tech News Automation</h1>
            <p className="text-sm text-slate-400">Top 5 tech stories to Instagram and Facebook, 9 AM and 5 PM IST</p>
          </div>
        </div>
        <RunControls running={running} onStarted={() => setSelectedId(null)} />
      </header>

      <StatusBar status={status.data} error={status.error} />

      <nav className="mb-4 flex gap-2 border-b border-slate-800">
        {[['runs', 'Runs'], ['stats', 'Likes & shares'], ['posts', 'Posted log']].map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`-mb-px border-b-2 px-4 py-2 text-sm font-medium ${tab === key ? 'border-violet-400 text-white' : 'border-transparent text-slate-400 hover:text-slate-200'}`}
          >
            {label}
          </button>
        ))}
      </nav>

      {tab === 'runs' ? (
        <div className="grid gap-6 lg:grid-cols-[300px_1fr]">
          <RunHistory runs={list} selectedId={selected?.id} onSelect={setSelectedId} loading={runs.isLoading} />
          {selected ? <RunDetail run={selected} /> : (
            <div className="rounded-xl border border-dashed border-slate-800 p-10 text-center text-slate-400">
              No runs yet. Start with <b>Preview</b>: it builds the slides without posting anything.
            </div>
          )}
        </div>
      ) : tab === 'stats' ? (
        <StatsPanel />
      ) : (
        <PostsTable />
      )}
    </div>
  )
}
