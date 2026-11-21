import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ResearchActivity } from '../types'

export default function VideoIntelligenceResearchActivity() {
  const [value, setValue] = useState<ResearchActivity | null>(null), [offset, setOffset] = useState(0)
  const [attempt, setAttempt] = useState(0), [error, setError] = useState(''), [busy, setBusy] = useState<number | null>(null)
  const inFlight = useRef(false)
  useEffect(() => {
    let live = true, timer: number | undefined
    const load = async () => {
      try {
        const next = await api.researchActivity(offset)
        if (!live) return
        setValue(next); setError('')
        if (next.active_count) timer = window.setTimeout(() => void load(), 5000)
      } catch { if (live) setError('Research activity could not load. Existing work remains unchanged.') }
    }
    void load()
    return () => { live = false; window.clearTimeout(timer) }
  }, [offset, attempt])
  const retry = async (id: number) => {
    if (inFlight.current) return
    inFlight.current = true; setBusy(id)
    try { await api.retryResearchQueueItem(id); setAttempt(n => n + 1) }
    catch { setError('Retry was not accepted. Only failed research can be retried; reload its current state.') }
    finally { inFlight.current = false; setBusy(null) }
  }
  return <section className="vi-learning" aria-label="Research activity"><a className="pc-button" href="#video-intelligence/discover">Back to Discover</a><h1 className="pc-page-title">Research activity</h1><p className="pc-body">Existing creator research jobs. Downloads and analysis start only from explicit queue or retry actions.</p>
    {error && <p role="alert">{error} <button className="pc-button" onClick={() => setAttempt(n => n + 1)}>Reload activity</button></p>}
    {!value && !error ? <p role="status">Loading research activity…</p> : value && <><p className="pc-meta">{value.total} records · {value.active_count} active</p>{!value.items.length && <p>No research activity recorded.</p>}<ul className="vi-learning-records">{value.items.map(row => <li key={row.id}><div><h2>{row.catalog_title || 'Untitled source video'}</h2><p>{row.creator_display_name || row.creator_handle || 'Creator unknown'} · {row.status.replaceAll('_', ' ')}{row.current_stage ? ` · ${row.current_stage.replaceAll('_', ' ')}` : ''}</p>{row.failure_summary && <p>{row.failure_summary}</p>}<div className="vi-learning-actions">{row.source_route && <a className="pc-button" href={row.source_route}>Open analysis</a>}{row.can_retry && <button className="pc-button" disabled={busy !== null} onClick={() => void retry(row.id)}>{busy === row.id ? 'Retrying…' : 'Retry research'}</button>}</div></div></li>)}</ul>{value.total > value.limit && <nav className="vi-learning-pages" aria-label="Research activity pages"><button className="pc-button" disabled={!offset} onClick={() => setOffset(n => Math.max(0, n - value.limit))}>Previous</button><span>{offset + 1}–{Math.min(offset + value.limit, value.total)}</span><button className="pc-button" disabled={offset + value.limit >= value.total} onClick={() => setOffset(n => n + value.limit)}>Next</button></nav>}</>}
  </section>
}
