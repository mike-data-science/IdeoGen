import { redesignedUI } from '../design-system/redesign'
import { sourceStatusLabel } from './sourceAnalysisStatus'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { LibraryAnalysisStatus, LibraryItem } from '../types'
import VideoIntelligenceAddSource from './VideoIntelligenceAddSource'
import VideoIntelligenceRemoveSource from './VideoIntelligenceRemoveSource'
import VideoIntelligenceArchiveSource from './VideoIntelligenceArchiveSource'
import { visibleInLibrary, libraryActions } from './libraryVisibility'
import type { VisibilityFilter } from './libraryVisibility'
import { toggleSourceSelection } from './librarySelection'
import VideoIntelligenceBulkActions from './VideoIntelligenceBulkActions'
import './VideoIntelligenceLibrary.css'

type Props = {
  onOpenSource: (identityId: string) => void
  onOpenAnalysis: (identityId: string) => void
  initialIdentityId?: string | null
  onOpenLearning: (sourceId: string) => void
  onOpenCreator: (creatorId: number) => void
  onOpenProject: (jobId: string) => void
}
type AnalysisFilter = 'all' | 'analyzed' | 'partial' | 'not_analyzed'
type Sort = 'recently_analyzed' | 'recently_added' | 'title' | 'duration'

export const duration = (seconds: number | null) => {
  if (seconds == null || !Number.isFinite(seconds)) return 'Duration unknown'
  const total = Math.round(seconds)
  const h = Math.floor(total / 3600)
  const m = Math.floor(total % 3600 / 60)
  const s = String(total % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`
}
export const platformName = (name: string | null) => name === 'youtube' ? 'YouTube' : name === 'tiktok' ? 'TikTok' : name ? name.charAt(0).toUpperCase() + name.slice(1) : 'Local source'
export const displayTitle = (item: LibraryItem) => item.source_title && item.source_title !== item.platform_media_id && item.source_title !== item.normalized_url && item.source_title !== item.identity_id && !/^[a-f0-9]{64}$/i.test(item.source_title)
  ? item.source_title : `Untitled ${item.platform ? platformName(item.platform) + ' ' : ''}video`
const analysisState = (item: LibraryItem): Exclude<AnalysisFilter, 'all'> =>
  item.source_analysis_status?.analysis_state === 'complete' ? 'analyzed'
    : item.source_analysis_status?.analysis_state === 'partial' ? 'partial'
    : !item.source_analysis_status && item.source_analysis_available && item.analyzer_job_ids.length > 0 ? 'analyzed'
    : item.source_analysis_available || item.transcript_available ? 'partial' : 'not_analyzed'
export { sourceStatusLabel } from './sourceAnalysisStatus'
export const analysisLabel = (item: LibraryItem) => item.source_analysis_status ? sourceStatusLabel(item.source_analysis_status) : ({
  analyzed: 'Analyzed', partial: 'Evidence available', not_analyzed: 'Not analyzed',
})[analysisState(item)]
export const safeWebUrl = (value: string | null) => {
  if (!value) return null
  try { return ['http:', 'https:'].includes(new URL(value).protocol) ? value : null } catch { return null }
}
export const mediaLabel = (item: LibraryItem) => item.local_available ? 'Media available'
  : item.durable_available ? 'Stored remotely' : 'Metadata only'
const ownRefs = (item: LibraryItem) => new Set([
  ...item.analyzer_job_ids.map(id => `analyzer_job:${id}`),
  ...item.dataset_source_ids.map(id => `dataset_source:${id}`),
  ...item.creator_catalog_ids.map(id => `creator_video:${id}`),
  ...item.library_source_ids.map(id => `library_source:${id}`),
])
export const counterpart = (item: LibraryItem, link: LibraryItem['match_evidence'][number], items: LibraryItem[]) => {
  const mine = ownRefs(item)
  const other = mine.has(link.left) ? link.right : link.left
  return items.find(candidate => candidate.identity_id !== item.identity_id && ownRefs(candidate).has(other))
}

function Icon({ name, size = 18 }: { name: 'search' | 'grid' | 'list' | 'play' | 'close' | 'arrow' | 'video'; size?: number }) {
  const paths = {
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 5 5" /></>,
    grid: <><rect x="3" y="3" width="7" height="7" rx="1" /><rect x="14" y="3" width="7" height="7" rx="1" /><rect x="3" y="14" width="7" height="7" rx="1" /><rect x="14" y="14" width="7" height="7" rx="1" /></>,
    list: <><path d="M8 5h13M8 12h13M8 19h13" /><path d="M3 5h1M3 12h1M3 19h1" /></>,
    play: <path d="m9 6 9 6-9 6z" />,
    close: <path d="M5 5 19 19M19 5 5 19" />,
    arrow: <path d="M5 12h14m-6-6 6 6-6 6" />,
    video: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m10 9 5 3-5 3z" /></>,
  }
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}

export function Poster({ item, detail = false }: { item: LibraryItem; detail?: boolean }) {
  const [failed, setFailed] = useState<Set<string>>(new Set())
  const datasetThumbnail = item.local_available && item.dataset_source_ids.length && item.media_sha256
    ? `/api/dataset/media/${item.media_sha256}/thumbnail` : null
  const matchingJob = redesignedUI ? item.source_job_ids?.[0] : undefined
  const source = [item.thumbnail_url, datasetThumbnail, matchingJob ? `/api/jobs/${encodeURIComponent(matchingJob)}/thumbnail` : null]
    .find(value => value && !failed.has(value))
  return <div className={`vi-poster${detail ? ' vi-poster-detail' : ''}`}>
    {source
      ? <img src={source} alt="" loading="lazy" onError={() => setFailed(previous => new Set([...previous, source]))} />
      : <div className="vi-poster-empty"><Icon name="video" size={30} /><span>Preview unavailable</span></div>}
    {!detail && <span className="vi-duration">{duration(item.duration_s)}</span>}
  </div>
}

export const evidenceStateLabel = (analysis: LibraryAnalysisStatus | null, field: 'transcript' | 'story' | 'visual' | 'audio') => {
  const state = analysis?.evidence_states?.[field] || 'unknown'
  return { available: 'Available', not_yet: 'Not yet', analyzing: 'Analyzing', failed: 'Failed', unknown: 'Unknown' }[state]
}

function EvidenceRow({ label, state }: { label: string; state: string }) {
  return <div className="vi-evidence-row"><span>{label}</span><strong className={state === 'Available' ? 'is-available' : ''}>{state}</strong></div>
}

export function SourceActions({ item, onOpen, onAnalyze, onArchive, onRestore, onRemove, busy }: { item: LibraryItem; onOpen: () => void; onAnalyze: () => void; onArchive: () => void; onRestore: () => void; onRemove: () => void; busy: boolean }) {
  const menu = useRef<HTMLDetailsElement>(null)
  const [removable, setRemovable] = useState(false)
  const [opened, setOpened] = useState(false)
  useEffect(() => {
    let active = true
    setRemovable(false)
    if (opened && item.visibility_state !== 'archived') api.librarySourceRemovalCheck(item.identity_id)
      .then(result => { if (active) setRemovable(result.removable) }).catch(() => {})
    return () => { active = false }
  }, [opened, item.identity_id, item.visibility_state])
  const handlers: Record<string, () => void> = { Open: onOpen, Analyze: onAnalyze, Archive: onArchive, 'Restore to Library': onRestore, 'Remove from Library': onRemove }
  const act = (action: () => void) => { if (menu.current) menu.current.open = false; action() }
  return <details className="vi-source-actions" ref={menu} onToggle={event => setOpened(event.currentTarget.open)} onKeyDown={event => { if (event.key === 'Escape' && menu.current) { menu.current.open = false; menu.current.querySelector('summary')?.focus() } }}><summary aria-label={`Source actions for ${displayTitle(item)}`}>•••</summary><div>{libraryActions(item.visibility_state, removable).map(label => <button key={label} disabled={busy || label === 'Analyze' && !item.local_available && !item.transcript_available && !item.source_analysis_available} className={label === 'Remove from Library' ? 'vi-remove-action' : ''} onClick={() => act(handlers[label])}>{label}</button>)}</div></details>
}

export default function VideoIntelligenceLibrary({ onOpenSource, onOpenAnalysis, onOpenLearning, onOpenCreator, onOpenProject, initialIdentityId }: Props) {
  const [items, setItems] = useState<LibraryItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [search, setSearch] = useState('')
  const [platform, setPlatform] = useState('all')
  const [creator, setCreator] = useState('all')
  const [status, setStatus] = useState<AnalysisFilter>('all')
  const [learning, setLearning] = useState('all')
  const [media, setMedia] = useState('all')
  const [longOnly, setLongOnly] = useState(false)
  const [sort, setSort] = useState<Sort>('recently_added')
  const [layout, setLayout] = useState<'grid' | 'list'>('grid')
  const [limit, setLimit] = useState(12)
  const [selectedId, setSelectedId] = useState<string | null>(initialIdentityId || null)
  const [visibility, setVisibility] = useState<VisibilityFilter>('active')
  const [archiving, setArchiving] = useState<LibraryItem | null>(null)
  const [visibilityBusy, setVisibilityBusy] = useState(false)
  const [visibilityError, setVisibilityError] = useState('')
  const [removing, setRemoving] = useState<LibraryItem | null>(null)
  const [selecting, setSelecting] = useState(false)
  const [selected, setSelected] = useState<Set<string>>(new Set())
  const [bulkAction, setBulkAction] = useState<'archive' | 'remove' | null>(null)
  const selectedItems = useMemo(() => items.filter(item => selected.has(item.identity_id)), [items, selected])
  const bulkItems = useRef<LibraryItem[]>([])
  const beginBulk = (action: 'archive' | 'remove') => { bulkItems.current = selectedItems; setBulkAction(action) }
  const [adding, setAdding] = useState(false)
  const [detail, setDetail] = useState<LibraryItem | null>(null)
  const [detailError, setDetailError] = useState('')
  const [analysis, setAnalysis] = useState<LibraryAnalysisStatus | null>(null)
  const [analysisBusy, setAnalysisBusy] = useState(false)
  const [analysisError, setAnalysisError] = useState('')
  const dialogRef = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    let active = true
    setLoading(true); setError('')
    api.videoIntelligenceLibrary('all').then(response => { if (active) setItems(response.items) })
      .catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Library could not load') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [retry])
  useEffect(() => {
    const dialog = dialogRef.current
    if (selectedId && dialog && !dialog.open) dialog.showModal()
    if (!selectedId && dialog?.open) dialog.close()
  }, [selectedId])
  useEffect(() => {
    if (!selectedId) { setDetail(null); return }
    let active = true
    setDetail(null); setDetailError('')
    api.videoIntelligenceItem(selectedId).then(item => { if (active) setDetail(item) })
      .catch(cause => { if (active) setDetailError(cause instanceof Error ? cause.message : 'Source details could not load') })
    return () => { active = false }
  }, [selectedId])
  useEffect(() => {
    setAnalysis(null); setAnalysisError('')
    if (!selectedId) return
    let active = true
    api.libraryAnalysisStatus(selectedId).then(result => { if (active) setAnalysis(result) })
      .catch(() => { if (active) setAnalysisError('Analysis status could not load.') })
    return () => { active = false }
  }, [selectedId])
  useEffect(() => {
    if (!selectedId || !analysis || !['queued', 'running'].includes(analysis.status)) return
    let active = true
    const timer = window.setInterval(() => {
      api.libraryAnalysisStatus(selectedId).then(result => {
        if (!active) return
        setAnalysis(result)
        if (result.status === 'completed' || result.status === 'failed') {
          setRetry(value => value + 1)
          api.videoIntelligenceItem(selectedId).then(item => { if (active) setDetail(item) }).catch(() => {})
        }
      }).catch(() => { if (active) setAnalysisError('Analysis status could not load. Reopen this source to retry.') })
    }, 1800)
    return () => { active = false; window.clearInterval(timer) }
  }, [selectedId, analysis?.status])
  useEffect(() => { setLimit(12) }, [search, platform, creator, status, learning, media, longOnly, sort, visibility])

  const platforms = useMemo(() => [...new Set(items.map(item => item.platform).filter((name): name is string => !!name))].sort(), [items])
  const creators = useMemo(() => [...new Set(items.map(item => item.creator).filter((name): name is string => !!name))].sort(), [items])
  const visible = useMemo(() => {
    const needle = search.trim().toLocaleLowerCase()
    return items.filter(item =>
      visibleInLibrary(item, visibility) &&
      (!needle || [item.source_title, item.creator, item.platform].some(value => value?.toLocaleLowerCase().includes(needle))) &&
      (platform === 'all' || item.platform === platform) &&
      (creator === 'all' || item.creator === creator) &&
      (status === 'all' || analysisState(item) === status) &&
      (learning === 'all' || (item.dataset_source_ids.length > 0) === (learning === 'yes')) &&
      (media === 'all' || item.metadata_only === (media === 'no')) &&
      (!longOnly || item.long_form)
    ).sort((a, b) => {
      const byTitle = displayTitle(a).localeCompare(displayTitle(b)) || a.identity_id.localeCompare(b.identity_id)
      if (sort === 'title') return byTitle
      const aValue = sort === 'duration' ? a.duration_s : sort === 'recently_analyzed' ? a.analysis_updated_at : a.newest_at
      const bValue = sort === 'duration' ? b.duration_s : sort === 'recently_analyzed' ? b.analysis_updated_at : b.newest_at
      return (bValue ?? -1) - (aValue ?? -1) || byTitle
    })
  }, [items, search, platform, creator, status, learning, media, longOnly, sort, visibility])
  const visibilityItems = items.filter(item => visibleInLibrary(item, visibility))
  const hasFilters = !!search || platform !== 'all' || creator !== 'all' || status !== 'all' || learning !== 'all' || media !== 'all' || longOnly
  const clearFilters = () => { setSearch(''); setPlatform('all'); setCreator('all'); setStatus('all'); setLearning('all'); setMedia('all'); setLongOnly(false) }
  const activeDetail = detail?.identity_id === selectedId ? detail : null
  const detailUrl = safeWebUrl(activeDetail?.normalized_url ?? null)
  const creatorSourceId = activeDetail?.creator_catalog_metadata.find(row => row.creator_source_id != null)?.creator_source_id
  const startAnalysis = async (identityId = selectedId) => {
    if (!identityId) return
    setAnalysisBusy(true); setAnalysisError('')
    try {
      const result = await api.analyzeLibrarySource(identityId)
      setAnalysis(result)
      setRetry(value => value + 1)
      setDetail(await api.videoIntelligenceItem(identityId))
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : 'Analysis could not start.'
      try { setAnalysisError(JSON.parse(message).detail || message) } catch { setAnalysisError(message) }
    } finally { setAnalysisBusy(false) }
  }

  const updateVisibility = (identityId: string, state: 'active' | 'archived') => {
    setItems(previous => previous.map(item => item.identity_id === identityId ? { ...item, visibility_state: state } : item))
    setDetail(previous => previous?.identity_id === identityId ? { ...previous, visibility_state: state } : previous)
  }
  const restoreSource = async (identityId: string) => {
    setVisibilityBusy(true); setVisibilityError('')
    try { await api.restoreLibrarySource(identityId); updateVisibility(identityId, 'active') }
    catch { setVisibilityError('Source could not be restored. Please try again.') }
    finally { setVisibilityBusy(false) }
  }

  return <section className="vi-library" aria-labelledby="vi-title">
    <div className="vi-heading"><div><p className="vi-eyebrow">VIDEO INTELLIGENCE <span>/</span> LIBRARY</p><h1 id="vi-title">Your source library</h1><p className="vi-subtitle">All analyzed and collected video sources in one place.</p></div><button className="vi-add" onClick={() => setAdding(true)}>+ Add source</button></div>
    {!loading && !error && <div className="vi-summary" aria-live="polite"><strong>{visibilityItems.length} sources</strong><small>{items.length} total · {items.filter(item => item.visibility_state === 'archived').length} archived</small><span>{visibilityItems.filter(item => item.source_analysis_available).length} analyzed</span><span>{visibilityItems.filter(item => item.dataset_source_ids.length).length} in learning</span><span>{visibilityItems.filter(item => item.long_form).length} long-form</span>{items.some(item => item.identity_state === 'probable') && <small>{items.filter(item => item.identity_state === 'probable').length} possible matches</small>}</div>}

    {visibilityError && <p className="vi-analysis-error" role="alert">{visibilityError}</p>}
    <div className="vi-toolbar"><label className="vi-search"><Icon name="search" /><span className="vi-sr-only">Search sources</span><input value={search} onChange={event => setSearch(event.target.value)} placeholder="Search videos, creators, platforms" type="search" /></label><div className="vi-filter-row"><label><span className="vi-sr-only">Library visibility</span><select aria-label="Library visibility" value={visibility} onChange={event => setVisibility(event.target.value as VisibilityFilter)}><option value="active">Active</option><option value="archived">Archived</option><option value="all">All</option></select></label>
      <label><span className="vi-sr-only">Platform</span><select aria-label="Platform" value={platform} onChange={event => setPlatform(event.target.value)}><option value="all">All platforms</option>{platforms.map(name => <option value={name} key={name}>{platformName(name)}</option>)}</select></label>
      <label><span className="vi-sr-only">Analysis status</span><select aria-label="Analysis status" value={status} onChange={event => setStatus(event.target.value as AnalysisFilter)}><option value="all">All analysis</option><option value="analyzed">Analyzed</option><option value="partial">Evidence available</option><option value="not_analyzed">Not analyzed</option></select></label>
      {creators.length > 0 && <label><span className="vi-sr-only">Creator</span><select aria-label="Creator" value={creator} onChange={event => setCreator(event.target.value)}><option value="all">All creators</option>{creators.map(name => <option value={name} key={name}>{name}</option>)}</select></label>}
      <label><span className="vi-sr-only">Learning</span><select aria-label="Learning" value={learning} onChange={event => setLearning(event.target.value)}><option value="all">All learning</option><option value="yes">In learning</option><option value="no">Not in learning</option></select></label>
      <label><span className="vi-sr-only">Media availability</span><select aria-label="Media availability" value={media} onChange={event => setMedia(event.target.value)}><option value="all">All media</option><option value="yes">Media available</option><option value="no">Metadata only</option></select></label>
      <label className="vi-check"><input type="checkbox" checked={longOnly} onChange={event => setLongOnly(event.target.checked)} />Long-form</label>
    </div></div>

    <div className="vi-results-head"><div><h2>Sources</h2><span aria-live="polite">{loading ? 'Loading…' : `${visible.length} shown${hasFilters ? ' with filters' : ''}`}</span>{hasFilters && <button className="vi-clear" onClick={clearFilters}>Clear filters</button>}</div><div className="vi-display-controls"><button className="pc-button" aria-pressed={selecting} onClick={() => { setSelecting(value => !value); setSelected(new Set()) }}>{selecting ? 'Done selecting' : 'Select'}</button><label><span className="vi-sr-only">Sort sources</span><select aria-label="Sort sources" value={sort} onChange={event => setSort(event.target.value as Sort)}><option value="recently_added">Recently added</option><option value="recently_analyzed">Recently analyzed</option><option value="title">Title</option><option value="duration">Duration</option></select></label><div className="vi-layout-toggle" role="group" aria-label="Library layout"><button title="Grid view" aria-label="Grid view" aria-pressed={layout === 'grid'} className={layout === 'grid' ? 'active' : ''} onClick={() => setLayout('grid')}><Icon name="grid" /></button><button title="Compact list view" aria-label="Compact list view" aria-pressed={layout === 'list'} className={layout === 'list' ? 'active' : ''} onClick={() => setLayout('list')}><Icon name="list" /></button></div></div></div>
    {selecting && <div className="vi-selection-toolbar pc-surface" aria-label="Selected source actions"><strong role="status">{selectedItems.length} selected</strong><button className="pc-button" disabled={!selectedItems.length} onClick={() => beginBulk('archive')}>Archive</button><button className="pc-button" disabled={!selectedItems.length} onClick={() => beginBulk('remove')}>Remove eligible</button><button className="pc-button" disabled={!selectedItems.length} onClick={() => setSelected(new Set())}>Clear</button></div>}
    {loading && <div className="vi-message" role="status">Loading source library…</div>}
    {error && (() => {
      let msg = error
      try {
        const parsed = JSON.parse(error)
        if (parsed.detail) msg = parsed.detail
      } catch {}
      const isSourceIndex = /source identity index is unavailable/i.test(msg)
      return (
        <div
          role="alert"
          style={{
            padding: '40px 24px',
            margin: '24px 0',
            background: 'linear-gradient(180deg, #151515, #0d0d0d)',
            border: '1px solid #282828',
            borderRadius: '24px',
            boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.06), inset 0 -1px 0 rgba(0, 0, 0, 0.4), 0 8px 24px rgba(0, 0, 0, 0.24)',
            textAlign: 'center',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: '14px'
          }}
        >
          <span style={{ fontSize: '32px' }}>◈</span>
          <h2 style={{ fontSize: '20px', fontWeight: 750, color: '#EDEDED', margin: 0 }}>
            {isSourceIndex ? 'Source Index Unavailable' : 'Library could not load'}
          </h2>
          <p style={{ fontSize: '14px', color: '#8E8E93', maxWidth: '480px', lineHeight: 1.5, margin: 0 }}>
            {isSourceIndex
              ? 'The source identity index has not been built yet. The backend requires building the source identity index before library records can be resolved.'
              : msg}
          </p>
          <button
            type="button"
            onClick={() => setRetry(value => value + 1)}
            style={{
              marginTop: '6px',
              height: '44px',
              padding: '0 24px',
              background: '#FFFFFF',
              color: '#000000',
              fontWeight: 700,
              fontSize: '13.5px',
              borderRadius: '9999px',
              border: '1px solid #E4E4E7',
              borderBottom: '2px solid #A1A1AA',
              cursor: 'pointer'
            }}
          >
            Retry connection
          </button>
        </div>
      )
    })()}
    {!loading && !error && visible.length === 0 && <div className="vi-message"><h2>{visibility === 'archived' && !visibilityItems.length ? 'No archived sources' : items.length ? 'No sources match these filters' : 'Your library is ready for sources'}</h2><p>{visibility === 'archived' && !visibilityItems.length ? 'Archived sources will appear here. You can restore them at any time.' : items.length ? 'Try another search or change Library visibility.' : 'Add a video link or file to begin.'}</p><button onClick={items.length ? () => { clearFilters(); setVisibility('active') } : () => setAdding(true)}>{items.length ? 'Show active sources' : 'Add source'}</button></div>}
    {!loading && !error && visible.length > 0 && <><div className={`vi-items vi-${layout}`}>{visible.slice(0, limit).map(item => <div className={`vi-item${selected.has(item.identity_id) ? ' is-selected' : ''}`} key={item.identity_id} data-source-id={item.identity_id}>{selecting && <label className="vi-selection-check"><input type="checkbox" checked={selected.has(item.identity_id)} onChange={() => setSelected(current => toggleSourceSelection(current, item.identity_id))} aria-label={`Select ${displayTitle(item)}`} /></label>}<button className="vi-item-open" onClick={() => selecting ? setSelected(current => toggleSourceSelection(current, item.identity_id)) : onOpenSource(item.identity_id)} aria-pressed={selecting ? selected.has(item.identity_id) : undefined} aria-label={`${selecting ? 'Select' : 'Open source'}: ${displayTitle(item)}`}><Poster item={item} /><div className="vi-item-content"><div className="vi-item-top"><span>{platformName(item.platform)}</span>{item.identity_state === 'conflict' && <strong className="vi-identity-warning">Identity conflict</strong>}{item.identity_state === 'probable' && <strong className="vi-identity-probable">Possible duplicate</strong>}</div><h3>{displayTitle(item)}</h3>{item.visibility_state === 'archived' && <span className="pc-meta">Archived</span>}<p>{item.creator || (item.creator_catalog_ids.length ? 'Creator not listed' : 'Source video')}</p><div className="vi-item-foot"><span className={`vi-status vi-${analysisState(item)}`}>{analysisLabel(item)}</span>{item.dataset_source_ids.length > 0 && <span>In learning{item.short_count ? ` · ${item.short_count} short${item.short_count === 1 ? '' : 's'}` : ''}</span>}<span>{mediaLabel(item)}</span></div></div></button></div>)}</div>{limit < visible.length && <button className="vi-more" onClick={() => setLimit(current => current + 12)}>Show more sources <span>{visible.length - limit} remaining</span></button>}</>}

    <dialog className="vi-dialog" ref={dialogRef} onClose={() => setSelectedId(null)} onClick={event => { if (event.target === event.currentTarget) dialogRef.current?.close() }} aria-label={activeDetail ? `${displayTitle(activeDetail)} details` : 'Source details'}>
      <div className="vi-detail"><div className="vi-detail-bar"><span>VIDEO INTELLIGENCE <b>/</b> SOURCE DETAILS</span>{activeDetail && <SourceActions busy={visibilityBusy} onArchive={() => setArchiving(activeDetail)} onRestore={() => void restoreSource(activeDetail.identity_id)} item={activeDetail} onOpen={() => dialogRef.current?.scrollTo({ top: 0 })} onAnalyze={() => { if (activeDetail.transcript_available || activeDetail.source_analysis_available) onOpenAnalysis(activeDetail.identity_id); else void startAnalysis() }} onRemove={() => setRemoving(activeDetail)} />}<button onClick={() => dialogRef.current?.close()} title="Close source details" aria-label="Close source details"><Icon name="close" /></button></div>
        {selectedId && !activeDetail && !detailError && <div className="vi-detail-message" role="status">Loading source details…</div>}
        {detailError && <div className="vi-detail-message" role="alert">{detailError}</div>}
        {activeDetail && <><Poster key={activeDetail.identity_id} item={activeDetail} detail /><div className="vi-detail-body"><div className="vi-detail-title"><span>{platformName(activeDetail.platform)} · {duration(activeDetail.duration_s)}</span><h2>{displayTitle(activeDetail)}</h2>{activeDetail.visibility_state === 'archived' && <div className="vi-archived-status"><span>Archived</span><button className="pc-button" disabled={visibilityBusy} onClick={() => void restoreSource(activeDetail.identity_id)}>Restore to Library</button></div>}<p>{activeDetail.creator || 'Creator not listed'}</p></div>
          <div className="vi-detail-status"><div><span>Analysis</span><strong>{analysisLabel(activeDetail)}</strong></div><div><span>Learning</span><strong>{activeDetail.dataset_source_ids.length ? `${activeDetail.short_count} reference short${activeDetail.short_count === 1 ? '' : 's'}` : 'No records yet'}</strong></div><div><span>Media</span><strong>{mediaLabel(activeDetail)}</strong></div></div>
          {activeDetail.match_evidence.some(link => link.status === 'probable' || link.status === 'conflict') && <div className={`vi-match-note ${activeDetail.identity_state === 'conflict' ? 'is-conflict' : ''}`}><strong>{activeDetail.identity_state === 'conflict' ? 'Identity conflict' : 'Possible duplicate source'}</strong><p>{activeDetail.identity_state === 'conflict' ? 'Existing records disagree. They remain separate until reviewed.' : 'This may be the same platform video. The media bytes have not been verified as identical.'}</p>{activeDetail.match_evidence.filter(link => link.status === 'probable' || link.status === 'conflict').map(link => { const match = counterpart(activeDetail, link, items); return <div key={`${link.left}-${link.right}`} className="vi-match-link"><span>{link.reason}</span>{match && <button onClick={() => setSelectedId(match.identity_id)}>View linked source <Icon name="arrow" size={15} /></button>}</div> })}</div>}
          <section className="vi-detail-section"><h3>Overview</h3><div className="vi-facts"><div><span>Platform</span><strong>{platformName(activeDetail.platform)}</strong></div><div><span>Creator</span><strong>{activeDetail.creator || 'Not listed'}</strong></div><div><span>Duration</span><strong>{duration(activeDetail.duration_s)}</strong></div><div><span>Media</span><strong>{mediaLabel(activeDetail)}</strong></div></div>{detailUrl && <a className="vi-source-link" href={detailUrl} target="_blank" rel="noreferrer">Open original source <Icon name="arrow" size={15} /></a>}</section>
          <section className="vi-detail-section"><h3>Analysis</h3><p className="vi-analysis-state" role="status">{analysis ? sourceStatusLabel(analysis) : 'Loading status…'}</p>{analysis?.progress != null && analysis.status === 'running' && <p className="vi-analysis-progress">{Math.round(analysis.progress * 100)}% of current stage</p>}<EvidenceRow label="Transcript" state={evidenceStateLabel(analysis, 'transcript')} /><EvidenceRow label="Story" state={evidenceStateLabel(analysis, 'story')} /><EvidenceRow label="Visual evidence" state={evidenceStateLabel(analysis, 'visual')} /><EvidenceRow label="Audio evidence" state={evidenceStateLabel(analysis, 'audio')} />{analysis?.error_summary && analysis.job_id && <p className="vi-analysis-error" role="alert">{analysis.error_summary}</p>}{analysisError && <p className="vi-analysis-error" role="alert">{analysisError}</p>}{(!analysis?.job_id || analysis.status === 'failed' && !analysis.error_summary?.startsWith('No speech')) && <button type="button" className="vi-analysis-action" disabled={!activeDetail.local_available || analysisBusy} onClick={() => void startAnalysis()}>{analysisBusy ? 'Starting analysis…' : analysis?.job_id ? 'Resume analysis' : 'Analyze source'}</button>}{!activeDetail.local_available && !analysis?.job_id && <p className="vi-technical-note">Download or upload the media before analysis.</p>}{activeDetail.legacy_analyzer_hidden && <p className="vi-technical-note">Long-form sources are supported in Video Intelligence.</p>}</section>
          {activeDetail.dataset_source_ids.length > 0 && <section className="vi-detail-section"><h3>Learning</h3><div className="vi-learning-counts"><div><strong>{activeDetail.short_count}</strong><span>Reference shorts</span></div><div><strong>{activeDetail.training_example_count}</strong><span>Examples</span></div><div><strong>{activeDetail.review_count}</strong><span>Reviews</span></div><div><strong>{activeDetail.preference_count}</strong><span>Preferences</span></div><div><strong>{activeDetail.performance_record_count}</strong><span>Performance records</span></div></div></section>}
          <section className="vi-detail-section"><h3>Linked work</h3><div className="vi-actions">{(activeDetail.transcript_available || activeDetail.source_analysis_available || activeDetail.visual_evidence_available || activeDetail.audio_evidence_available || !!analysis?.job_id) && <button onClick={() => onOpenAnalysis(activeDetail.identity_id)}>Open analysis <Icon name="arrow" size={15} /></button>}{activeDetail.dataset_source_ids.length > 0 && <button onClick={() => onOpenLearning(activeDetail.identity_id)}>Open learning data <Icon name="arrow" size={15} /></button>}{creatorSourceId != null && <button onClick={() => onOpenCreator(Number(creatorSourceId))}>Open creator research <Icon name="arrow" size={15} /></button>}{activeDetail.edit_timeline_refs.length > 0 && activeDetail.source_job_ids.length > 0 && <button onClick={() => onOpenProject(activeDetail.source_job_ids[0])}>Open project <Icon name="arrow" size={15} /></button>}{activeDetail.analyzer_job_ids.length === 0 && activeDetail.dataset_source_ids.length === 0 && creatorSourceId == null && <span>No linked workspace yet.</span>}</div></section>
          <details className="vi-technical"><summary>Technical metadata</summary><dl><div><dt>Identity ID</dt><dd>{activeDetail.identity_id}</dd></div><div><dt>Identity state</dt><dd>{activeDetail.identity_state}</dd></div>{activeDetail.media_sha256 && <div><dt>Media SHA-256</dt><dd>{activeDetail.media_sha256}</dd></div>}{activeDetail.analyzer_job_ids.length > 0 && <div><dt>Analyzer jobs</dt><dd>{activeDetail.analyzer_job_ids.join(', ')}</dd></div>}{activeDetail.dataset_source_ids.length > 0 && <div><dt>Dataset sources</dt><dd>{activeDetail.dataset_source_ids.join(', ')}</dd></div>}{activeDetail.creator_catalog_ids.length > 0 && <div><dt>Creator records</dt><dd>{activeDetail.creator_catalog_ids.join(', ')}</dd></div>}{activeDetail.missing_evidence.length > 0 && <div><dt>Missing evidence</dt><dd>{activeDetail.missing_evidence.join(', ')}</dd></div>}</dl></details>
        </div></>}
      </div>
    </dialog>
    {bulkAction && <VideoIntelligenceBulkActions items={bulkItems.current} action={bulkAction} onClose={() => setBulkAction(null)} onChanged={(identityId, action) => { if (action === 'archive') updateVisibility(identityId, 'archived'); else setItems(previous => previous.filter(item => item.identity_id !== identityId)); setSelected(previous => { const next = new Set(previous); next.delete(identityId); return next }) }} />}
    <VideoIntelligenceArchiveSource item={archiving} onClose={() => setArchiving(null)} onArchived={identityId => { updateVisibility(identityId, 'archived'); setArchiving(null); setSelectedId(null) }} />
    <VideoIntelligenceRemoveSource item={removing} onClose={() => setRemoving(null)} onRemoved={identityId => { setItems(previous => previous.filter(item => item.identity_id !== identityId)); setSelectedId(null); setDetail(null); setRemoving(null) }} />
    <VideoIntelligenceAddSource open={adding} onClose={() => setAdding(false)} onAdded={identityId => { setAdding(false); setRetry(value => value + 1); onOpenSource(identityId) }} onOpenExisting={identityId => { setAdding(false); onOpenSource(identityId) }} />
  </section>
}
