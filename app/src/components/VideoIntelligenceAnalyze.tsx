import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent } from 'react'
import type { LibraryAnalysisStatus, LibraryItem, ReferenceShort, ReferenceSourceSpan, SourceIntelligence } from '../types'
import { displayTitle, Poster, evidenceStateLabel } from './VideoIntelligenceLibrary'
import type { SourceEvidenceResources } from './useSourceEvidence'
import VideoIntelligenceSourceIntelligence from './VideoIntelligenceSourceIntelligence'
import VideoIntelligenceTranscript from './VideoIntelligenceTranscript'
import VideoIntelligenceStory from './VideoIntelligenceStory'
import VideoIntelligenceVisual from './VideoIntelligenceVisual'
import VideoIntelligenceAudio from './VideoIntelligenceAudio'
import VideoIntelligenceTimeline from './VideoIntelligenceTimeline'
import { sourceTracks, sourceTimeLabel } from './sourceTimeline'
import { momentEvidence } from './momentEvidence'
import { referenceMoments } from './referenceShorts'
import VideoIntelligenceReferenceShort from './VideoIntelligenceReferenceShort'
import './VideoIntelligenceAnalyze.css'

type Props = { item: LibraryItem; analysis: LibraryAnalysisStatus | null; evidence: SourceEvidenceResources; referenceShorts: ReferenceShort[] | null; referencesError: string; onInspect: (short: ReferenceShort) => void; intelligence: SourceIntelligence | null; intelligenceError: string; onIntelligenceRetry: () => void; onRetryAnalysis: () => void; busy: boolean; active?: boolean }
const evidencePanels = ['Transcript', 'Story', 'Visual', 'Audio'] as const
const panels = [...evidencePanels, 'Intelligence', 'Runs'] as const
const stages: Record<string, string> = { ingest: 'Preparing media', asr: 'Transcribing', diarize: 'Identifying speakers', events: 'Analyzing audio', source_analysis: 'Analyzing story and visuals' }

