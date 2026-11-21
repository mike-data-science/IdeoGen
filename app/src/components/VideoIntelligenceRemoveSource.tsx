import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { LibraryItem, SourceRemovalCheck } from '../types'
import { displayTitle } from './VideoIntelligenceLibrary'

export default function VideoIntelligenceRemoveSource({ item, onClose, onRemoved }: { item: LibraryItem | null; onClose: () => void; onRemoved: (identityId: string) => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [check, setCheck] = useState<SourceRemovalCheck | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let active = true
    setCheck(null); setError('')
    if (!item) { dialog.current?.close(); return }
    dialog.current?.showModal()
    api.librarySourceRemovalCheck(item.identity_id).then(result => { if (active) setCheck(result) })
      .catch(() => { if (active) setError('Source relationships could not be checked. Removal is unavailable.') })
    return () => { active = false }
  }, [item])
  const remove = async () => {
    if (!item || !check?.removable) return
    setBusy(true); setError('')
    try { await api.removeLibrarySource(item.identity_id); onRemoved(item.identity_id); dialog.current?.close() }
    catch { setError('Source could not be removed. Its relationships may have changed. Close and check again.') }
    finally { setBusy(false) }
  }
  return <dialog className="vi-remove-dialog" ref={dialog} aria-labelledby="vi-remove-title" onClose={onClose} onCancel={event => { if (busy) event.preventDefault() }}>
    <h2 id="vi-remove-title" className="pc-section-title">{check && !check.removable ? 'This source is protected' : 'Remove this source from your Library?'}</h2>
    {item && <p className="pc-body">{displayTitle(item)}</p>}
    {!check && !error && <p className="pc-meta" role="status">Checking source relationships…</p>}
    {check?.relationships.length ? <><p className="pc-body">This source has:</p><ul>{check.relationships.map(row => <li key={row.kind}>{row.count} {row.label}</li>)}</ul></> : null}
    {check?.local_media.map(row => <p className="vi-removal-media pc-meta" key={row.path}>{row.path}{row.size_bytes != null && ` · ${(row.size_bytes / 1048576).toFixed(1)} MB`}</p>)}
    {check?.reasons.map(reason => <p className="pc-body" key={reason}>{reason}</p>)}
    {check?.removable && <p className="pc-meta">Only this metadata record will be removed. Possible duplicate sources remain separate.</p>}
    {error && <p className="vi-analysis-error" role="alert">{error}</p>}
    <div className="vi-removal-actions"><button className="pc-button" autoFocus disabled={busy} onClick={() => dialog.current?.close()}>Cancel</button>{check?.removable && <button className="pc-button vi-remove-confirm" disabled={busy} onClick={() => void remove()}>{busy ? 'Removing…' : 'Remove source'}</button>}</div>
  </dialog>
}
