import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { LibraryItem, SourceRemovalCheck } from '../types'
import { displayTitle } from './VideoIntelligenceLibrary'
import { removalEligibility } from './librarySelection'

type Props = { items: LibraryItem[]; action: 'archive' | 'remove'; onClose: () => void; onChanged: (identityId: string, action: 'archive' | 'remove') => void }

export default function VideoIntelligenceBulkActions({ items, action, onClose, onChanged }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [checks, setChecks] = useState<Record<string, SourceRemovalCheck | null>>({})
  const [loading, setLoading] = useState(action === 'remove')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => {
    dialog.current?.showModal()
    if (action !== 'remove') return
    let active = true
    Promise.all(items.map(async item => {
      try { return [item.identity_id, await api.librarySourceRemovalCheck(item.identity_id)] as const }
      catch { return [item.identity_id, null] as const }
    })).then(results => { if (active) { setChecks(Object.fromEntries(results)); setLoading(false) } })
    return () => { active = false }
  }, [items, action])
  const eligible = items.filter(item => removalEligibility(checks[item.identity_id] || null).removable)
  const execute = async (operation: 'archive' | 'remove') => {
    const targets = operation === 'remove' ? eligible : items
    setBusy(true); setError('')
    const failed: string[] = []
    for (const item of targets) {
      try {
        // Each remove request rechecks dependencies under the existing backend lock.
        if (operation === 'archive') await api.archiveLibrarySource(item.identity_id)
        else await api.removeLibrarySource(item.identity_id)
        onChanged(item.identity_id, operation)
      } catch { failed.push(displayTitle(item)) }
    }
    setBusy(false)
    if (failed.length) setError(`${failed.length} source${failed.length === 1 ? '' : 's'} could not be ${operation === 'remove' ? 'removed; relationships may have changed' : 'archived'}. Successful changes were saved. Close and check the remaining sources again.`)
    else onClose()
  }
  return <dialog ref={dialog} className="vi-remove-dialog vi-bulk-dialog" aria-labelledby="vi-bulk-title" onClose={onClose} onCancel={event => { if (busy) event.preventDefault() }}>
    <h2 id="vi-bulk-title" className="pc-section-title">{action === 'archive' ? `Archive ${items.length} selected sources?` : `${items.length} sources selected`}</h2>
    {action === 'archive' ? <p className="pc-body">Sources will be hidden from your active Library. Media, analysis, learning data, and linked work remain unchanged. You can restore them later.</p>
      : loading ? <p className="pc-body" role="status">Checking source relationships…</p> : <>
        <p className="pc-body">{eligible.length} can be permanently removed · {items.length - eligible.length} protected or unresolved</p>
        <ul className="vi-bulk-checks">{items.map(item => <li key={item.identity_id}><strong>{displayTitle(item)}</strong><span>{removalEligibility(checks[item.identity_id] || null).labels.join(' · ')}</span></li>)}</ul>
        <p className="pc-meta">Only eligible metadata records can be removed. Protected sources and possible duplicate counterparts will not be deleted.</p>
      </>}
    {error && <p className="vi-analysis-error" role="alert">{error}</p>}
    <div className="vi-removal-actions"><button className="pc-button" autoFocus disabled={busy} onClick={onClose}>Cancel</button>
      {action === 'remove' && <button className="pc-button vi-remove-confirm" disabled={loading || busy || !eligible.length || !!error} onClick={() => void execute('remove')}>Remove {eligible.length} eligible</button>}
      <button className="pc-button" disabled={busy || !!error} onClick={() => void execute('archive')}>{busy ? 'Saving…' : action === 'archive' ? 'Archive' : 'Archive all'}</button>
    </div>
  </dialog>
}