export default function VideoIntelligenceAnalyze({ item, analysis, evidence, referenceShorts, referencesError, onInspect, intelligence, intelligenceError, onIntelligenceRetry, onRetryAnalysis, busy, active = true }: Props) {
  const [panel, setPanel] = useState<typeof panels[number]>('Transcript')
  const [currentTime, setCurrentTime] = useState(0)
  const [mediaDuration, setMediaDuration] = useState(0)
  const [mediaFailed, setMediaFailed] = useState(false)
  const [reference, setReference] = useState<{ short: ReferenceShort; span: ReferenceSourceSpan | null } | null>(null)
  const player = useRef<HTMLVideoElement>(null)
  useEffect(() => { if (!active) player.current?.pause() }, [active])
  const pendingSeek = useRef<number | null>(null)
  const mediaUrl = evidence.transcript.data?.media_url
  const tracks = useMemo(() => sourceTracks(evidence.story.data, evidence.transcript.data, evidence.visual.data, evidence.audio.data),
    [evidence.story.data, evidence.transcript.data, evidence.visual.data, evidence.audio.data])
  const moment = useMemo(() => momentEvidence(tracks, currentTime), [tracks, currentTime])
  const referencesAtMoment = useMemo(() => referenceMoments(referenceShorts || [], currentTime), [referenceShorts, currentTime])
  const sourceDuration = mediaDuration || (item.duration_s && Number.isFinite(item.duration_s) ? item.duration_s : 0)
  useEffect(() => { setMediaFailed(false) }, [mediaUrl])
  const seek = (seconds: number) => {
    if (!Number.isFinite(seconds) || seconds < 0) return
    const target = Math.min(seconds, sourceDuration || seconds)
    setCurrentTime(target)
    if (!player.current || player.current.readyState < 1) { pendingSeek.current = target; return }
    player.current.currentTime = target
  }
  const navigateTabs = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    const next = event.key === 'ArrowRight' ? (index + 1) % panels.length : event.key === 'ArrowLeft' ? (index + panels.length - 1) % panels.length
      : event.key === 'Home' ? 0 : event.key === 'End' ? panels.length - 1 : null
    if (next == null) return
    event.preventDefault(); setPanel(panels[next])
    document.getElementById(`vi-inspector-${panels[next].toLowerCase()}`)?.focus()
  }
  const shared = { canSeek: sourceDuration > 0, onSeek: seek }
  return <div className="vi-analyze-workstation" aria-label="Source analysis workstation">
    <section className="vi-viewer-zone" aria-label="Source viewer">
      <div className="vi-analyze-preview">{mediaUrl && !mediaFailed ? <video ref={player} src={mediaUrl} controls playsInline preload="metadata" aria-label={`Source video: ${displayTitle(item)}`}
        onError={() => setMediaFailed(true)} onTimeUpdate={event => setCurrentTime(event.currentTarget.currentTime)} onSeeked={event => setCurrentTime(event.currentTarget.currentTime)}
        onLoadedMetadata={event => { if (Number.isFinite(event.currentTarget.duration)) setMediaDuration(event.currentTarget.duration); if (pendingSeek.current != null) { seek(pendingSeek.current); pendingSeek.current = null } }} />
        : <Poster item={item} detail />}{mediaFailed && <p className="pc-meta">Playback unavailable. Cached evidence remains readable.</p>}</div>
      <aside className="vi-viewer-status"><h2>Evidence availability</h2><dl>{evidencePanels.map(label => {
        const field = label.toLowerCase() as keyof SourceEvidenceResources
        const state = evidence[field].error ? 'Unknown' : evidenceStateLabel(analysis, field)
        return <div key={field}><dt>{label}</dt><dd className={state === 'Available' ? 'is-available' : ''}>{state}</dd></div>
      })}</dl>{['running', 'queued'].includes(analysis?.status || '') && <p className="pc-meta" role="status">{analysis?.current_stage ? stages[analysis.current_stage] || 'Processing' : 'Queued'}{analysis?.status === 'running' && analysis.progress != null ? ` · ${Math.round(analysis.progress * 100)}% of stage` : ''}</p>}
        {analysis?.job_id && <details className="vi-analysis-provenance"><summary>Analysis provenance</summary><p className="pc-meta">Cached source evidence · {analysis.profile || 'Existing analysis run'}</p><code>{analysis.job_id}</code></details>}
      </aside>
    </section>
    {sourceDuration > 0 ? <VideoIntelligenceTimeline duration={sourceDuration} currentTime={currentTime} tracks={tracks} referenceShorts={referenceShorts || []} referencesLoading={!referenceShorts && !referencesError} referencesError={referencesError} selectedShortId={reference?.short.short_id || null} onReferenceSelect={(short, span) => setReference({ short, span })} onSeek={seek} />
      : <p className="pc-meta">Timeline available once source duration is known.</p>}
    <section className="vi-inspector-zone" aria-label="Evidence inspector">
      <aside className="vi-moment-inspector"><h2>Moment <output aria-label="Moment timestamp">{sourceTimeLabel(currentTime)}</output></h2><dl>{moment.map(({ name, event }) => <div key={name}><dt>{name === 'Speech' ? 'Transcript' : name === 'Story' ? 'Story role' : `${name} event`}</dt><dd title={event?.label}>{event ? name === 'Story' ? event.type.replaceAll('_', ' ') : event.label : 'Unknown'}</dd></div>)}</dl>{referencesAtMoment.length > 0 && <div className="vi-moment-references"><h3>Reference Shorts</h3><ul>{referencesAtMoment.map(({ short, label }, index) => <li key={`${short.short_id}:${label}:${index}`}>{short.display_title} · {label}</li>)}</ul></div>}</aside>
      <div className="vi-evidence-inspector"><div className="vi-inspector-tabs" role="tablist" aria-label="Evidence panels">{panels.map((label, index) => <button key={label} id={`vi-inspector-${label.toLowerCase()}`} role="tab" aria-selected={panel === label} aria-controls="vi-inspector-panel" tabIndex={panel === label ? 0 : -1} onClick={() => setPanel(label)} onKeyDown={event => navigateTabs(event, index)}>{label}</button>)}</div>
        {reference && <VideoIntelligenceReferenceShort short={reference.short} span={reference.span} onClose={() => setReference(null)} onInspect={onInspect} />}
        <div id="vi-inspector-panel" role="tabpanel" aria-labelledby={`vi-inspector-${panel.toLowerCase()}`} tabIndex={0}>
          {panel === 'Transcript' && <VideoIntelligenceTranscript resource={evidence.transcript} {...shared} />}
          {panel === 'Story' && <VideoIntelligenceStory resource={evidence.story} {...shared} />}
          {panel === 'Visual' && <VideoIntelligenceVisual resource={evidence.visual} {...shared} />}
          {panel === 'Audio' && <VideoIntelligenceAudio resource={evidence.audio} {...shared} />}
          {(panel === 'Intelligence' || panel === 'Runs') && <VideoIntelligenceSourceIntelligence mode={panel} data={intelligence} error={intelligenceError} status={analysis} busy={busy} onReload={onIntelligenceRetry} onRetry={onRetryAnalysis} onInspect={name => setPanel(name as typeof panels[number])} />}
        </div>
      </div>
    </section>
  </div>
}
