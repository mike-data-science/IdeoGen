import test from 'node:test'
import assert from 'node:assert/strict'
import {evidenceEvents,panels} from '../src/components/collectionWorkspace.ts'

test('unified v2 tracks use final milliseconds, retain uncertainty, and expose reverse operations',()=>{
 const data={multimodal_v2:{timeline:{tracks:{speech:[{start_ms:100,end_ms:1000,text:'Exact transcript'}],caption:[{event_id:'c',start_ms:300,end_ms:800,text:'Exact caption',verification_state:'CANDIDATE'}],graphics:[{start_ms:1000,end_ms:2000,type:'HEADLINE_CARD'}],motion:[{start_ms:1200,end_ms:1600,type:'ZOOM_IN',verification_state:'CANDIDATE'}]}},operations:{operations:[{start_ms:400,end_ms:400,type:'REMOVE_SOURCE',verification_state:'VERIFIED'}]}}}
 const events=evidenceEvents(data)
 assert.equal(events.find(e=>e.track==='Speech').start,.1)
 assert.equal(events.find(e=>e.track==='Captions').uncertain,true)
 assert.equal(events.find(e=>e.track==='Operations').uncertain,false)
 assert(events.some(e=>e.track==='Text/Graphics'))
 assert.deepEqual(events,evidenceEvents(data))
 assert(panels.includes('Reverse engineering'))
})
test('unknown v2 does not become synthetic observations or duplicate legacy data',()=>{
 assert.deepEqual(evidenceEvents({multimodal_v2:{timeline:{tracks:{speech:[],motion:[]}},operations:{operations:[]}},transcript:{segments:[{start:0,end:1,text:'old'}]}}),[])
})
