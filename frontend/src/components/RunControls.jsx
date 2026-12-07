import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Eye, Loader2, Send } from 'lucide-react'
import { api } from '../api'

export default function RunControls({ running, onStarted }) {
  const queryClient = useQueryClient()
  const [confirming, setConfirming] = useState(false)
  const start = useMutation({
    mutationFn: ({ mode, confirm }) => api.startRun(mode, confirm),
    onSuccess: () => {
      setConfirming(false)
      onStarted()
      queryClient.invalidateQueries({ queryKey: ['status'] })
      queryClient.invalidateQueries({ queryKey: ['runs'] })
    },
  })
  const busy = running || start.isPending

  return (
    <div className="flex flex-col items-end gap-2">
      <div className="flex gap-2">
        <button
          onClick={() => start.mutate({ mode: 'preview' })}
          disabled={busy}
          className="flex items-center gap-2 rounded-lg bg-slate-800 px-4 py-2 text-sm font-medium hover:bg-slate-700 disabled:opacity-50"
        >
          {busy ? <Loader2 size={16} className="animate-spin" /> : <Eye size={16} />}
          Preview (no posting)
        </button>
        <button
          onClick={() => setConfirming(true)}
          disabled={busy}
          className="flex items-center gap-2 rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium hover:bg-violet-500 disabled:opacity-50"
        >
          <Send size={16} /> Publish now
        </button>
      </div>
      {start.error && <p className="text-sm text-red-300">{start.error.message}</p>}

      {confirming && (
        <div className="fixed inset-0 z-10 flex items-center justify-center bg-black/60 p-4" onClick={() => setConfirming(false)}>
          <div className="max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-6" onClick={e => e.stopPropagation()}>
            <h2 className="mb-2 text-lg font-semibold">Publish a real post?</h2>
            <p className="mb-5 text-sm text-slate-300">
              This posts a carousel to Instagram and Facebook right now, logs it to the Google Sheet and sends the email.
              If n8n is still running, it may post this slot as well.
            </p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setConfirming(false)} className="rounded-lg px-4 py-2 text-sm hover:bg-slate-800">Cancel</button>
              <button
                onClick={() => start.mutate({ mode: 'publish', confirm: true })}
                disabled={start.isPending}
                className="rounded-lg bg-violet-600 px-4 py-2 text-sm font-medium hover:bg-violet-500 disabled:opacity-50"
              >
                Yes, publish
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
