import test from 'node:test'
import assert from 'node:assert/strict'
import {build} from '../node_modules/esbuild/lib/main.js'
const bundle=await build({entryPoints:[new URL('../src/creativeFormat.ts',import.meta.url).pathname],bundle:true,write:false,format:'esm',platform:'node'})
const {formatForConfig,normalizeFormat,selectFormat}=await import('data:text/javascript;base64,'+Buffer.from(bundle.outputFiles[0].text).toString('base64'))
import {centeredCrop} from '../src/sourceCrop.ts'
for(const format of ['1:1','3:4','9:16','4:3','16:9'])test(`Format ${format} synchronizes source crop and frame`,()=>{
 const c=selectFormat({},format,1920,1080)
 assert.deepEqual(c.source_crop,centeredCrop(1920,1080,format));assert.equal(c.layout.frame_aspect_ratio,format);assert.equal(c.layout.fit_mode,'contain')
})
test('switching Format resets the previous manually adjusted rectangle',()=>{
 const square=selectFormat({},'1:1',1920,1080);square.source_crop.x=.3;square.user_overrides.manual_choices.crop=true
 const portrait=selectFormat(square,'3:4',1920,1080);assert.deepEqual(portrait.source_crop,centeredCrop(1920,1080,'3:4'))
 assert.deepEqual(selectFormat(portrait,'1:1',1920,1080).source_crop,centeredCrop(1920,1080,'1:1'))
})
test('manual position survives serialization and normalization; explicit crop wins old mismatch',()=>{
 const c={source_crop:{...centeredCrop(1920,1080,'1:1'),x:.3},layout:{frame_aspect_ratio:'9:16',fit_mode:'cover'}}
 const n=normalizeFormat(JSON.parse(JSON.stringify(c)),1920,1080)
 assert.deepEqual(n.source_crop,c.source_crop);assert.equal(n.layout.frame_aspect_ratio,'1:1');assert.equal(n.layout.fit_mode,'contain')
})
test('nonmanual crop yields to media ratio; legacy media ratio aliases load',()=>{
 const c={source_crop:centeredCrop(1920,1080,'1:1'),media_ratio:'3:4',user_overrides:{manual_choices:{crop:false}}}
 assert.equal(formatForConfig(c),'3:4');assert.deepEqual(normalizeFormat(c,1920,1080).source_crop,centeredCrop(1920,1080,'3:4'))
 assert.equal(formatForConfig({layout:{target_aspect_ratio:'4:3'}}),'4:3')
})
test('unknown source waits for actual dimensions; sample geometry is not treated as a manual crop',()=>{
 const c=selectFormat({},'1:1');assert(c.user_overrides.source_crop_pending)
 const n=normalizeFormat(c,1080,1920);assert.deepEqual(n.source_crop,centeredCrop(1080,1920,'1:1'));assert.equal(n.user_overrides.source_crop_pending,false)
})
test('historical Free/manual coordinates are not destroyed',()=>{
 const c={source_crop:{...centeredCrop(1920,1080),x:.2,width:.7},layout:{frame_aspect_ratio:'1:1'}}
 assert.deepEqual(normalizeFormat(c,1920,1080).source_crop,c.source_crop)
})
test('manual full-source Free crop takes precedence when its real aspect is known',()=>{
 const c={source_crop:centeredCrop(1920,1080),layout:{frame_aspect_ratio:'1:1'}}
 const n=normalizeFormat(c,1920,1080);assert.equal(n.layout.frame_aspect_ratio,'16:9');assert.deepEqual(n.source_crop,c.source_crop)
})
