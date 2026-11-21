import { useEffect, useMemo, useRef, useState } from 'react'
import { dataset } from './client'
import type { Alignment, BatchDetail, DNA, Range, Short, TimedEvent } from './types'
import { frameUrl, metric, pretty, reasonTags, time } from './types'

type EvidenceTab = 'Story' | 'Edit' | 'Visual' | 'Captions' | 'Audio' | 'Performance' | 'Review'
const tabs: EvidenceTab[] = ['Story', 'Edit', 'Visual', 'Captions', 'Audio', 'Performance', 'Review']
const overlap = (a: Range, b: Range) => a[0] < b[1] && b[0] < a[1]
const percent = (value: number | null | undefined) => value == null ? 'Unknown' : `${Math.round(value * 100)}%`

function Frame({ short, at, children }: { short: Short; at: number; children?: React.ReactNode }) {
  const url = frameUrl(short, at)
  return <div className="dw-frame">{url ? <img src={url} loading="lazy" alt={`Short frame at ${time(at)}`} /> : <span>Frame unavailable locally</span>}{children}</div>
}

function MiniTrack({ label, events, duration, seek }: { label: string; events: TimedEvent[]; duration: number; seek: (s: number) => void }) {
  return <div className="dw-audio-row"><span>{label}</span><div className="dw-mini-track">{events.filter(e => e.output_s).map((event, index) => <button key={index} type="button" title={`${pretty(event.kind)} · ${time(event.output_s![0])} · ${percent(event.confidence)}`} style={{ left: `${event.output_s![0] / duration * 100}%`, width: `${Math.max(1, (event.output_s![1] - event.output_s![0]) / duration * 100)}%` }} onClick={() => seek(event.output_s![0])} />)}</div><small>{events.length || 'unknown'}</small></div>
}

