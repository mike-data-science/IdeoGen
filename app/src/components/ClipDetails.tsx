import { redesignedUI, safeUserMessage } from '../design-system/redesign'
import { ClipReview } from '../design-system/ClipReview'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Clip, JobResults, RenderOutput } from '../types'
import { formatClipTime as fmtTime, isSourceTimeRetained, outputToSourceTime, sourceToOutputTime, type EditEvidence } from '../design-system/editEvidence'
import { EditorialContextPanel } from './EditorialContextPanel'
import { ReviewTranscriptPanel } from './ReviewTranscriptPanel'
import './ReviewWorkspace.css'

interface Word { word: string; start: number; end: number }
interface TimelineEvent { type: string; start: number; end: number }
interface EditTimelineData extends EditEvidence {
  duration_ms?: number
  editorial_decisions?: {
    callouts_scheduled?: Array<{ id: string; start_ms: number; end_ms: number; callout_meta?: { stat_text?: string; label_text?: string } }>
    callouts_rejected?: Array<{ stat_text?: string; reason?: string }>
    sfx_scheduled?: Array<{ id: string; kind?: string; start_ms: number; end_ms: number; gain_db?: number }>
    sfx_suppressed?: Array<{ kind?: string; start_ms: number; reason?: string; protected_word?: string }>
  }
  overlay_track?: Array<{ id: string; start_ms: number; end_ms: number; asset?: string }>
  sfx_track?: Array<{ id: string; kind?: string; start_ms: number; end_ms: number; gain_db?: number }>
  music_track?: Array<{ id: string; asset?: string; gain_db?: number }>
}
interface EditContext { words?: Word[]; events?: TimelineEvent[]; edit_timeline?: EditTimelineData; rendered_review?:{start:number;end:number;words:Word[]} }
interface Props { results: JobResults; clipIndex: number; onBack: () => void; onEdit: () => void }

function titleCase(value: string) { return value.replaceAll('_', ' ').replace(/\b\w/g, (letter) => letter.toUpperCase()) }

function IconButton({ label, onClick, children, disabled = false, pressed }: { label: string; onClick: () => void; children: React.ReactNode; disabled?: boolean; pressed?: boolean }) {
  return <button className="review-icon-button" title={label} aria-label={label} aria-pressed={pressed} onClick={onClick} disabled={disabled}>{children}</button>
}

