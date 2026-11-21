import test from 'node:test'
import assert from 'node:assert/strict'
import { pipelineJson } from './helpers/pipelinePython.mjs'
import {build} from '../node_modules/esbuild/lib/main.js'
const bundled=await build({entryPoints:[new URL('../src/layoutPlacement.ts',import.meta.url).pathname],bundle:true,write:false,format:'esm',platform:'node'})
const {captionPosition,logoPosition}=await import('data:text/javascript;base64,'+Buffer.from(bundled.outputFiles[0].text).toString('base64'))
test('semantic caption placement matches backend across style media ratios',()=>{
 for(const ratio of [9/16,1,3/4]){
  const height=Math.min(1,9/16/ratio)
  const rect={left:0,top:(1-height)*50,width:100,height:height*100}
  for(const placement of ['center','near_end','end']){
   const result=captionPosition(placement,rect,.08)
   const expected=pipelineJson(`import json;from ideogen_pipeline.layout_placement import caption_position;print(json.dumps(caption_position('${placement}',{'position':{'x':.5,'y':.5},'width':1,'height':${height}},height=.08)))`)
   assert(Math.abs(result.x/100-expected.x)<1e-9)
   assert(Math.abs(result.y/100-expected.y)<1e-9)
  }
 }
})
test('logo 3x3 alignment and size agree with backend',()=>{
 for(const vertical of ['start','center','end'])for(const horizontal of ['start','center','end']){
  const actual=logoPosition(vertical,horizontal,1,2)
  const expected=pipelineJson(`import json;from ideogen_pipeline.layout_placement import logo_position;print(json.dumps(logo_position({'vertical':'${vertical}','horizontal':'${horizontal}'},1,2)))`)
  assert(Math.abs(actual.x/100-expected.x)<1e-9)
  assert(Math.abs(actual.y/100-expected.y)<1e-9)
 }
})
