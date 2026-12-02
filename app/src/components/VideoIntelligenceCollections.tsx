import SourceOperations from './SourceOperationsPanel'
import type { SourceSnapshot } from './sourceOperations'
import MatchDiagnostics, { QualityOverview, LearningReadiness } from './AnalyzerQuality'
import './AnalyzerQuality.css'
import CollectionAcquisition from './CollectionAcquisition'
import { useEffect, useRef, useState } from 'react'
import CollectionInspector from './CollectionInspector'
import { MediaPoster, WorkspaceIcon } from './CollectionMedia'
import { active, hours, insightValue, known, number, record, label, matchLabel, platformName, readWorkspace, referenceInputKind, timecode, views, workspaceHash } from './collectionWorkspace'
import type { Collection, CollectionItem, Detail, Preview, WorkspaceView } from './collectionWorkspace'
import './VideoIntelligenceCollections.css'

const root = '/api/video-intelligence/collections'
async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(root + path, body === undefined ? undefined : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const data = await response.json()
  if (!response.ok) throw Error(typeof data.detail === 'string' ? data.detail : 'Check the collection inputs and try again.')
  return data
}
type Page = { key?: string; items: CollectionItem[]; total: number }
type Insights = Record<string, unknown>
export default function VideoIntelligenceCollections({ collectionId }: { collectionId?: string }) {
  const cid = collectionId || '', [collections, setCollections] = useState<Collection[]>([]), [collection, setCollection] = useState<Collection | null>(null)
  const [sourceSnapshot, setSourceSnapshot] = useState<SourceSnapshot | null>(null)
  const [location, setLocation] = useState(() => readWorkspace(window.location.hash)), [page, setPage] = useState<Page>({ items: [], total: 0 })
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [offset, setOffset] = useState(0), [platform, setPlatform] = useState(''), [loading, setLoading] = useState(false)
  const [error, setError] = useState(''), [busy, setBusy] = useState(false), [createOpen, setCreateOpen] = useState(false), [startOpen, setStartOpen] = useState(false)
  const [detail, setDetail] = useState<Detail | null>(null), [detailError, setDetailError] = useState(''), [detailLoading, setDetailLoading] = useState(false), [detailAttempt, setDetailAttempt] = useState(0)
  const [insights, setInsights] = useState<Insights | null>(null), [homePage, setHomePage] = useState(0)
  const pages = useRef(new Map<string, Page>()), evidenceCache = useRef(new Map<string, Detail>()), pendingEvidence = useRef(new Map<string, Promise<Detail>>()), insightCache = useRef(new Map<string, Insights>())
  const fullCollections = useRef(new Map<string, Collection>())
  const acceptSources = (data: SourceSnapshot) => {
    const cached = fullCollections.current.get(data.collection.collection_id)
    const c = cached ? { ...cached, name: data.collection.name, status: data.collection.status } : data.collection
    if (cached) fullCollections.current.set(c.collection_id, c)
    setSourceSnapshot(data); setCollection(c)
  }
  const groups: Record<WorkspaceView, string> = { Overview: 'Sources', Sources: 'Sources', References: 'Social references', Matches: 'Source matches', Insights: '' }
  const query = ['Insights', 'Matches', 'Sources'].includes(location.view) ? '' : new URLSearchParams({ view: groups[location.view], offset: String(offset), limit: location.view === 'Overview' ? '4' : '12', ...(platform ? { platform } : {}), ...filters }).toString()
  const currentQuery = useRef(query); currentQuery.current = query
  const currentView = useRef(location.view); currentView.current = location.view
  const modalButton = useRef<HTMLButtonElement>(null), previousView = useRef(location.view), offsets = useRef(new Map<WorkspaceView, number>())
  useEffect(() => { const update = () => { const next = readWorkspace(window.location.hash); if (next.view !== previousView.current) { setOffset(offsets.current.get(next.view) || 0); previousView.current = next.view }; setLocation(next) }; update(); window.addEventListener('hashchange', update); window.addEventListener('popstate', update); return () => { window.removeEventListener('hashchange', update); window.removeEventListener('popstate', update) } }, [cid])
  useEffect(() => { let live = true; setError(''); setCollection(current => current?.collection_id === cid ? current : null)
    const load = async () => { try { if (cid && location.view === 'Sources') { const data = await request<SourceSnapshot>('/' + cid + '/sources/operations'); if (live) acceptSources(data) } else if (cid) { const c = fullCollections.current.get(cid) || await request<Collection>('/' + cid); if (live) { fullCollections.current.set(cid, c); setCollection(c) } } else { const c = await request<{ items: Collection[] }>(''); if (live) setCollections(c.items) } } catch (e) { if (live) setError(String(e)) } }
    void load(); return () => { live = false }
  }, [cid, location.view === 'Sources'])
  useEffect(() => { if (!cid) return; let live = true; setError('')
    if (location.view === 'Matches' || location.view === 'Sources') { setLoading(false); return }
    if (!query) { setLoading(false); const cached = insightCache.current.get(cid); if (cached) { setInsights(cached); return }
      setLoading(true); request<Insights>('/' + cid + '/insights').then(value => { insightCache.current.set(cid, value); if (live) setInsights(value) }).catch(e => { if (live) setError(String(e)) }).finally(() => { if (live) setLoading(false) }); return () => { live = false } }
    const key = cid + '?' + query, cached = pages.current.get(key)
    if (cached) { setPage({ ...cached, key }); setLoading(false); return }
    setLoading(true); setPage({ items: [], total: 0 }); request<Page>('/' + cid + '/items?' + query).then(value => { pages.current.set(key, value); if (live) setPage({ ...value, key }) }).catch(e => { if (live) setError(String(e)) }).finally(() => { if (live) setLoading(false) })
    return () => { live = false }
  }, [cid, query, location.view])
  const isActive = cid ? active(collection?.status) : collections.some(c => active(c.status))
  useEffect(() => {
    if (!isActive) return
    let live = true; let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      try {
        if (cid) {
          if (currentView.current === 'Sources') {
            const data = await request<SourceSnapshot>('/' + cid + '/sources/operations')
            if (!live) return
            acceptSources(data)
            if (active(data.collection_status)) timer = setTimeout(poll, 5000)
            return
          }
          const c = await request<Collection>('/' + cid)
          if (!live) return
          const q = currentQuery.current
          if (q) {
            const p = await request<Page>('/' + cid + '/items?' + q)
            if (!live) return
            pages.current.set(cid + '?' + q, p)
            if (q === currentQuery.current) setPage({ ...p, key: cid + '?' + q })
          } else if (!active(c.status) && currentView.current === 'Insights') {
            const value = await request<Insights>('/' + cid + '/insights')
            if (!live) return
            insightCache.current.set(cid, value); setInsights(value)
          }
          if (!active(c.status)) {
            for (const key of pages.current.keys()) if (key.startsWith(cid + '?') && key !== cid + '?' + q) pages.current.delete(key)
            if (q) insightCache.current.delete(cid)
          }
          // Load the final visible data before terminal status cleans up this polling effect.
          fullCollections.current.set(cid, c); setCollection(c)
          if (active(c.status)) timer = setTimeout(poll, 2500)
        } else {
          const c = await request<{ items: Collection[] }>('')
          if (!live) return
          setCollections(c.items)
          if (c.items.some(i => active(i.status))) timer = setTimeout(poll, 2500)
        }
      } catch (e) { if (live) setError(String(e)) }
    }
    timer = setTimeout(poll, currentView.current === 'Sources' ? 5000 : 2500)
    return () => { live = false; clearTimeout(timer) }
  }, [cid, isActive])
  useEffect(() => { if (!cid || !location.itemId || location.view === 'Sources') { setDetail(null); return }; let live = true; const key = cid + '/' + location.itemId
    setDetailError(''); const cached = evidenceCache.current.get(key)
    if (cached && !detailAttempt) { setDetail(cached); setDetailLoading(false); return }
    setDetail(null); setDetailLoading(true); let pending = pendingEvidence.current.get(key)
    if (!pending) { pending = request<Detail>('/' + cid + '/items/' + location.itemId + '/evidence'); pendingEvidence.current.set(key, pending) }
    pending.then(value => { evidenceCache.current.set(key, value); if (live) setDetail(value) }).catch(e => { if (live) setDetailError(String(e)) }).finally(() => { pendingEvidence.current.delete(key); if (live) setDetailLoading(false) })
    return () => { live = false }
  }, [cid, location.itemId, location.view, detailAttempt])
  const navigate = (view: WorkspaceView, item?: CollectionItem) => { if (item) { setDetailAttempt(0); window.history.pushState({ vicReturn: window.location.hash }, '', workspaceHash(cid, view, item.item_id)); window.dispatchEvent(new HashChangeEvent('hashchange')) } else window.location.hash = workspaceHash(cid, view) }
  const close = () => { if (window.history.state?.vicReturn) window.history.back(); else window.location.hash = workspaceHash(cid, location.view) }
  const refresh = async () => { if (currentView.current === 'Sources') { const data = await request<SourceSnapshot>('/' + cid + '/sources/operations'); acceptSources(data); setError(''); return }; pages.current.clear(); insightCache.current.delete(cid); const c = await request<Collection>('/' + cid); fullCollections.current.set(cid, c); setCollection(c); if (query) { const p = await request<Page>('/' + cid + '/items?' + query); pages.current.set(cid + '?' + query, p); setPage({ ...p, key: cid + '?' + query }) } }
  const act = async (action: string) => { if (busy) return; setBusy(true); setError(''); try { if (action === 'discover') { await request('/' + cid + '/discover?refresh=true', {}); await refresh() } else { await request('/' + cid + '/actions/' + action, {}); await refresh() } } catch (e) { setError(String(e)) } finally { setBusy(false) } }
  const openCreate = () => setCreateOpen(true)
  const openItem = (item: CollectionItem) => navigate(location.view, item)
  const total = collection?.statistics.discovered || 0
  const summary = collection?.summary
  const shownPage = page.key === cid + '?' + query ? page : { items: [], total: 0 }
  return <section className="vi-collections vic-workspace" aria-label="Automated Analyzer">
    {!cid ? <>
      <header className="vic-page-header"><div><p className="pc-eyebrow">Video Intelligence / Analyze</p><h1>Analyze creators and collections</h1><p className="vic-intro">Your source videos, edited references, and the evidence connecting them.</p></div><button ref={modalButton} className="pc-button pc-button--primary" onClick={openCreate}><WorkspaceIcon type="plus" />New collection</button></header>
      {error && <p className="vic-error" role="alert">{error}</p>}
      <div className="vic-section-heading"><h2>{collections.some(c => active(c.status)) ? 'Active collections' : 'Your collections'}</h2><span>{collections.length} {collections.length === 1 ? 'collection' : 'collections'}</span></div>
      <div className="vic-collection-grid">{collections.slice(homePage * 12, homePage * 12 + 12).map(c => <CollectionCard key={c.collection_id} collection={c} />)}</div>
      {!collections.length && !error && <div className="vic-empty"><WorkspaceIcon type="video" /><h2>Bring a creator’s work together</h2><p>Start with a YouTube channel and optional social profiles. Preview the collection before analysis.</p><button className="pc-button" onClick={openCreate}>New collection</button></div>}
      {collections.length > 12 && <Pagination offset={homePage * 12} total={collections.length} change={offset => setHomePage(offset / 12)} />}
    </> : <>
      <a className="vic-back" href="#video-intelligence/analyze">← All collections</a>
      <header className="vic-collection-heading"><div className="vic-creator-art">{summary?.covers?.[0] ? <MediaPoster item={summary.covers[0]} compact /> : <WorkspaceIcon type="video" />}</div><div><p className="pc-eyebrow">Analysis collection</p><h1>{collection?.name || 'Loading collection…'}</h1><div className="vic-platforms">{(location.view === 'Sources' ? collection?.summary?.platforms || [] : ['youtube', 'instagram', 'tiktok']).map(p => { const state = collection?.preview?.platforms[p]; return <span key={p} className={location.view === 'Sources' || state?.status === 'SUPPORTED' ? '' : 'is-muted'}>{platformName(p)}{state?.status && state.status !== 'SUPPORTED' && <small> · {label(state.status)}</small>}</span> })}</div></div><div className="vic-collection-controls"><StateBadge state={collection?.status || 'Loading'} />{active(collection?.status) ? <button className="pc-button" disabled={busy} onClick={() => void act('pause')}>Pause</button> : collection?.status === 'PAUSED' ? <button className="pc-button" disabled={busy} onClick={() => void act('resume')}>Resume</button> : <button className="pc-button pc-button--primary" disabled={!collection || busy} onClick={() => setStartOpen(true)}>Start analysis</button>}<details className="vic-action-menu"><summary aria-label="Collection actions">•••</summary><div><button disabled={busy} onClick={() => void act('discover')}>Refresh metadata</button><button disabled={busy || active(collection?.status)} onClick={() => void act('retry')}>Retry failed items</button><a href={'#video-intelligence/collections/' + cid}>Collection overview</a></div></details></div></header>
      {error && location.view !== 'Sources' && <p className="vic-error" role="alert">{error}</p>}
      {location.view !== 'Sources' && <>
      <div className="vic-metrics" aria-label="Collection totals">{[[total, 'Videos'], [summary?.sources, 'Full sources'], [summary?.references, 'Edited references'], [summary?.matched_pairs, 'Matched pairs']].map(([count, name]) => <div key={String(name)}><strong>{known(typeof count === 'number' ? count : undefined)}</strong><span>{name}</span></div>)}</div>
      <section className="vic-progress" aria-label="Analysis progress"><header><h2>Analysis progress</h2><span>{collection?.preview?.already_cached ?? 0} cached · {active(collection?.status) ? 'Work in progress' : 'Recorded collection work'}</span></header><ol>{summary?.progress.map(step => <li key={step.id} className={step.total != null && step.total > 0 && step.done === step.total ? 'is-complete' : ''}><span>{step.label}</span>{step.total == null ? <div className="vic-progress-unknown" aria-label="Discovery incomplete" /> : <progress value={step.done} max={Math.max(1, step.total)} aria-label={step.label} />}<small>{step.total == null ? `${step.done} found · Partial` : `${step.done} / ${step.total}${step.id === 'match' ? ' checked' : ''}`}</small></li>)}</ol></section>
      <CollectionAcquisition key={cid} collectionId={cid} onAcquired={() => { void refresh() }} />
      {collection?.quality && <aside className="vic-pipeline-health" aria-label="Pipeline bottleneck"><strong>Pipeline bottleneck: Full sources {collection.quality.source_catalog.indexed} / {collection.quality.source_catalog.total} ready</strong><p>{collection.scheduling_cursor != null ? 'Prioritizing source analysis' : 'Source readiness unlocks matching'} · {collection.quality.outcomes.WAITING_FOR_SOURCE ?? 0} references waiting for source matching</p>{collection.integrity_summary && <p>Data integrity · {collection.integrity_summary.repaired} artifacts repaired · {collection.integrity_summary.needs_attention} items need attention</p>}</aside>}
      {!!summary?.issues.length && <details className="vic-issues"><summary><WorkspaceIcon type="warning" /><strong>Issues</strong><span>{summary.issues.reduce((n, i) => n + i.count, 0)}</span><small>Some items need attention</small></summary><div>{summary.issues.map((issue, i) => <article key={i}><div><strong>{platformName(issue.platform)}</strong><p>{label(issue.status)}{issue.count > 1 && ` · ${issue.count} items`}</p></div><button className="pc-button" disabled={busy || active(collection?.status)} onClick={() => void act(issue.action)}>Retry</button><details><summary>Details</summary><p>{issue.details || 'This input could not be processed.'}</p></details></article>)}</div></details>}
      </>}
      <div className="vic-section-tabs" role="tablist" aria-label="Collection views">{views.map((v, i) => <button key={v} role="tab" id={'vic-view-' + v} aria-selected={location.view === v} tabIndex={location.view === v ? 0 : -1} onClick={() => navigate(v)} onKeyDown={event => { const next = event.key === 'ArrowRight' ? (i + 1) % views.length : event.key === 'ArrowLeft' ? (i + views.length - 1) % views.length : null; if (next != null) { event.preventDefault(); navigate(views[next]); document.getElementById('vic-view-' + views[next])?.focus() } }}>{v}</button>)}</div>
      <section className="vic-view-content" role="tabpanel" aria-labelledby={'vic-view-' + location.view}>
      {location.view === 'Sources' ? <SourceOperations key={cid} cid={cid} snapshot={sourceSnapshot?.collection.collection_id === cid ? sourceSnapshot : null} error={error} onRefresh={() => { void refresh().catch(e => setError(String(e))) }} selectedId={location.itemId} onOpen={openItem} onClose={close} /> : location.view === 'Overview' ? <><QualityOverview data={collection?.quality} /><div className="vic-section-heading"><div><h2>Source → edited references</h2><p>Verified connections show how each story was edited.</p></div><button className="vic-text-button" onClick={() => navigate('Sources')}>All sources <WorkspaceIcon type="arrow" /></button></div>
        {loading ? <Loading /> : shownPage.items.length ? <div className="vic-relationship-list">{shownPage.items.map(source => <Relationship key={source.item_id} source={source} onOpen={openItem} onMore={() => navigate('References')} />)}</div> : <Empty title="No sources have been discovered yet" message="Preview or refresh the creator catalog to see available full videos." />}
        <section className="vic-cached-summary"><div><h3>Ready when you are</h3><p>{collection?.preview?.already_cached ?? 0} cached items can reuse existing media and transcript evidence.</p></div><div><span>Need download</span><strong>{known(collection?.preview?.need_download)}</strong></div><div><span>Known source duration</span><strong>{collection?.preview ? hours(collection.preview.estimated_source_hours) : 'Unknown'}</strong></div></section>
      </> : location.view === 'Matches' ? <MatchDiagnostics cid={cid} data={collection?.quality} onInspect={openItem} /> : location.view === 'Insights' ? <><LearningReadiness data={collection?.quality} />{loading ? <Loading /> : <InsightsView data={insights} />}</> : <>
        <div className="vic-content-toolbar"><div><h2>Edited reference catalog</h2><span>{shownPage.total} {location.view.toLowerCase()}</span></div><div><label className="vic-filter">Platform<select value={platform} onChange={event => { setPlatform(event.target.value); setOffset(0) }}><option value="">All platforms</option><option value="youtube">YouTube</option><option value="instagram">Instagram</option><option value="tiktok">TikTok</option></select></label></div></div>
        <details className="vic-filters"><summary>More filters{Object.values(filters).some(Boolean) ? ' · Applied' : ''}</summary><form onSubmit={event => { event.preventDefault(); const values = new FormData(event.currentTarget); setFilters(Object.fromEntries(Array.from(values.entries()).map(([k, v]) => [k, String(v)]).filter(([, v]) => v))); setOffset(0) }}>
          <label>Analysis state<select name="state" defaultValue={filters.state || ''}><option value="">All states</option>{['DISCOVERED','DOWNLOADED','TRANSCRIBED','FAST_ANALYZED','MATCHED','COMPLETE','FAILED'].map(s => <option key={s} value={s}>{label(s)}</option>)}</select></label>
          <label>Reference trust<select name="trust" defaultValue={filters.trust || ''}><option value="">All tiers</option><option value="A">Tier A</option><option value="C">Tier C</option></select></label>
          <label>Creator<input name="creator" defaultValue={filters.creator || ''} placeholder="Creator name" /></label>
          <label>Media<select name="media" defaultValue={filters.media || ''}><option value="">All media</option><option value="available">Available</option><option value="missing">Missing</option></select></label>
          <button className="pc-button" type="submit">Apply filters</button><button className="vic-text-button" type="reset" onClick={() => { setFilters({}); setOffset(0) }}>Clear</button>
        </form></details>
        {loading ? <Loading /> : !shownPage.items.length ? <Empty title={'No videos in this view'} message={'Try another platform filter or refresh the catalog.'} /> : <div className="vic-content-scroll"><div className={location.view === 'References' ? 'vic-reference-grid' : 'vic-source-grid'}>{shownPage.items.map(item => <VideoCard key={item.item_id} item={item} onOpen={openItem} />)}</div></div>}
        <Pagination offset={offset} total={shownPage.total} change={value => { offsets.current.set(location.view, value); setOffset(value) }} />
      </>}
      </section>
      <details className="vic-technical vic-collection-technical"><summary>Technical details</summary><dl><div><dt>Collection ID</dt><dd><code>{cid}</code></dd></div>{collection?.inputs.map((input, i) => <div key={i}><dt>{input.role}</dt><dd>{input.value}</dd></div>)}</dl></details>
      {location.itemId && location.view !== 'Sources' && <CollectionInspector cid={cid} detail={detail} loading={detailLoading} error={detailError} onClose={close} onRetry={() => setDetailAttempt(n => n + 1)} />}
    </>}
    {createOpen && <CreateCollection onClose={() => { setCreateOpen(false); modalButton.current?.focus() }} />}
    {startOpen && collection && <StartCollection collection={collection} busy={busy} onClose={() => setStartOpen(false)} onStart={async () => { await act('start'); setStartOpen(false) }} />}
  </section>
}
function CollectionCard({ collection: c }: { collection: Collection }) {
  const count = c.statistics.discovered || 0, analyzed = c.statistics.analyzed || 0, percent = count ? Math.round(analyzed / count * 100) : null
  return <article className="vic-collection-card"><a href={workspaceHash(c.collection_id, 'Overview')} aria-label={'Open collection: ' + c.name}><div className="vic-cover-mosaic">{c.summary?.covers?.length ? c.summary.covers.map(i => <MediaPoster key={i.item_id} item={i} compact />) : <div className="vic-cover-placeholder"><WorkspaceIcon type="video" /></div>}</div><div className="vic-card-body"><div className="vic-card-heading"><h3>{c.name}</h3><StateBadge state={c.status} /></div><p className="vic-muted">{c.summary?.platforms.map(platformName).join(' · ') || 'Cached collection'}</p><div className="vic-card-numbers"><strong>{count} <span>videos</span></strong><strong>{known(c.summary?.sources)} <span>sources</span></strong></div><progress value={analyzed} max={Math.max(1, count)} aria-label={`${c.name} analysis progress`} /><p className="vic-card-progress">{percent == null ? 'Awaiting discovery' : `${percent}% analyzed`}<span>{c.summary?.matched_pairs ?? 0} matched · {c.summary?.issues.reduce((sum, i) => sum + i.count, 0) ?? 0} issues</span></p><div className="vic-card-footer"><span>{c.summary?.references ?? 0} edited references</span><strong>Open collection <WorkspaceIcon type="arrow" /></strong></div></div></a></article>
}
function StateBadge({ state }: { state: string }) { return <span className={'vic-status state-' + state.toLowerCase()}>{active(state) && <i />}{state === 'DRAFT' ? 'Ready to analyze' : label(state)}</span> }
function VideoCard({ item, onOpen }: { item: CollectionItem; onOpen: (i: CollectionItem) => void }) {
  return <article className={'vic-video-card ' + (item.role === 'reference' ? 'is-reference' : '')}><button className="vic-video-open" aria-label={`Inspect ${item.role}: ${item.title || 'Untitled video'}`} onClick={() => onOpen(item)}><MediaPoster item={item} portrait={item.role === 'reference'} /><div className="vic-video-copy"><p className="vic-muted">{platformName(item.platform)}{item.media_available && ' · Cached'}</p><h3>{item.title || 'Untitled video'}</h3></div></button><div className="vic-video-meta">{item.role === 'source' ? <><span className={item.state === 'FAILED' ? 'vic-card-failed' : ''}>{item.state === 'FAILED' ? item.error?.code === 'AUTH_REQUIRED' ? 'Needs access' : 'Failed' : item.analysis ? 'Evidence recorded' : item.state === 'TRANSCRIBED' ? 'Transcript ready' : item.acquisition_analysis_pending ? 'Analysis queued' : 'Not analyzed'}</span><span>{item.linked_reference_count || 0} linked edits</span></> : <><span className={'vic-match-state verdict-' + (item.match?.verdict || 'pending')}>{matchLabel(item)}</span>{item.state === 'FAILED' ? <span className="vic-card-failed">{item.error?.code === 'AUTH_REQUIRED' ? 'Needs access' : 'Failed'}</span> : item.analysis ? <span>Evidence available</span> : item.state === 'TRANSCRIBED' ? <span>Transcript ready</span> : item.acquisition_analysis_pending ? <span>Analysis queued</span> : null}</>}</div>{item.role === 'source' && <div className="vic-mini-timeline" aria-label="Matched source spans">{item.source_spans?.length && item.duration_s ? item.source_spans.map((span, i) => <i key={i} style={{ left: `${Math.min(100, span.source_start_ms / 1000 / item.duration_s! * 100)}%`, width: `${Math.max(.7, (span.source_end_ms - span.source_start_ms) / 1000 / item.duration_s! * 100)}%` }} />) : <span>Alignment not established</span>}</div>}{item.role === 'reference' && <div className="vic-modality-row">{['Audio', 'Motion', 'B-roll', 'Text'].filter(name => item.coverage?.[(name === 'B-roll' ? 'broll' : name.toLowerCase()) + '_coverage']?.status === 'AVAILABLE' || item.coverage?.[(name === 'B-roll' ? 'broll' : name.toLowerCase()) + '_coverage']?.status === 'PARTIAL').map(name => <span key={name}>{name}</span>)}</div>}{item.source_identity_id && <a className="vic-text-link" href={'#video-intelligence/source/' + item.source_identity_id}>Open Source Workspace</a>}</article>
}
function Relationship({ source, onOpen, onMore }: { source: CollectionItem; onOpen: (i: CollectionItem) => void; onMore: () => void }) {
  const references = source.linked_references || []
  return <article className="vic-relationship"><div className="vic-relationship-source"><small>Full source</small><button onClick={() => onOpen(source)} aria-label={'Inspect source: ' + source.title}><MediaPoster item={source} /><h3>{source.title || 'Untitled source'}</h3></button></div><div className="vic-relationship-connector" aria-hidden="true"><i /><WorkspaceIcon type="arrow" /></div><div className="vic-relationship-edits">{references.length ? <><div className="vic-link-label">{source.linked_reference_count} verified linked edits</div><div className="vic-linked-cards">{references.slice(0, 4).map(r => <button key={r.item_id} onClick={() => onOpen(r)} aria-label={'Inspect reference: ' + r.title}><MediaPoster item={r} portrait compact /><span>{r.title}</span><small>{matchLabel(r)} · {timecode(r.duration_s)}</small></button>)}{(source.linked_reference_count || 0) > 4 && <button className="vic-more-edits" onClick={onMore}>+{(source.linked_reference_count || 0) - 4} more</button>}</div></> : <div className="vic-unlinked"><strong>No verified edits linked yet</strong><p>Source matching will connect the references to their original story.</p><button className="vic-text-button" onClick={onMore}>Browse references <WorkspaceIcon type="arrow" /></button></div>}</div></article>
}
function InsightsView({ data }: { data: Insights | null }) { const metric = (name: string, key: string, suffix = '') => <div key={key}><span>{name}</span><strong>{['broll_time_ratio','music_presence'].includes(key) && number(record(data?.[key]).value) != null ? `${Math.round(Number(record(data?.[key]).value) * 100)}%` : insightValue(data?.[key], suffix)}</strong><small>{Number((data?.[key] as { sample_count?: number })?.sample_count || 0)} references with recorded evidence</small></div>
  return <section className="vic-insights"><div className="vic-section-heading"><div><h2>Editing patterns</h2><p>Measured grammar from recorded references. No quality or virality score.</p></div></div><div className="vic-insight-metrics">{metric('Average edited length', 'average_duration', 's')}{metric('Cuts / 10s', 'cuts_per_10s')}{metric('B-roll time ratio', 'broll_time_ratio')}{metric('Music presence ratio', 'music_presence')}</div>{Object.keys(record(data?.multimodal_v2)).length > 0 && <><h3>Multimodal sample</h3><p className="vic-muted">Coverage-qualified reference observations. Candidate B-roll remains uncertain; unknown values are excluded from averages.</p><div className="vic-insight-metrics">{[['Caption changes / 10s','caption_changes_per_10s'],['Motion / 10s','motion_events_per_10s'],['SFX / 10s','sfx_events_per_10s'],['Candidate B-roll ratio','broll_time_ratio']].map(([name,key]) => { const sample=record(record(data?.multimodal_v2)[key]); return <div key={key}><span>{name}</span><strong>{insightValue(sample)}</strong><small>{Number(sample.sample_count || 0)} references with evidence</small></div> })}</div></>}<dl className="vic-insight-families">{[['Caption family','caption_family'],['Common opening','opening_type']].map(([name,key]) => <div key={key}><dt>{name}</dt><dd>{typeof record(data?.[key]).value === 'string' ? label(String(record(data?.[key]).value)) : 'Unknown'}</dd></div>)}</dl><div className="vic-learning-note"><WorkspaceIcon type="video" /><div><h3>{Number(data?.reference_dna_count || 0)} references have Reference DNA</h3><p>Unknown metrics stay unknown. Observations are distinct from human approval and eligibility to teach source editing.</p><a className="vic-text-link" href="#video-intelligence/learning">Open Learning →</a></div></div></section>
}
function Empty({ title, message }: { title: string; message: string }) { return <div className="vic-empty"><WorkspaceIcon type="video" /><h3>{title}</h3><p>{message}</p></div> }
function Loading() { return <p className="vic-loading" role="status">Loading videos…</p> }
function Pagination({ offset, total, change }: { offset: number; total: number; change: (offset: number) => void }) { return total ? <div className="vic-pagination"><span>{offset + 1}–{Math.min(offset + 12, total)} of {total}</span><div><button className="pc-button" disabled={!offset} onClick={() => change(Math.max(0, offset - 12))}>Previous</button><button className="pc-button" disabled={offset + 12 >= total} onClick={() => change(offset + 12)}>Next</button></div></div> : null }
function PreviewContent({ preview }: { preview: Preview }) { return <section className="vic-preview" aria-label="Collection preview"><h3>Collection preview</h3><div className="vic-preview-platforms">{['youtube', 'instagram', 'tiktok'].map(p => { const state = preview.platforms[p]; return <div key={p}><strong>{platformName(p)}</strong><span>{state?.references == null ? label(state?.status) : `${state.references} ${p === 'youtube' ? 'Shorts' : 'references'}`}</span>{p === 'youtube' && <small>{preview.youtube_long_form_discovered} full sources</small>}</div> })}</div><dl><div><dt>Already cached</dt><dd>{preview.already_cached}</dd></div><div><dt>Need download</dt><dd>{preview.need_download}</dd></div><div><dt>Estimated source duration</dt><dd>{hours(preview.estimated_source_hours)}</dd></div></dl>{!preview.discovery_complete && <p className="vic-preview-warning">Some platforms are unavailable. Their counts remain unknown.</p>}</section> }
function CreateCollection({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null), [name, setName] = useState(''), [youtube, setYoutube] = useState(''), [instagram, setInstagram] = useState(''), [tiktok, setTiktok] = useState(''), [extra, setExtra] = useState<string[]>([])
  const [preview, setPreview] = useState<Preview | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState('')
  useEffect(() => { const element = dialog.current, opener = document.activeElement as HTMLElement | null; element?.showModal(); return () => { element?.close(); requestAnimationFrame(() => { if (opener?.isConnected) opener.focus() }) } }, [])
  const config = () => ({ name, inputs: [...(youtube.trim() ? [{ kind: youtube.includes('playlist?') ? 'youtube_playlist' : 'youtube_channel', role: 'source', value: youtube.trim() }, ...(youtube.includes('playlist?') ? [] : [{ kind: 'creator', role: 'reference', value: youtube.trim() }])] : []), ...[instagram, tiktok].filter(v => v.trim()).map(value => ({ kind: 'creator', role: 'reference', value: value.trim() })), ...extra.filter(v => v.trim()).map(value => ({ kind: referenceInputKind(value.trim()), role: 'reference', value: value.trim() }))] })
  const change = (setter: (value: string) => void, value: string) => { setter(value); setPreview(null); setError('') }
  const inspect = async () => { setBusy(true); setError(''); try { setPreview((await request<{ preview: Preview }>('/preview', config())).preview) } catch (e) { setError(String(e)) } finally { setBusy(false) } }
  const start = async () => { if (!preview) return; setBusy(true); setError(''); try { const c = await request<Collection>('', config()); await request('/' + c.collection_id + '/discover?refresh=true', {}); await request('/' + c.collection_id + '/actions/start', {}); onClose(); window.location.hash = workspaceHash(c.collection_id, 'Overview') } catch (e) { setError(String(e)) } finally { setBusy(false) } }
  return <dialog ref={dialog} className="vic-create-dialog" aria-labelledby="vic-create-title" onCancel={event => { event.preventDefault(); if (!busy) onClose() }}><header><div><p className="pc-eyebrow">Video Intelligence</p><h2 id="vic-create-title">New collection</h2></div><button className="vic-icon-button" aria-label="Close new collection" disabled={busy} onClick={onClose}><WorkspaceIcon type="close" /></button></header><p className="vic-muted">Bring a creator’s sources and social edits into one collection.</p><form onSubmit={event => { event.preventDefault(); void inspect() }}>
    <label>Collection name<input required disabled={busy} autoFocus value={name} onChange={e => change(setName, e.target.value)} placeholder="e.g. Double Coverage" maxLength={160} /></label><fieldset disabled={busy}><legend>Creator sources</legend>{[['YouTube', youtube, setYoutube, 'Channel or playlist URL'], ['Instagram', instagram, setInstagram, 'Public profile URL'], ['TikTok', tiktok, setTiktok, 'Public profile URL']].map(([title, value, setter, placeholder]) => <label key={String(title)}><span>{String(title)}</span><input type="url" value={String(value)} onChange={event => change(setter as (v: string) => void, event.target.value)} placeholder={String(placeholder)} /></label>)}</fieldset>
    <div className="vic-optional-urls"><span>Optional references</span>{extra.map((url, i) => <label key={i}>Reference URL {i + 1}<input disabled={busy} type="url" value={url} onChange={event => { setExtra(previous => previous.map((v, n) => n === i ? event.target.value : v)); setPreview(null) }} /></label>)}<button className="vic-text-button" type="button" disabled={busy} onClick={() => { setExtra([...extra, '']); setPreview(null) }}><WorkspaceIcon type="plus" />Add URL</button></div>
    {error && <p className="vic-error" role="alert">{error}</p>}{preview && <PreviewContent preview={preview} />}
    <footer><span>{preview ? 'No media downloaded. Catalogs are checked again on start.' : 'Preview metadata first. Nothing is created yet.'}</span>{preview ? <button type="button" className="pc-button pc-button--primary" disabled={busy || preview.social_items_discovered + preview.youtube_long_form_discovered === 0} onClick={() => void start()}>{busy ? 'Starting…' : 'Start analysis'}</button> : <button type="submit" className="pc-button pc-button--primary" disabled={busy || !name.trim() || ![youtube, instagram, tiktok, ...extra].some(v => v.trim())}>{busy ? 'Checking public catalogs…' : 'Preview collection'}</button>}</footer>
  </form></dialog>
}
function StartCollection({ collection, onClose, onStart, busy }: { collection: Collection; onClose: () => void; onStart: () => Promise<void>; busy: boolean }) { const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { const element = dialog.current, opener = document.activeElement as HTMLElement | null; element?.showModal(); return () => { element?.close(); requestAnimationFrame(() => { if (opener?.isConnected) opener.focus() }) } }, [])
  return <dialog className="vic-create-dialog" ref={dialog} aria-labelledby="vic-start-title" onCancel={event => { event.preventDefault(); if (!busy) onClose() }}><header><h2 id="vic-start-title">Start {collection.name}</h2><button className="vic-icon-button" aria-label="Close start preview" onClick={onClose} disabled={busy}><WorkspaceIcon type="close" /></button></header>{collection.preview && <PreviewContent preview={collection.preview} />}<p className="vic-muted">Uses the existing saved analysis profile and cached evidence. Unavailable items remain explicit.</p><footer><button className="pc-button" onClick={onClose} disabled={busy}>Cancel</button><button className="pc-button pc-button--primary" disabled={busy} onClick={() => void onStart()}>{busy ? 'Starting…' : 'Start analysis'}</button></footer></dialog>
}
