import VideoIntelligenceLearning from './VideoIntelligenceLearning'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { LibraryAnalysisStatus, LibraryItem, ReferenceShort, ReferenceShortDetail, SourceIntelligence } from '../types'
import { counterpart, sourceStatusLabel, displayTitle, duration, evidenceStateLabel, mediaLabel, platformName, Poster, safeWebUrl, SourceActions } from './VideoIntelligenceLibrary'
import VideoIntelligenceArchiveSource from './VideoIntelligenceArchiveSource'
import VideoIntelligenceRemoveSource from './VideoIntelligenceRemoveSource'
import VideoIntelligenceAnalyze from './VideoIntelligenceAnalyze'
import VideoIntelligenceCompare from './VideoIntelligenceCompare'
import VideoIntelligenceShortDetail from './VideoIntelligenceShortDetail'
import VideoIntelligenceSourceShorts from './VideoIntelligenceSourceShorts'
import { useSourceEvidence } from './useSourceEvidence'
import { intelligenceHash } from './videoIntelligenceRoute'
import './VideoIntelligenceWorkspace.css'

type Props = { identityId: string; section: 'source' | 'analyze' | 'shorts' | 'short' | 'compare' | 'learning'; shortA?: string; shortB?: string; shortId?: string; onOpenShort: (shortId: string) => void; onOpenShorts: () => void; onOpenSource: () => void; onOpenLibrary: () => void; onOpenAnalysis: (identityId: string) => void; onOpenLearning: (sourceId: string) => void; onOpenCreator: (creatorId: number) => void; onOpenProject: (jobId: string) => void }
type Tab = 'overview' | 'analyze' | 'shorts' | 'compare' | 'learning'

