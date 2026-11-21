import test from 'node:test'
import assert from 'node:assert/strict'
import { build } from 'esbuild'
const result=await build({entryPoints:[new URL('../src/clipStyles.ts',import.meta.url).pathname],bundle:true,write:false,platform:'node',format:'esm'})
const {CLIP_STYLES,applyClipStyle}=await import('data:text/javascript;base64,'+Buffer.from(result.outputFiles[0].text).toString('base64'))

test('six intentional gallery entries have explicit crop/frame and title geometry',()=>{
 // Automatic is an intentional synthetic entry, alongside five curated styles.
 const expected = {
  automatic: ['9:16', .341796875, .31640625],
  ideogen_clean: ['9:16', .341796875, .31640625],
  ideogen_square: ['1:1', .21875, .5625],
  ideogen_portrait: ['3:4', .2890625, .421875],
  podcast_focus: ['1:1', .21875, .5625],
  educational: ['3:4', .2890625, .421875],
 }
 assert.deepEqual(CLIP_STYLES.map(s=>s.id).sort(), Object.keys(expected).sort())
 for(const s of CLIP_STYLES){
  const cfg=applyClipStyle({},s.id,1920,1080)
  const [ratio, x, width] = expected[s.id]
  assert.equal(cfg.source_crop.x,x)
  assert.equal(cfg.source_crop.width,width)
  assert.equal(cfg.source_crop.height,1)
  assert.equal(cfg.source_crop.preset,ratio)
  assert.equal(cfg.layout.frame_aspect_ratio,s.media_format)
  assert.equal(cfg.layout.fit_mode,'contain')
  assert.equal(cfg.layout.title_space,'overlay')
  assert.equal(cfg.user_overrides.side_inset,0)
  assert.equal(cfg.user_overrides.manual_choices.layout,false)
 }
 const square=applyClipStyle({},'ideogen_square',1920,1080)
 assert.equal(square.source_crop.x,.21875)
 assert.equal(square.source_crop.width,.5625)
 assert.equal(square.source_crop.height,1)
})

test('manual crop/font/caption/headline/logo and inset remain unchanged',()=>{
 const cfg=applyClipStyle({},'ideogen_square',1920,1080)
 cfg.source_crop.x=.3
 cfg.captions={preset_id:'gaming',enabled:false}
 cfg.title_hook={mode:'manual',manual_text:'My own headline'}
 cfg.user_overrides={manual_choices:{crop:true,layout:true,font:true,caption:true,headline:true},caption_settings:{font:'Anton'},logo:{enabled:true},side_inset:4}
 const next=applyClipStyle(cfg,'ideogen_clean',1920,1080)
 assert.deepEqual(next.source_crop,cfg.source_crop)
 assert.deepEqual(next.captions,cfg.captions)
 assert.deepEqual(next.title_hook,cfg.title_hook)
 assert.deepEqual(next.user_overrides,cfg.user_overrides)
 assert.equal(next.layout.frame_aspect_ratio,'1:1')
})

test('style changes reset only style-owned defaults; unknown dimensions stay pending',()=>{
 const square=applyClipStyle({},'ideogen_square')
 assert.equal(square.user_overrides.source_crop_pending,true)
 const portrait=applyClipStyle(square,'ideogen_portrait',1920,1080)
 assert.equal(portrait.source_crop.width,.421875)
 assert.equal(portrait.source_crop.height,1)
 assert.equal(portrait.user_overrides.source_crop_pending,false)
 const clean=applyClipStyle(portrait,'ideogen_clean',1920,1080)
 assert.equal(clean.user_overrides.corner_radius,'square')
 assert.equal(clean.layout.frame_aspect_ratio,'9:16')
})
