import test from 'node:test'
import assert from 'node:assert/strict'
import { momentEvidence } from '../src/components/momentEvidence.ts'

test('moment inspector uses cached events and half-open source intervals', () => {
  const earlier = { start: 1, end: 3, type: 'context', label: 'Exact earlier text' }
  const later = { start: 3, end: 5, type: 'unknown', label: 'Exact later text' }
  const tracks = [{ name: 'Story', loaded: true, events: [earlier, later] }]
  assert.equal(momentEvidence(tracks, 2)[0].event, earlier)
  assert.equal(momentEvidence(tracks, 3)[0].event, later)
  assert.equal(momentEvidence(tracks, 6)[0].event, null)
})

test('missing evidence stays unknown; point observations are only shown near their timestamp', () => {
  const measured = { start: 10, end: 10, type: 'transient_peaks', label: 'measured signal · rms: .1' }
  const tracks = [{ name: 'Visual', loaded: false, events: [] }, { name: 'Audio', loaded: true, events: [measured] }]
  assert.deepEqual(momentEvidence(tracks, 10.4).map(row => row.event), [null, measured])
  assert.deepEqual(momentEvidence(tracks, 11).map(row => row.event), [null, null])
})
