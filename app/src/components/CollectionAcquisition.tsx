import { useEffect, useRef, useState } from 'react'
import { label, platformName } from './collectionWorkspace'

type WorkerStatus = {
  workers: { worker_id: string; name: string; connected: boolean; status: string; auth?: Record<string, string> }[]
  platform_counts: Record<string, Record<string, number>>
  analysis?: { status: string; stage?: string; queued: number; transcribed: number; analyzed: number; sources_ready: number; sources_total: number }
  counts: Record<string, number>
  tasks: { platform: string; status: string; progress?: number }[]
  preview?: { need_download: number; discovery_tasks: number; already_cached: number; estimated_media_gb: number | null }
}
export default function CollectionAcquisition({ collectionId, onAcquired }: { collectionId: string; onAcquired: () => void }) {
  const [status, setStatus] = useState<WorkerStatus | null>(null), [error, setError] = useState(''), [confirm, setConfirm] = useState(false), [busy, setBusy] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null), completed = useRef<number | null>(null), callback = useRef(onAcquired); callback.current = onAcquired
  const connected = status?.workers.filter(w => w.connected) || []
  const load = async () => {
    const r = await fetch(`/api/video-intelligence/collections/${collectionId}/worker-status`)
    if (!r.ok) throw Error('Laptop status unavailable')
    const data: WorkerStatus = await r.json(); setStatus(data)
    if (completed.current != null && (data.counts.COMPLETE || 0) > completed.current) callback.current()
    completed.current = data.counts.COMPLETE || 0
    return data
  }
  useEffect(() => {
    let live = true; let timer: ReturnType<typeof setTimeout>
    const poll = async () => { try { const data = await load(); if (live && (data.workers.some(w => w.connected) || ['QUEUED', 'LEASED', 'DISCOVERING', 'DOWNLOADING', 'UPLOADING'].some(s => data.counts[s]))) timer = setTimeout(poll, 10000) } catch { if (live) setError('Laptop status unavailable') } }
    void poll(); return () => { live = false; clearTimeout(timer) }
  }, [collectionId])
  useEffect(() => { if (confirm) dialog.current?.showModal(); else dialog.current?.close() }, [confirm])
  const queue = async () => {
    setBusy(true); setError('')
    try {
      const r = await fetch(`/api/video-intelligence/collections/${collectionId}/route-to-worker`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })
      if (!r.ok) throw Error('Pause analysis before routing acquisition to your laptop.')
      setConfirm(false); await load()
    } catch (e) { setError(String(e)) } finally { setBusy(false) }
  }
  return <aside className="vic-worker" aria-label="Laptop acquisition">
    <div><strong>Laptop acquisition</strong><span>{connected.length ? connected.map(w => `${w.name} · Connected`).join(', ') : 'No connected worker'}</span></div>
    {status && <div className="vic-worker-progress">{['youtube', 'instagram'].map(p => {
      const counts = status.platform_counts[p] || {}, tasks = status.tasks.filter(t => t.platform === p), running = tasks.find(t => ['DISCOVERING', 'DOWNLOADING', 'UPLOADING', 'USER_INTERACTION_REQUIRED'].includes(t.status))
      return <span key={p}>{platformName(p)} · {running ? label(running.status) : counts.QUEUED ? `Queued locally · ${counts.QUEUED}` : Object.values(counts).some(Boolean) ? `${counts.COMPLETE || 0} / ${Object.values(counts).reduce((a,b) => a+b,0)} complete` : 'Waiting'}{running?.progress != null && ` ${Math.round(running.progress * 100)}%`}</span>
    })}</div>}
    <div className="vic-worker-actions"><button className="pc-button" onClick={() => { void load().catch(() => setError('Laptop status unavailable')) }}>Refresh</button><button className="pc-button" disabled={!connected.length || !status?.preview || busy} onClick={() => setConfirm(true)}>Send to laptop</button></div>
    {status?.analysis && <p className="vic-worker-analysis" aria-live="polite">Azure: {status.analysis.stage ? label(status.analysis.stage) : label(status.analysis.status)} · {status.analysis.queued} queued · {status.analysis.transcribed} transcripts · {status.analysis.analyzed} analyzed · Sources {status.analysis.sources_ready} / {status.analysis.sources_total} ready</p>}
    {error && <p role="alert">{error}</p>}
    <dialog ref={dialog} className="vic-worker-confirm" onCancel={() => setConfirm(false)} onClose={() => setConfirm(false)} aria-labelledby="worker-confirm-title">
      <h2 id="worker-confirm-title">Start full acquisition?</h2><p>Your laptop will discover blocked creator inputs and acquire waiting public videos. Analysis stays on Azure.</p>
      <dl><dt>Waiting downloads</dt><dd>{status?.preview?.need_download ?? 'Unknown'}</dd><dt>Creator discovery tasks</dt><dd>{status?.preview?.discovery_tasks ?? 'Unknown'}</dd><dt>Already cached</dt><dd>{status?.preview?.already_cached ?? 'Unknown'}</dd><dt>Estimated media</dt><dd>{status?.preview?.estimated_media_gb == null ? 'Unknown' : `${status.preview.estimated_media_gb} GB`}</dd></dl>
      <p>No cookies or browser profiles are uploaded.</p><div className="vic-worker-actions"><button className="pc-button" disabled={busy} onClick={() => setConfirm(false)}>Cancel</button><button className="pc-button pc-button--primary" disabled={busy} onClick={() => void queue()}>Start full acquisition</button></div>
    </dialog>
  </aside>
}
