import { intelligenceHash } from './videoIntelligenceRoute'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { LibraryItem, ReferenceShort, ReferenceShortDetail } from '../types'
import type { SourceEvidenceResources } from './useSourceEvidence'
import { duration } from './VideoIntelligenceLibrary'
import { ReferenceShortFacts } from './VideoIntelligenceReferenceShort'
import VideoIntelligenceTimeline from './VideoIntelligenceTimeline'
import { sourceTracks, sourceTimeLabel } from './sourceTimeline'
import { momentEvidence } from './momentEvidence'
import { mappedTime } from './referenceShorts'
import VideoIntelligenceShortReview from './VideoIntelligenceShortReview'
import VideoIntelligenceRepairLineage from './VideoIntelligenceRepairLineage'

const panels = ['Story', 'Edit', 'Visual', 'Captions', 'Audio', 'Review', 'Performance'] as const
// Render recorded fields without interpreting their labels. Large arrays stay paged/collapsed.
function RecordedFields({ value }: { value: unknown }) {
  const [limit, setLimit] = useState(30)
  if (value == null) return <span className="pc-meta">Unknown / not recorded</span>
  if (Array.isArray(value)) return value.length ? <><ol className="vi-recorded-list">{value.slice(0, limit).map((row, index) => <li key={index}><RecordedFields value={row} /></li>)}</ol>{value.length > limit && <button className="pc-button" onClick={() => setLimit(n => n + 30)}>Show more ({value.length - limit})</button>}</> : <span className="pc-meta">No recorded entries (not evidence of absence)</span>
  if (typeof value === 'object') return <dl className="vi-recorded-fields">{Object.entries(value).map(([key, field]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{(key === 'source_s' || key === 'output_s') && Array.isArray(field) && field.length === 2 ? `${field[0].toFixed(3)}–${field[1].toFixed(3)}s` : field != null && typeof field === 'object' ? <details><summary>Recorded fields{Array.isArray(field) ? ` (${field.length})` : ''}</summary><RecordedFields value={field} /></details> : <RecordedFields value={field} />}</dd></div>)}</dl>
  return <span>{typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)}</span>
}
function timedEvidence(value: unknown, sourceTime: number, shortTime: number | null): unknown[] {
  if (!value || typeof value !== 'object') return []
  return Object.values(value).flatMap(group => Array.isArray(group) ? group.filter(row => {
    if (!row || typeof row !== 'object') return false
    const range = shortTime != null && Array.isArray(row.output_s) ? row.output_s : row.source_s
    const time = shortTime != null && Array.isArray(row.output_s) ? shortTime : sourceTime
    return Array.isArray(range) && time >= range[0] && time < range[1]
  }) : [])
}

function momentLabels(events: unknown[]) {
  return events.map(event => { const row = event as Record<string, unknown>; return [row.kind, row.reason, row.speaker_id != null ? `Speaker ${row.speaker_id}` : null].filter(Boolean).join(' · ') || 'Recorded timed observation' }).join('; ') || 'Unknown / not recorded at this moment'
}

