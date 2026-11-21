import test from 'node:test'
import assert from 'node:assert/strict'
import { referenceSpanEvents, referenceMarkers, visibleReferenceShorts, visibleSourceEvents, sourceWindow, followSourceTime } from '../src/components/sourceTimeline.ts'
import { referenceMoments, shortMomentUrl } from '../src/components/referenceShorts.ts'

const short = { short_id: 'test', display_name: 'Question recut', mapping_state: 'exact_known_generation', retained_source_spans: [
  { source_start_s: 982.817, source_end_s: 986.2, short_start_s: 0, short_end_s: 3.383 },
  { source_start_s: 989.42, source_end_s: 991.07, short_start_s: 3.383, short_end_s: 5.033 },
] }

test('reference blocks use the same source scale and clipped window as evidence', () => {
  const marks = visibleSourceEvents(referenceSpanEvents(short), 980, 1000).marks
  assert.equal(marks.length, 2)
  assert.ok(Math.abs(marks[0].left - 14.085) < .000001)
  assert.ok(Math.abs(marks[0].width - 16.915) < .000001)
  const clipped = visibleSourceEvents(referenceSpanEvents(short), 985, 990).marks
  assert.equal(clipped[0].left, 0)
  assert.ok(Math.abs(clipped[0].width - 24) < .000001)
  assert.ok(Math.abs(clipped[1].width - 11.6) < .000001)
})

test('selected clipped span seeks the original source timestamp and shares playhead follow', () => {
  const event = visibleSourceEvents(referenceSpanEvents(short), 985, 990).marks[0].event
  let selectedTime
  const onSeek = seconds => { selectedTime = seconds }
  onSeek(event.start)
  assert.equal(selectedTime, 982.817)
  const window = followSourceTime(sourceWindow(0, 120, 2979), selectedTime, 2979)
  assert.ok(window.start <= selectedTime && window.end >= selectedTime)
  assert.match(event.label, /Used source/)
  assert.match(event.label, /Short position/)
  assert.match(event.label, /Known generation/)
})

test('row expansion is independent from portfolio count and unavailable stays unknown', () => {
  const many = Array.from({ length: 53 }, (_, index) => ({ ...short, short_id: String(index) }))
  assert.equal(visibleReferenceShorts(many, 6).length, 6)
  assert.equal(visibleReferenceShorts(many, 12).length, 12)
  assert.equal(visibleReferenceShorts(many, 60).length, 53)
  assert.equal(many.length, 53)
  assert.deepEqual(referenceSpanEvents({ ...short, mapping_state: 'unavailable', retained_source_spans: [] }), [])
})

test('full-source fit keeps all three real recut spans on the source scale', () => {
  const real = { ...short, retained_source_spans: [...short.retained_source_spans,
    { source_start_s: 994.24, source_end_s: 1003.7, short_start_s: 5.033, short_end_s: 14.493 }] }
  const fit = sourceWindow(0, 2979.021, 2979.021)
  const marks = visibleSourceEvents(referenceSpanEvents(real), fit.start, fit.end).marks
  assert.equal(marks.length, 3)
  assert.ok(Math.abs(marks[0].left - 982.817 / 2979.021 * 100) < .000001)
})

test('unresolved gaps and verified removals retain distinct markers and factual moment labels', () => {
  const mapped = { ...short, display_title: 'Question recut', alignment_state: 'partial',
    verified_removed_spans: [{ source_start_s: 986.2, source_end_s: 987, evidence_type: 'verified_removal' }],
    candidate_gaps: [{ source_start_s: 987, source_end_s: 989.42, evidence_type: 'unresolved_gap' }] }
  const marks = referenceMarkers(mapped)
  assert.deepEqual(marks.map(mark => mark.kind), ['retained', 'retained', 'verified_removal', 'unresolved_gap'])
  assert.match(marks[3].label, /Unresolved gap/)
  assert.doesNotMatch(marks[3].label, /Verified|\bcut\b/)
  assert.equal(referenceMoments([mapped], 986.5)[0].label, 'verified removal')
  assert.equal(referenceMoments([mapped], 988)[0].label, 'unresolved gap')
  assert.equal(referenceMoments([mapped], 983)[0].label, 'retained here')
  assert.equal(referenceMoments([mapped], 1200).length, 0)
})

test('unavailable mappings produce no retained moments; corresponding short time is optional', () => {
  const unavailable = { ...short, media_url: null, retained_source_spans: [], candidate_gaps: [], verified_removed_spans: [], alignment_state: 'unavailable' }
  assert.deepEqual(referenceMoments([unavailable], 983), [])
  assert.equal(shortMomentUrl(unavailable, short.retained_source_spans[0]), null)
  assert.equal(shortMomentUrl({ ...short, media_url: '/api/dataset/media/sha' }, short.retained_source_spans[1]), '/api/dataset/media/sha#t=3.383')
  assert.equal(shortMomentUrl({ ...short, media_url: '/api/dataset/media/sha' }, { source_start_s: 1, source_end_s: 2 }), null)
})
