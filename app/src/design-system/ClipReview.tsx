import { useRef, useState } from 'react'
import { api } from '../api'
import type { Clip, JobResults, RenderOutput } from '../types'
import { formatClipTime as clipTime, type EditEvidence } from './editEvidence'
import { ReviewTranscriptPanel } from '../components/ReviewTranscriptPanel'
import { safeUserMessage } from './redesign'

export type ReviewWord = { word: string; start: number; end: number }
export const reviewReasons = ['Strong moment', 'Missing context', 'Awkward cut', 'Framing', 'Captions', 'Sound'] as const

export function ClipReview({ results, output, clip, words, timeline, sourceStart=clip.start, sourceEnd=clip.end, onBack, onEdit }: {
  results: JobResults; output: RenderOutput; clip: Clip; words: ReviewWord[]; timeline?:EditEvidence; sourceStart?:number; sourceEnd?:number; onBack: () => void; onEdit: () => void
}) {
  const [original, setOriginal] = useState(false)
  const [reason, setReason] = useState('')
  const [feedback, setFeedback] = useState('')
  const [failed, setFailed] = useState(false)
  const [saving, setSaving] = useState(false)
  const player = useRef<HTMLVideoElement>(null)
  const { job_id: id } = results
  const sourceUrl = api.sourceMediaUrl(results.ingest, results.dir)
  const headline = clip.headline?.trim() || `Clip ${output.clip + 1}`
  const explanation = clip.why_it_hits?.find(text => text.trim()) || clip.story_angle
  const caption = timeline?.tracks?.captions?.[0]?.style?.name
  const audio = timeline?.final_audio_loudness
  const measured = audio?.after

  async function review(label: 'approved' | 'rejected') {
    setSaving(true)
    setFailed(false)
    setFeedback('')
    try {
      await api.submitClipFeedback(id, output.clip, label, reason || undefined)
      setFeedback(label === 'approved' ? 'Approval saved.' : 'Rejection saved.')
    } catch (error) {
      setFailed(true)
      setFeedback(safeUserMessage(error instanceof Error ? error.message : null, 'Could not save the review.'))
    } finally { setSaving(false) }
  }

  return <main className="cz-review">
    <button className="cz-quiet" type="button" onClick={onBack}>Back to clips</button>
    <div className="cz-review-layout">
      <div className="cz-review-media">
        <video ref={player} controls playsInline preload="metadata" aria-label={headline}
          poster={api.clipPosterUrl(output)}
          src={original ? api.originalClipUrl(output) : api.previewUrl(id, output.clip)}
          onError={() => setOriginal(true)} />
        <p className="cz-muted">{clipTime(output.duration)} edited clip</p>
      </div>
      <div className="cz-review-panels">
        <header><p className="cz-muted">{results.ingest?.title || 'Generated clip'}</p><h1>{headline}</h1></header>
        <div className="cz-review-actions">
          <button className="cz-primary" type="button" onClick={onEdit}>Edit clip</button>
          <a className="pc-button" href={api.downloadUrl(id, output.clip)}>Download MP4</a>
        </div>
        <section className="cz-info">
          <h2>{explanation || clip.hook_line ? 'Why this moment' : 'Source range'}</h2>
          <p>{clipTime(sourceStart)}–{clipTime(sourceEnd)}</p>
          {explanation && <p>{explanation}</p>}
          {clip.hook_line && <blockquote>{clip.hook_line}</blockquote>}
          {sourceUrl && <a href={`${sourceUrl}#t=${Math.max(0, sourceStart)}`} target="_blank" rel="noreferrer">Open source at {clipTime(sourceStart)}</a>}
        </section>
        {(caption || timeline?.tracks?.broll?.length || timeline?.tracks?.sfx?.length) ? <section className="cz-info">
          <h2>How it was edited</h2>
          {caption && <p>Captions: {caption}</p>}
          {!!timeline?.tracks?.broll?.length && <p>B-roll: {timeline.tracks.broll.length} placements</p>}
          {!!timeline?.tracks?.sfx?.length && <p>Sound: {timeline.tracks.sfx.length} cues</p>}
        </section> : null}
        <ReviewTranscriptPanel words={words} start={sourceStart} end={sourceEnd} timeline={timeline}
          onSeek={time=>{if(player.current)player.current.currentTime=time}} />
        <section className="cz-info">
          <h2>Checks</h2>
          <dl className="cz-checks">
            <dt>Rendered duration</dt><dd>{clipTime(output.duration)}</dd>
            {typeof measured?.input_i === 'number' && <><dt>Measured loudness</dt><dd>{measured.input_i.toFixed(1)} LUFS{typeof audio?.target_lufs === 'number' ? ` · target ${audio.target_lufs} LUFS` : ''}</dd></>}
            {timeline?.retention_edit?.audit?.safety_status === 'safe' && <><dt>Recorded edit safety</dt><dd>Passed the pipeline's edit checks</dd></>}
            {typeof measured?.input_tp === 'number' && <><dt>True peak</dt><dd>{measured.input_tp.toFixed(1)} dBTP</dd></>}
          </dl>
        </section>
        <section className="cz-info">
          <h2>Review</h2>
          <label>Reason (optional) <select value={reason} onChange={event => setReason(event.target.value)}><option value="">Choose a reason</option>{reviewReasons.map(item => <option key={item}>{item}</option>)}</select></label>
          <div className="cz-review-actions">
            <button className="pc-button" type="button" disabled={saving} onClick={() => void review('approved')}>Approve</button>
            <button className="pc-button" type="button" disabled={saving} onClick={() => void review('rejected')}>Reject</button>
          </div>
          {feedback && <p role={failed ? 'alert' : 'status'}>{feedback}</p>}
        </section>
      </div>
    </div>
  </main>
}
