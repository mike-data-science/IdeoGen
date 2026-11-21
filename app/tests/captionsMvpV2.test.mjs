import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { pipelineJson } from './helpers/pipelinePython.mjs'
import { build } from '../node_modules/esbuild/lib/main.js'
const bundled=await build({entryPoints:[new URL('../src/captionPreview.ts',import.meta.url).pathname],bundle:true,write:false,format:'esm',platform:'node'})
const {emphasisRank,previewCaption}=await import('data:text/javascript;base64,'+Buffer.from(bundled.outputFiles[0].text).toString('base64'))
const contract=JSON.parse(readFileSync(new URL('../../pipeline/ideogen_pipeline/captions/styles_v2.json',import.meta.url)))
test('curated presets share renderer contract, preserve legacy IDs and meaningful emphasis',()=>{
 const words=['I','and','not','$300k','software','John','made','today']
 const expected=pipelineJson(`import json; from ideogen_pipeline.captions.ass import Word,_emphasis_rank; print(json.dumps([_emphasis_rank(Word(t,0,1)) for t in ${JSON.stringify(words)}]))`)
 assert.deepEqual(words.map(emphasisRank),expected)
 assert.equal(contract.curated_presets.length,5)
 assert(contract.presets.some(p=>p.caption_preset_id==='creator'))
 const curated=contract.curated_presets.map(id=>contract.presets.find(p=>p.caption_preset_id===id))
 assert.equal(new Set(curated.map(p=>JSON.stringify([p.font_family,p.font_size,p.active_word_style,p.background_style,p.animation_style]))).size,5)
 for(const preset of curated)assert.equal(preset.max_lines,2)
})
test('preview balances at most two lines and selects only the strongest word',()=>{
 // Layout self-check uses deterministic metrics; real font bounds are checked in the browser.
 globalThis.document={createElement:()=>({getContext:()=>({font:'',measureText:text=>({width:text.length*40})})})}
 const preview=previewCaption(['Build','a','$300k','business'],'Inter',70,450,2,1)
 assert.equal(preview.lines.length,2)
 assert.deepEqual(preview.emphasized,[2])
 assert.equal(preview.lines.flat().join(' '),'Build a $300k business')
 assert.equal(previewCaption(['A','quiet','phrase'],'Inter',48,900,2,0).emphasized.length,0)
})
