import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import ts from '../node_modules/typescript/lib/typescript.js'
async function module(name) {
  const code=ts.transpileModule(fs.readFileSync(new URL(`../src/components/${name}.ts`,import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ES2022,target:ts.ScriptTarget.ES2022}}).outputText
  return import('data:text/javascript;base64,'+Buffer.from(code).toString('base64'))
}
const {createEditorSaveQueue,trackClipEditWrite,waitForClipEditWrites}=await module('editorSaveQueue')
const {replaceCaptionCorrection,correctedCaption,captionAnchor}=await module('captionCorrections')

test('slow saves are serialized and intermediate pending states coalesce',async()=>{
  let release
  const gate=new Promise(resolve=>{release=resolve})
  const sent=[],saved=[]
  const queue=createEditorSaveQueue(async value=>{sent.push(value);if(value===1)await gate},value=>saved.push(value),error=>assert.fail(error))
  queue.enqueue(1);queue.enqueue(2);queue.enqueue(3)
  assert.deepEqual(sent,[1])
  release();await queue.flush()
  assert.deepEqual(sent,[1,3]);assert.deepEqual(saved,[3])
})
test('failed save is visible to flush and an explicit retry can recover',async()=>{
  let fail=true;const errors=[]
  const queue=createEditorSaveQueue(async()=>{if(fail)throw new Error('offline')},()=>{},error=>errors.push(error.message))
  queue.enqueue('draft')
  await assert.rejects(queue.flush(),/offline/)
  assert.deepEqual(errors,['offline'])
  fail=false;queue.enqueue('latest');await queue.flush()
})

test('older completion does not announce saved while the latest request is still running',async()=>{
  const releases=[],saved=[]
  const queue=createEditorSaveQueue(value=>new Promise(resolve=>{releases.push(resolve)}),value=>saved.push(value),assert.fail)
  queue.enqueue('old');queue.enqueue('latest')
  releases[0]()
  await new Promise(resolve=>setImmediate(resolve))
  assert.equal(releases.length,2)
  assert.deepEqual(saved,[])
  releases[1]();await queue.flush()
  assert.deepEqual(saved,['latest'])
})

test('reopening a clip waits for its queued edits and visual suggestions only',async()=>{
  const releases=[],saved=[]
  const queue=createEditorSaveQueue(value=>new Promise(resolve=>{releases.push(resolve)}),value=>saved.push(value),assert.fail,'project:0')
  queue.enqueue('first')
  queue.enqueue('latest')
  let rejectSuggestion
  const suggestion=trackClipEditWrite('project:0',new Promise((_,reject)=>{rejectSuggestion=reject}))
  const rejected=assert.rejects(suggestion,/provider unavailable/)
  let loaded=false
  const reopen=waitForClipEditWrites('project:0').then(()=>{loaded=true})
  await waitForClipEditWrites('project:1')
  assert.equal(loaded,false)
  releases[0]()
  await new Promise(resolve=>setImmediate(resolve))
  releases[1]()
  await queue.flush()
  assert.deepEqual(saved,['latest'])
  assert.equal(loaded,false)
  rejectSuggestion(new Error('provider unavailable'))
  await rejected
  await reopen
  assert.equal(loaded,true)
})

test('a superseded failure is cleared only after the newer save succeeds',async()=>{
  let rejectOld;const errors=[],saved=[]
  const queue=createEditorSaveQueue(value=>value==='old'?new Promise((_,reject)=>{rejectOld=reject}):Promise.resolve(),value=>saved.push(value),error=>errors.push(error))
  queue.enqueue('old');queue.enqueue('latest');rejectOld(new Error('offline'))
  await queue.flush()
  assert.deepEqual(errors,[]);assert.deepEqual(saved,['latest'])
})

test('even a rejection without an error value prevents a successful flush',async()=>{
  const queue=createEditorSaveQueue(()=>Promise.reject(undefined),()=>assert.fail('not saved'),()=>{})
  queue.enqueue('draft')
  let rejected=false
  try { await queue.flush() } catch { rejected=true }
  assert.equal(rejected,true)
})
test('caption spelling changes only its exact source occurrence and can be undone',()=>{
  const a={word:'Micheal',start:10,end:10.5},b={...a,start:20,end:20.5}
  const edits=replaceCaptionCorrection([],a,'Michael')
  assert.equal(correctedCaption(a,edits),'Michael')
  assert.equal(correctedCaption(b,edits),'Micheal')
  assert.deepEqual(replaceCaptionCorrection(edits,a,a.word),[])
  assert.throws(()=>replaceCaptionCorrection(edits,a,''))
})

test('caption input matches server Unicode, linebreak, timestamp and count limits',()=>{
  const word={word:'name',start:.0078125,end:1}
  assert.equal(captionAnchor(word),'0.007813:1.000000:name')
  const emoji='🎬'.repeat(80)
  assert.equal(replaceCaptionCorrection([],word,emoji)[0].replacement,emoji)
  for(const text of ['\nMichael','Michael\n','a\u0085b','a\u2028b','a\ud800b','🎬'.repeat(81)])assert.throws(()=>replaceCaptionCorrection([],word,text))
  for(const changes of [{start:NaN},{start:true},{end:Infinity},{end:366*86400+1},{end:.00781250001},{word:'\u2029'}])assert.throws(()=>captionAnchor({...word,...changes}))
  assert.equal(correctedCaption({...word,end:word.start},[]),word.word)
  const full=Array.from({length:500},(_,i)=>({start:i+10,end:i+11,original:'name',replacement:'fixed'}))
  assert.throws(()=>replaceCaptionCorrection(full,word,'fixed'),/500/)
  assert.equal(replaceCaptionCorrection(full,{word:'name',start:10,end:11},'new').length,500)
})
