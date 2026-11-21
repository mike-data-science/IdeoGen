import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ReferenceIntakeStatus } from '../types'

type Draft = { key: string; url?: string; file?: File; title: string; origin: string; platform: string; views: string; likes: string; comments: string; shares: string; saves: string; uploaded_at: string; note: string; creator_name: string; followers: string; origin_detail: string; preview?: string }
const make = (url?: string, file?: File): Draft => ({ key: crypto.randomUUID(), url, file, title: file?.name || '', origin: 'unknown', platform: '', views: '', likes: '', comments: '', shares: '', saves: '', uploaded_at: '', note: '', creator_name: '', followers: '', origin_detail: '' })
export default function VideoIntelligenceReferenceIntake({ identity, onClose, onStarted }: { identity: string; onClose: () => void; onStarted: (value: ReferenceIntakeStatus) => void }) {
  const dialog = useRef<HTMLDialogElement>(null), inFlight = useRef(false)
  const [mode, setMode] = useState<'urls' | 'upload'>('urls'), [text, setText] = useState('')
  const [drafts, setDrafts] = useState<Draft[]>([]), [origin, setOrigin] = useState('unknown')
  const [generateAsr, setGenerateAsr] = useState(false), [localVisual, setLocalVisual] = useState(false)
  const [busy, setBusy] = useState(false), [error, setError] = useState('')
  useEffect(() => { const previous = document.activeElement as HTMLElement; dialog.current?.showModal(); return () => previous?.focus() }, [])
  const urls = () => text.split(/\r?\n/).map(url => url.trim()).filter(Boolean)
  const rows = () => drafts.length ? drafts : urls().map(url => ({ ...make(url), origin }))
  const update = (key: string, changes: Partial<Draft>) => setDrafts(previous => previous.map(row => row.key === key ? { ...row, ...changes } : row))
  const preview = async () => {
    if (inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    const entries = rows(); setDrafts(entries)
    try {
      for (const entry of entries) {
        if (!entry.url) continue
        try {
          const value = await api.previewLibrarySource(entry.url)
          update(entry.key, { title: entry.title || value.title || '', platform: value.platform || '', preview: value.metadata_status === 'available' ? 'Metadata preview available' : 'Metadata unavailable; download may still work' })
        } catch { update(entry.key, { preview: 'Preview unavailable; invalid URLs will fail clearly during intake' }) }
      }
    } finally { inFlight.current = false; setBusy(false) }
  }
  const submit = async () => {
    if (inFlight.current) return
    const entries = rows()
    if (!entries.length) { setError('Paste at least one video URL, or choose a file.'); return }
    inFlight.current = true; setBusy(true); setError('')
    try {
      const items = entries.map(entry => ({ url: entry.url, title: entry.title || undefined, origin: entry.origin === 'unknown' ? origin : entry.origin,
        platform: entry.platform || undefined, note: entry.note || null, creator_name: entry.creator_name || null, followers: entry.followers === '' ? null : Number(entry.followers), origin_detail: entry.origin_detail || null, uploaded_at: entry.uploaded_at || null,
        ...Object.fromEntries(['views', 'likes', 'comments', 'shares', 'saves'].map(field => [field, entry[field as 'views'] === '' ? null : Number(entry[field as 'views'])])) }))
      const options = { origin, generate_asr: generateAsr, local_visual: localVisual }
      const result = mode === 'urls' ? await api.addReferenceUrls(identity, { items, ...options }) : await api.uploadReferences(identity, items, entries.map(entry => entry.file!), options)
      onStarted(result)
    } catch (cause) {
      let message = cause instanceof Error ? cause.message : 'Reference intake could not start.'
      try { message = JSON.parse(message).detail || message } catch { /* Safe existing API error */ }
      setError(typeof message === 'string' ? message : 'Reference intake could not start. Check media and URLs.')
    } finally { inFlight.current = false; setBusy(false) }
  }
  return <dialog ref={dialog} className="vi-reference-dialog" aria-labelledby="vi-reference-intake-title" onCancel={event => { if (busy) event.preventDefault(); else onClose() }}>
    <header><div><h2 id="vi-reference-intake-title">Add reference shorts</h2><p>Attach real edits to this source. Successful references remain saved if another fails.</p></div><button className="pc-button" disabled={busy} onClick={onClose}>Close</button></header>
    <form onSubmit={event => { event.preventDefault(); void submit() }}>
      <label>Origin<select value={origin} disabled={busy} onChange={event => setOrigin(event.target.value)}>{['unknown', 'human', 'ideogen', 'opus', 'vizard', 'submagic'].map(value => <option key={value} value={value}>{value === 'unknown' ? 'Unknown / not recorded' : value}</option>)}</select></label>
      {mode === 'urls' ? <><label>Video URLs · one per line<textarea autoFocus rows={5} value={text} disabled={busy} onChange={event => { setText(event.target.value); setDrafts([]) }} placeholder="YouTube, TikTok or Instagram video URLs" /></label><div className="vi-learning-actions"><button type="button" className="pc-button" disabled={busy || !text.trim()} onClick={() => void preview()}>Preview metadata</button><button type="button" className="pc-button" disabled={busy} onClick={() => { setMode('upload'); setDrafts([]) }}>Upload files instead</button></div></> : <><label>Reference video files<input type="file" accept="video/mp4,video/quicktime,video/webm,.mkv,.m4v" multiple disabled={busy} onChange={event => setDrafts(Array.from(event.target.files || []).map(file => make(undefined, file)))} /></label><button type="button" className="pc-button" disabled={busy} onClick={() => { setMode('urls'); setDrafts([]) }}>Use URLs</button></>}
      {drafts.length > 0 && <details><summary>Reference metadata ({drafts.length})</summary><div className="vi-reference-drafts">{drafts.map(entry => <fieldset key={entry.key} disabled={busy}><legend>{entry.url || entry.file?.name}</legend>{entry.preview && <p className="pc-meta">{entry.preview}</p>}<label>Title<input value={entry.title} onChange={e => update(entry.key, { title: e.target.value })} /></label><label>Origin<select value={entry.origin} onChange={e => update(entry.key, { origin: e.target.value })}>{['unknown', 'human', 'ideogen', 'opus', 'vizard', 'submagic'].map(v => <option key={v}>{v}</option>)}</select></label><label>Platform<input value={entry.platform} onChange={e => update(entry.key, { platform: e.target.value })} /></label><details><summary>Creator, notes & performance (optional)</summary><label>Creator<input value={entry.creator_name} onChange={e => update(entry.key, { creator_name: e.target.value })} /></label><label>Origin detail<input value={entry.origin_detail} onChange={e => update(entry.key, { origin_detail: e.target.value })} /></label><label>Notes<textarea rows={2} value={entry.note} onChange={e => update(entry.key, { note: e.target.value })} /></label><label>Followers at post<input type="number" min={0} step={1} value={entry.followers} onChange={e => update(entry.key, { followers: e.target.value })} /></label>{(['views', 'likes', 'comments', 'shares', 'saves'] as const).map(field => <label key={field}>{field}<input type="number" min={0} step={1} value={entry[field]} onChange={e => update(entry.key, { [field]: e.target.value })} /></label>)}<label>Upload date<input type="date" value={entry.uploaded_at} onChange={e => update(entry.key, { uploaded_at: e.target.value })} /></label></details></fieldset>)}</div></details>}
      <details><summary>Evidence build options</summary><label className="vi-learning-check"><input type="checkbox" checked={generateAsr} disabled={busy} onChange={e => setGenerateAsr(e.target.checked)} />Generate missing ASR for reference alignment</label><label className="vi-learning-check"><input type="checkbox" checked={localVisual} disabled={busy} onChange={e => setLocalVisual(e.target.checked)} />Run existing local visual extraction</label><p className="pc-meta">Uses the existing Dataset builder. Cached evidence is reused. Optional analysis runs only after this explicit submission.</p></details>
      <p className="pc-meta">Known generation and independent alignment remain distinct. Weak matches or unresolved gaps are not verified removals.</p>
      {error && <p role="alert">{error}</p>}
      <footer><button type="button" className="pc-button" disabled={busy} onClick={onClose}>Cancel</button><button className="pc-button pc-button--primary" disabled={busy || mode === 'urls' && !text.trim() || mode === 'upload' && !drafts.length}>{busy ? 'Starting intake…' : mode === 'urls' ? 'Download & build evidence' : 'Add & build evidence'}</button></footer>
    </form>
  </dialog>
}
