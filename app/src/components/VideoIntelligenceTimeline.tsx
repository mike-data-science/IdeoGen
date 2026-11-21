import { useEffect, useId, useMemo, useState } from 'react'
import type { ReferenceShort, ReferenceSourceSpan } from '../types'
import { referenceMarkers, visibleReferenceShorts } from './sourceTimeline'
import { alignmentLabel } from './referenceShorts'
import type { SourceEvent, SourceTrack } from './sourceTimeline'
import { followSourceTime, sourceTimeLabel, sourceWindow, visibleSourceEvents } from './sourceTimeline'

type Props = { duration: number; currentTime: number; tracks: SourceTrack[]; referenceShorts: ReferenceShort[]; referencesLoading: boolean; referencesError: string; selectedShortId: string | null; onReferenceSelect: (short: ReferenceShort, span: ReferenceSourceSpan | null) => void; onSeek: (seconds: number) => void }

export default function VideoIntelligenceTimeline({ duration, currentTime, tracks, referenceShorts, referencesLoading, referencesError, selectedShortId, onReferenceSelect, onSeek }: Props) {
  const headingId = useId()
  const [window, setWindow] = useState(() => sourceWindow(0, 120, duration))
  const [referenceLimit, setReferenceLimit] = useState(6)
  const [selectedReference, setSelectedReference] = useState<{ shortId: string; index: number } | null>(null)
  const [selected, setSelected] = useState<SourceEvent | null>(null)
  useEffect(() => { setWindow(previous => followSourceTime(sourceWindow(previous.start, previous.span, duration), currentTime, duration)) }, [currentTime, duration])
  const view = sourceWindow(window.start, window.span, duration)
  const referenceRows = useMemo(() => visibleReferenceShorts(referenceShorts, referenceLimit).map(short => ({ short, ...visibleSourceEvents(referenceMarkers(short), view.start, view.end) })), [referenceShorts, referenceLimit, window.start, window.span, duration])
  const rows = useMemo(() => tracks.map(track => ({ ...track, ...visibleSourceEvents(track.events, view.start, view.end) })), [tracks, view.start, view.end])
  const zoom = (factor: number) => setWindow(sourceWindow(currentTime - view.span * factor / 2, view.span * factor, duration))
  const choose = (event: SourceEvent) => { setSelectedReference(null); setSelected(event); onSeek(event.start) }

  return <section className="vi-source-timeline pc-surface" aria-labelledby={headingId}>
    <div className="vi-timeline-heading"><div><h2 id={headingId} className="pc-section-title">Source timeline</h2><p className="pc-meta">Read-only evidence · {sourceTimeLabel(view.start)}–{sourceTimeLabel(view.end)} of {sourceTimeLabel(duration)}</p></div>
      <div className="vi-timeline-controls"><output className="vi-timeline-time" aria-label="Current source timestamp">{sourceTimeLabel(currentTime)}</output><button className="pc-button" onClick={() => zoom(.5)} disabled={view.span <= Math.min(5, duration)} aria-label="Zoom in">+</button><button className="pc-button" onClick={() => zoom(2)} disabled={view.span >= duration} aria-label="Zoom out">−</button><button className="pc-button" onClick={() => setWindow(sourceWindow(0, duration, duration))}>Fit source</button></div>
    </div>
    <div className="vi-timeline-ruler"><span className="pc-meta">Source time</span><div><div className="vi-timeline-ticks">{[0, .25, .5, .75, 1].map(fraction => <span key={fraction}>{sourceTimeLabel(view.start + fraction * view.span)}</span>)}</div><input type="range" min={view.start} max={view.end} step="0.01" value={Math.max(view.start, Math.min(view.end, currentTime))} onChange={event => onSeek(Number(event.target.value))} aria-label="Seek source within visible window" aria-valuetext={sourceTimeLabel(currentTime)} /></div></div>
    {rows.map(track => <div className={`vi-timeline-row is-${track.name.toLowerCase()}`} key={track.name}><span className="vi-timeline-track-name">{track.name}</span><div className="vi-timeline-lane">
      <button className="vi-timeline-lane-seek" aria-label={`Seek within ${track.name} track`} onClick={event => { const box = event.currentTarget.getBoundingClientRect(); onSeek(view.start + (event.detail === 0 ? .5 : Math.max(0, Math.min(1, (event.clientX - box.left) / box.width))) * view.span) }} />
      {!track.marks.length && <span className="vi-timeline-empty">{!track.loaded ? 'Evidence not loaded · see panel below' : track.events.length ? 'No events in this window' : 'No timed evidence'}</span>}
      {track.marks.map(({ event, left, width }, index) => <button key={index} className="vi-timeline-event" style={{ left: `${left}%`, width: `max(4px, ${width}%)`, maxWidth: `${100 - left}%` }} onClick={() => choose(event)} title={`${event.type} · ${sourceTimeLabel(event.start)}–${sourceTimeLabel(event.end)}\n${event.label}`} aria-label={`${track.name}: ${event.type}, ${sourceTimeLabel(event.start)}. ${event.label}`} />)}
      <span className="vi-timeline-playhead" style={{ left: `${Math.max(0, Math.min(100, (currentTime - view.start) / view.span * 100))}%` }} />
    </div></div>)}
    <div className="vi-reference-heading"><h3 className="pc-card-title">Reference shorts</h3><span className="pc-meta">{referenceShorts.length ? `${referenceShorts.length} linked shorts` : ''}</span></div>
    {referencesLoading ? <p className="pc-meta" role="status">Loading reference short mappings…</p> : referencesError ? <p className="pc-meta" role="alert">{referencesError}</p> : !referenceShorts.length ? <p className="pc-meta">No linked reference shorts.</p> : <>
      {referenceRows.map(({ short, marks, total }) => <div className={`vi-timeline-row vi-reference-row${selectedShortId === short.short_id ? ' is-selected' : ''}`} key={short.short_id} data-short-id={short.short_id}>
        <button className="vi-timeline-track-name vi-reference-name" title={`${short.display_title} · ${short.origin} · ${alignmentLabel(short)}`} aria-label={`Select reference: ${short.display_title}`} aria-pressed={selectedShortId === short.short_id} onClick={() => { setSelectedReference(null); onReferenceSelect(short, short.retained_source_spans[0] || null); if (short.retained_source_spans[0]) onSeek(short.retained_source_spans[0].source_start_s) }}>{short.display_title}</button>
        <div className={`vi-timeline-lane${['partial', 'uncertain'].includes(short.alignment_state) ? ' is-uncertain' : ''}`}>
          {!marks.length && <span className="vi-timeline-empty">{short.alignment_state === 'unavailable' ? 'Mapping unavailable' : total === 0 ? 'No mapped evidence in this window' : 'No timed mapping'}</span>}
          {marks.map(({ event, left, width }) => <button key={`${event.kind}:${event.index}`} className={`vi-timeline-event is-${event.kind}${selectedReference?.shortId === short.short_id && selectedReference.index === event.index && event.kind === 'retained' ? ' is-selected' : ''}`} style={{ left: `${left}%`, width: `max(4px, ${width}%)`, maxWidth: `${100 - left}%`, opacity: event.kind === 'retained' && event.span.confidence != null ? Math.max(.45, event.span.confidence) : undefined }} title={event.label} aria-label={event.label} onClick={() => { setSelectedReference(event.kind === 'retained' ? { shortId: short.short_id, index: event.index } : null); setSelected(event); onReferenceSelect(short, event.kind === 'retained' ? event.span : null); onSeek(event.start) }} />)}
          <span className="vi-timeline-playhead" style={{ left: `${Math.max(0, Math.min(100, (currentTime - view.start) / view.span * 100))}%` }} />
        </div>
      </div>)}
      {referenceLimit < referenceShorts.length && <button className="pc-button vi-reference-more" onClick={() => setReferenceLimit(value => value + 6)}>Show more shorts ({referenceShorts.length - referenceLimit})</button>}
      <p className="pc-meta vi-reference-note">Known generation records editing decisions; it is not independent alignment verification. Dashed marks indicate partial alignment.</p>
    </>}
    <div className="vi-timeline-footer"><p className="pc-meta">{rows.some(row => row.total > row.marks.length) ? 'Overview thinned for readability. Zoom in for more events; full evidence remains in the panels.' : 'Select a mark or source time to inspect. No editing controls.'}</p>
      {view.span < duration && <label className="vi-timeline-window pc-meta">Visible window <input type="range" min="0" max={duration - view.span} step="0.1" value={view.start} onChange={event => setWindow(sourceWindow(Number(event.target.value), view.span, duration))} aria-label="Move visible source window" /></label>}
    </div>
    {selected && <p className="vi-timeline-selection" role="status"><strong>{selected.type.replaceAll('_', ' ')} · {sourceTimeLabel(selected.start)}–{sourceTimeLabel(selected.end)}</strong><span>{selected.label}</span></p>}
  </section>
}