function Glyph({ name }: { name: 'edit' | 'send' | 'download' | 'approve' | 'reject' | 'fullscreen' }) {
  const common = { width: 15, height: 15, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  if (name === 'edit') return <svg {...common}><path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L8 18l-4 1 1-4Z"/></svg>
  if (name === 'send') return <svg {...common}><path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/></svg>
  if (name === 'download') return <svg {...common}><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>
  if (name === 'approve') return <svg {...common}><path d="m5 12 4 4L19 6"/></svg>
  if (name === 'reject') return <svg {...common}><path d="m6 6 12 12M18 6 6 18"/></svg>
  return <svg {...common}><path d="M8 3H3v5M16 3h5v5M21 16v5h-5M3 16v5h5"/></svg>
}

function VideoStage({ output, clip, jobId, context, onSourceTime }: { output: RenderOutput; clip: Clip; jobId: string; context: EditContext | null; onSourceTime: (time: number) => void }) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const stageRef = useRef<HTMLDivElement>(null)
  const [playing, setPlaying] = useState(false)
  const [hasPlayed, setHasPlayed] = useState(false)
  const [time, setTime] = useState(0)
  const [duration, setDuration] = useState(output.duration)
  const [muted, setMuted] = useState(false)
  const [volume, setVolume] = useState(0.9)
  const [volumeOpen, setVolumeOpen] = useState(false)
  const [showControls, setShowControls] = useState(true)
  const [qualityOpen, setQualityOpen] = useState(false)
  const [quality, setQuality] = useState<'preview' | 'original'>('preview')
  const [previewFailed, setPreviewFailed] = useState(false)
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const source = quality === 'original' || previewFailed ? api.originalClipUrl(output) : api.previewUrl(jobId, output.clip)

  useEffect(() => () => { if (hideTimer.current) clearTimeout(hideTimer.current) }, [])
  function revealControls() { setShowControls(true); if (hideTimer.current) clearTimeout(hideTimer.current); if (playing) hideTimer.current = setTimeout(() => setShowControls(false), 1800) }
  function togglePlay() { const video = videoRef.current; if (!video) return; if (video.paused) void video.play(); else video.pause() }
  function seek(next: number) { const video = videoRef.current; if (video) video.currentTime = Math.max(0, Math.min(duration, next)) }
  function toggleFullscreen() { void stageRef.current?.requestFullscreen?.() }
  function setPlayerVolume(next: number) {
    const video = videoRef.current
    if (video) { video.volume = next; video.muted = next === 0 }
    setVolume(next)
    setMuted(next === 0)
  }
  const timeline = context?.edit_timeline
  const markers = (context?.events ?? []).filter((event) => event.start >= clip.start && event.start < clip.end && isSourceTimeRetained(event.start, timeline))
    .map(event => ({ ...event, outputTime: sourceToOutputTime(event.start, clip.start, timeline) }))

  return <section className="review-video-zone"><div className="review-video-stage" ref={stageRef} onMouseMove={revealControls} onMouseLeave={() => playing && setShowControls(false)}><video ref={videoRef} src={source} poster={api.clipPosterUrl(output)} playsInline preload="metadata" muted={muted} onClick={togglePlay} onPlay={() => { setHasPlayed(true); setPlaying(true); revealControls() }} onPause={() => { setPlaying(false); setShowControls(true) }} onLoadedMetadata={(event) => { event.currentTarget.volume = volume; setDuration(event.currentTarget.duration || output.duration) }} onTimeUpdate={(event) => { setTime(event.currentTarget.currentTime); onSourceTime(outputToSourceTime(event.currentTarget.currentTime, clip.start, timeline)) }} onError={() => { if (quality === 'preview') setPreviewFailed(true) }} /> <div className="review-video-top"><div className="quality-menu-wrap"><button className="quality-trigger" onClick={() => setQualityOpen((open) => !open)}>{quality === 'preview' ? '720p' : 'Original'} <span>⌄</span></button>{qualityOpen && <div className="quality-menu"><button onClick={() => { setQuality('preview'); setQualityOpen(false) }}>720p <span>Preview</span></button><button onClick={() => { setQuality('original'); setQualityOpen(false) }}>Original <span>Source</span></button><button disabled>1080p <span>Unavailable</span></button><button disabled>2K <span>Unavailable</span></button><button disabled>4K <span>Unavailable</span></button><button disabled>AI Enhance <span>Coming soon</span></button></div>}</div></div>{!playing && <button className="review-center-play" onClick={togglePlay} aria-label="Play clip"><span>▶</span></button>}{hasPlayed && <div className={`review-video-controls ${showControls || !playing ? 'visible' : ''}`}><input className="review-progress" aria-label="Video progress" type="range" min="0" max={Math.max(duration, 0.1)} step="0.01" value={Math.min(time, duration)} onChange={(event) => seek(Number(event.target.value))} /><div className="review-control-row"><button onClick={togglePlay} aria-label={playing ? 'Pause' : 'Play'}>{playing ? 'Ⅱ' : '▶'}</button><span>{fmtTime(time)} / {fmtTime(duration)}</span><div className="review-volume" onMouseEnter={() => setVolumeOpen(true)} onMouseLeave={() => setVolumeOpen(false)}><button onClick={() => setPlayerVolume(muted ? Math.max(volume, 0.2) : 0)} aria-label={muted ? 'Unmute' : 'Mute'}>{muted ? '🔇' : '🔊'}</button><input className={volumeOpen ? 'open' : ''} aria-label="Volume" type="range" min="0" max="1" step="0.05" value={muted ? 0 : volume} onChange={(event) => setPlayerVolume(Number(event.target.value))} /></div><button onClick={toggleFullscreen} aria-label="Fullscreen"><Glyph name="fullscreen" /></button></div></div>}</div>{markers.length > 0 && <div className="ai-clip-timeline"><span>AI MOMENTS</span><div className="ai-clip-rail" onClick={(event) => { const rect = event.currentTarget.getBoundingClientRect(); seek(((event.clientX - rect.left) / rect.width) * duration) }}><button className="ai-clip-marker hook" style={{ left: '0%' }} onClick={(event) => { event.stopPropagation(); seek(0) }} title="Clip opening hook" /><i style={{ width: `${duration ? (time / duration) * 100 : 0}%` }} />{markers.map((event, index) => <button key={`${event.type}-${index}`} className="ai-clip-marker" style={{ left: `${((event.outputTime) / Math.max(0.1, duration)) * 100}%` }} onClick={(clickEvent) => { clickEvent.stopPropagation(); seek(event.outputTime) }} title={`${titleCase(event.type)} at ${fmtTime(event.outputTime)}`} />)}</div><span>{markers.length} detected moments</span></div>}</section>
}