export default function VideoIntelligenceSource({ identityId, section, shortId, shortA, shortB, onOpenShort, onOpenShorts, onOpenSource, onOpenLibrary, onOpenAnalysis, onOpenCreator, onOpenProject }: Props) {
  const [item, setItem] = useState<LibraryItem | null>(null)
  const [analysis, setAnalysis] = useState<LibraryAnalysisStatus | null>(null)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [acquiring, setAcquiring] = useState(false)
  const [acquisitionMessage, setAcquisitionMessage] = useState('')
  const acquisitionInFlight = useRef(false)
  const mounted = useRef(true)
  useEffect(() => { mounted.current = true; return () => { mounted.current = false } }, [])
  const download = async () => {
    if (acquisitionInFlight.current) return
    acquisitionInFlight.current = true; setAcquiring(true); setAcquisitionMessage('Downloading source…')
    try {
      const started = await api.acquireLibrarySource(identityId)
      if (started.status !== 'already') {
        if (!started.intake_id) throw new Error('Acquisition could not be started.')
        while (mounted.current) {
          const state = await api.librarySourceIntake(started.intake_id)
          if (!mounted.current) return
          if (state.status === 'failed') throw new Error(state.message || 'Download failed. Please retry.')
          if (state.status === 'saved') break
          setAcquisitionMessage(state.status === 'probing' ? 'Checking downloaded media…' : 'Downloading source…')
          await new Promise(resolve => window.setTimeout(resolve, 700))
        }
      }
      if (!mounted.current) return
      const source = await api.videoIntelligenceItem(identityId)
      setItem(source); setAcquisitionMessage(source.local_available ? 'Media available. Analyze when you’re ready.' : 'Download finished, but local media could not be resolved.')
    } catch (cause) {
      if (mounted.current) {
        let message = cause instanceof Error ? cause.message : 'Download could not be completed.'
        try { message = JSON.parse(message).detail || message } catch { /* existing downloader summary */ }
        setAcquisitionMessage(message)
      }
    } finally { acquisitionInFlight.current = false; if (mounted.current) setAcquiring(false) }
  }
  const [refresh, setRefresh] = useState(0)
  const [tab, setTab] = useState<Tab>(section === 'learning' ? 'learning' : section === 'compare' ? 'compare' : section === 'analyze' ? 'analyze' : section === 'shorts' || section === 'short' ? 'shorts' : 'overview')
  const [inspected, setInspected] = useState(section === 'analyze' || section === 'short')
  const evidence = useSourceEvidence(inspected && (analysis || actionError) ? identityId : null, analysis)
  const [intelligence, setIntelligence] = useState<SourceIntelligence | null>(null)
  const [intelligenceError, setIntelligenceError] = useState('')
  const [intelligenceAttempt, setIntelligenceAttempt] = useState(0)
  const intelligenceRevision = ['queued', 'running'].includes(analysis?.status || '') ? 'active' :
    `${analysis?.latest_run?.analysis_run_id || 'historical'}:${analysis?.analysis_state || analysis?.status || 'loading'}`
  useEffect(() => {
    if (!inspected || !analysis) return
    let active = true
    setIntelligenceError('')
    api.librarySourceIntelligence(identityId).then(value => { if (active) setIntelligence(value) })
      .catch(() => { if (active) setIntelligenceError('Source intelligence and run history could not load.') })
    return () => { active = false }
  }, [identityId, inspected, intelligenceRevision, intelligenceAttempt])
  const [shorts, setShorts] = useState<ReferenceShort[] | null>(null)
  const [shortsError, setShortsError] = useState('')
  const selectedShort = section === 'short' ? shorts?.find(short => short.short_id === shortId) || null : null
  const [details, setDetails] = useState<Record<string, ReferenceShortDetail>>({})
  const [detailErrors, setDetailErrors] = useState<Record<string, string>>({})
  const [detailRetry, setDetailRetry] = useState(0)
  const inspectShort = (short: ReferenceShort) => onOpenShort(short.short_id)
  const closeShort = () => {
    if (window.history.state?.viShortReturn) window.history.back()
    else onOpenShorts()
  }
  useEffect(() => {
    if (!selectedShort || details[selectedShort.short_id]) return
    let active = true
    const id = selectedShort.short_id
    api.libraryReferenceDetail(identityId, id).then(value => { if (active) { setDetails(previous => ({ ...previous, [id]: value })); setDetailErrors(previous => ({ ...previous, [id]: '' })) } })
      .catch(() => { if (active) setDetailErrors(previous => ({ ...previous, [id]: 'Recorded short evidence could not load.' })) })
    return () => { active = false }
  }, [identityId, selectedShort?.short_id, detailRetry])
  const comparePair = useRef({ a: shortA, b: shortB })
  if (section === 'compare') comparePair.current = { a: shortA, b: shortB }
  const [shortsRevision, setShortsRevision] = useState(0)
  const [learningRevision, setLearningRevision] = useState(0)
  const learningChanged = () => { setLearningRevision(n => n + 1); setShortsRevision(n => n + 1); setRefresh(n => n + 1) }
  const [learningVisited, setLearningVisited] = useState(section === 'learning')
  useEffect(() => { if (section === 'learning') setLearningVisited(true) }, [section])
  const [compareVisited, setCompareVisited] = useState(section === 'compare')
  useEffect(() => { if (section === 'compare') setCompareVisited(true) }, [section])
  const [matches, setMatches] = useState<LibraryItem[]>([])
  const [archiving, setArchiving] = useState(false)
  const [removing, setRemoving] = useState(false)
  useEffect(() => { setTab(section === 'learning' ? 'learning' : section === 'compare' ? 'compare' : section === 'analyze' ? 'analyze' : section === 'shorts' || section === 'short' ? 'shorts' : 'overview') }, [section])
  useEffect(() => { if (tab === 'analyze' || section === 'short') setInspected(true) }, [tab, section])
  useEffect(() => {
    let active = true
    let timer: number | undefined
    setError(''); setActionError('')
    const poll = async () => {
      try {
        const status = await api.libraryAnalysisStatus(identityId)
        if (!active) return
        setAnalysis(status)
        if (['queued', 'running'].includes(status.status)) timer = window.setTimeout(() => void poll(), 2000)
      } catch { if (active) setActionError('Analysis status could not load. Refresh status to retry.') }
    }
    api.videoIntelligenceItem(identityId).then(source => { if (active) setItem(source) })
      .catch(() => { if (active) setError('Source could not load. Return to Library or try again.') })
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [identityId, refresh])
  useEffect(() => {
    let active = true
    if (item?.match_evidence.some(link => link.status === 'probable' || link.status === 'conflict')) {
      api.videoIntelligenceLibrary('all').then(result => { if (active) setMatches(result.items) }).catch(() => {})
    }
    return () => { active = false }
  }, [item?.identity_id])
  useEffect(() => {
    let active = true
    api.libraryReferenceShorts(identityId).then(result => { if (active) setShorts(result.shorts) })
      .catch(() => { if (active) setShortsError('Reference shorts could not load. Reopen this source to retry.') })
    return () => { active = false }
  }, [identityId, shortsRevision])
  const analysisInFlight = useRef(false)
  const start = async (retry = false) => {
    if (analysisInFlight.current) return
    analysisInFlight.current = true
    setBusy(true); setActionError('')
    try { await (retry ? api.retryLibraryAnalysis(identityId) : api.analyzeLibrarySource(identityId)); setRefresh(value => value + 1); onOpenAnalysis(identityId) }
    catch (cause) {
      let message = cause instanceof Error ? cause.message : 'Analysis could not start. Check source media and try again.'
      try { message = JSON.parse(message).detail || message } catch { /* API summaries are already safe. */ }
      setActionError(typeof message === 'string' ? message : 'Analysis could not start. Check source media and try again.')
    }
    finally { analysisInFlight.current = false; setBusy(false) }
  }
  const restore = async () => {
    setBusy(true); setActionError('')
    try { await api.restoreLibrarySource(identityId); setItem(previous => previous ? { ...previous, visibility_state: 'active' } : previous) }
    catch { setActionError('Source could not be restored. Please try again.') }
    finally { setBusy(false) }
  }
  const overview = () => { setTab('overview'); onOpenSource() }
  const status = analysis?.status || 'unknown'
  const statusLabel = !analysis && !actionError ? 'Loading status…' : analysis ? sourceStatusLabel(analysis) : 'Analysis status unknown'
  const originalUrl = safeWebUrl(item?.normalized_url || null)
  const creatorId = item?.creator_catalog_metadata.find(row => row.creator_source_id != null)?.creator_source_id
  const learningCounts = item ? [[item.short_count, 'Reference shorts'], [item.training_example_count, 'Examples'], [item.review_count, 'Reviews'], [item.preference_count, 'Preferences'], [item.performance_record_count, 'Performance records']] as const : []
  return <section className="vi-workspace" aria-labelledby="vi-source-title">
    <header className="vi-workspace-header"><button className="pc-button vi-back-library" onClick={() => window.history.state?.viReviewReturn ? window.history.back() : onOpenLibrary()}>{window.history.state?.viReviewReturn ? '← Back to Review' : '← Back to Library'}</button>{item && <SourceActions item={item} busy={busy || acquiring} onOpen={overview} onAnalyze={() => onOpenAnalysis(identityId)} onArchive={() => setArchiving(true)} onRestore={() => void restore()} onRemove={() => setRemoving(true)} />}
      <div className="vi-workspace-title"><h1 id="vi-source-title">{item ? displayTitle(item) : 'Source workspace'}</h1>{item && <p>{platformName(item.platform)}<span>·</span>{item.creator || 'Creator not listed'}<span>·</span>{duration(item.duration_s)}</p>}</div>
      {item && <div className="vi-workspace-state"><span className={`is-${status}`} role="status">{statusLabel}</span>{item.visibility_state === 'archived' && <span>Archived</span>}<span>{mediaLabel(item)}</span>{item.short_count > 0 && <span>{item.short_count} reference shorts</span>}</div>}
    </header>
    {error ? <div className="vi-analyze-notice" role="alert"><p>{error}</p><button className="pc-button" onClick={() => setRefresh(value => value + 1)}>Try again</button></div> : !item ? <p role="status">Loading source…</p> : <>
      <div hidden={section === 'short'}><nav className="vi-workspace-tabs" aria-label="Source workspace"><button aria-current={tab === 'overview' ? 'page' : undefined} onClick={overview}>Overview</button><a href={intelligenceHash('analyze', identityId)} onClick={() => setTab('analyze')} aria-current={tab === 'analyze' ? 'page' : undefined}>Analyze</a><button aria-current={tab === 'shorts' ? 'page' : undefined} onClick={onOpenShorts}>Shorts{item.short_count ? ` (${item.short_count})` : ''}</button><a href={intelligenceHash('learning', identityId)} aria-current={tab === 'learning' ? 'page' : undefined}>Learning</a></nav>
      {actionError && <div className="vi-workspace-notice" role="alert"><p>{actionError}</p><button className="pc-button" onClick={() => setRefresh(value => value + 1)}>Refresh status</button></div>}
      {status === 'failed' && tab !== 'analyze' && <div className="vi-workspace-notice" role="alert"><p>{analysis?.error_summary || 'Analysis could not complete.'}</p><button className="pc-button" disabled={busy || !item.local_available} onClick={() => void start(true)}>{busy ? 'Starting…' : 'Retry analysis'}</button></div>}
      {inspected && <div hidden={tab !== 'analyze'}><VideoIntelligenceAnalyze item={item} analysis={analysis} evidence={evidence} referenceShorts={shorts} referencesError={shortsError} onInspect={inspectShort} intelligence={intelligence} intelligenceError={intelligenceError} onIntelligenceRetry={() => setIntelligenceAttempt(value => value + 1)} onRetryAnalysis={() => void start(true)} busy={busy} active={tab === 'analyze' && section !== 'short'} /></div>}
      {tab === 'overview' && <div className="vi-workspace-overview">
        <div className="vi-overview-preview"><Poster item={item} detail /><div className="vi-source-media-actions">
          {!item.local_available ? <><p className="pc-meta">Media not downloaded</p><button className="pc-button pc-button--primary" disabled={acquiring || busy || !originalUrl || item.identity_state === 'conflict'} onClick={() => void download()}>{acquiring ? 'Downloading…' : 'Download source'}</button>{!originalUrl && <p className="pc-meta">No supported original URL is available for acquisition.</p>}</> : status === 'completed' ? <button className="pc-button pc-button--primary" onClick={() => onOpenAnalysis(identityId)}>Open analysis</button> : !['running', 'queued'].includes(status) && <button className="pc-button pc-button--primary" disabled={busy || !analysis} onClick={() => void start(status === 'failed')}>{busy ? 'Starting…' : status === 'failed' ? 'Retry analysis' : 'Analyze source'}</button>}
          {acquisitionMessage && <p className="pc-meta" role="status">{acquisitionMessage}</p>}
          {creatorId != null && <button className="pc-button" onClick={() => onOpenCreator(Number(creatorId))}>Back to creator</button>}
        </div>{originalUrl && <a className="pc-button" href={originalUrl} target="_blank" rel="noreferrer">Open original source</a>}</div>
        <div><section className="vi-workspace-section"><h2>Overview</h2><dl className="vi-overview-facts"><div><dt>Media</dt><dd>{mediaLabel(item)}</dd></div>{learningCounts.filter(([count, label]) => count > 0 || label === 'Reference shorts').map(([count, label]) => <div key={label}><dt>{label}</dt><dd>{count}</dd></div>)}</dl></section>
          <section className="vi-workspace-section"><h2>Analysis evidence</h2><dl className="vi-overview-facts">{(['transcript', 'story', 'visual', 'audio'] as const).map(field => <div key={field}><dt>{field[0].toUpperCase() + field.slice(1)}</dt><dd>{evidenceStateLabel(analysis, field)}</dd></div>)}</dl></section>
          {item.match_evidence.filter(link => ['probable', 'conflict'].includes(link.status)).map(link => {
            const other = counterpart(item, link, matches)
            return <div className="vi-workspace-match" key={`${link.left}:${link.right}`}><strong>{link.status === 'conflict' ? 'Identity conflict' : 'Possible duplicate'}</strong><p>{link.status === 'conflict' ? 'Existing records disagree and remain separate.' : 'The platform video may match, but media identity has not been verified.'}</p>{other && <a href={intelligenceHash('source', other.identity_id)}>View linked source</a>}</div>
          })}
          {item.edit_timeline_refs.length > 0 && item.source_job_ids.length > 0 && <section className="vi-workspace-section"><h2>Linked work</h2><div className="vi-source-links">{item.edit_timeline_refs.length > 0 && item.source_job_ids.length > 0 && <button className="pc-button" onClick={() => onOpenProject(item.source_job_ids[0])}>Open project</button>}</div></section>}
          <details className="vi-workspace-technical"><summary>Technical metadata</summary><dl><dt>Identity</dt><dd>{item.identity_id}</dd><dt>Match state</dt><dd>{item.identity_state}</dd>{item.media_sha256 && <><dt>Media SHA-256</dt><dd>{item.media_sha256}</dd></>}<dt>Analysis jobs</dt><dd>{item.analyzer_job_ids.join(', ') || 'None linked'}</dd></dl></details>
        </div>
      </div>}
      {tab === 'shorts' && <VideoIntelligenceSourceShorts shorts={shorts} error={shortsError} onInspect={inspectShort} />}
      {compareVisited && <div hidden={tab !== 'compare'}><VideoIntelligenceCompare onPreferenceSaved={learningChanged} identityId={identityId} a={comparePair.current.a} b={comparePair.current.b} onSelect={(a, b) => { window.location.hash = intelligenceHash('compare', identityId, undefined, { a, b }) }} /></div>}
      {learningVisited && <div hidden={tab !== 'learning'}><VideoIntelligenceLearning identity={identityId} source={item} revision={learningRevision} onChanged={() => { setRefresh(n => n + 1); setShortsRevision(n => n + 1) }} /></div>}
      </div>
      {section === 'short' && !selectedShort && <div role="status" className="vi-analyze-notice"><p>{!shorts && !shortsError ? 'Loading reference short…' : shortsError || 'Short not found for this source. The source relationship could not be established.'}</p><button className="pc-button" onClick={onOpenShorts}>Back to source shorts</button></div>}
      {selectedShort && <VideoIntelligenceShortDetail key={selectedShort.short_id} item={item} short={selectedShort} evidence={evidence} detail={details[selectedShort.short_id] || null} error={detailErrors[selectedShort.short_id] || ''} onRetry={() => setDetailRetry(value => value + 1)} onBack={closeShort} onReviewSaved={learningChanged} />}
      <VideoIntelligenceArchiveSource item={archiving ? item : null} onClose={() => setArchiving(false)} onArchived={() => { setItem(previous => previous ? { ...previous, visibility_state: 'archived' } : previous); setArchiving(false) }} />
      <VideoIntelligenceRemoveSource item={removing ? item : null} onClose={() => setRemoving(false)} onRemoved={onOpenLibrary} />
    </>}
  </section>
}