type Props = { item: LibraryItem; short: ReferenceShort; evidence: SourceEvidenceResources; detail: ReferenceShortDetail | null; error: string; onRetry: () => void; onBack: () => void; onReviewSaved?: () => void }
export default function VideoIntelligenceShortDetail({ item, short, evidence, detail, error, onRetry, onBack, onReviewSaved }: Props) {
  const [reviewVersion, setReviewVersion] = useState(0)
  const [panel, setPanel] = useState<typeof panels[number]>(window.history.state?.viReviewReturn || window.history.state?.viReviewFocus ? 'Review' : 'Edit')
  const [time, setTime] = useState(short.retained_source_spans[0]?.source_start_s || 0)
  const [shortTime, setShortTime] = useState<number | null>(short.retained_source_spans[0]?.short_start_s ?? null)
  const [sourceFailed, setSourceFailed] = useState(false)
  const [shortFailed, setShortFailed] = useState(false)
  const backButton = useRef<HTMLButtonElement>(null)
  useEffect(() => { backButton.current?.focus({ preventScroll: true }); document.querySelector('.new-main')?.scrollTo({ top: 0 }) }, [])
  const sourcePlayer = useRef<HTMLVideoElement>(null)
  const shortPlayer = useRef<HTMLVideoElement>(null)
  const pendingSource = useRef<number | null>(time)
  const pendingShort = useRef<number | null>(shortTime)
  const tracks = useMemo(() => sourceTracks(evidence.story.data, evidence.transcript.data, evidence.visual.data, evidence.audio.data), [evidence.story.data, evidence.transcript.data, evidence.visual.data, evidence.audio.data])
  const moments = momentEvidence(tracks, time)
  const seek = (target: number) => {
    setTime(target)
    const mapped = mappedTime(short.retained_source_spans, target, 'source')
    setShortTime(mapped)
    pendingSource.current = target; pendingShort.current = mapped
    if (sourcePlayer.current?.readyState) sourcePlayer.current.currentTime = target
    if (mapped != null && shortPlayer.current?.readyState) shortPlayer.current.currentTime = mapped
  }
  const sourceMoved = (target: number) => { setTime(target); setShortTime(mappedTime(short.retained_source_spans, target, 'source')) }
  const shortMoved = (target: number) => { const mapped = mappedTime(short.retained_source_spans, target, 'short'); setShortTime(mapped == null ? null : target); if (mapped != null) setTime(mapped) }
  const caption = shortTime == null ? [] : detail?.caption_words.filter(word => shortTime >= word.start_ms / 1000 && shortTime < word.end_ms / 1000) || []
  const navigateTabs = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const next = event.key === 'ArrowRight' ? (index + 1) % panels.length : event.key === 'ArrowLeft' ? (index + panels.length - 1) % panels.length : event.key === 'Home' ? 0 : event.key === 'End' ? panels.length - 1 : null
    if (next == null) return
    event.preventDefault(); setPanel(panels[next]); document.getElementById(`vi-short-tab-${panels[next]}`)?.focus()
  }
  const fields = detail ? panel === 'Review' ? detail.reviews : panel === 'Performance' ? detail.performance : detail.evidence[({ Story: 'story_dna', Edit: 'edit_dna', Visual: 'visual_dna', Captions: 'caption_dna', Audio: 'audio_dna' } as const)[panel]] : null
  return <section className="vi-short-detail" aria-label="Reference short detail">
    <button ref={backButton} className="pc-button" onClick={onBack}>← Back to source workspace</button><a className="pc-button" href={intelligenceHash('compare', item.identity_id, undefined, { a: short.short_id })}>Compare with…</a>
    <header className="vi-short-detail-header"><h2>{short.display_title}</h2><p className="pc-meta">{short.origin}{short.platform ? ` · ${short.platform}` : ''} · {duration(short.duration_s)}</p><ReferenceShortFacts short={short} /></header>
    <VideoIntelligenceRepairLineage identity={item.identity_id} shortId={short.short_id} reviewVersion={reviewVersion} />
    <div className="vi-short-players"><div><h3 className="pc-card-title">Source</h3>{evidence.transcript.data?.media_url && !sourceFailed ? <video ref={sourcePlayer} src={evidence.transcript.data.media_url} controls playsInline preload="metadata" aria-label="Reference source player" onError={() => setSourceFailed(true)} onTimeUpdate={e => sourceMoved(e.currentTarget.currentTime)} onLoadedMetadata={e => { if (pendingSource.current != null) e.currentTarget.currentTime = pendingSource.current }} /> : <p className="pc-meta">Source playback unavailable</p>}</div><div><h3 className="pc-card-title">Reference short</h3>{short.media_url && !shortFailed ? <video ref={shortPlayer} src={short.media_url} poster={short.thumbnail_url || undefined} controls playsInline preload="metadata" aria-label="Reference short player" onError={() => setShortFailed(true)} onTimeUpdate={e => shortMoved(e.currentTarget.currentTime)} onLoadedMetadata={e => { if (pendingShort.current != null) e.currentTarget.currentTime = pendingShort.current }} /> : <p className="pc-meta">Short playback unavailable</p>}</div></div>
    <p className="pc-meta">{short.alignment_state === 'unavailable' ? 'Mapping unavailable. Players can be viewed independently.' : 'Linked seeking within recorded spans. Playback is independent; continuous synchronization is not enabled.'}</p>
    <VideoIntelligenceTimeline duration={item.duration_s || 0} currentTime={time} tracks={tracks} referenceShorts={[short]} referencesLoading={false} referencesError="" selectedShortId={short.short_id} onReferenceSelect={(_, span) => { if (span) seek(span.source_start_s) }} onSeek={seek} />
    <p className="pc-meta vi-short-legend">KEEP · solid &nbsp; VERIFIED REMOVE · red outline &nbsp; UNRESOLVED GAP · dashed &nbsp; MOVE / REORDER · dotted (only recorded evidence)</p>
    <div className="vi-inspector-zone"><aside className="vi-moment-inspector"><h3>Selected moment</h3><p>Source {sourceTimeLabel(time)} · Short {shortTime == null ? 'Unmapped' : sourceTimeLabel(shortTime)}</p><dl>{moments.map(moment => <div key={moment.name}><dt>Source {moment.name}</dt><dd>{moment.event ? `${moment.event.type}: ${moment.event.label}` : 'Unknown'}</dd></div>)}<div><dt>Short captions</dt><dd>{caption.length ? caption.map(word => word.text).join(' ') : 'Unknown / not recorded at this moment'}</dd></div><div><dt>Short visual</dt><dd>{momentLabels(timedEvidence(detail?.evidence.visual_dna, time, shortTime))}</dd></div><div><dt>Short audio</dt><dd>{momentLabels(timedEvidence(detail?.evidence.audio_dna, time, shortTime))}</dd></div></dl><details><summary>Mapping provenance</summary><RecordedFields value={short.provenance} /></details></aside>
    <section className="vi-short-evidence"><div className="vi-inspector-tabs" role="tablist" aria-label="Reference evidence">{panels.map((name, index) => <button role="tab" id={`vi-short-tab-${name}`} aria-controls="vi-short-panel" aria-selected={panel === name} tabIndex={panel === name ? 0 : -1} onKeyDown={event => navigateTabs(event, index)} key={name} onClick={() => setPanel(name)}>{name}</button>)}</div><div hidden={panel === 'Review'} id={panel === 'Review' ? undefined : 'vi-short-panel'} role="tabpanel" aria-labelledby={`vi-short-tab-${panel}`} className="vi-short-evidence-body" key={panel}><h3>{panel} · {panel === 'Performance' ? 'raw platform context' : 'recorded short evidence'}</h3>{panel === 'Performance' && <p className="pc-meta">Performance is recorded platform context, not a quality judgment.</p>}{error ? <p role="alert">{error} <button className="pc-button" onClick={onRetry}>Retry</button></p> : !detail ? <p role="status">Loading recorded evidence…</p> : fields == null || Array.isArray(fields) && !fields.length ? <p className="pc-meta">{panel} evidence not available.</p> : <RecordedFields value={fields} />}{panel === 'Captions' && detail?.caption_words.length ? <details><summary>Cached caption words ({detail.caption_words.length})</summary><RecordedFields value={detail.caption_words} /></details> : null}</div><VideoIntelligenceShortReview shortId={short.short_id} active={panel === 'Review'} onReviewSaved={() => { setReviewVersion(n => n + 1); onReviewSaved?.() }} /></section>
    </div>
  </section>
}
