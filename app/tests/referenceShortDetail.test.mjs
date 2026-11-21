import test from 'node:test'
import assert from 'node:assert/strict'
import { mappedTime } from '../src/components/referenceShorts.ts'
const spans = [{ source_start_s: 982.817, source_end_s: 986.2, short_start_s: 0, short_end_s: 3.383 }, { source_start_s: 989.42, source_end_s: 991.07, short_start_s: 3.383, short_end_s: 5.033 }, { source_start_s: 994.24, source_end_s: 1003.7, short_start_s: 5.033, short_end_s: 14.493 }]
test('real recut maps both directions inside each recorded span', () => {
  for (const span of spans) {
    assert.equal(mappedTime(spans, span.source_start_s, 'source'), span.short_start_s)
    assert.equal(mappedTime(spans, span.short_start_s, 'short'), span.source_start_s)
    assert.ok(Math.abs(mappedTime(spans, span.short_start_s + .2, 'short') - span.source_start_s - .2) < 1e-8)
  }
})
test('source gaps and unavailable mappings never acquire invented short timing', () => {
  assert.equal(mappedTime(spans, 988, 'source'), null)
  assert.equal(mappedTime([], 1, 'short'), null)
  assert.equal(mappedTime([{ source_start_s: 0, source_end_s: 2 }], 1, 'source'), null)
})
test('exact joins use the following span; malformed ranges cannot synchronize', () => {
  assert.equal(mappedTime(spans, 3.383, 'short'), 989.42)
  assert.equal(mappedTime(spans, 14.493, 'short'), null)
  assert.equal(mappedTime([{ source_start_s: 0, source_end_s: 1, short_start_s: 1, short_end_s: 1 }], .5, 'source'), null)
})

import { referenceMarkers } from '../src/components/sourceTimeline.ts'
test('explicit MOVE markers remain separate from verified removals and unresolved gaps', () => {
  const span = spans[0]
  const short = { display_title:'Recut', mapping_state:'exact_known_generation', alignment_state:'known_generation', retained_source_spans:[span], reordered_spans:[span], verified_removed_spans:[], candidate_gaps:[{source_start_s:986.2,source_end_s:989.42}] }
  const marks = referenceMarkers(short)
  assert.deepEqual(marks.map(mark=>mark.kind),['retained','unresolved_gap','reorder'])
  assert.ok(marks[2].label.includes('Move / reorder'))
  assert.equal(marks.filter(mark=>mark.kind==='verified_removal').length,0)
})
