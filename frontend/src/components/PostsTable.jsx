import { useQuery } from '@tanstack/react-query'
import { ExternalLink } from 'lucide-react'
import { api } from '../api'

export default function PostsTable() {
  const posts = useQuery({ queryKey: ['posts'], queryFn: api.posts })

  if (posts.isLoading) return <div className="h-64 animate-pulse rounded-xl bg-slate-900" />
  if (posts.error) return <p className="rounded-xl border border-red-900 bg-red-950/40 p-4 text-sm text-red-200">{posts.error.message}</p>

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800">
      <table className="w-full text-left text-sm">
        <thead className="bg-slate-900 text-xs uppercase tracking-wide text-slate-400">
          <tr>
            <th className="px-4 py-3">Date</th>
            <th className="px-4 py-3">Slot</th>
            <th className="px-4 py-3">Platform</th>
            <th className="px-4 py-3">Headlines</th>
            <th className="px-4 py-3">Link</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {posts.data.map((p, i) => (
            <tr key={i} className="align-top hover:bg-slate-900/60">
              <td className="whitespace-nowrap px-4 py-3">{p.date}</td>
              <td className="whitespace-nowrap px-4 py-3">{p.time_slot}</td>
              <td className="px-4 py-3">{p.platform}</td>
              <td className="px-4 py-3 text-slate-300">
                <ul className="list-disc pl-4">
                  {String(p.headlines_used || '').split(' | ').filter(Boolean).map(h => <li key={h}>{h}</li>)}
                </ul>
              </td>
              <td className="px-4 py-3">
                {p.permalink && (
                  <a href={p.permalink} target="_blank" rel="noreferrer" className="text-violet-300 hover:text-violet-200">
                    <ExternalLink size={16} />
                  </a>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
