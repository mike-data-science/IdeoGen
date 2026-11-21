import test from 'node:test';import assert from 'node:assert/strict';import {decisions,ordered,category,progress,description,nextUnreviewed} from '../src/teachingReview.ts'
const row=(id,modality,prediction={})=>({observation_id:id,modality,label:'UNKNOWN',prediction:{start_ms:0,...prediction}})
test('plain decisions preserve the four append-only verdicts',()=>assert.deepEqual(decisions.map(d=>d.verdict),['CORRECT','PARTIAL','INCORRECT','UNVERIFIABLE']))
test('guided order skips empty categories and preserves input',()=>{const rows=[row('music','Music'),row('head','Caption/Text',{role:'HEADLINE'}),row('cap','Caption/Text',{role:'CAPTIONS'}),row('frame','Layout')];assert.deepEqual(ordered(rows).map(category),['Layout','Captions','Headline','Audio']);assert.equal(rows[0].observation_id,'music')})
test('progress counts decisions separately from confirmation',()=>{const rows=[row('a','Layout'),{...row('b','Motion'),review:{human_verdict:'PARTIAL'}},{...row('c','Music'),review:{human_verdict:'CORRECT'}}];assert.deepEqual(progress(rows),{total:3,reviewed:2,confirmed:1});assert.equal(nextUnreviewed(ordered(rows),'b'),'a')})
test('primary descriptions hide enums and make uncertainty clear',()=>{assert.equal(description(row('a','Layout',{layout:'speaker_full'})),'Speaker fills the frame');assert.equal(description(row('b','Caption/Text',{role:'CAPTIONS',zone:'lower_middle'})),'Captions near the bottom');assert.equal(description(row('c','Motion',{type:'PUNCH_IN'})),'Quick punch-in')})
test('motion and sound names stay human readable',()=>{assert.equal(description(row('hit','SFX',{schema_version:'sound_design_event_v1',type:'IMPACT_HIT'})),'Impact hit');assert.equal(description(row('beat','Editorial beats',{type:'EDITORIAL_BEAT'})),'An editorial beat');assert.equal(category(row('beat','Editorial beats')),'Motion')})
test('canonical labels separate layout, visual uncertainty and source removals',()=>{
 assert.equal(description(row('split','Layout',{layout_state:'TOP_BOTTOM_SPLIT'})),'Top and bottom split screen')
 assert.equal(description(row('full','Layout',{layout_state:'FULL_FRAME'})),'Full-frame layout')
 assert.equal(description(row('text','Caption/Text',{role:'TEXT_OWNERSHIP_UNKNOWN'})),'On-screen text — ownership uncertain')
 assert.equal(description(row('insert','B-roll',{classification:'INSERTED_VISUAL_CANDIDATE'})),'Possible inserted visual — origin uncertain')
 assert.equal(description(row('remove','Source/Edit operations',{display_type:'SOURCE_REMOVAL'})),'Source passage removed here')
})
