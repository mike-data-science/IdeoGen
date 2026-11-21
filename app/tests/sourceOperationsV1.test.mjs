import test from 'node:test'
import assert from 'node:assert/strict'
import {sourceGroup,sourceCounts,sourceList} from '../src/components/sourceOperations.ts'
const rows=['READY','INDEXED','FAILED','DOWNLOADED','DOWNLOADING','ANALYZING','WAITING_FOR_WORKER'].map((state,i)=>({item_id:String(i),primary_state:state,title:state}))
test('source summaries use the same disjoint groups as card filters',()=>{
 const counts=sourceCounts(rows)
 assert.equal(counts.All,7);assert.equal(counts.Ready,2);assert.equal(counts.Waiting,2)
 for(const group of ['Ready','Failed','Waiting','Downloading','Processing'])assert.equal(sourceList(rows,group,'activity').length,counts[group])
})
test('active work precedes blocked and ready; sorting does not mutate snapshots',()=>{
 const before=JSON.stringify(rows);const sorted=sourceList(rows,'All','activity')
 assert.equal(sorted[0].primary_state,'DOWNLOADING');assert.equal(sorted[1].primary_state,'ANALYZING')
 assert(['READY','INDEXED'].includes(sorted.at(-1).primary_state));assert.equal(JSON.stringify(rows),before)
 assert.equal(sourceGroup('DOWNLOADED'),'Waiting');assert.equal(sourceGroup('INDEXED'),'Ready')
})
