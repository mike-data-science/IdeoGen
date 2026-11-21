import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Clip, JobResults, RenderOutput } from '../types'
import { sourceToOutputTime, type EditEvidence } from './editEvidence'
import { safeUserMessage } from './redesign'

export type ReviewWord = { word: string; start: number; end: number }
export const reviewReasons = ['Strong moment', 'Missing context', 'Awkward cut', 'Framing', 'Captions', 'Sound'] as const

export function clipTime(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  return [Math.floor(total / 3600), Math.floor(total % 3600 / 60), total % 60].map(n => String(n).padStart(2,'0')).join(':').replace(/^00:/,'')
}

export function ClipReview({ results, output, clip, words, onBack, onEdit }: {
  results: JobResults; output: RenderOutput; clip: Clip; words: ReviewWord[]; onBack: () => void; onEdit: () => void
}) {
  const [timeline, setTimeline] = useState<EditEvidence>()
  const [original, setOriginal] = useState(false)
  const [reason, setReason] = useState('')
  const [feedback, setFeedback] = useState('')
  const [failed, setFailed] = useState(false)
  const [saving, setSaving] = useState(false)
  const player = useRef<HTMLVideoElement>(null)
  const { job_id: id } = results
  useEffect(() => {
    const controller = new AbortController()
    void fetch(`/api/jobs/${encodeURIComponent(id)}/clips/${output.clip}/edit-data`, { signal: controller.signal })
      .then(response => response.ok ? response.json() : undefined).then(value => { if (value) setTimeline(value) }).catch(() => {})
    return () => controller.abort()
  }, [id, output.clip])
  const headline = clip.headline?.trim() || `Clip ${output.clip + 1}`
  const explanation = clip.why_it_hits?.find(text => text.trim()) || clip.story_angle
  const caption = timeline?.tracks?.captions?.[0]?.style?.name
  const audio = timeline?.final_audio_loudness
  const measured = audio?.after
  const ranges = timeline?.edit_decisions?.retained_ranges_ms
  const transcript = words.filter(word => word.start >= clip.start && word.start < clip.end)
  const groups = Array.from({ length: Math.ceil(transcript.length / 14) }, (_, i) => transcript.slice(i * 14, (i + 1) * 14))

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
          poster={output.thumbnail_path ? api.fileUrl(output.thumbnail_path) : undefined}
          src={original ? api.fileUrl(output.path) : api.previewUrl(id, output.clip)}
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
          <p>{clipTime(clip.start)}–{clipTime(clip.end)}</p>
          {explanation && <p>{explanation}</p>}
          {clip.hook_line && <blockquote>{clip.hook_line}</blockquote>}
          {results.ingest?.media_path && <a href={`${api.fileUrl(results.ingest.media_path)}#t=${Math.max(0, clip.start)}`} target="_blank" rel="noreferrer">Open source at {clipTime(clip.start)}</a>}
        </section>
        {(groups.length > 0 || caption || timeline?.tracks?.broll?.length || timeline?.tracks?.sfx?.length) ? <section className="cz-info">
          <h2>How it was edited</h2>
          {caption && <p>Captions: {caption}</p>}
          {!!timeline?.tracks?.broll?.length && <p>B-roll: {timeline.tracks.broll.length} placements</p>}
          {!!timeline?.tracks?.sfx?.length && <p>Sound: {timeline.tracks.sfx.length} cues</p>}
          {groups.length > 0 && <div className="cz-transcript">
            {ranges?.length ? <p className="cz-muted">Struck-through words were removed.</p> : null}
            {groups.map((group, index) => <div key={index}>
              <button type="button" className="cz-quiet" onClick={() => {
                if (player.current) player.current.currentTime = sourceToOutputTime(group[0].start, clip.start, timeline)
              }}>{clipTime(group[0].start)}</button>
              <p>{group.map((word, i) => {
                const midpoint = (word.start + word.end) * 500
                const removed = ranges?.length && !ranges.some(([a, b]) => a <= midpoint && midpoint < b)
                return removed ? <del key={i}>{word.word}{' '}</del> : <span key={i}>{word.word}{' '}</span>
              })}</p>
            </div>)}
          </div>}
        </section> : null}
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
