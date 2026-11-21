import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { CatalogLibraryResult, CreatorCatalog, CreatorPerformanceLabel } from '../types'
import { intelligenceHash } from './videoIntelligenceRoute'
import { duration } from './VideoIntelligenceLibrary'
import './VideoIntelligenceDiscover.css'
import VideoIntelligenceFindCreator from './VideoIntelligenceFindCreator'

const date = (value: number | null) => value == null ? 'Date unknown' : new Date(value * 1000).toLocaleDateString()
const count = (value: number | null) => value == null ? 'Unknown' : value.toLocaleString()
const name = (creator: CreatorCatalog) => creator.display_name || creator.handle || `${creator.platform || 'Unknown platform'} creator`
function Preview({ src, avatar = false, label }: { src: string | null; avatar?: boolean; label?: string }) {
  const [failed, setFailed] = useState(false)
  return <div className={avatar ? 'vi-discover-avatar' : `vi-discover-preview${!src || failed ? ' is-missing' : ''}`}>{src && !failed ? <img src={src} alt="" loading="lazy" onError={() => setFailed(true)} /> : <span>{avatar ? label?.slice(0, 1).toUpperCase() || '?' : 'Preview unavailable'}</span>}</div>
}
export default function VideoIntelligenceDiscover({ creatorId }: { creatorId: string | null }) {
  const [finding, setFinding] = useState(false)
  const [selectionMode, setSelectionMode] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [activity, setActivity] = useState('')
  const [working, setWorking] = useState(false)
  const [results, setResults] = useState<CatalogLibraryResult[]>([])
  const inFlight = useRef(false)
  const refresh = async () => {
    if (!creatorId || inFlight.current) return
    inFlight.current = true; setWorking(true); setActivity('Refreshing catalog…')
    try { const result = await api.refreshCreatorCatalog(creatorId); setActivity(`Catalog updated · ${result.video_count} known videos`); setRetry(value => value + 1) }
    catch { setActivity('Catalog refresh failed. Existing catalog remains available; retry explicitly.') }
    finally { inFlight.current = false; setWorking(false) }
  }
  const addSelected = async () => {
    if (!creatorId || !selected.size || inFlight.current) return
    inFlight.current = true; setWorking(true); setActivity('Resolving selected sources…')
    try { const result = await api.addCatalogToLibrary(creatorId, [...selected]); setResults(result.results); setActivity('Library handoff complete. No download or analysis started.'); setRetry(value => value + 1) }
    catch { setActivity('Library handoff could not be confirmed. Retry safely; existing sources are reused.') }
    finally { inFlight.current = false; setWorking(false) }
  }
  const catalogAction = async (action: () => Promise<unknown>, message: string) => {
    if (inFlight.current) return
    inFlight.current = true; setWorking(true)
    try { await action(); setActivity(message); setRetry(n => n + 1) }
    catch { setActivity('Catalog action could not be confirmed. Reload before retrying; no learning records are changed.') }
    finally { inFlight.current = false; setWorking(false) }
  }
  const toggleVideo = (id: number) => setSelected(previous => { const next = new Set(previous); if (next.has(id)) next.delete(id); else next.add(id); return next })
  const [creators, setCreators] = useState<CreatorCatalog[] | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [search, setSearch] = useState('')
  const [platform, setPlatform] = useState('all')
  const [analysis, setAnalysis] = useState('all')
  const [media, setMedia] = useState('all')
  const [identity, setIdentity] = useState('all')
  const [annotation, setAnnotation] = useState('all')
  const [sort, setSort] = useState('views')
  const [limit, setLimit] = useState(30)
  useEffect(() => {
    let live = true
    setError('')
    const read = creatorId ? api.videoIntelligenceCreator(creatorId).then(row => [row]) : api.videoIntelligenceCreators().then(result => result.creators)
    read.then(rows => { if (live) setCreators(rows) }).catch(() => { if (live) setError('Stored catalog could not load. The creator may be unavailable; retry or return to Discover.') })
    return () => { live = false }
  }, [creatorId, retry])
  const query = search.trim().toLocaleLowerCase()
  const platforms = [...new Set(creators?.map(row => row.platform).filter(Boolean))] as string[]
  const visibleCreators = creators?.filter(row => (platform === 'all' || row.platform === platform) && [name(row), row.handle, row.platform, ...(row.search_titles || [])].some(value => value?.toLocaleLowerCase().includes(query))) || []
  const creator = creatorId ? creators?.[0] : null
  const videos = useMemo(() => (creator?.videos || []).filter(row =>
    (!query || [row.title, row.platform, creator?.handle, creator && name(creator)].some(value => value?.toLocaleLowerCase().includes(query))) &&
    (analysis === 'all' || row.analysis_available === (analysis === 'analyzed')) &&
    (media === 'all' || row.local_available === (media === 'available')) &&
    (identity === 'all' || row.identity_state === identity) && (annotation === 'all' || (annotation === 'references' ? row.is_reference || row.is_editing_reference : row.performance_label === annotation)))
    .sort((a, b) => (sort === 'views' ? (b.views ?? -1) - (a.views ?? -1) : sort === 'newest' ? (b.published_at ?? -1) - (a.published_at ?? -1) : (b.first_seen_at ?? -1) - (a.first_seen_at ?? -1)) || a.id - b.id),
    [creator, query, analysis, media, identity, annotation, sort])
  const change = (setter: (value: string) => void, value: string) => { setter(value); setLimit(30) }
  return <section className="vi-discover" aria-label={creatorId ? 'Creator catalog' : 'Discover creators'}>
    {finding && <VideoIntelligenceFindCreator onClose={() => setFinding(false)} />}
    <a className="pc-button" href={intelligenceHash('activity')}>Research activity</a>
    {creatorId && <a className="pc-button" href={intelligenceHash('discover')}>Back to Discover</a>}
    <header className="vi-discover-header">{creator && <Preview src={creator.thumbnail_url} avatar label={name(creator)} />}<div><p className="pc-eyebrow">Video Intelligence / {creatorId ? 'Creator' : 'Discover'}</p><h1 className="pc-page-title">{creator ? name(creator) : creatorId ? 'Creator catalog' : 'Discover'}</h1><p className="pc-meta">{creator ? `${creator.platform || 'Platform unknown'} · ${creator.handle ? '@' + creator.handle : 'Handle unknown'} · ${creator.video_count} known videos` : 'Find creators and source videos. Your stored catalog stays local until you request a refresh.'}</p>{creator && <p className="pc-meta">{creator.analyzed_count} with analysis · {creator.local_media_count} locally available · Updated {date(creator.last_refreshed_at)}{creator.subscriber_count != null ? ` · ${count(creator.subscriber_count)} subscribers` : ''}</p>}</div><div className="vi-catalog-actions">{creatorId ? <><button className="pc-button" disabled={working || !creator} onClick={() => void refresh()}>Refresh catalog</button><button className="pc-button" disabled={working || !creator} aria-pressed={selectionMode} onClick={() => { setSelectionMode(value => !value); setSelected(new Set()); setResults([]) }}>{selectionMode ? 'Done selecting' : 'Select videos'}</button></> : <button className="pc-button is-primary" onClick={() => setFinding(true)}>Find creator</button>}</div></header>
    {activity && <p role="status" className="pc-meta">{activity}</p>}
    {creator && <details className="vi-catalog-results"><summary>Research selection & catalog annotations</summary><p className="pc-meta">{creator.videos?.filter(row => row.selected_for_analysis).length || 0} saved for research. Reference flags and creator-relative performance labels are catalog metadata, not Dataset judgments.</p><div className="vi-catalog-actions"><button className="pc-button" disabled={working} onClick={() => { setSelectionMode(true); setSelected(new Set(creator.videos?.filter(row => row.selected_for_analysis).map(row => row.id))) }}>Load saved selection</button><button className="pc-button" disabled={working || !selected.size} onClick={() => void catalogAction(() => api.setCreatorSelection(creator.id, [...selected], true, 'manual'), 'Selected videos saved for research. No jobs started.')}>Save selected for research</button><button className="pc-button" disabled={working} onClick={() => void catalogAction(() => api.clearCreatorSelection(creator.id), 'Saved research selection cleared.')}>Clear saved selection</button><button className="pc-button" disabled={working} onClick={() => void catalogAction(() => api.autoSelectCreatorSample(creator.id), 'Existing creator-relative sample selected. No jobs started.')}>Select research sample</button><button className="pc-button" disabled={working || !creator.videos?.some(row => row.selected_for_analysis)} onClick={() => { if (window.confirm('Queue the saved selection for download and analysis using the existing research worker?')) void catalogAction(async () => { const result = await api.queueSelectedCreatorVideos(creator.id); if (result.errors.length) throw new Error('Some research items were not queued') }, 'Research selection queued. Open Research activity for results.') }}>Queue saved research</button></div><label>Catalog annotations <select value={annotation} onChange={e => change(setAnnotation, e.target.value)}><option value="all">All</option><option value="references">Reference flags</option><option value="strong">Strong (creator-relative)</option><option value="average">Average (creator-relative)</option><option value="weak">Weak (creator-relative)</option><option value="unclassified">Unclassified</option></select></label></details>}
    {selectionMode && <div className="vi-catalog-selection" aria-label="Selected catalog sources"><strong>{selected.size} selected</strong><button className="pc-button is-primary" disabled={working || !selected.size} onClick={() => void addSelected()}>Add to Library</button><button className="pc-button" disabled={working} onClick={() => { setSelected(new Set()); setResults([]) }}>Clear selection</button><span className="pc-meta">Metadata/link only · no download or analysis</span></div>}
    {results.length > 0 && <p className="pc-meta" role="status">{results.filter(row => row.state === 'already_in_library').length} already in Library · {results.filter(row => row.state === 'added').length} added metadata-only · {results.filter(row => row.state === 'possible_match').length} possible matches · {results.filter(row => row.state === 'could_not_resolve').length} could not resolve. Open a source to download it explicitly.</p>}
    {results.length > 0 && <details className="vi-catalog-results" open><summary>Library handoff results ({results.length})</summary><ul>{results.map(result => <li key={result.video_id}><span>{creator?.videos?.find(video => video.id === result.video_id)?.title || 'Catalog video'}</span> · <strong>{({ already_in_library: 'Already in Library', added: 'Added metadata-only', possible_match: 'Possible existing source', could_not_resolve: 'Could not resolve' })[result.state]}</strong>{result.message && <p className="pc-meta">{result.message}</p>}{result.identity_id && <a className="pc-button" href={intelligenceHash('source', result.identity_id)}>{result.state === 'possible_match' ? 'View possible source' : 'Open source'}</a>}</li>)}</ul></details>}
    {error ? (
      <div
        role="alert"
        style={{
          padding: '36px 24px',
          margin: '20px 0',
          background: 'linear-gradient(180deg, #151515, #0d0d0d)',
          border: '1px solid #282828',
          borderRadius: '20px',
          boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.06), inset 0 -1px 0 rgba(0, 0, 0, 0.4), 0 8px 24px rgba(0, 0, 0, 0.24)',
          textAlign: 'center',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '12px'
        }}
      >
        <span style={{ fontSize: '28px' }}>◈</span>
        <h3 style={{ fontSize: '18px', fontWeight: 700, color: '#EDEDED', margin: 0 }}>Stored catalog could not load</h3>
        <p style={{ fontSize: '14px', color: '#8E8E93', maxWidth: '440px', lineHeight: 1.5, margin: 0 }}>
          {error}
        </p>
        <button
          className="pc-button--primary"
          onClick={() => setRetry(value => value + 1)}
          style={{
            marginTop: '6px',
            height: '44px',
            padding: '0 24px',
            borderRadius: '9999px',
            background: '#FFFFFF',
            color: '#000000',
            fontWeight: 700,
            fontSize: '13.5px',
            border: '1px solid #E4E4E7',
            borderBottom: '2px solid #A1A1AA',
            cursor: 'pointer'
          }}
        >
          Retry catalog
        </button>
      </div>
    ) : !creators ? <p role="status">Loading stored catalog…</p> : <>
      <div className="vi-discover-controls"><label className="vi-discover-search"><span className="vi-sr-only">{creatorId ? 'Search videos' : 'Search creators or channels'}</span><input type="search" value={search} placeholder={creatorId ? 'Search videos' : 'Search creators, channels or video titles'} onChange={event => change(setSearch, event.target.value)} /></label>
        {!creatorId && platforms.length > 1 && <label>Platform <select value={platform} onChange={event => change(setPlatform, event.target.value)}><option value="all">All</option>{platforms.map(value => <option key={value}>{value}</option>)}</select></label>}
        {creatorId && <><label>Analysis <select value={analysis} onChange={event => change(setAnalysis, event.target.value)}><option value="all">All</option><option value="analyzed">Evidence available</option><option value="not_analyzed">No resolved evidence</option></select></label><label>Media <select value={media} onChange={event => change(setMedia, event.target.value)}><option value="all">All</option><option value="available">Available locally</option><option value="missing">Unavailable locally</option></select></label><label>Source link <select value={identity} onChange={event => change(setIdentity, event.target.value)}><option value="all">All</option><option value="verified">Verified</option><option value="probable">Possible match</option><option value="unresolved">Unverified</option><option value="conflict">Conflicting</option></select></label><label>Sort <select value={sort} onChange={event => change(setSort, event.target.value)}><option value="views">Most viewed</option><option value="newest">Newest published</option><option value="added">Recently added</option></select></label></>}
      </div>
      {!creatorId ? visibleCreators.length ? <ul className="vi-creator-list">{visibleCreators.map(row => <li key={row.id}><a href={intelligenceHash('creator', String(row.id))}><Preview src={row.thumbnail_url} avatar label={name(row)} /><div><h2>{name(row)}</h2><p className="pc-meta">{row.platform || 'Platform unknown'}{row.handle ? ` · @${row.handle}` : ''}</p><p className="pc-meta">{row.video_count} videos · {row.analyzed_count} analyzed · {row.local_media_count} locally available</p></div><span className="pc-meta">Updated {date(row.last_refreshed_at)}</span></a></li>)}</ul> : <p className="pc-meta">{creators.length ? 'No creators match this search.' : 'No creators in the local catalog yet. Use Find creator to explicitly fetch a YouTube catalog.'}</p>
        : <><p className="pc-meta">{videos.length} videos · Platform metrics are observed context, not editing quality.</p><ul className="vi-catalog-grid">{videos.slice(0, limit).map(video => <li key={video.id} data-video-id={video.id}>
          {selectionMode && <label className="vi-catalog-checkbox"><input type="checkbox" disabled={working} checked={selected.has(video.id)} onChange={() => toggleVideo(video.id)} aria-label={`Select ${video.title || 'catalog video'}`} /> Select</label>}
          <Preview src={video.thumbnail_url} /><div className="vi-catalog-content"><h2>{video.title || `Untitled ${video.platform || 'source'} video`}</h2><p className="pc-meta">{duration(video.duration_sec)} · {video.content_type || 'Format unknown'} · {date(video.published_at)}</p><p className="pc-meta">{count(video.views)} views{video.likes != null ? ` · ${count(video.likes)} likes` : ''}</p><p className="pc-meta">{video.analysis_available ? 'Analysis available' : video.analysis_status === 'failed' ? 'Analysis failed' : 'No resolved analysis'} · {video.local_available === true ? 'Media available' : video.local_available === false ? 'Media unavailable' : 'Media unknown'}</p><p className={`vi-catalog-identity is-${video.identity_state}`}>{video.identity_state === 'verified' ? 'Verified source' : video.identity_state === 'probable' ? 'Possible match · not merged' : video.identity_state === 'conflict' ? 'Conflicting identity evidence' : video.source_identity ? 'Catalog source · identity unverified' : 'Not in Library · identity unresolved'}{video.visibility_state === 'archived' ? ' · Archived' : ''}</p>
          <details><summary>Catalog annotations</summary><p className="pc-meta">Recorded label: {video.performance_label || 'unclassified'} · {video.manual_performance_label ? 'Manual catalog label' : video.performance_metric || 'Derived / unknown baseline'}</p><label>Manual performance label<select value={video.manual_performance_label || 'unclassified'} disabled={working} onChange={e => void catalogAction(() => api.setCreatorVideoPerformance(video.id, e.target.value === 'unclassified' ? null : e.target.value as CreatorPerformanceLabel), 'Catalog label saved. No learning judgment was created.')}><option value="unclassified">Use derived label</option><option value="strong">Strong</option><option value="average">Average</option><option value="weak">Weak</option></select></label><label><input type="checkbox" disabled={working} checked={!!video.is_reference} onChange={e => void catalogAction(() => api.setCreatorVideoReferences(video.id, e.target.checked), 'Reference flag saved.')} /> Catalog reference</label><label><input type="checkbox" disabled={working} checked={!!video.is_editing_reference} onChange={e => void catalogAction(() => api.setCreatorVideoReferences(video.id, undefined, e.target.checked), 'Editing-reference flag saved.')} /> Editing reference</label></details>
          <div className="vi-catalog-actions">{video.source_identity ? <><a className="pc-button" href={intelligenceHash('source', video.source_identity)}>Open source</a>{(video.analysis_available || video.local_available) && <a className="pc-button" href={intelligenceHash('analyze', video.source_identity)}>Analyze</a>}</> : <>{video.possible_sources.map(match => <a className="pc-button" key={match.identity_id} href={intelligenceHash('source', match.identity_id)}>View {match.state === 'verified' ? 'linked' : 'possible'} source</a>)}<a className="pc-button" href={intelligenceHash('library')}>Add via Library</a></>}</div>
          {!video.source_identity && video.canonical_url && <details><summary>Source URL</summary><p className="pc-meta vi-catalog-url">{video.canonical_url}</p><p className="pc-meta">Use Library’s Add source flow to check existing identity before acquisition. Nothing is added here.</p></details>}
        </div></li>)}</ul>{!videos.length && <p className="pc-meta">{creator?.videos?.length ? 'No videos match these filters.' : 'This creator has no stored catalog videos.'}</p>}{videos.length > limit && <button className="pc-button" onClick={() => setLimit(value => value + 30)}>Show more ({videos.length - limit})</button>}</>}
    </>}
  </section>
}
