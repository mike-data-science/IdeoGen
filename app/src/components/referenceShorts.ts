import type { ReferenceShort, ReferenceSourceSpan } from '../types'

export const alignmentLabel = (short: ReferenceShort) => ({ verified: 'Verified alignment', known_generation: 'Known generation', partial: 'Partial alignment', unavailable: 'Mapping unavailable', uncertain: 'Uncertain alignment' })[short.alignment_state]
export const mappingMethodLabel = (short: ReferenceShort) => ({ reverse_edit: 'Reverse Edit', edit_timeline: 'EditTimeline', generated_source_mapping: 'Generated source mapping', imported_alignment: 'Imported alignment', unknown: 'Unknown' })[short.source_mapping_method]
export const retainedSeconds = (short: ReferenceShort) => short.retained_source_spans.reduce((total, span) => total + span.source_end_s - span.source_start_s, 0)
export const shortMomentUrl = (short: ReferenceShort, span?: ReferenceSourceSpan | null) => short.media_url && span?.short_start_s != null ? `${short.media_url}#t=${span.short_start_s}` : null
export function referenceMoments(shorts: ReferenceShort[], time: number) {
  const contains = (span: ReferenceSourceSpan) => span.source_start_s <= time && time < span.source_end_s
  return shorts.flatMap(short => [
    ...short.retained_source_spans.filter(contains).map(() => ({ short, label: 'retained here' })),
    ...short.verified_removed_spans.filter(contains).map(() => ({ short, label: 'verified removal' })),
    ...short.candidate_gaps.filter(contains).map(() => ({ short, label: 'unresolved gap' })),
  ])
}

// Mapping is defined only inside recorded spans; never interpolate across source gaps.
export function mappedTime(spans: ReferenceSourceSpan[], time: number, direction: 'source' | 'short'): number | null {
  for (const span of spans) {
    if (span.short_start_s == null || span.short_end_s == null) continue
    const [start, end, targetStart, targetEnd] = direction === 'source'
      ? [span.source_start_s, span.source_end_s, span.short_start_s, span.short_end_s]
      : [span.short_start_s, span.short_end_s, span.source_start_s, span.source_end_s]
    if ([start, end, targetStart, targetEnd, time].every(Number.isFinite) && end > start && targetEnd > targetStart && time >= start && time < end)
      return targetStart + (time - start) / (end - start) * (targetEnd - targetStart)
  }
  return null
}
