import test from 'node:test'
import assert from 'node:assert/strict'
import {referenceInputKind,evidenceEvents,insightValue,readWorkspace,workspaceHash,matchLabel} from '../src/components/collectionWorkspace.ts'
import {readIntelligenceRoute,intelligenceHash} from '../src/components/videoIntelligenceRoute.ts'
test('collection view and selected item survive canonical routing',()=>{
 const hash=workspaceHash('collection','References','reference_ID')
 const route=readIntelligenceRoute(hash)
 assert.equal(route.collectionView,'references');assert.equal(route.collectionItem,'reference_ID')
 assert.equal(intelligenceHash('collections',route.collectionId,undefined,{view:route.collectionView,item:route.collectionItem}),hash)
 assert.deepEqual(readWorkspace(hash),{view:'References',itemId:'reference_ID'})
})
test('unknown measurements and unattempted source matching are not shown as zero/exact',()=>{
 assert.equal(insightValue({value:null,sample_count:0}),'Unknown')
 assert.equal(insightValue({value:0,sample_count:2}),'0')
 assert.equal(matchLabel({}),'Awaiting match')
 assert.equal(matchLabel({match:{verdict:'PROBABLE_SOURCE'}}),'Probable')
})
test('evidence timeline preserves real units, uncertainty and valid timestamps',()=>{
 const events=evidenceEvents({transcript:{segments:[{start:1,end:2,text:'Exact wording'},{start:-1,end:0,text:'Invalid'}]},audio:{music_regions:[{start_ms:400,end_ms:1500}],sfx_events:[{start_ms:750,end_ms:800,type:'impact',confidence:.5}]},visual_grammar:{cuts_ms:[1500],motion_observations:[{start_ms:1000,end_ms:1400,type:'punch_in',confidence:.9}]}})
 assert.equal(events.length,5);assert.equal(events.find(e=>e.track==='Speech').text,'Exact wording')
 assert.equal(events.find(e=>e.track==='SFX').uncertain,true)
 assert.equal(events.find(e=>e.track==='Motion').start,1)
 assert.deepEqual(events,evidenceEvents({transcript:{segments:[{start:1,end:2,text:'Exact wording'},{start:-1,end:0,text:'Invalid'}]},audio:{music_regions:[{start_ms:400,end_ms:1500}],sfx_events:[{start_ms:750,end_ms:800,type:'impact',confidence:.5}]},visual_grammar:{cuts_ms:[1500],motion_observations:[{start_ms:1000,end_ms:1400,type:'punch_in',confidence:.9}]}}))
})
test('missing source observations remain absent, not generated',()=>{
 assert.deepEqual(evidenceEvents({reference_dna:{motion:{observations:[]}}}),[])
 assert.deepEqual(readWorkspace('#video-intelligence/collections/x?view=unsupported'),{view:'Overview',itemId:null})
})

test('optional references distinguish creator profiles from individual videos',()=>{
 assert.equal(referenceInputKind('https://www.youtube.com/@DoubleCoverageCity'),'creator')
 assert.equal(referenceInputKind('https://www.instagram.com/doublecoverage/reels/'),'creator')
 assert.equal(referenceInputKind('https://www.tiktok.com/@example'),'creator')
 assert.equal(referenceInputKind('https://www.youtube.com/watch?v=video'),'url')
 assert.equal(referenceInputKind('https://www.instagram.com/reel/post/'),'url')
 assert.equal(referenceInputKind('https://www.tiktok.com/@example/video/123'),'url')
})
