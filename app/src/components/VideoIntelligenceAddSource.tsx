import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { SourcePreview } from '../types'

type Props = {
  open: boolean
  initialUrl?: string
  initialTitle?: string
  onClose: () => void
  onAdded: (identityId: string) => void
  onOpenExisting: (identityId: string) => void
}

function errorText(error: unknown): string {
  if (!(error instanceof Error)) return 'Something went wrong. Please try again.'
  try { return JSON.parse(error.message).detail || error.message } catch { return error.message }
}

function time(seconds: number | null): string {
  if (seconds == null) return 'Duration unavailable'
  const rounded = Math.round(seconds)
  return `${Math.floor(rounded / 60)}:${String(rounded % 60).padStart(2, '0')}`
}

export default function VideoIntelligenceAddSource({ open, onClose, onAdded, onOpenExisting, initialUrl = '', initialTitle = '' }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const urlInput = useRef<HTMLInputElement>(null)
  const [mode, setMode] = useState<'url' | 'upload'>('url')
  const [url, setUrl] = useState(initialUrl)
  const [file, setFile] = useState<File | null>(null)
  const [title, setTitle] = useState(initialTitle)
  const [creator, setCreator] = useState('')
  const [preview, setPreview] = useState<SourcePreview | null>(null)
  const [busy, setBusy] = useState<'previewing' | 'downloading' | 'probing' | 'add' | null>(null)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')

  useEffect(() => {
    if (open && !dialog.current?.open) {
      dialog.current?.showModal()
      urlInput.current?.focus()
    }
    if (!open && dialog.current?.open) dialog.current.close()
  }, [open])

  const close = () => { if (!busy) dialog.current?.close() }
  const switchMode = (next: 'url' | 'upload') => { setMode(next); setError(''); setPreview(null) }
  const inspect = async () => {
    setError(''); setPreview(null); setBusy('previewing')
    try { setPreview(await api.previewLibrarySource(url.trim())) }
    catch (cause) { setError(errorText(cause)) }
    finally { setBusy(null) }
  }
  const add = async (allowProbable = false) => {
    setError(''); setBusy(mode === 'url' ? 'previewing' : 'add'); setProgress(0)
    try {
      let identityId: string
      if (mode === 'url') {
        const started = await api.addLibrarySource(url.trim(), allowProbable)
        if (started.status === 'already') identityId = started.identity_id!
        else {
          if (!started.intake_id) throw new Error('Source intake did not start.')
          setBusy('downloading')
          while (true) {
            const state = await api.librarySourceIntake(started.intake_id)
            setProgress(state.progress)
            if (state.status === 'failed') throw new Error(state.message || 'Download failed.')
            if (state.status === 'saved') {
              if (!state.identity_id) throw new Error('Source was saved but Library identity is missing.')
              identityId = state.identity_id
              break
            }
            setBusy(state.status)
            await new Promise(resolve => setTimeout(resolve, 700))
          }
        }
      } else identityId = (await api.uploadLibrarySource(file!, title.trim(), creator.trim())).identity_id
      dialog.current?.close()
      onAdded(identityId)
    } catch (cause) { setError(errorText(cause)) }
    finally { setBusy(null) }
  }
  const existing = () => {
    if (!preview?.duplicate.identity_id) return
    dialog.current?.close()
    onOpenExisting(preview.duplicate.identity_id)
  }

  return <dialog ref={dialog} className="vi-intake" aria-labelledby="vi-intake-title"
    onClose={onClose} onCancel={event => { if (busy) event.preventDefault() }}>
    <div className="vi-intake-head"><div><p className="vi-intake-kicker">VIDEO INTELLIGENCE</p><h2 id="vi-intake-title">Add to your library</h2><p>Collect a source for analysis and reference. No clips will be created.</p></div><button type="button" className="vi-intake-close" onClick={close} disabled={!!busy} aria-label="Close Add source" title="Close">×</button></div>
    <div className="vi-intake-tabs" role="group" aria-label="Source type"><button type="button" aria-pressed={mode === 'url'} className={mode === 'url' ? 'active' : ''} onClick={() => switchMode('url')} disabled={!!busy}>Paste URL</button><button type="button" aria-pressed={mode === 'upload'} className={mode === 'upload' ? 'active' : ''} onClick={() => switchMode('upload')} disabled={!!busy}>Upload file</button></div>
    {mode === 'url' ? <div className="vi-intake-content"><label htmlFor="vi-source-url">Video URL</label><div className="vi-intake-url-row"><input ref={urlInput} id="vi-source-url" type="url" value={url} onChange={event => { setUrl(event.target.value); setPreview(null); setError('') }} placeholder="Paste a video link" autoComplete="url" disabled={!!busy} onKeyDown={event => { if (event.key === 'Enter' && url.trim()) void inspect() }} /><button type="button" className="vi-intake-preview-button" onClick={() => void inspect()} disabled={!url.trim() || !!busy}>{busy === 'previewing' ? 'Checking…' : 'Preview'}</button></div><p className="vi-intake-hint">Public YouTube, TikTok, and Instagram links. Some posts require sign-in and cannot be added.</p>
      {preview && <><div className="vi-intake-preview"><div className="vi-intake-preview-media">{preview.thumbnail_url ? <img src={preview.thumbnail_url} alt="" /> : <span>Preview unavailable</span>}</div><div><span className="vi-intake-platform">{preview.platform}</span><strong>{preview.title || `${preview.platform.charAt(0).toUpperCase() + preview.platform.slice(1)} video`}</strong><p>{[preview.creator, time(preview.duration_s)].filter(Boolean).join(' · ')}</p></div></div>{preview.metadata_status === 'unavailable' && <p className="vi-intake-info">Metadata preview unavailable. IDEOGEN will still try to download this public video.</p>}{preview.duplicate.state !== 'already' && <p className="vi-intake-info">Ready to download · no clips will be created.</p>}
        {preview.duplicate.state !== 'none' && <div className="vi-intake-duplicate"><strong>{preview.duplicate.state === 'already' ? 'Already in Library' : preview.duplicate.state === 'needs_media' ? 'Media not downloaded yet' : 'Possible existing source'}</strong><p>{preview.duplicate.state === 'already' ? 'This source is already linked to a verified or previously added Library record.' : preview.duplicate.state === 'needs_media' ? 'The link is in Library. Download its media to enable preview and future analysis.' : 'This may refer to the same platform video, but the media has not been verified as identical.'}</p></div>}</>}
    </div> : <div className="vi-intake-content"><label htmlFor="vi-source-file">Video file</label><input id="vi-source-file" type="file" accept=".mp4,.mov,.mkv,.webm,.m4v,video/*" onChange={event => { setFile(event.target.files?.[0] || null); setError('') }} disabled={!!busy} /><p className="vi-intake-hint">The file stays in the Library media area. No project or clips are created.</p>{file && <div className="vi-intake-upload-fields"><label htmlFor="vi-source-title">Title <span>optional</span></label><input id="vi-source-title" value={title} onChange={event => setTitle(event.target.value)} placeholder={file.name.replace(/\.[^.]+$/, '')} disabled={!!busy} /><label htmlFor="vi-source-creator">Creator <span>optional</span></label><input id="vi-source-creator" value={creator} onChange={event => setCreator(event.target.value)} placeholder="Creator name" disabled={!!busy} /></div>}</div>}
    {busy && <div className="vi-intake-progress" role="status" aria-live="polite"><span>{busy === 'previewing' ? 'Checking public metadata…' : busy === 'probing' ? 'Checking downloaded media…' : busy === 'downloading' ? `Downloading source… ${progress}%` : 'Adding source…'}</span>{busy === 'downloading' && <progress value={progress} max="100" aria-label="Download progress" />}</div>}
    {error && <p className="vi-intake-error" role="alert">{error}</p>}
    <div className="vi-intake-actions"><button type="button" className="vi-intake-cancel" onClick={close} disabled={!!busy}>Cancel</button>{mode === 'url' && preview?.duplicate.state === 'already' ? <button type="button" className="vi-intake-primary" onClick={existing}>Open source</button> : mode === 'url' && preview?.duplicate.state === 'possible' ? <><button type="button" className="vi-intake-cancel" onClick={existing}>View existing</button><button type="button" className="vi-intake-primary" onClick={() => void add(true)} disabled={!!busy}>Download separately</button></> : <button type="button" className="vi-intake-primary" onClick={() => void add()} disabled={!!busy || (mode === 'url' ? !preview : !file)}>{busy ? 'Working…' : preview?.duplicate.state === 'needs_media' ? 'Download source' : 'Add source'}</button>}</div>
  </dialog>
}
