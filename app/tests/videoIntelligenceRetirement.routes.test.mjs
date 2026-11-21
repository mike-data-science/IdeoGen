import test from 'node:test'
import assert from 'node:assert/strict'
import { readLegacyIntelligenceRoute as legacy } from '../src/components/videoIntelligenceRoute.ts'
import { readIntelligenceRoute as read, intelligenceHash as hash } from '../src/components/videoIntelligenceRoute.ts'

test('legacy Analyzer entries preserve native creator versus job context', () => {
  for (const path of ['#analyzer', '#analyzer/home', '#analyzer/list']) assert.equal(legacy(path).destination, '#video-intelligence/library')
  assert.equal(legacy('#analyzer-sources').destination, '#video-intelligence/discover')
  for (const path of ['#analyzer/queue', '#analyzer-research-queue']) assert.equal(legacy(path).destination, '#video-intelligence/discover/activity')
  assert.deepEqual(legacy('#analyzer/detail/job%2F1'), { kind: 'job', recordId: 'job/1' })
  assert.deepEqual(legacy('#analyzer-source-detail/12'), { kind: 'creator', recordId: '12' })
  assert.equal(read('#analyzer/detail/job').section, 'legacy')
  assert.equal(read('#video-intelligence/analyze').section, 'collections')
})
test('Dataset redirects and native detail context are unified', () => {
  for (const path of ['#dataset', '#dataset/overview', '#dataset/collections']) assert.equal(legacy(path).destination, '#video-intelligence/learning')
  assert.equal(legacy('#dataset/review').destination, '#video-intelligence/review')
  assert.equal(legacy('#dataset/compare').destination, '#video-intelligence/compare')
  assert.deepEqual(legacy('#dataset/collection/group/short/short'), { kind: 'short', recordId: 'short', contextId: 'group' })
  assert.deepEqual(legacy('#dataset/compare?a=A&b=B'), { kind: 'compare', recordId: '', a: 'A', b: 'B' })
  assert.equal(legacy('#dataset/intake/draft').kind, 'batch')
})
test('unresolved drafts and activity are canonical and reloadable; unrelated routes unchanged', () => {
  assert.deepEqual(read(hash('intake', null, undefined, { intake: 'draft/A' })), { section: 'intake', identityId: null, intakeId: 'draft/A' })
  assert.deepEqual(read(hash('activity')), { section: 'activity', identityId: null })
  assert.notEqual(hash('source', 'probable_A'), hash('source', 'probable_B'))
  for (const path of ['#project/A/clips', '#analytics', '#home']) assert.equal(legacy(path), null)
  assert.equal(legacy('#dataset/short/%ZZ').recordId, '')
})

 test('legacy Backups opens the unified panel and survives canonical normalization', () => {
  const destination=legacy('#dataset/backups').destination
  assert.equal(destination,'#video-intelligence/learning?panel=backups')
  const route=read(destination)
  assert.equal(route.backupPanel,true)
  assert.equal(hash('learning',null,undefined,{panel:'backups'}),destination)
 })
