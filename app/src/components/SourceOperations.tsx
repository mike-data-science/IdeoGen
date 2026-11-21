import { useEffect, useRef, useState } from 'react'
import { MediaPoster, WorkspaceIcon } from './CollectionMedia'
import { active, label, platformName, timecode } from './collectionWorkspace'
import { sourceCounts, sourceFilters, sourceGroup, sourceList, sourceStatusLabel } from './sourceOperations'
import type { SourceDetail, SourceFilter, SourceOperation, SourceSnapshot } from './sourceOperations'
import './SourceOperations.css'

export default function SourceOperations({ cid, snapshot, error, onRefresh, selectedId, onOpen, onClose }: { cid: string; snapshot: SourceSnapshot | null; error: string; onRefresh: () => void; selectedId: string | null; onOpen: (item: SourceOperation) => void; onClose: () => void }) {
  const [filter, setFilter] = useState<SourceFilter>('All'), [platform, setPlatform] = useState(''), [sort, setSort] = useState('activity')
  const [detail, setDetail] = useState<SourceDetail | null>(null), [detailError, setDetailError] = useState('')
  const cache = useRef(new Map<string, SourceDetail>()), dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    if (!selectedId) { dialog.current?.close(); setDetail(null); return }
    if (!dialog.current?.open) dialog.current?.showModal()
    const key = cid + '/' + selectedId; const cached = cache.current.get(key)
    setDetailError(''); setDetail(cached || null)
    if (cached) return
    let live = true; const controller = new AbortController()
    fetch(`/api/video-intelligence/collections/${cid}/sources/operations/${encodeURIComponent(selectedId)}`, { signal: controller.signal }).then(async response => {
      if (!response.ok) throw Error('Source detail is temporarily unavailable.')
      const value: SourceDetail = await response.json(); cache.current.set(key, value); if (live) setDetail(value)
    }).catch(e => { if (live) setDetailError(String(e)) })
    return () => { live = false; controller.abort() }
  }, [cid, selectedId])
  const all = snapshot?.items || [], platformItems = all.filter(item => !platform || item.platform === platform)
  const counts = sourceCounts(platformItems), shown = sourceList(platformItems, filter, sort)
  const processing = sourceList(platformItems.filter(item => ['Processing', 'Downloading'].includes(sourceGroup(item.primary_state))), 'All', 'activity').slice(0, 3)
  const selected = all.find(item => item.item_id === selectedId) || detail?.item
  return <section className="sop-workspace" aria-label="Full source operations">
    <header className="sop-heading"><div><p className="pc-eyebrow">Source catalog</p><h2>{snapshot ? snapshot.total : '…'} Full sources</h2><p>From discovery to ready for matching.</p></div><button className="pc-button" onClick={onRefresh}>Refresh status</button></header>
    <nav className="sop-summary" aria-label="Filter source status">{sourceFilters.map(name => <button key={name} className={filter === name ? 'is-selected' : ''} aria-pressed={filter === name} onClick={() => setFilter(name)}><strong>{counts[name]}</strong><span>{name === 'All' ? 'All sources' : name}</span></button>)}</nav>
    {error && <p className="sop-error" role="alert">{error} <button onClick={onRefresh}>Try again</button></p>}
    {!!processing.length && <section className="sop-activity" aria-label="Current source activity" aria-live="polite"><h3>Currently processing</h3><div>{processing.map(item => <button key={item.item_id} onClick={() => onOpen(item)}><MediaPoster item={item} compact /><span><strong>{item.title}</strong><small>{item.reason}{item.progress != null && ` · ${Math.round(item.progress * 100)}%`}</small></span><i className={'sop-live state-' + item.primary_state} aria-hidden="true" /></button>)}</div></section>}
    <div className="sop-toolbar"><p>{shown.length} {filter === 'All' ? 'sources' : filter.toLowerCase()} · {snapshot ? 'Updated ' + new Date(snapshot.as_of).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'Loading status'}</p><div><label>Platform<select value={platform} onChange={event => setPlatform(event.target.value)}><option value="">All platforms</option>{Array.from(new Set(all.map(item => item.platform).filter(Boolean))).map(name => <option key={name} value={name}>{platformName(name)}</option>)}</select></label><label>Sort<select value={sort} onChange={event => setSort(event.target.value)}><option value="activity">Active work first</option><option value="recent">Recently updated</option><option value="duration">Source duration</option><option value="title">Title</option></select></label></div></div>
    {!snapshot && !error ? <p role="status">Loading source operations…</p> : !shown.length ? <div className="sop-empty">No sources in this filter. <button className="vic-text-button" onClick={() => { setFilter('All'); setPlatform('') }}>Show all sources</button></div> : <div className="sop-grid">{shown.map(item => <SourceCard key={item.item_id} item={item} onOpen={() => onOpen(item)} activeRun={active(snapshot?.collection_status)} />)}</div>}
    <dialog ref={dialog} className="sop-drawer" aria-labelledby="sop-detail-title" onCancel={event => { event.preventDefault(); onClose() }}>
      <header><div><p className="pc-eyebrow">Source operations</p><h2 id="sop-detail-title">Source status</h2></div><button className="pc-button" onClick={onClose} aria-label="Close detail">Close</button></header>
      {selected && <><MediaPoster item={selected} /><h3>{selected.title}</h3><StatusPill item={selected} /><p className="sop-detail-reason">{selected.reason}</p><dl className="sop-checklist">{Object.entries(selected.modality_stages).map(([name, state]) => <div key={name}><dt>{label(name)}</dt><dd className={state === 'COMPLETE' ? 'is-complete' : ''}>{label(state)}</dd></div>)}</dl>
        <dl className="sop-detail-meta"><div><dt>Current task</dt><dd>{selected.current_task}</dd></div><div><dt>Last updated</dt><dd>{selected.updated_at ? new Date(selected.updated_at).toLocaleString() : 'Unknown'}</dd></div><div><dt>Acquisition</dt><dd>{selected.worker_name || (selected.acquisition_mode === 'local_worker' ? 'Laptop worker' : selected.acquisition_mode === 'cloud' ? 'Cloud' : 'Not recorded')}</dd></div></dl>
        {selected.source_identity_id ? <a className="pc-button pc-button--primary sop-workspace-link" href={'#video-intelligence/source/' + encodeURIComponent(selected.source_identity_id)}>Open Source Workspace <WorkspaceIcon type="arrow" /></a> : <p>Source Workspace becomes available when this source is registered.</p>}
        {selected.primary_state === 'FAILED' && <p className="sop-retry-note">Retry is managed through the collection controls after the active run finishes.</p>}
      </>}
      {detailError ? <p role="alert">{detailError}</p> : !detail && selectedId ? <p role="status">Loading operational detail…</p> : detail && <details className="sop-technical"><summary>Technical details</summary><dl>{Object.entries(detail.technical).filter(([key]) => !['artifact_refs', 'error'].includes(key)).map(([key, value]) => <div key={key}><dt>{label(key)}</dt><dd>{String(value || 'Not recorded')}</dd></div>)}</dl>{detail.technical.error && <p>{detail.technical.error.code}: {detail.technical.error.message}</p>}<ul>{Object.entries(detail.technical.artifact_refs || {}).map(([key, value]) => <li key={key}>{label(key)} · <code>{value.sha256}</code></li>)}</ul></details>}
    </dialog>
  </section>
}
function StatusPill({ item }: { item: SourceOperation }) { return <span className={'sop-status state-' + item.primary_state}><i aria-hidden="true">{sourceGroup(item.primary_state) === 'Ready' ? '✓' : sourceGroup(item.primary_state) === 'Failed' ? '!' : '●'}</i>{sourceStatusLabel(item.primary_state)}</span> }
function SourceCard({ item, onOpen, activeRun }: { item: SourceOperation; onOpen: () => void; activeRun: boolean }) {
  return <article className={'sop-card state-' + item.primary_state} data-source-id={item.item_id} data-status={item.primary_state}>
    <button className="sop-card-open" onClick={onOpen} aria-label={'Inspect source: ' + item.title}><div className="sop-card-poster"><MediaPoster item={item} /><span className="sop-platform">{platformName(item.platform)}</span><StatusPill item={item} /></div><div className="sop-card-title"><h3>{item.title || 'Untitled source'}</h3><small>{timecode(item.duration_s)} · Full source</small></div></button>
    <div className={'sop-card-reason ' + (sourceGroup(item.primary_state) === 'Ready' ? 'is-ready' : '')}>{sourceGroup(item.primary_state) === 'Ready' && <span aria-hidden="true">✓ </span>}{item.reason}{item.primary_state === 'DOWNLOADING' && item.progress != null && <strong>{Math.round(item.progress * 100)}%</strong>}</div>
    {item.primary_state === 'DOWNLOADING' && <div className="sop-transfer"><progress aria-label={item.reason} value={item.progress ?? undefined} max={1} /><small>{item.progress == null ? 'Progress not reported' : 'Reported by laptop worker'}</small></div>}
    {item.flags.integrity_issue && item.primary_state !== 'FAILED' && <small className="sop-integrity">Integrity check needs attention</small>}
    <ol className="sop-pipeline" aria-label="Source pipeline">{Object.entries(item.stages).map(([name, value]) => <li key={name} className={'stage-' + value.state} title={label(name) + ': ' + label(value.state)}><i aria-hidden="true">{value.state === 'COMPLETE' ? '✓' : value.state === 'FAILED' ? '!' : value.state === 'RUNNING' ? '●' : '○'}</i><span>{name === 'analysis' ? 'Analysis' : label(name)}</span><span className="sop-sr-only">{label(value.state)}</span></li>)}</ol>
    {item.primary_state === 'FAILED' && <div className="sop-card-actions"><button className="pc-button" disabled={activeRun} title={activeRun ? 'Retry is unavailable while this collection is active' : 'Inspect retry guidance'} onClick={onOpen}>Retry</button><button className="vic-text-button" onClick={onOpen}>View details</button></div>}
  </article>
}
