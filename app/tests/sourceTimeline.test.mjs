import test from 'node:test'
import assert from 'node:assert/strict'
import { sourceTracks, sourceWindow, followSourceTime, visibleSourceEvents } from '../src/components/sourceTimeline.ts'

test('cached evidence maps source milliseconds/seconds without inventing labels', () => {
  const story = { semantic_units: [{ start_ms: 982817, end_ms: 986200, primary_story_role: 'unknown', transcript: 'Exact words.' }], story_segments: [] }
  const speech = { segments: [{ start_s: 982.817, end_s: 986.2, speaker: '2', text: 'Exact words.' }, { start_s: null, end_s: null, text: 'Untimed' }] }
  const visual = { groups: [{ category: 'Shots', events: [{ start_s: 984, end_s: null, type: 'source_cut', description: 'Cached cut', confidence: .2 }] }] }
  const audio = { groups: [{ category: 'Dynamics', events: [{ start_s: 985, end_s: null, type: 'transient_peaks', description: 'rms: .1', confidence: null, evidence_class: 'measured_signal' }] }] }
  const tracks = sourceTracks(story, speech, visual, audio)
  assert.deepEqual(tracks.map(t => t.name), ['Story', 'Speech', 'Visual', 'Audio'])
  assert.deepEqual(tracks[0].events[0], { start: 982.817, end: 986.2, type: 'unknown', label: 'Exact words.' })
  assert.equal(tracks[1].events.length, 1)
  assert.match(tracks[1].events[0].label, /Speaker 2 · Exact words\./)
  assert.equal(tracks[2].events[0].type, 'source_cut')
  assert.match(tracks[3].events[0].label, /measured signal/)
  assert.doesNotMatch(tracks[3].events[0].label, /impact|Confidence/)
})

test('window clips intersecting evidence and excludes distant events', () => {
  const events = [{ start: 5, end: 15 }, { start: 15, end: 15 }, { start: 30, end: 35 }]
  const result = visibleSourceEvents(events, 10, 20)
  assert.equal(result.total, 2)
  assert.deepEqual(result.marks.map(e => [e.left, e.width]), [[0, 50], [50, 0]])
  assert.equal(result.marks[0].event, events[0])
})

test('long-form overview thins original marks and focused window stays bounded', () => {
  const events = Array.from({ length: 10000 }, (_, i) => ({ start: i * .29, end: i * .29 + .1, type: 'cached', label: String(i) }))
  const result = visibleSourceEvents(events, 0, 2979)
  assert.equal(result.total, 10000)
  assert.ok(result.marks.length <= 160)
  assert.ok(result.marks.every(mark => events.includes(mark.event)))
  assert.deepEqual(sourceWindow(2950, 120, 2979), { start: 2859, end: 2979, span: 120 })
  assert.deepEqual(sourceWindow(0, 9999, 2979), { start: 0, end: 2979, span: 2979 })
})

test('shared seeks follow distant source time while retaining zoom', () => {
  const window = sourceWindow(0, 120, 2979)
  assert.equal(followSourceTime(window, 60, 2979), window)
  assert.deepEqual(followSourceTime(window, 2000, 2979), { start: 1940, end: 2060, span: 120 })
  assert.deepEqual(sourceWindow(-2, 1, 14.381), { start: 0, end: 5, span: 5 })
})

test('unknown or invalid timings are absent rather than placed at zero', () => {
  const tracks = sourceTracks(null, { segments: [
    { start_s: null, end_s: 3, text: 'unknown' }, { start_s: -1, end_s: 1, text: 'bad' },
    { start_s: 5, end_s: 3, text: 'reversed' }, { start_s: 0, end_s: 1, text: 'real zero' },
  ] }, null, null)
  assert.equal(tracks[1].events.length, 1)
  assert.equal(tracks[1].events[0].start, 0)
  assert.equal(tracks[0].loaded, false)
})
