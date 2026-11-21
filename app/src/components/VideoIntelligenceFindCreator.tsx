import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { CreatorLookup } from '../types'
import { intelligenceHash } from './videoIntelligenceRoute'

export default function VideoIntelligenceFindCreator({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [source, setSource] = useState('')
  const [preview, setPreview] = useState<CreatorLookup | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const inFlight = useRef(false)
  useEffect(() => { dialog.current?.showModal() }, [])
  const dismiss = () => { dialog.current?.close(); onClose() }
  const lookup = async () => {
    if (!source.trim() || inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    try { setPreview(await api.lookupCreator(source.trim())) }
    catch { setError('Use a YouTube @handle or channel URL. Individual video URLs and other platforms are not supported here.') }
    finally { inFlight.current = false; setBusy(false) }
  }
  const add = async () => {
    if (!preview || inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    try { const result = await api.addCreator(preview.normalized_source); window.location.hash = intelligenceHash('creator', String(result.creator_id)); dismiss() }
    catch { setError('Public catalog fetch failed. No download or analysis was started. Retry or cancel.') }
    finally { inFlight.current = false; setBusy(false) }
  }
  return <dialog ref={dialog} className="vi-find-creator" aria-labelledby="vi-find-creator-title" onCancel={event => { event.preventDefault(); if (!busy) dismiss() }}>
    <h2 id="vi-find-creator-title">Find creator</h2><p className="pc-meta">YouTube channels only. Preview checks stored profiles; catalog fetching happens only when explicitly requested.</p>
    <form onSubmit={event => { event.preventDefault(); void lookup() }}><label>Channel URL or @handle<input autoFocus value={source} disabled={busy} onChange={event => { setSource(event.target.value); setPreview(null); setError('') }} placeholder="@creator or youtube.com/channel/…" /></label><button className="pc-button" disabled={busy || !source.trim()}>Preview creator</button></form>
    {error && <p role="alert">{error}</p>}
    {busy && <p role="status">{preview && preview.state === 'not_in_catalog' ? 'Fetching public catalog metadata…' : 'Checking stored creator…'}</p>}
    {preview && <section className="vi-creator-lookup-preview"><h3>{preview.creator?.display_name || preview.creator?.handle || preview.handle || 'YouTube channel'}</h3><p className="pc-meta">YouTube · {preview.state === 'existing' ? 'Already in your catalog' : 'Not in your local catalog'}</p>{preview.creator?.thumbnail_url && <img src={preview.creator.thumbnail_url} alt="" />}{preview.creator?.subscriber_count != null && <p className="pc-meta">{preview.creator.subscriber_count.toLocaleString()} subscribers</p>}<p className="pc-meta vi-catalog-url">{preview.normalized_source}</p>
      {preview.state === 'existing' ? <a className="pc-button is-primary" href={intelligenceHash('creator', String(preview.creator!.id))} onClick={dismiss}>Open creator</a> : <><p className="pc-meta">Profile metadata is unknown until the public catalog is fetched. This saves creator/video metadata only—no media, jobs or clips.</p><button className="pc-button is-primary" disabled={busy} onClick={() => void add()}>Add creator &amp; fetch catalog</button></>}
    </section>}
    <button className="pc-button" disabled={busy} onClick={dismiss}>Cancel</button>
  </dialog>
}
