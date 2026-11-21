import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { LibraryItem } from '../types'
import { displayTitle } from './VideoIntelligenceLibrary'

export default function VideoIntelligenceArchiveSource({ item, onClose, onArchived }: { item: LibraryItem | null; onClose: () => void; onArchived: (identityId: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    setError('')
    if (item && !dialog.current?.open) dialog.current?.showModal()
    if (!item) dialog.current?.close()
  }, [item])
  const archive = async () => {
    if (!item) return
    setBusy(true); setError('')
    try { await api.archiveLibrarySource(item.identity_id); onArchived(item.identity_id); dialog.current?.close() }
    catch { setError('Source could not be archived. Please try again.') }
    finally { setBusy(false) }
  }
  return <dialog className="vi-remove-dialog" ref={dialog} aria-labelledby="vi-archive-title" onClose={onClose} onCancel={event => { if (busy) event.preventDefault() }}>
    <h2 id="vi-archive-title" className="pc-section-title">Archive this source?</h2>
    {item && <p className="pc-body">{displayTitle(item)}</p>}
    <p className="pc-body">It will be hidden from your active Library. Analysis, media, learning data, and linked work will remain unchanged.</p>
    {error && <p className="vi-analysis-error" role="alert">{error}</p>}
    <div className="vi-removal-actions"><button className="pc-button" autoFocus disabled={busy} onClick={() => dialog.current?.close()}>Cancel</button><button className="pc-button pc-button--primary" disabled={busy} onClick={() => void archive()}>{busy ? 'Archiving…' : 'Archive'}</button></div>
  </dialog>
}
