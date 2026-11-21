import { ClipPoster } from '../design-system/ClipPoster'
import { redesignedUI, safeUserMessage } from '../design-system/redesign'
import { JobProof } from '../design-system/JobProof'
import { useMemo, useState } from 'react'
import type { Clip, JobResults, ProjectLifecycle, RenderOutput } from '../types'
import { api } from '../api'
import {templateFor} from '../creativeTemplates'
import GoldRetentionModal from './GoldRetentionModal'

type Props = {
  results: JobResults
  lifecycle?: ProjectLifecycle | null
  onBack: () => void
  onCreateClips: () => void
  onOpenClipDetails: (index: number) => void
  onEditClip: (index: number) => void
  onOpenAnalytics: () => void
  onOpenCampaigns: () => void
}
type ReviewFilter = 'all' | 'unreviewed' | 'approved' | 'rejected'
type DurationFilter = 'all' | 'under30' | '30to60' | 'over60'
type Sort = 'recommended' | 'score' | 'duration' | 'source'
type ClipRow = { out: RenderOutput; clip?: Clip; ordinal: number }

function time(seconds: number): string {
  const total = Math.max(0, Math.floor(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor(total % 3600 / 60)
  const rest = String(total % 60).padStart(2, '0')
  return hours ? `${hours}:${String(minutes).padStart(2, '0')}:${rest}` : `${minutes}:${rest}`
}

function sourcePlatform(source?: string): string | null {
  if (!source) return null
  try {
    const host = new URL(source).hostname.toLowerCase()
    if (host === 'youtu.be' || host === 'youtube.com' || host.endsWith('.youtube.com')) return 'YouTube'
    if (host === 'tiktok.com' || host.endsWith('.tiktok.com')) return 'TikTok'
    if (host === 'instagram.com' || host.endsWith('.instagram.com')) return 'Instagram'
    return 'Web source'
  } catch { return 'Local video' }
}

function Icon({ name }: { name: 'back' | 'chart' | 'clips' | 'campaign' | 'download' | 'video' | 'play' | 'edit' | 'check' | 'close' | 'arrow' }) {
  const paths = {
    back: <path d="m14 5-7 7 7 7M7 12h14" />,
    chart: <><path d="M4 19h16M7 16V9m5 7V5m5 11v-4" /></>,
    clips: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M8 4v16m8-16v16" /></>,
    campaign: <><rect x="4" y="4" width="16" height="16" rx="2" /><path d="M8 9h8M8 13h8M8 17h5" /></>,
    download: <><path d="M12 3v12m-4-4 4 4 4-4M4 17v3h16v-3" /></>,
    video: <><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m10 9 5 3-5 3z" /></>,
    play: <path d="m9 6 9 6-9 6z" />,
    edit: <><path d="M12 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7" /><path d="m11 15-2 1 1-3L19 4a2 2 0 0 1 3 3z" /></>,
    check: <path d="m4 12 5 5L20 6" />,
    close: <path d="M5 5 19 19M19 5 5 19" />,
    arrow: <path d="M5 12h14m-6-6 6 6-6 6" />,
  }
  return <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>
}

function ClipCard({ row, jobId, approved, rejected, onOpenDetails, onEdit, onApprove, onReject }: {
  row: ClipRow; jobId: string; approved: boolean; rejected: boolean
  onOpenDetails: () => void; onEdit: () => void; onApprove: () => void; onReject: () => void
}) {
  const { out, clip, ordinal } = row
  const label = out.template_id ? `Moment ${(out.source_clip_index ?? out.clip)+1} · ${templateFor(out.template_id).name}` : `Clip ${String(ordinal).padStart(2, '0')}`
  const headline = clip?.headline?.trim()
  const hook = clip?.hook_line?.trim()
  const summary = clip?.summary?.trim()
  const score = Math.round(clip?.score ?? out.score)
  return <article className={`pc-clip-card pc-surface${approved ? ' is-approved' : rejected ? ' is-rejected' : ''}`}>
    <button className="pc-clip-preview" type="button" onClick={onOpenDetails} aria-label={`Preview ${label}`}>
      {redesignedUI ? <ClipPoster output={out} /> : <video src={api.previewUrl(jobId, out.clip)} poster={out.thumbnail_path ? api.fileUrl(out.thumbnail_path) : undefined} muted playsInline preload={out.thumbnail_path ? 'none' : 'metadata'} aria-hidden="true" />}
      <span className="pc-clip-play"><Icon name="play" /></span>
      <span className="pc-clip-duration pc-data">{time(out.duration)}</span>
    </button>
    <div className="pc-clip-content">
      <div className="pc-clip-overline"><span>{label}</span>{approved && <span className="pc-review-state is-approved">Approved in this view</span>}{rejected && <span className="pc-review-state is-rejected">Rejected in this view</span>}</div>
      <h3 className="pc-card-title"><button type="button" onClick={onOpenDetails}>{headline || label}</button></h3>
      {hook && <p className="pc-clip-hook"><span>{redesignedUI ? 'Hook' : 'Opening'}</span> {hook}</p>}
      {redesignedUI
        ? <>{(clip?.why_it_hits?.[0] || clip?.story_angle || summary) && <p className="pc-clip-summary">{clip?.why_it_hits?.[0] || clip?.story_angle || summary}</p>}</>
        : <p className="pc-clip-summary">{summary || 'No transcript excerpt available.'}</p>}
      <div className="pc-clip-facts pc-meta"><span>{time(out.duration)} clip</span>{clip && <span>{time(clip.start)}–{time(clip.end)} in source</span>}</div>
      {!redesignedUI && Number.isFinite(score) && <div className="pc-clip-score pc-meta" title="Relative ranking used for clip selection; not a prediction of audience performance.">Selection score <strong>{score}</strong><span className="pc-sr-only">. A relative ranking used for clip selection, not a prediction of audience performance.</span></div>}
      <div className="pc-clip-actions">
        <button type="button" className="pc-button pc-button--primary" onClick={onEdit}><Icon name="edit" /> Edit clip</button>
        <a className="pc-button pc-clip-download" href={api.downloadUrl(jobId, out.clip)} aria-label={`Download ${label}`} title={`Download ${label}`}><Icon name="download" /></a>
        <details className="pc-review-menu"><summary className="pc-button" aria-label={`Review ${label}`}>Review</summary><div className="pc-review-options"><button type="button" aria-pressed={approved} onClick={onApprove}><Icon name="check" /> {approved ? 'Undo approval' : 'Mark approved'}</button><button type="button" aria-pressed={rejected} onClick={onReject}><Icon name="close" /> {rejected ? 'Undo rejection' : 'Mark rejected'}</button>{!redesignedUI && <p>Review marks stay in this view only.</p>}</div></details>
      </div>
    </div>
  </article>
}

export default function ProjectClips({ results, lifecycle, onBack, onCreateClips, onOpenClipDetails, onEditClip, onOpenAnalytics, onOpenCampaigns }: Props) {
  const outputs = results.render?.outputs ?? []
  const clips = results.score?.clips ?? []
  const title = results.ingest?.title || lifecycle?.title || 'Untitled project'
  const source = lifecycle?.source || ''
  const sourceUrl = /^https?:\/\//i.test(source) ? source : null
  const platform = sourcePlatform(source)
  const generationState = !outputs.length ? 'No renders yet' : lifecycle?.rendered ? 'Generation complete' : 'Clips available'
  const [approved, setApproved] = useState<Set<number>>(new Set())
  const [rejected, setRejected] = useState<Set<number>>(new Set())
  const [listView, setListView] = useState(false)
  const [feedbackMessage, setFeedbackMessage] = useState('')
  const [reviewing, setReviewing] = useState(false)
  const [compare, setCompare] = useState<number | null>(null)
  const [selecting, setSelecting] = useState(false)
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [search, setSearch] = useState('')
  const [showGoldModal, setShowGoldModal] = useState(false)
  const [reviewFilter, setReviewFilter] = useState<ReviewFilter>('all')
  const [durationFilter, setDurationFilter] = useState<DurationFilter>('all')
  const [sort, setSort] = useState<Sort>('recommended')

  const visible = useMemo(() => {
    const needle = search.trim().toLocaleLowerCase()
    return outputs.map((out, index): ClipRow => ({ out, clip: clips[out.source_clip_index ?? out.clip], ordinal: index + 1 }))
      .filter(({ out, clip, ordinal }) =>
        (!needle || [clip?.headline, clip?.hook_line, clip?.summary, `clip ${ordinal}`, `clip ${String(ordinal).padStart(2, '0')}`].some(text => text?.toLocaleLowerCase().includes(needle))) &&
        (reviewFilter === 'all' || reviewFilter === 'approved' && approved.has(out.clip) || reviewFilter === 'rejected' && rejected.has(out.clip) || reviewFilter === 'unreviewed' && !approved.has(out.clip) && !rejected.has(out.clip)) &&
        (durationFilter === 'all' || durationFilter === 'under30' && out.duration < 30 || durationFilter === '30to60' && out.duration >= 30 && out.duration <= 60 || durationFilter === 'over60' && out.duration > 60))
      .sort((a, b) => sort === 'score' ? (b.clip?.score ?? b.out.score) - (a.clip?.score ?? a.out.score) || a.ordinal - b.ordinal
        : sort === 'duration' ? b.out.duration - a.out.duration || a.ordinal - b.ordinal
          : sort === 'source' ? (a.clip?.start ?? a.ordinal) - (b.clip?.start ?? b.ordinal) || a.ordinal - b.ordinal
            : a.ordinal - b.ordinal)
  }, [outputs, clips, search, reviewFilter, durationFilter, sort, approved, rejected])
  const reviewOptions: Array<{ value: ReviewFilter; label: string; count: number }> = [
    { value: 'all', label: 'All clips', count: outputs.length },
    { value: 'unreviewed', label: 'To review', count: outputs.filter(out => !approved.has(out.clip) && !rejected.has(out.clip)).length },
    { value: 'approved', label: 'Approved', count: approved.size },
    { value: 'rejected', label: 'Rejected', count: rejected.size },
  ]
  const hasFilters = !!search || reviewFilter !== 'all' || durationFilter !== 'all'
  const toggleApprove = (clipIndex: number) => {
    setApproved(previous => { const next = new Set(previous); next.has(clipIndex) ? next.delete(clipIndex) : next.add(clipIndex); return next })
    setRejected(previous => { const next = new Set(previous); next.delete(clipIndex); return next })
  }
  const toggleReject = (clipIndex: number) => {
    setRejected(previous => { const next = new Set(previous); next.has(clipIndex) ? next.delete(clipIndex) : next.add(clipIndex); return next })
    setApproved(previous => { const next = new Set(previous); next.delete(clipIndex); return next })
  }
  async function recordReview(clipIndex: number, label: 'approved' | 'rejected') {
    if (!redesignedUI) { (label === 'approved' ? toggleApprove : toggleReject)(clipIndex); return }
    if (reviewing) return
    setReviewing(true)
    setFeedbackMessage('')
    try {
      const selectedState = label === 'approved' ? approved : rejected
      const removed = selectedState.has(clipIndex)
      const toggle = label === 'approved' ? toggleApprove : toggleReject
      await api.submitClipFeedback(results.job_id, clipIndex, removed ? 'neutral' : label)
      toggle(clipIndex)
      setFeedbackMessage(removed ? 'Review cleared.' : 'Review saved.')
    } catch (error) {
      setFeedbackMessage(safeUserMessage(error instanceof Error ? error.message : null, 'Could not save the review.'))
    } finally { setReviewing(false) }
  }

  const variants = outputs.filter(out => out.source_clip_index != null && out.output_variant_id && out.source_clip_index === compare)
  const comparable = [...new Set(outputs.filter(out => out.source_clip_index != null && out.output_variant_id).map(out => out.source_clip_index!))]
    .filter(index => new Set(outputs.filter(out => out.source_clip_index === index).map(out => out.output_variant_id).filter(Boolean)).size > 1)
  const resetFilters = () => { setSearch(''); setReviewFilter('all'); setDurationFilter('all') }

  return <div className="project-view media-gallery-theme">
    <aside className="project-view-side" aria-label="Project navigation">
      <div className="project-view-brand"><span className="new-brand-mark" aria-hidden="true">✦</span><span>ideogen.</span></div>
      <button type="button" className="project-back" onClick={onBack} title="Back to workspace"><Icon name="back" /> Back to workspace</button>
      <nav className="project-view-nav" aria-label="Project sections">
        <button type="button" onClick={onOpenAnalytics} title="Analytics"><Icon name="chart" /> Analytics</button>
        <span className="selected" aria-current="page" title="Clips"><Icon name="clips" /> Clips</span>
        <button type="button" onClick={onOpenCampaigns} title="Campaigns"><Icon name="campaign" /> Campaigns</button>
      </nav>
    </aside>
    <main className="project-view-main">
      <header className="project-view-head"><div><div className="project-header-meta"><p className="pc-eyebrow">Project / Generated clips</p><span className={`project-generation-state${outputs.length ? '' : ' is-empty'}`}>{generationState}</span></div><h1 className="pc-page-title">{title}</h1><p className="pc-body">{outputs.length} generated clip{outputs.length === 1 ? '' : 's'}{results.ingest?.probe ? ` · ${time(results.ingest.probe.duration_sec)} source video` : ''}</p></div><div className="project-head-actions"><button type="button" className="pc-button" onClick={() => setShowGoldModal(true)}>{redesignedUI ? 'Reference edits' : '✦ Gold DNA'}</button><button type="button" className="pc-button pc-button--primary" onClick={onCreateClips} title="Open workspace to create clips">Create clips <Icon name="arrow" /></button><button type="button" className="pc-button" onClick={onOpenCampaigns}>Campaigns</button></div></header>
      <section className="project-source pc-surface" aria-label="Source video"><div className="project-source-art">{lifecycle?.thumbnail_url ? <img src={lifecycle.thumbnail_url} alt="" /> : <Icon name="video" />}</div><div className="project-source-info"><span className="pc-eyebrow">Source video</span><strong>{title}</strong><p className="pc-meta">{platform || 'Source'}{results.ingest?.probe ? ` · ${time(results.ingest.probe.duration_sec)}` : ''} · {results.score ? 'Selection complete' : 'Selection unavailable'}</p></div><div className="project-source-count"><strong>{outputs.length}</strong><span>Generated clips</span></div>{sourceUrl && <a href={sourceUrl} target="_blank" rel="noreferrer" className="project-source-link">Open source <Icon name="arrow" /></a>}</section>
      {redesignedUI && lifecycle?.status === 'failed' && <p className="cz-error">Some clips could not be rendered. <a href={`#project/${encodeURIComponent(results.job_id)}/lifecycle`}>View progress and retry</a></p>}
      <section className="project-clips" aria-labelledby="project-clips-title"><div className="project-clip-toolbar"><div><h2 className="pc-section-title" id="project-clips-title">Generated clips</h2><p className="pc-meta">{visible.length} of {outputs.length} shown</p></div><div className="project-clip-filters"><label><span className="pc-sr-only">Search clips</span><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Search clips" /></label><label><span className="pc-sr-only">Duration</span><select value={durationFilter} onChange={event => setDurationFilter(event.target.value as DurationFilter)}><option value="all">All durations</option><option value="under30">Under 30s</option><option value="30to60">30–60s</option><option value="over60">Over 60s</option></select></label><label><span className="pc-sr-only">Sort clips</span><select value={sort} onChange={event => setSort(event.target.value as Sort)}><option value="recommended">Recommended order</option><option value="score">Selection score</option><option value="duration">Duration</option><option value="source">Source order</option></select></label></div></div>
        {outputs.length > 0 && (
          <div className="workspace-filter-bar" role="group" aria-label="Clip review filters">
            {reviewOptions.map(option => (
              <button type="button" key={option.value} aria-pressed={reviewFilter === option.value}
                onClick={() => setReviewFilter(option.value)}>{option.label}<small>{option.count}</small></button>
            ))}
          </div>
        )}
        {redesignedUI && !!outputs.length && <div className="cz-review-actions" aria-label="Clip view and actions">
          <button type="button" className="pc-button" aria-pressed={!listView} onClick={() => setListView(false)}>Grid</button>
          <button type="button" className="pc-button" aria-pressed={listView} onClick={() => setListView(true)}>List</button>
          <button type="button" className="pc-button" aria-pressed={selecting} onClick={() => { setSelecting(!selecting); setSelected(new Set()) }}>{selecting ? 'Cancel selection' : 'Select clips'}</button>
          {selecting && <span>{selected.size} selected</span>}
          {comparable.length > 0 && <label className="cz-compare-control">Compare layouts <select value={compare ?? ''} onChange={event => setCompare(event.target.value ? Number(event.target.value) : null)}>
            <option value="">Choose a moment</option>{comparable.map(index => <option value={index} key={index}>Moment {index + 1}</option>)}
          </select></label>}
        </div>}
        {redesignedUI && selecting && selected.size > 0 && <details className="cz-info"><summary>Download selected clips</summary><ul>
          {outputs.filter(out => selected.has(out.clip)).map(out => <li key={out.clip}><a href={api.downloadUrl(results.job_id, out.clip)}>Download clip {out.clip + 1}</a></li>)}
        </ul></details>}
        {redesignedUI && compare != null && <section className="cz-info"><h3>Layout variants</h3><div className="cz-compare-grid">
          {variants.map(out => <figure key={out.clip}><video controls playsInline preload="none" src={api.previewUrl(results.job_id, out.clip)}
            poster={out.thumbnail_path ? api.fileUrl(out.thumbnail_path) : undefined} />
          <figcaption>{out.template_id ? templateFor(out.template_id).name : `Clip ${out.clip + 1}`}</figcaption></figure>)}</div></section>}
        {feedbackMessage && <p role="status">{feedbackMessage}</p>}
        {visible.length ? <div className={`project-clips-grid${listView ? ' cz-clip-list' : ''}`}>{visible.map(row => <div key={row.out.clip}>
          {selecting && <label className="cz-clip-select"><input type="checkbox" checked={selected.has(row.out.clip)} onChange={() => setSelected(previous => {
            const next = new Set(previous); next.has(row.out.clip) ? next.delete(row.out.clip) : next.add(row.out.clip); return next
          })} /> Select clip {row.ordinal}</label>}
          <ClipCard key={row.out.clip} row={row} jobId={results.job_id} approved={approved.has(row.out.clip)} rejected={rejected.has(row.out.clip)} onOpenDetails={() => onOpenClipDetails(row.out.clip)} onEdit={() => onEditClip(row.out.clip)} onApprove={() => void recordReview(row.out.clip, 'approved')} onReject={() => void recordReview(row.out.clip, 'rejected')} /></div>)}</div> : <div className="project-clips-empty pc-surface"><h3>{outputs.length ? 'No clips match these filters' : 'No rendered clips yet'}</h3><p>{outputs.length ? 'Try a different search or filter.' : 'Create clips from the workspace to get started.'}</p>{hasFilters && <button type="button" className="pc-button" onClick={resetFilters}>Clear filters</button>}</div>}
      </section>
      {redesignedUI && <JobProof jobId={results.job_id} results={results} />}
    </main>
    {showGoldModal && <GoldRetentionModal onClose={() => setShowGoldModal(false)} />}
  </div>
}
