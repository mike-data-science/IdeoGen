import test from 'node:test'
import assert from 'node:assert/strict'
import { sourceStatusLabel } from '../src/components/sourceAnalysisStatus.ts'

test('failed latest run preserves visible previous-success context', () => {
  assert.equal(sourceStatusLabel({ status: 'failed', analysis_state: 'failed', has_usable_previous_analysis: true }),
    'Latest run failed — previous analysis available')
})

test('canonical evidence completeness overrides compatibility status', () => {
  assert.equal(sourceStatusLabel({ status: 'completed', analysis_state: 'partial' }), 'Partial analysis')
  assert.equal(sourceStatusLabel({ status: 'completed', analysis_state: 'complete' }), 'Analysis complete')
  assert.equal(sourceStatusLabel({ status: 'failed', analysis_state: 'interrupted' }), 'Analysis interrupted')
})

test('historical complete evidence without DNA and legacy payloads remain readable', () => {
  assert.equal(sourceStatusLabel({ status: 'completed', analysis_state: 'complete', dna_run_id: null }), 'Analysis complete')
  assert.equal(sourceStatusLabel({ status: 'not_analyzed' }), 'Not analyzed')
  assert.equal(sourceStatusLabel({ status: 'running' }), 'Analyzing source')
})
