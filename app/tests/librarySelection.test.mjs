import test from 'node:test'
import assert from 'node:assert/strict'
import { toggleSourceSelection, removalEligibility } from '../src/components/librarySelection.ts'
import { readIntelligenceRoute, intelligenceHash } from '../src/components/videoIntelligenceRoute.ts'

test('selection supports more than twenty independent sources and preserves previous state', () => {
  let selected = new Set()
  for (let n = 0; n < 27; n++) selected = toggleSourceSelection(selected, `source-${n}`)
  const next = toggleSourceSelection(selected, 'source-4')
  assert.equal(selected.size, 27); assert.equal(next.size, 26)
  assert(next.has('source-24')); assert(!next.has('source-4'))
})
test('bulk eligibility requires the existing positive safety classification; unknown stays protected', () => {
  assert.equal(removalEligibility({ removable: true, classifications: ['SAFE_METADATA_ONLY'] }).removable, true)
  assert.equal(removalEligibility(null).removable, false)
  assert.equal(removalEligibility({ removable: true, classifications: ['future_unknown'] }).removable, false)
  const protectedSource = removalEligibility({ removable: false, classifications: ['HAS_ANALYSIS', 'HAS_LEARNING_DATA'] })
  assert.deepEqual(protectedSource.labels, ['Protected by analysis', 'Protected by learning data'])
})
test('source and Analyze deep links roundtrip and retain legacy Library compatibility', () => {
  for (const section of ['source', 'analyze']) {
    assert.deepEqual(readIntelligenceRoute(intelligenceHash(section, 'identity/with space')), { section, identityId: 'identity/with space' })
  }
  assert.deepEqual(readIntelligenceRoute(intelligenceHash('library', 'identity/with space')), { section: 'library', identityId: null })
  assert.deepEqual(readIntelligenceRoute('#video-intelligence/source'), { section: 'invalid', identityId: null })
  assert.deepEqual(readIntelligenceRoute('#video-intelligence/source/%wrong'), { section: 'invalid', identityId: null })
  assert.deepEqual(readIntelligenceRoute('#video-intelligence/library'), { section: 'library', identityId: null })
})