function EditorialSummary({ clip }: { clip: Clip }) {
  const strengths = clip.why_it_hits?.slice(0, 3) ?? []
  const risks = clip.risk_flags?.slice(0, 3) ?? []
  const interpretation = clip.story_angle || clip.hook_line || strengths[0] || risks[0]
  return (
    <section className="review-intelligence clip-dna">
      <div className="clip-dna-head">
        <p className="review-section-label">EDITORIAL ASSESSMENT</p>
        {interpretation && <p>{interpretation}</p>}
      </div>
      {clip.summary && <p className="review-summary">{clip.summary}</p>}
      <div className="clip-dna-editorial">
        <div className="clip-dna-working">
          <span>Strengths</span>
          {strengths.length > 0 ? strengths.map((item) => <p key={item}>{item}</p>) : <p>No specific strengths recorded.</p>}
        </div>
        <div className="clip-dna-friction">
          <span>Risks</span>
          {risks.length > 0 ? risks.map((item) => <p key={item}>{item}</p>) : <p>No specific risks flagged.</p>}
        </div>
      </div>
    </section>
  )
}

function DeepAnalysis({ clip, output, editTimeline }: { clip: Clip; output: RenderOutput; editTimeline?: EditTimelineData | null }) {
  const decisions = editTimeline?.editorial_decisions
  const callouts = decisions?.callouts_scheduled || []
  const sfxList = decisions?.sfx_scheduled || []
  const sfxSuppressed = decisions?.sfx_suppressed || []
  return <section className="deep-analysis"><p className="review-section-label">DEEP ANALYSIS</p><div className="deep-analysis-grid"><article><h2>Story &amp; hook</h2>{clip.hook_line && <div><b>Opening hook</b><p>{clip.hook_line}</p></div>}{clip.story_angle && <div><b>Story angle</b><p>{clip.story_angle}</p></div>}{clip.why_it_hits?.length ? <div><b>Why it works</b><ul>{clip.why_it_hits.map((item) => <li key={item}>{item}</li>)}</ul></div> : null}<p className="deep-meta">{output.words} words · {fmtTime(clip.start)}–{fmtTime(clip.end)} in source</p></article><article><h2>Editorial decisions &amp; sound</h2>{callouts.length > 0 && <div className="editorial-callouts"><b>Visual stat callouts ({callouts.length})</b>{callouts.map((c, i) => <p key={i}>✨ {c.callout_meta?.stat_text} — <em>{c.callout_meta?.label_text}</em> ({fmtTime(c.start_ms / 1000)})</p>)}</div>}{sfxList.length > 0 && <div className="editorial-sfx"><b>Audio sound design ({sfxList.length})</b>{sfxList.map((s, i) => <p key={i}>🔊 {titleCase(s.kind || 'SFX')} ({fmtTime(s.start_ms / 1000)}) · {s.gain_db} dB</p>)}</div>}{sfxSuppressed.length > 0 && <div className="editorial-suppressed"><small>Protected speech: {sfxSuppressed.length} SFX avoided collision with spoken words</small></div>}{!callouts.length && !sfxList.length && <p>Continuous subject speech; no intrusive callouts scheduled.</p>}</article><article><h2>Risks &amp; adjustments</h2>{clip.risk_flags?.length ? <div className="risk-tags">{clip.risk_flags.map((item) => <span key={item}>{item}</span>)}</div> : <p>No specific watch-outs recorded.</p>}{clip.adjustments.map((item, index) => <div className="adjustment" key={index}><span><strong>{titleCase(item.rule)}</strong>{item.reason}</span></div>)}</article>{clip.music && <article><h2>Creative direction</h2><div><b>Music direction</b><p>{clip.music.genre} · {clip.music.mood} · {clip.music.bpm_range} bpm</p><p>{clip.music.theme}</p></div></article>}</div></section>
}

function ReviewActions({ jobId, clipIndex, title, onEdit }: { jobId: string; clipIndex: number; title: string; onEdit: () => void }) {
  const [review, setReview] = useState<'approved' | 'rejected' | 'neutral'>('neutral')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  async function save(label: 'approved' | 'rejected') {
    if (busy) return
    setBusy(true); setMessage('')
    const next = review === label ? 'neutral' : label
    try {
      await api.submitClipFeedback(jobId, clipIndex, next, 'Clip review')
      setReview(next)
      setMessage(next === 'neutral' ? 'Review cleared.' : next === 'approved' ? 'Marked as approved.' : 'Marked as rejected.')
    } catch (error) { setMessage(safeUserMessage(error instanceof Error ? error.message : null, 'Could not save the review. Try again.')) }
    finally { setBusy(false) }
  }
  return <div className="review-actions-workspace">
    <div className="review-action-bar">
      <button className="review-edit-primary" onClick={onEdit}><Glyph name="edit" />Edit clip</button>
      <button onClick={() => void api.exportClip(jobId, clipIndex, title)}><Glyph name="download" />Download</button>
      <IconButton label="Approve clip" pressed={review === 'approved'} disabled={busy} onClick={() => void save('approved')}><Glyph name="approve" /></IconButton>
      <IconButton label="Reject clip" pressed={review === 'rejected'} disabled={busy} onClick={() => void save('rejected')}><Glyph name="reject" /></IconButton>
    </div>
    {message && <p className="review-feedback-message" role="status">{message}</p>}
  </div>
}

