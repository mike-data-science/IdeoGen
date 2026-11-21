import test from 'node:test'
import assert from 'node:assert/strict'
import { readIntelligenceRoute as read, intelligenceHash as hash } from '../src/components/videoIntelligenceRoute.ts'
test('collection Analyzer and source Analyze routes remain distinct',()=>{
 assert.deepEqual(read('#video-intelligence/analyze'),{section:'collections',identityId:null})
 assert.equal(read(hash('collections','analysis_collection_test')).collectionId,'analysis_collection_test')
 assert.equal(read('#video-intelligence/source/source_A/analyze').section,'analyze')
 assert.equal(read('#video-intelligence/source/source_A/analyze').identityId,'source_A')
})
