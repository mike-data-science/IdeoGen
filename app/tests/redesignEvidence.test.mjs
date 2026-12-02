import assert from 'node:assert/strict'
import test from 'node:test'
import { outputToSourceTime, sourceToOutputTime } from '../src/design-system/editEvidence.ts'
import { phaseForStage, showProjectClips } from '../src/design-system/jobPhases.ts'

test('a transcript seek maps to the rendered clock across removed speech', () => {
  const timeline = { edit_decisions: { retained_ranges_ms: [[10000, 12000], [16000, 19000]] } }
  assert.equal(sourceToOutputTime(11, 10, timeline), 1)
  assert.equal(sourceToOutputTime(13, 10, timeline), 2)
  assert.equal(sourceToOutputTime(17, 10, timeline), 3)
  assert.equal(outputToSourceTime(2, 10, timeline), 16)
  assert.equal(outputToSourceTime(5, 10, timeline), 19)
  assert.equal(outputToSourceTime(2, 10), 12)
})

test('partial failures keep the retry page and its direct clip route available', () => {
  assert.equal(phaseForStage('render')?.name, 'Render')
  assert.equal(showProjectClips('failed', true), false)
  assert.equal(showProjectClips('failed', true, 'lifecycle'), false)
  assert.equal(showProjectClips('failed', true, 'clips'), true)
  assert.equal(showProjectClips('failed', false, 'clips'), false)
  assert.equal(showProjectClips('done', true), true)
})

test('edit preparation and analysis after rendering have accurate progress labels', () => {
  assert.equal(phaseForStage('visual_join_treatment')?.name, 'Edit')
  assert.equal(phaseForStage('ai_edit_plan')?.name, 'Edit')
  assert.equal(phaseForStage('source_analysis')?.name, 'Source analysis')
})