export default function ClipDetails({ results, clipIndex, onBack, onEdit }: Props) {
  const output = (results.render?.outputs ?? []).find((item) => item.clip === clipIndex)
  const clip = results.score?.clips?.[output?.source_clip_index ?? clipIndex]
  const contextKey=`${results.job_id}:${clipIndex}:${output?.edit_timeline || ''}:${output?.path || ''}`
  const [loadedContext, setLoadedContext] = useState<{key:string;value:EditContext} | null>(null)
  const context=loadedContext?.key===contextKey?loadedContext.value:null
  const [renaming, setRenaming] = useState(false)
  const [title, setTitle] = useState(clip?.headline || `Clip ${String(clipIndex + 1).padStart(2, '0')}`)
  const [sourceTime, setSourceTime] = useState(clip?.start ?? 0)

  useEffect(() => {
    let active=true
    api.editTool(results.job_id,'context',{clip:clipIndex}).then(value=>{if(active)setLoadedContext({key:contextKey,value:value as EditContext})}).catch(()=>{if(active)setLoadedContext(null)})
    return()=>{active=false}
  },[clipIndex,results.job_id,contextKey])
  useEffect(()=>{setTitle(clip?.headline || `Clip ${String(clipIndex+1).padStart(2,'0')}`);setRenaming(false);setSourceTime(clip?.start ?? 0)},[contextKey])
  const reviewStart=context?.rendered_review?.start ?? clip?.start ?? 0
  const reviewEnd=context?.rendered_review?.end ?? clip?.end ?? 0
  const reviewWords=context?.rendered_review?.words ?? context?.words ?? []
  if (!clip || !output) return <main className="clip-details-page"><button className="detail-back" onClick={onBack}>Back to clips</button><p className="detail-empty">This clip is no longer available in the project.</p></main>
  if (redesignedUI) return <ClipReview key={contextKey} results={results} output={output}
    clip={clip} words={reviewWords} timeline={context?.edit_timeline} sourceStart={reviewStart} sourceEnd={reviewEnd} onBack={onBack} onEdit={onEdit} />
  function seekSource(outputTime:number,time: number) {
    const video = document.querySelector<HTMLVideoElement>('.review-video-stage video')
    if (video) {
      video.currentTime = outputTime
      void video.play().catch(() => {})
    }
    setSourceTime(time)
  }

  return <div className="clip-details-page review-workspace">
    <header className="clip-details-head review-app-header">
      <button className="detail-back" onClick={onBack} aria-label="Back to clips" />
      <div className="review-source-context"><span className="review-source-icon" aria-hidden="true">▣</span><b title={results.ingest?.title ?? results.job_id}>{results.ingest?.title ?? results.job_id}</b><span className="review-header-label">Clip review</span></div>
    </header>
    <main className="review-workspace-main">
      <div className="review-layout">
        <div className="review-left">
          <VideoStage key={contextKey} output={output} clip={{...clip,start:reviewStart,end:reviewEnd}} jobId={results.job_id} context={context} onSourceTime={setSourceTime} />
          <div className="review-video-metadata"><span>{output.words} words</span><span>{fmtTime(reviewStart)}–{fmtTime(reviewEnd)} in source</span></div>
        </div>
        <aside className="review-panel">
          <div className="review-identity">
            <p>Clip {String(clipIndex + 1).padStart(2, '0')}</p>
            <div className="review-title-row">
              {renaming ? <input aria-label="Clip title" autoFocus value={title} onChange={event => setTitle(event.target.value)} onBlur={() => setRenaming(false)} onKeyDown={event => event.key === 'Enter' && setRenaming(false)} /> : <h1>{title}</h1>}
              <IconButton label="Rename title" onClick={() => setRenaming(true)}>✎</IconButton>
            </div>
          </div>
          <ReviewActions key={`${results.job_id}:${clipIndex}`} jobId={results.job_id} clipIndex={output.clip} title={title} onEdit={onEdit} />
          <details className="review-selection-insights"><summary>Editorial assessment<span>Strengths &amp; risks</span></summary><EditorialSummary clip={clip} /></details>
          <EditorialContextPanel key={`editorial-context:${results.job_id}:${clipIndex}`} transcriptExcerpt={clip.summary} />
          <ReviewTranscriptPanel key={contextKey} words={reviewWords} start={reviewStart} end={reviewEnd} currentSourceTime={sourceTime} onSeek={seekSource} timeline={context?.edit_timeline} />
        </aside>
      </div>
      <details className="review-analysis-details"><summary>Why this moment works<span>Story, pacing &amp; editing details</span></summary><DeepAnalysis clip={clip} output={output} editTimeline={context?.edit_timeline} /></details>
    </main>
  </div>
}
