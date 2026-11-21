import test from 'node:test'
import assert from 'node:assert/strict'
import {build} from 'esbuild'
import {readFile} from 'node:fs/promises'
const bundle=await build({entryPoints:[new URL('../src/clipStyles.ts',import.meta.url).pathname],bundle:true,write:false,format:'esm',platform:'node'})
const {applyClipStyle,previewGeometry,CLIP_STYLES}=await import('data:text/javascript;base64,'+Buffer.from(bundle.outputFiles[0].text).toString('base64'))

test('all six styles preserve requested clip count',()=>{
 for(const style of CLIP_STYLES)assert.equal(applyClipStyle({target_clip_count:4},style.id,1920,1080).target_clip_count,4)
})

test('landscape sample is one original 1920×1080 frame',async()=>{
 const buffer=await readFile(new URL('../src/assets/demo/podcast-landscape.jpg',import.meta.url))
 let offset=2,dimensions
 while(offset<buffer.length){
  assert.equal(buffer[offset],255)
  const marker=buffer[offset+1],size=buffer.readUInt16BE(offset+2)
  if([0xc0,0xc1,0xc2].includes(marker)){dimensions=[buffer.readUInt16BE(offset+7),buffer.readUInt16BE(offset+5)];break}
  offset+=size+2
 }
 assert.deepEqual(dimensions,[1920,1080])
})

for(const [id,ratio,width,height] of [['ideogen_clean','9:16',.31640625,1],['ideogen_square','1:1',.5625,1],['ideogen_portrait','3:4',.421875,1]])test(`${id} preview uses renderer source crop and media region`,()=>{
 const config=applyClipStyle({target_clip_count:4},id,1920,1080)
 const p=previewGeometry(config,1920,1080)
 assert.equal(config.target_clip_count,4)
 assert.equal(p.crop.width,width);assert.equal(p.crop.height,height)
 assert.equal(p.ratio,ratio)
 assert.equal(p.viewport.width,100)
 assert.equal(p.viewport.height,id==='ideogen_clean'?100:id==='ideogen_square'?56.25:75)
 assert.equal(p.viewport.top,(100-p.viewport.height)/2)
})
