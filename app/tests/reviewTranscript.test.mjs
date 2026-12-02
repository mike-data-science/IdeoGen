import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import ts from '../node_modules/typescript/lib/typescript.js'

const code = ts.transpileModule(fs.readFileSync(new URL('../src/design-system/editEvidence.ts', import.meta.url), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 },
}).outputText
const { projectSourceTime, sourceAtOutputTime, sourceToOutputTime, outputToSourceTime, retainedRanges, reviewTranscript, transcriptText, transcriptSrt, formatClipTime } = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'))
const timeline = { edit_decisions: { retained_ranges_ms: [[100000, 105000], [110000, 115000]] } }

test('review and export clocks agree for timestamps beyond an hour', () => {
  const rows = reviewTranscript([{ word:'Late answer', start:3661.234, end:3662 }],0,3700)
  assert.equal(formatClipTime(3661.234),'01:01:01')
  assert.match(transcriptText(rows), /^\[01:01:01\]/)
  assert.match(transcriptSrt(rows), /01:01:01,234 --> 01:01:02,000/)
  assert.equal(formatClipTime(NaN),'00:00')
})

test('transcript seeking and highlighting follow retained ranges after removed pauses', () => {
  assert.equal(sourceToOutputTime(112, 100, timeline), 7)
  assert.equal(outputToSourceTime(7, 100, timeline), 112)
  assert.equal(outputToSourceTime(5, 100, timeline), 110)
  assert.equal(sourceToOutputTime(107, 100, timeline), 5)
  assert.equal(outputToSourceTime(30, 100, timeline), 115)
  assert.equal(outputToSourceTime(-1, 100, timeline), 100)
})

test('explicit source reordering follows saved playback order', () => {
  const reordered = { edit_decisions: { retained_ranges_ms: [[110000, 115000], [100000, 105000]] } }
  assert.equal(sourceToOutputTime(102, 100, reordered), 7)
  assert.equal(outputToSourceTime(7, 100, reordered), 102)
  assert.equal(sourceToOutputTime(112, 100, reordered), 2)
})

test('editor scrub maps to the cut boundary without showing a visual in removed source', () => {
  const draft = [[100.5, 103], [110, 114.25]]
  assert.deepEqual(projectSourceTime(102, draft), { time: 1.5, retained: true })
  assert.deepEqual(projectSourceTime(107, draft), { time: 2.5, retained: false })
  assert.deepEqual(projectSourceTime(110, draft), { time: 2.5, retained: true })
  assert.deepEqual(projectSourceTime(114.25, draft), { time: 6.75, retained: false })
  assert.equal(sourceAtOutputTime(2.5, draft), 110)
  assert.equal(sourceAtOutputTime(3.25, draft), 110.75)
})

test('legacy clips without mapping retain continuous-source behavior', () => {
  assert.equal(sourceToOutputTime(112, 100), 12)
  assert.equal(outputToSourceTime(12, 100), 112)
  assert.equal(outputToSourceTime(NaN, 100), 100)
  for (const ranges of [[], [[100,100]], [[NaN,100]], [[200,100]], [[-1,100]], ['invalid']]) {
    assert.equal(retainedRanges({ edit_decisions: { retained_ranges_ms:ranges } }), undefined)
  }
})

test('removed words are distinct from surviving speech without changing ASR data', () => {
  const words = [{ word:'Opening', start:100, end:101 }, { word:'Removed', start:107, end:108 }, { word:'Payoff', start:112, end:113 }]
  const before = JSON.stringify(words)
  const rows = reviewTranscript(words,100,115,timeline)
  assert.deepEqual(rows.map(r => [r.text, r.removed]), [['Opening',false],['Removed',true],['Payoff',false]])
  assert.equal(JSON.stringify(words),before)
  assert.deepEqual(reviewTranscript([{ word:'bad', start:NaN, end:10 }],0,20),[])
})

test('a cut splits adjacent source words into distinct cues with clipped output times',()=>{
  const timeline={edit_decisions:{retained_ranges_ms:[[100000,101000],[101500,103000]]}}
  const rows=reviewTranscript([
    {word:'before',start:100.4,end:101.2},
    {word:'after',start:101.4,end:102},
  ],100,103,timeline)
  assert.equal(rows.length,2)
  assert.equal(rows[0].outputEnd,1)
  assert.equal(rows[1].outputStart,1)
  assert.equal(rows[1].outputEnd,1.5)
  assert.equal(transcriptSrt(rows),'1\n00:00:00,400 --> 00:00:01,000\nbefore\n\n2\n00:00:01,000 --> 00:00:01,500\nafter\n')
})

test('exports follow playback order and omit removed words regardless of display order',()=>{
  const timeline={edit_decisions:{retained_ranges_ms:[[110000,115000],[100000,105000]]}}
  const rows=reviewTranscript([{word:'first in source',start:102,end:103},{word:'removed',start:107,end:108},{word:'first in output',start:112,end:113}],100,115,timeline)
  assert.equal(transcriptText(rows),'[00:02] first in output\n[00:07] first in source')
  const srt=transcriptSrt(rows)
  assert(srt.indexOf('first in output')<srt.indexOf('first in source'))
  assert(!srt.includes('removed'))
})

test('only applied render corrections replace exact unique source anchors',()=>{
  const words=[{word:'Micheal',start:100,end:101},{word:'Micheal',start:112,end:113}]
  const before=JSON.stringify(words)
  const corrected={...timeline,caption_corrections:{applied:[{start:100,end:101,original:'Micheal',replacement:'Michael'}],unapplied:[{start:112,end:113,original:'Micheal',replacement:'WRONG'}]}}
  assert.equal(transcriptText(reviewTranscript(words,100,115,corrected)),'[00:00] Michael\n[00:07] Micheal')
  assert.equal(JSON.stringify(words),before)
  assert(!transcriptText(reviewTranscript([words[0],words[0]],100,115,corrected)).includes('Michael'))
})

test('SRT escapes markup and cannot inject extra cues through caption text',()=>{
  const rows=reviewTranscript([{word:'<b>Română 🎬</b>\n2\n00:00:01 --> 00:00:02 &',start:3661.234,end:3662.345}],3660,3670)
  assert.equal(transcriptSrt(rows),'1\n00:00:01,234 --> 00:00:02,345\n&lt;b&gt;Română 🎬&lt;/b&gt; 2 00:00:01 --&gt; 00:00:02 &amp;\n')
  assert.equal(transcriptSrt(reviewTranscript([{word:'tiny',start:0,end:.00001}],0,1)),'')
  assert.deepEqual(reviewTranscript([null,{word:42,start:0,end:1}],0,1),[])
})

test('a word spanning the first saved boundary is retained and clamped to the output',()=>{
  const rows=reviewTranscript([{word:'boundary',start:99.8,end:100.6}],100,105,{edit_decisions:{retained_ranges_ms:[[100000,105000]]}})
  assert.equal(rows.length,1)
  assert.equal(rows[0].outputStart,0)
  assert.equal(Math.round(rows[0].outputEnd*1000),600)
  assert.match(transcriptSrt(rows),/00:00:00,000 --> 00:00:00,600\nboundary/)
})
