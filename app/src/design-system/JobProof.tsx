import { ClipPoster } from './ClipPoster'
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { Clip, JobResults, RenderOutput } from '../types'
import { outputToSourceTime, sourceToOutputTime, type EditEvidence } from './editEvidence'

function clock(seconds: number) {
  const value = Math.floor(seconds)
  return `${Math.floor(value / 60)}:${String(value % 60).padStart(2, '0')}`
}

export function JobProof({ jobId, results }: { jobId: string; results?: JobResults }) {
  const [loaded, setLoaded] = useState<JobResults>()
  useEffect(() => {
    if (results) return
    let current = true
    void api.jobResults(jobId).then(value => { if (current) setLoaded(value) }).catch(() => {})
    return () => { current = false }
  }, [jobId, results])
  const job = results || (loaded?.job_id === jobId ? loaded : undefined)
  const output = job?.render?.outputs.find(item => job.score?.clips[item.source_clip_index ?? item.clip])
  const clip = output && job?.score?.clips[output.source_clip_index ?? output.clip]
  if (!job?.ingest?.media_path || !clip || !output) return null
  return <ProofMedia key={`${jobId}:${output.clip}`} jobId={jobId} job={job} clip={clip} output={output} />
}

function ProofMedia({ job, jobId, clip, output }: { job: JobResults; jobId: string; clip: Clip; output: RenderOutput }) {
  const [mode, setMode] = useState<'source' | 'edited' | null>(null)
  const [timeline, setTimeline] = useState<EditEvidence>()
  const [error, setError] = useState(false)
  const [transcript, setTranscript] = useState<Array<{ word: string; start: number; end: number }>>([])
  const [loadedEvidence, setLoadedEvidence] = useState(false)
  const video = useRef<HTMLVideoElement>(null)
  const sourceTime = useRef(clip.start)
  useEffect(() => {
    if (!mode || !video.current) return
    const player = video.current
    const seek = () => { player.currentTime = mode === 'source' ? sourceTime.current : sourceToOutputTime(sourceTime.current, clip.start, timeline) }
    if (player.readyState >= 1) seek()
    else player.addEventListener('loadedmetadata', seek, { once: true })
    return () => player.removeEventListener('loadedmetadata', seek)
  }, [mode, clip.start, timeline])
  const hasSelectedMode = mode !== null
  useEffect(() => {
    if (!hasSelectedMode || loadedEvidence) return
    const controller = new AbortController()
    const timelineRequest = fetch(`/api/jobs/${encodeURIComponent(jobId)}/clips/${output.clip}/edit-data`, { signal: controller.signal })
      .then(response => response.ok ? response.json() : undefined).then(value => { if (value) setTimeline(value) }).catch(() => {})
    const transcriptRequest = api.editTool(jobId, 'context', { clip: output.clip }).then(value => {
      if (controller.signal.aborted) return
      const context = value as { words?: Array<{ word: string; start: number; end: number }> }
      setTranscript((context.words || []).filter(word => word.start >= clip.start && word.end <= clip.end))
    }).catch(() => {})
    void Promise.all([timelineRequest, transcriptRequest]).then(() => { if (!controller.signal.aborted) setLoadedEvidence(true) })
    return () => controller.abort()
  }, [jobId, hasSelectedMode, output.clip, loadedEvidence, clip.start, clip.end])
  const sourceEnd = job.ingest?.probe.duration_sec
  return <section className="cz-proof" data-rights="internal_only">
    <div className="cz-proof-copy">
      <h2>From source to short</h2>
      <p className="cz-muted">From your saved projects</p>
      <dl>
        <dt>Source</dt><dd>{job.ingest?.title || 'Saved recording'}</dd>
        <dt>Moment</dt><dd>{clock(clip.start)}–{clock(clip.end)}{clip.hook_line ? <blockquote>{clip.hook_line}</blockquote> : null}</dd>
        <dt>Result</dt><dd>{clock(output.duration)} · {clip.headline || 'Edited clip'}</dd>
      </dl>
      {!!sourceEnd && clip.end <= sourceEnd && <div className="cz-proof-track" aria-label={`Moment ${clock(clip.start)} to ${clock(clip.end)} of ${clock(sourceEnd)}`}>
        <span style={{ left: `${100 * clip.start / sourceEnd}%`, width: `${100 * (clip.end - clip.start) / sourceEnd}%` }} />
      </div>}
      {transcript.length > 0 && <details className="cz-proof-transcript">
        <summary>Moment transcript</summary>
        <p>{transcript.map((word, index) => {
          const midpoint = (word.start + word.end) * 500
          const ranges = timeline?.edit_decisions?.retained_ranges_ms
          return ranges?.length && !ranges.some(([a, b]) => a <= midpoint && midpoint < b)
            ? <del key={index}>{word.word}{' '}</del> : <span key={index}>{word.word}{' '}</span>
        })}</p>
      </details>}
      <div className="cz-launch-shortcuts">
        <button type="button" aria-pressed={mode === 'source'} onClick={() => { setError(false); setMode('source') }}>Continuous source</button>
        <button type="button" aria-pressed={mode === 'edited'} onClick={() => { setError(false); setMode('edited') }}>Edited clip</button>
      </div>
    </div>
    <div className="cz-proof-frame" data-mode={mode || 'poster'}>
      {mode && !error ? <video key={mode} ref={video} controls playsInline preload="metadata" aria-label={mode === 'source' ? 'Continuous source excerpt' : 'Edited clip'}
        src={mode === 'source' ? api.fileUrl(job.ingest!.media_path!) : api.fileUrl(output.path)}
        onError={() => setError(true)} onTimeUpdate={event => {
          const player = event.currentTarget
          if (mode === 'source') {
            if (player.currentTime < clip.start - .04) player.currentTime = clip.start
            if (player.currentTime >= clip.end && !player.paused) player.pause()
            sourceTime.current = Math.max(clip.start, Math.min(clip.end, player.currentTime))
          } else sourceTime.current = outputToSourceTime(player.currentTime, clip.start, timeline)
        }} /> : <div className="cz-proof-poster"><ClipPoster output={output} /></div>}
      {error && <p role="status">This video cannot be previewed in this browser.</p>}
    </div>
  </section>
}
