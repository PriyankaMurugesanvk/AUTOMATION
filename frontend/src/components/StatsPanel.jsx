import { useQuery } from '@tanstack/react-query'
import { Bookmark, Eye, Heart, MessageCircle, RefreshCw, Share2, ThumbsUp, Users } from 'lucide-react'
import { format } from 'date-fns'
import { api } from '../api'

const IG_METRICS = [
  ['like_count', 'Likes', Heart],
  ['comments_count', 'Comments', MessageCircle],
  ['shares', 'Shares', Share2],
  ['saved', 'Saves', Bookmark],
  ['reach', 'Reach', Users],
  ['views', 'Views', Eye],
]
const FB_METRICS = [
  ['reactions', 'Reactions', ThumbsUp],
  ['comments', 'Comments', MessageCircle],
  ['shares', 'Shares', Share2],
]

function MissingPermission({ name }) {
  return (
    <p className="mb-3 rounded-lg border border-amber-900 bg-amber-950/40 p-3 text-sm text-amber-200">
      Some numbers are hidden: the Meta token needs the <b>{name}</b> permission.
    </p>
  )
}

function Section({ title, data, metrics }) {
  const posts = data.posts
  // Only show columns we actually have numbers for
  const shown = metrics.filter(([key]) => posts.some(p => p[key] !== undefined))
  const totals = shown.map(([key, label, Icon]) => [label, Icon, posts.reduce((sum, p) => sum + (p[key] || 0), 0)])

  return (
    <section className="mb-8">
      <h2 className="mb-3 text-lg font-semibold">{title}</h2>
      {data.missing_permission && <MissingPermission name={data.missing_permission} />}
      {posts.length > 0 && (
        <>
          <div className="mb-3 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {totals.map(([label, Icon, total]) => (
              <div key={label} className="rounded-xl border border-slate-800 bg-slate-900 p-3">
                <div className="flex items-center gap-2 text-xs text-slate-400"><Icon size={14} />{label}</div>
                <div className="mt-1 text-2xl font-semibold">{total.toLocaleString()}</div>
              </div>
            ))}
          </div>
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-900 text-xs uppercase tracking-wide text-slate-400">
                <tr>
                  <th className="px-4 py-3">Post</th>
                  <th className="px-4 py-3">Date</th>
                  {shown.map(([key, label]) => <th key={key} className="px-4 py-3 text-right">{label}</th>)}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {posts.map(p => (
                  <tr key={p.id} className="hover:bg-slate-900/60">
                    <td className="px-4 py-3">
                      <a href={p.permalink} target="_blank" rel="noreferrer" className="flex items-center gap-3 hover:text-violet-200">
                        {p.image && <img src={p.image} alt="" className="h-12 w-10 shrink-0 rounded object-cover" />}
                        <span className="line-clamp-2">{p.title || '(no caption)'}</span>
                      </a>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-400">{format(new Date(p.timestamp), 'd MMM, h:mm a')}</td>
                    {shown.map(([key]) => <td key={key} className="px-4 py-3 text-right tabular-nums">{(p[key] ?? 0).toLocaleString()}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  )
}

export default function StatsPanel() {
  const stats = useQuery({ queryKey: ['stats'], queryFn: api.stats, refetchInterval: 5 * 60_000 })

  if (stats.isLoading) return <div className="h-64 animate-pulse rounded-xl bg-slate-900" />
  if (stats.error) return <p className="rounded-xl border border-red-900 bg-red-950/40 p-4 text-sm text-red-200">{stats.error.message}</p>

  return (
    <div>
      <div className="mb-4 flex justify-end">
        <button
          onClick={() => stats.refetch()}
          className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-sm text-slate-300 hover:bg-slate-800"
        >
          <RefreshCw size={14} className={stats.isFetching ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>
      <Section title="Instagram" data={stats.data.instagram} metrics={IG_METRICS} />
      <Section title="Facebook" data={stats.data.facebook} metrics={FB_METRICS} />
    </div>
  )
}
