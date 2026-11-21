import type { LibraryAudio, LibraryStory, LibraryTranscript, LibraryVisual, ReferenceShort, ReferenceSourceSpan } from '../types'

export type SourceEvent = { start: number; end: number; type: string; label: string }
export type SourceTrack = { name: string; events: SourceEvent[]; loaded: boolean }
const validTime = (value: unknown): value is number => typeof value === 'number' && Number.isFinite(value) && value >= 0

export function sourceTracks(story: LibraryStory | null, transcript: LibraryTranscript | null, visual: LibraryVisual | null, audio: LibraryAudio | null): SourceTrack[] {
  const event = (start: unknown, end: unknown, type: string, label: string): SourceEvent[] =>
    validTime(start) && (end == null || validTime(end) && end >= start)
      ? [{ start, end: validTime(end) ? end : start, type, label }] : []
  return [
    { name: 'Story', loaded: story != null, events: (story?.semantic_units.length ? story.semantic_units.map(row => ({ start: row.start_ms, end: row.end_ms, type: row.primary_story_role || 'unknown', label: row.transcript || '' }))
      : (story?.story_segments || []).map(row => ({ start: row.start_ms, end: row.end_ms, type: 'story_segment', label: row.story_id || '' })))
      .flatMap(row => event(validTime(row.start) ? row.start / 1000 : null, validTime(row.end) ? row.end / 1000 : null, row.type, row.label)) },
    { name: 'Speech', loaded: transcript != null, events: (transcript?.segments || []).flatMap(row => event(row.start_s, row.end_s, 'speech', [row.speaker != null ? `Speaker ${row.speaker}` : '', row.text].filter(Boolean).join(' · '))) },
    ...([['Visual', visual], ['Audio', audio]] as const).map(([name, data]) => ({ name, loaded: data != null, events: (data?.groups || []).flatMap(group => group.events.flatMap(row => event(row.start_s, row.end_s, row.type,
      `${group.category} · ${'evidence_class' in row ? row.evidence_class.replaceAll('_', ' ') + ' · ' : ''}${row.description}${row.confidence != null ? ` · Confidence ${Math.round(row.confidence * 100)}%` : ''}`))) })),
  ].map(track => ({ ...track, events: track.events.sort((a, b) => a.start - b.start || a.end - b.end) }))
}

export function sourceWindow(start: number, span: number, duration: number) {
  const width = Math.min(duration, Math.max(Math.min(5, duration), span))
  const left = Math.max(0, Math.min(start, duration - width))
  return { start: left, end: left + width, span: width }
}

export function followSourceTime(window: ReturnType<typeof sourceWindow>, time: number, duration: number) {
  return time < window.start || time > window.end
    ? sourceWindow(time - window.span / 2, window.span, duration) : window
}

export function visibleSourceEvents<T extends SourceEvent>(events: T[], start: number, end: number, limit = 160) {
  const visible = events.filter(event => event.start <= end && event.end >= start)
  // shortcut: show one original event per time bucket in dense views; add canvas detail if overlap inspection is needed.
  const sampled = visible.length <= limit ? visible : [...new Map(visible.map(event => [
    Math.min(limit - 1, Math.floor(Math.max(0, event.start - start) / (end - start) * limit)), event,
  ])).values()]
  return { total: visible.length, marks: sampled.map(event => ({ event,
    left: Math.max(0, (event.start - start) / (end - start)) * 100,
    width: (Math.min(end, event.end) - Math.max(start, event.start)) / (end - start) * 100,
  })) }
}

export function sourceTimeLabel(seconds: number) {
  const whole = Math.floor(seconds)
  return `${Math.floor(whole / 3600) ? Math.floor(whole / 3600) + ':' : ''}${String(Math.floor(whole / 60) % 60).padStart(2, '0')}:${String(whole % 60).padStart(2, '0')}`
}

export const mappingLabel = (state: ReferenceShort['mapping_state']) => ({ exact_known_generation: 'Known generation', verified_alignment: 'Verified alignment', partial_alignment: 'Partial alignment', unavailable: 'Mapping unavailable' })[state]
export const visibleReferenceShorts = (shorts: ReferenceShort[], limit: number) => shorts.slice(0, limit)
export const referenceSpanLabel = (short: ReferenceShort, span: ReferenceSourceSpan) => [
  short.display_title || short.display_name,
  `Used source: ${sourceTimeLabel(span.source_start_s)}–${sourceTimeLabel(span.source_end_s)}`,
  span.short_start_s != null && span.short_end_s != null ? `Short position: ${sourceTimeLabel(span.short_start_s)}–${sourceTimeLabel(span.short_end_s)}` : null,
  `Mapping: ${short.alignment_state === 'uncertain' ? 'Uncertain alignment' : mappingLabel(short.mapping_state)}`,
  span.confidence != null ? `Confidence ${Math.round(span.confidence * 100)}%` : null,
].filter(Boolean).join(' · ')
export const referenceSpanEvents = (short: ReferenceShort) => short.retained_source_spans.map((span, index) => ({
  start: span.source_start_s, end: span.source_end_s, type: 'reference_short', label: referenceSpanLabel(short, span), index,
}))
export const referenceMarkers = (short: ReferenceShort) => [
  ...referenceSpanEvents(short).map(event => ({ ...event, kind: 'retained' as const, span: short.retained_source_spans[event.index] })),
  ...([['verified_removal', short.verified_removed_spans], ['unresolved_gap', short.candidate_gaps], ['reorder', short.reordered_spans]] as const).flatMap(([kind, spans]) => (spans || []).map((span, index) => ({
    start: span.source_start_s, end: span.source_end_s, type: kind, kind, index, span,
    label: `${short.display_title} · ${kind === 'verified_removal' ? 'Verified removal' : kind === 'reorder' ? 'Move / reorder' : 'Unresolved gap'}: ${sourceTimeLabel(span.source_start_s)}–${sourceTimeLabel(span.source_end_s)}`,
  }))),
]
