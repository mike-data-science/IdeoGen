import test from 'node:test'
import assert from 'node:assert/strict'
import { readIntelligenceRoute as read, intelligenceHash as hash } from '../src/components/videoIntelligenceRoute.ts'
test('editing observation reviews retain their mode through canonical routing', () => {
  const url=hash('review',null,undefined,{mode:'observations'})
  assert.equal(url,'#video-intelligence/review?mode=observations')
  assert.deepEqual(read(url),{section:'review',identityId:null,reviewMode:'observations'})
  assert.equal(hash(read(url).section,null,undefined,{mode:read(url).reviewMode}),url)
})
test('canonical routes roundtrip source context and encoded IDs', () => {
  for (const section of ['source', 'analyze', 'shorts', 'short']) {
    const route = read(hash(section, 'source A', section === 'short' ? 'short/1' : undefined))
    assert.equal(route.section, section); assert.equal(route.identityId, 'source A')
    if (section === 'short') assert.equal(route.shortId, 'short/1')
  }
  for (const section of ['library', 'review']) assert.deepEqual(read(hash(section)), { section, identityId: null })
})
test('legacy Analyze normalizes; malformed and isolated short routes rejected', () => {
  assert.equal(hash(...['analyze', read('#video-intelligence/analyze/A').identityId]), '#video-intelligence/source/A/analyze')
  for (const path of ['source', 'source/A/short', 'source/A/short/B/extra', 'review/A', 'short/B', 'source/%ZZ', 'source//short/B']) assert.equal(read('#video-intelligence/' + path).section, 'invalid')
  assert.equal(read('#home'), null)
  assert.notEqual(hash('source', 'probable_A'), hash('source', 'probable_B'))
})
test('Compare pair is source scoped, encoded and reloadable; global entry is a chooser', () => {
  const url = hash('compare', 'source A', undefined, { a: 'short/1', b: 'short B' })
  assert.deepEqual(read(url), { section: 'compare', identityId: 'source A', shortA: 'short/1', shortB: 'short B' })
  assert.deepEqual(read('#video-intelligence/compare'), { section: 'compare', identityId: null })
})
test('Discover and Creator routes reload without borrowing creator ID as source context', () => {
  assert.deepEqual(read(hash('discover')), { section: 'discover', identityId: null })
  assert.deepEqual(read(hash('creator', '23')), { section: 'creator', identityId: null, creatorId: '23' })
  assert.equal(read('#video-intelligence/creator/invalid').section, 'invalid')
  assert.equal(read('#video-intelligence/creator/1/extra').section, 'invalid')
})
test('Learning is globally and source addressable; saved draft context does not alter identity', () => {
  assert.deepEqual(read(hash('learning')), { section: 'learning', identityId: null })
  assert.deepEqual(read(hash('learning', 'source A')), { section: 'learning', identityId: 'source A' })
  assert.deepEqual(read(hash('learning', 'source A') + '?intake=draft'), { section: 'learning', identityId: 'source A', intakeId: 'draft' })
})