export default function EvidenceWorkspace({ batch, shortId, onBack, onReviewed }: {
  batch: BatchDetail; shortId: string; onBack: () => void; onReviewed: () => void;
}) {
  const [short, setShort] = useState<Short | null>(null)
  const [alignment, setAlignment] = useState<Alignment | null>(null)
  const [dna, setDna] = useState<DNA | null>(null)
  const [tab, setTab] = useState<EvidenceTab>('Story')
  const [position, setPosition] = useState(0)
  const [sourcePosition, setSourcePosition] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [reviewStatus, setReviewStatus] = useState('approved')
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const sourcePlayer = useRef<HTMLVideoElement>(null)
  const shortPlayer = useRef<HTMLVideoElement>(null)
  useEffect(() => {
    let live = true
    setShort(null); setAlignment(null); setDna(null); setError('')
    Promise.all([dataset.short(shortId), dataset.alignment(shortId), dataset.dna(shortId)])
      .then(([s, a, d]) => { if (live) { setShort(s); setAlignment(a); setDna(d) } })
      .catch(cause => { if (live) setError(String(cause)) })
    return () => { live = false }
  }, [shortId])
  const trusted = alignment?.aligned_spans.filter(s => s.decision !== 'UNKNOWN') || []
  const mapSource = (output: number) => {
    const span = trusted.find(s => output >= s.output_s[0] && output <= s.output_s[1])
    return span ? span.source_s[0] + (output - span.output_s[0]) * (span.source_s[1] - span.source_s[0]) / (span.output_s[1] - span.output_s[0]) : null
  }
  const mapOutput = (source: number) => {
    const span = trusted.find(s => source >= s.source_s[0] && source <= s.source_s[1])
    return span ? span.output_s[0] + (source - span.source_s[0]) * (span.output_s[1] - span.output_s[0]) / (span.source_s[1] - span.source_s[0]) : null
  }
  const seekOutput = (at: number) => {
    if (!short) return
    const safe = Math.max(0, Math.min(at, short.duration_s || at))
    setPosition(safe)
    if (shortPlayer.current) shortPlayer.current.currentTime = safe
    const target = mapSource(safe)
    if (target != null) { setSourcePosition(target); if (sourcePlayer.current) sourcePlayer.current.currentTime = target }
  }
  const seekSource = (at: number) => {
    setSourcePosition(at)
    if (sourcePlayer.current) sourcePlayer.current.currentTime = at
    const target = mapOutput(at)
    if (target != null) { setPosition(target); if (shortPlayer.current) shortPlayer.current.currentTime = target }
  }
  const editPoints = useMemo(() => [...new Set([...(alignment?.aligned_spans || []).flatMap(s => [s.output_s[0], s.output_s[1]]),
    ...(dna?.edit_dna || []).flatMap(op => op.output_s ? [op.output_s[0]] : [])])].filter(x => x >= 0).sort((a, b) => a - b), [alignment, dna])
  const jumpEdit = (direction: number) => {
    const next = direction > 0 ? editPoints.find(x => x > position + .15) : [...editPoints].reverse().find(x => x < position - .15)
    if (next != null) seekOutput(next)
  }
  const sourceWindow = useMemo<Range>(() => {
    const ranges = [...(alignment?.aligned_spans || []).map(s => s.source_s), ...(alignment?.gaps || []).map(g => g.source_s)]
    if (!ranges.length) return [0, batch.source.duration_s || 1]
    return [Math.max(0, Math.min(...ranges.map(r => r[0])) - 3), Math.min(batch.source.duration_s || Infinity, Math.max(...ranges.map(r => r[1])) + 3)]
  }, [alignment, batch.source.duration_s])
  const sourceWidth = Math.max(1, sourceWindow[1] - sourceWindow[0])
  const outputWidth = Math.max(1, short?.duration_s || 1)
  const sourceStyle = (range: Range) => ({ left: `${(range[0] - sourceWindow[0]) / sourceWidth * 100}%`, width: `${Math.max(.5, (range[1] - range[0]) / sourceWidth * 100)}%` })
  const outputStyle = (range: Range) => ({ left: `${range[0] / outputWidth * 100}%`, width: `${Math.max(.5, (range[1] - range[0]) / outputWidth * 100)}%` })
  const transcriptNear = (at: number) => dna?.source_transcript_snippets?.find(u => u.source_s[0] <= at && u.source_s[1] >= at)?.text ||
    dna?.story_units?.find(u => u.start_ms / 1000 <= at && u.end_ms / 1000 >= at)?.text || ''
  const storyStatus = (range: Range | null): string => {
    if (!range) return 'Unknown'
    if (trusted.some(s => overlap(s.source_s, range))) return 'Kept'
    if (alignment?.gaps.some(g => g.classification === 'verified_removed_gap' && overlap(g.source_s, range))) return 'Verified removed'
    return 'Unresolved'
  }
  const beats = useMemo(() => {
    const reverse = (dna?.story_beats || []).map(beat => ({ id: beat.id || crypto.randomUUID(), role: beat.role || 'unknown',
      text: beat.text || beat.transcript || '', source: beat.source_start_ms == null || beat.source_end_ms == null ? null : [beat.source_start_ms / 1000, beat.source_end_ms / 1000] as Range,
      output: beat.final_start_ms == null || beat.final_end_ms == null ? null : [beat.final_start_ms / 1000, beat.final_end_ms / 1000] as Range, confidence: beat.confidence }))
    const source = Object.entries(dna?.story_dna?.roles || {}).flatMap(([role, ids]) => ids.flatMap(id => {
      const unit = dna?.story_units?.find(u => u.semantic_unit_id === id)
      const range = unit ? [unit.start_ms / 1000, unit.end_ms / 1000] as Range : id.startsWith('source:') ? id.slice(7).split('-').map(Number) as Range : null
      if (!range || range.length !== 2 || !Number.isFinite(range[0]) || !Number.isFinite(range[1])) return []
      return [{ id, role, text: unit?.text || unit?.transcript_text || '', source: range,
        output: mapOutput(range[0]) == null ? null : [mapOutput(range[0])!, mapOutput(range[0])! + (range[1] - range[0])] as Range,
        confidence: dna?.story_dna?.confidence ?? null }]
    }))
    return [...reverse, ...source]
  }, [dna, alignment])
  const moment = dna?.multimodal_events.reduce<typeof dna.multimodal_events[number] | null>((best, event) =>
    !best || Math.abs(event.time_s - position) < Math.abs(best.time_s - position) ? event : best, null)
  const activeMoment = moment && Math.abs(moment.time_s - position) <= 1 ? moment : null
  const saveReview = async () => {
    try {
      await dataset.review({ short_id: shortId, status: reviewStatus, reason_tags: reason ? [reason] : [], note: note.trim() || null })
      setShort(previous => previous ? { ...previous, review_status: reviewStatus } : previous)
      setNotice('Review appended. Previous judgments remain in the dataset.'); setNote(''); onReviewed()
    } catch (cause) { setError(String(cause)) }
  }

  if (error && !short) return <div className="dw-error">{error}<button onClick={onBack}>Back</button></div>
  if (!short || !alignment || !dna) return <div className="dw-empty">Loading short evidence…</div>
  return <div className="dw-detail">
    <div className="dw-page-head"><div><button className="dw-text-button" onClick={onBack}>← {batch.manifest.collection_name || 'Collection'}</button><h1>{short.display_title}</h1><p>{pretty(short.origin_detail || short.origin)} · {time(short.duration_s)} · {short.platform ? pretty(short.platform) : 'Platform unknown'} <span className="dw-technical">{short.short_id}</span></p></div><span className={`dw-pill ${alignment.status === 'known_generation' || alignment.status === 'aligned' ? 'good' : 'warn'}`}>{pretty(alignment.status)} alignment</span></div>
    {error && <div className="dw-error">{error}</div>}{notice && <div className="dw-success">{notice}</div>}
    <div className="dw-player-grid"><section className="dw-panel"><div className="dw-panel-head"><b>Source</b><span>{time(sourcePosition)}</span></div>{batch.source.media_url ? <video ref={sourcePlayer} src={batch.source.media_url} controls preload="metadata" onTimeUpdate={e => setSourcePosition(e.currentTarget.currentTime)} onSeeked={e => { const target = mapOutput(e.currentTarget.currentTime); if (target != null && shortPlayer.current && Math.abs(shortPlayer.current.currentTime - target) > .2) { shortPlayer.current.currentTime = target; setPosition(target) } }} /> : <div className="dw-video-missing">Media unavailable locally</div>}</section><section className="dw-panel"><div className="dw-panel-head"><b>Edited short</b><span>{time(position)}</span></div>{short.media_url ? <video ref={shortPlayer} src={short.media_url} controls preload="metadata" onTimeUpdate={e => { setPosition(e.currentTarget.currentTime); const mapped = mapSource(e.currentTarget.currentTime); if (mapped != null && sourcePlayer.current && Math.abs(sourcePlayer.current.currentTime - mapped) > .35) sourcePlayer.current.currentTime = mapped }} /> : <div className="dw-video-missing">Media unavailable locally</div>}</section></div>
    <div className="dw-transport"><button onClick={() => jumpEdit(-1)}>← Previous edit</button><button onClick={() => { if (!shortPlayer.current) return; if (shortPlayer.current.paused) void shortPlayer.current.play(); else shortPlayer.current.pause() }}>Play / Pause</button><button onClick={() => jumpEdit(1)}>Next edit →</button><span>Click an evidenced span to seek both players. Source gaps without support remain unresolved.</span></div>
    <section className="dw-panel dw-timeline"><div className="dw-panel-head"><b>Source ↔ short alignment</b><small>{pretty(alignment.method)} · {trusted.length} supported spans · {alignment.gaps.length} gap candidates</small></div>
      <div className="dw-track-label"><span>Source · {time(sourceWindow[0])}–{time(sourceWindow[1])}</span><small>Focused source window of {time(batch.source.duration_s)}</small></div><div className="dw-track" onClick={e => seekSource(sourceWindow[0] + (e.clientX - e.currentTarget.getBoundingClientRect().left) / e.currentTarget.clientWidth * sourceWidth)}>
        {alignment.aligned_spans.map((s, i) => <button key={`s${i}`} className={`dw-region ${s.decision.toLowerCase()}`} style={sourceStyle(s.source_s)} title={`${s.decision} · source ${time(s.source_s[0])} → short ${time(s.output_s[0])} · confidence ${percent(s.confidence)} · ${s.evidence_refs.join(', ')} · ${transcriptNear(s.source_s[0])}`} onClick={e => { e.stopPropagation(); seekSource(s.source_s[0]) }} />)}
        {alignment.gaps.map((g, i) => <button key={`g${i}`} className={`dw-region ${g.classification === 'verified_removed_gap' ? 'removed' : 'candidate'}`} style={sourceStyle(g.source_s)} title={`${pretty(g.classification)} · ${time(g.source_s[0])}–${time(g.source_s[1])} · ${percent(g.confidence)} · ${g.evidence_refs.join(', ')}`} onClick={e => { e.stopPropagation(); seekSource(g.source_s[0]) }} />)}
        <span className="dw-playhead" style={{ left: `${(sourcePosition - sourceWindow[0]) / sourceWidth * 100}%` }} /></div>
      <div className="dw-track-label"><span>Short · {time(0)}–{time(short.duration_s)}</span><small>{alignment.abstentions.map(pretty).join(' · ')}</small></div><div className="dw-track" onClick={e => seekOutput((e.clientX - e.currentTarget.getBoundingClientRect().left) / e.currentTarget.clientWidth * outputWidth)}>
        {alignment.aligned_spans.map((s, i) => <button key={i} className={`dw-region ${s.decision.toLowerCase()}`} style={outputStyle(s.output_s)} title={`${s.decision} · short ${time(s.output_s[0])} → source ${time(s.source_s[0])} · ${percent(s.confidence)} · ${s.evidence_refs.join(', ')}`} onClick={e => { e.stopPropagation(); seekOutput(s.output_s[0]) }} />)}
        {editPoints.slice(1, -1).map((at, i) => <button key={`cut${i}`} className="dw-cut-marker" title={`Edit boundary ${time(at)}`} style={{ left: `${at / outputWidth * 100}%` }} onClick={e => { e.stopPropagation(); seekOutput(at) }} />)}<span className="dw-playhead" style={{ left: `${position / outputWidth * 100}%` }} /></div>
      <div className="dw-legend"><span className="keep">KEEP</span><span className="move">MOVE</span><span className="removed">Verified removal</span><span className="candidate">Candidate / unresolved</span></div>
    </section>
    <section className="dw-panel dw-moment"><div className="dw-panel-head"><b>Moment inspector</b><span>{time(position)}</span></div>{activeMoment ? <div className="dw-moment-grid"><Frame short={short} at={position} /><div><small>STORY</small><b>{pretty(activeMoment.semantic_role)}</b></div><div><small>VISUAL</small><b>{activeMoment.visual.map(pretty).join(', ') || 'No event detected'}</b></div><div><small>CAPTION</small><b>{activeMoment.caption.map(pretty).join(', ') || 'No event detected'}</b></div><div><small>AUDIO</small><b>{activeMoment.audio.map(pretty).join(', ') || 'No event detected'}</b></div></div> : <p className="dw-muted">No synchronized event at this moment. Select a marker or event below.</p>}{dna.multimodal_events.length > 0 && <div className="dw-moment-events">{dna.multimodal_events.map((event, i) => <button key={i} className={Math.abs(event.time_s - position) < .2 ? 'active' : ''} onClick={() => seekOutput(event.time_s)}>{time(event.time_s)} · {pretty(event.semantic_role || event.visual[0] || event.audio[0])}</button>)}</div>}</section>
    <div className="dw-evidence-tabs" role="tablist">{tabs.map(name => <button role="tab" aria-selected={tab === name} className={tab === name ? 'active' : ''} key={name} onClick={() => setTab(name)}>{name}</button>)}</div>
    <section className="dw-panel dw-evidence-body">
      {tab === 'Story' && <><div className="dw-panel-head"><b>Story flow</b><small>Only observed or imported roles are populated</small></div><div className="dw-story-flow">{['hook', 'context', 'core', 'proof', 'payoff', 'ending'].map(role => { const members = beats.filter(beat => beat.role.toLowerCase().includes(role)); return <div className="dw-story-beat" key={role}><span className="dw-story-role">{pretty(role)}</span>{members.length ? members.map(beat => <button key={beat.id} onClick={() => beat.output ? seekOutput(beat.output[0]) : beat.source && seekSource(beat.source[0])}><b>{beat.text || 'Transcript snippet unavailable'}</b><small>Source {time(beat.source?.[0])} · Short {time(beat.output?.[0])} · {storyStatus(beat.source)} · {percent(beat.confidence)}</small></button>) : <span className="dw-muted">No supported beat</span>}</div> })}</div></>}
      {tab === 'Edit' && <><div className="dw-panel-head"><b>Editorial decisions</b><small>Verified removal is distinct from a candidate gap</small></div><div className="dw-edit-list">{dna.edit_dna.length ? dna.edit_dna.map((op, index) => <button key={index} onClick={() => op.output_s ? seekOutput(op.output_s[0]) : op.source_s && seekSource(op.source_s[0])}><span className={`dw-op ${op.operation.toLowerCase()}`}>{op.operation}</span><span>Source {time(op.source_s?.[0])}–{time(op.source_s?.[1])} → Short {time(op.output_s?.[0])}–{time(op.output_s?.[1])}</span><small>{op.reason || op.evidence_refs?.join(', ') || 'Reason unknown'} · {percent(op.confidence)}</small></button>) : <p className="dw-empty">No edit decisions are supported yet.</p>}{alignment.gaps.map((gap, index) => <button key={`gap${index}`} onClick={() => seekSource(gap.source_s[0])}><span className={`dw-op ${gap.classification === 'verified_removed_gap' ? 'remove' : 'unknown'}`}>{pretty(gap.classification)}</span><span>Source {time(gap.source_s[0])}–{time(gap.source_s[1])}</span><small>{percent(gap.confidence)} · {gap.evidence_refs.join(', ')}</small></button>)}</div></>}
      {tab === 'Visual' && <><div className="dw-panel-head"><b>Visual events</b><small>Frames sampled from the local short where available</small></div><div className="dw-visual-grid">{dna.visual_dna?.framing.map((event, index) => <button key={`frame${index}`} onClick={() => seekOutput(event.output_s[0])}><Frame short={short} at={event.output_s[0]}><span className="dw-crop-box" style={{ left: `${event.crop_box[0] * 100}%`, top: `${event.crop_box[1] * 100}%`, width: `${event.crop_box[2] * 100}%`, height: `${event.crop_box[3] * 100}%` }} /></Frame><b>Framing · {time(event.output_s[0])}</b><small>Speaker {event.speaker_id || 'unknown'} · {percent(event.confidence)}</small></button>)}{(['motion', 'cuts', 'broll', 'graphics', 'transitions'] as const).flatMap(group => (dna.visual_dna?.[group] || []).map((event, index) => <button key={`${group}${index}`} onClick={() => event.output_s && seekOutput(event.output_s[0])}><Frame short={short} at={event.output_s?.[0] || 0} /><b>{pretty(event.kind)} · {time(event.output_s?.[0])}</b><small>{percent(event.confidence)} · {group}</small></button>))}</div>{!dna.visual_dna || !(dna.visual_dna.framing.length + dna.visual_dna.motion.length + dna.visual_dna.cuts.length + dna.visual_dna.broll.length + dna.visual_dna.graphics.length + dna.visual_dna.transitions.length) ? <p className="dw-empty">Visual evidence unavailable.</p> : null}<p className="dw-muted">{dna.visual_dna?.unknown.map(pretty).join(' · ')}</p></>}
      {tab === 'Captions' && <><div className="dw-panel-head"><b>Caption treatment</b><small>{dna.caption_dna?.font_family ? 'Known font' : 'Exact font unavailable'}</small></div>{dna.caption_dna ? <><div className="dw-caption-stage"><Frame short={short} at={Math.min(1, short.duration_s || 1)} /><div className="dw-caption-overlay" style={{ top: `${(dna.caption_dna.position?.y ?? .82) * 100}%`, left: `${(dna.caption_dna.position?.x ?? .5) * 100}%`, color: dna.caption_dna.base_color || '#fff', fontFamily: dna.caption_dna.font_family || 'Arial, sans-serif', backgroundColor: dna.caption_dna.background || 'transparent', WebkitTextStroke: dna.caption_dna.stroke_width ? `${Math.min(2, dna.caption_dna.stroke_width / 5)}px #111` : undefined }}>{short.opening_text || 'Caption text unavailable'}</div></div><div className="dw-facts">{[['Grouping', dna.caption_dna.words_per_phrase ? `${dna.caption_dna.words_per_phrase} words` : 'Unknown'], ['Font', dna.caption_dna.font_family || pretty(dna.caption_dna.font_class)], ['Size', dna.caption_dna.size || 'Unknown'], ['Base color', dna.caption_dna.base_color || 'Unknown'], ['Active color', dna.caption_dna.active_color || 'Unknown'], ['Position', dna.caption_dna.position ? `${Math.round(dna.caption_dna.position.x * 100)}% / ${Math.round(dna.caption_dna.position.y * 100)}%` : 'Unknown'], ['Emphasis', dna.caption_dna.active_word_emphasis == null ? 'Unknown' : dna.caption_dna.active_word_emphasis ? 'Active word' : 'None'], ['Animation', pretty(dna.caption_dna.animation_mode)]].map(([key, value]) => <div key={key}><span>{key}</span><b>{String(value)}</b></div>)}</div><p className="dw-muted">Visual approximation from recorded style, not a frame-accurate caption render.</p></> : <p className="dw-empty">Caption evidence unavailable.</p>}</>}
      {tab === 'Audio' && <><div className="dw-panel-head"><b>Audio events</b><small>Event positions only; no inferred sound subtype</small></div>{dna.audio_dna ? <div className="dw-audio-tracks"><MiniTrack label="Speech" events={dna.audio_dna.speech} duration={outputWidth} seek={seekOutput} /><MiniTrack label="Music" events={dna.audio_dna.music} duration={outputWidth} seek={seekOutput} /><MiniTrack label="SFX" events={dna.audio_dna.sfx} duration={outputWidth} seek={seekOutput} /><MiniTrack label="Pauses" events={dna.audio_dna.pauses} duration={outputWidth} seek={seekOutput} /><MiniTrack label="Speakers" events={dna.audio_dna.speaker_switches} duration={outputWidth} seek={seekOutput} /></div> : <p className="dw-empty">Audio evidence unavailable.</p>}<p className="dw-muted">{dna.audio_dna?.unknown.map(pretty).join(' · ')}</p></>}
      {tab === 'Performance' && <><div className="dw-panel-head"><b>Raw platform data</b><small>No derived quality score</small></div>{short.performance ? <div className="dw-facts">{['views', 'likes', 'comments', 'shares', 'saves', 'followers_at_post', 'uploaded_at', 'collected_at'].map(key => <div key={key}><span>{pretty(key)}</span><b>{key.endsWith('_at') ? String(short.performance?.[key] || '—') : metric(short.performance?.[key])}</b></div>)}</div> : <p className="dw-empty">Performance data has not been added.</p>}</>}
      {tab === 'Review' && <><div className="dw-panel-head"><b>Human review</b><small>Current verdict: {pretty(short.review_status)}</small></div><div className="dw-review-form"><label>Verdict<select value={reviewStatus} onChange={e => setReviewStatus(e.target.value)}><option value="approved">Approved</option><option value="needs_fix">Needs fix</option><option value="rejected">Rejected</option></select></label><label>Reason<select value={reason} onChange={e => setReason(e.target.value)}><option value="">No reason tag</option>{reasonTags.map(tag => <option value={tag} key={tag}>{pretty(tag)}</option>)}</select></label><label className="wide">Note<textarea value={note} onChange={e => setNote(e.target.value)} placeholder="What should be corrected or preserved?" /></label><button className="dw-primary" onClick={() => void saveReview()}>Append review</button></div><p className="dw-muted">Labels are append-only. Dataset identity: {short.short_id}.</p></>}
    </section>
  </div>
}
