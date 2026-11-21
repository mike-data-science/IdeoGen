import document from '../../pipeline/ideogen_pipeline/clip_styles_v1.json'
import type { GenerationConfig } from './types'
import { selectFormat, formatForConfig, type Format } from './creativeFormat'
import { centeredCrop, CROP_RATIOS } from './sourceCrop'

export function mediaViewportFor(ratio: string, sideInset=0, reserveHeadline=false) {
  const inset=Math.max(0,Math.min(18,sideInset))
  let width=100-inset*2, height=Math.min(100,width*(9/16)/CROP_RATIOS[ratio])
  width=Math.min(width,height*CROP_RATIOS[ratio]/(9/16))
  let top=(100-height)/2
  if(reserveHeadline&&top<18){width*=.8;height*=.8;top=18}
  return {left:(100-width)/2,width,height,top}
}

export function previewGeometry(config: GenerationConfig, width:number, height:number) {
  const ratio=formatForConfig(config)
  const overrides=(config.user_overrides || {}) as Record<string,any>
  return {ratio,crop:config.source_crop&&!overrides.source_crop_pending?config.source_crop:centeredCrop(width,height,ratio),
    viewport:mediaViewportFor(ratio,overrides.side_inset||0,config.title_hook?.enabled!==false&&config.layout?.title_space!=='overlay')}
}

export const CLIP_STYLES = [{...document.presets[0],id:'automatic',name:'Automatic / IDEOGEN'}, ...document.presets.filter(style => document.gallery_presets.includes(style.id))]
export function applyClipStyle(config: GenerationConfig, id: string, width?: number, height?: number): GenerationConfig {
  const style = document.presets.find(s => s.id === (id === 'automatic' ? 'ideogen_clean' : id))
  if (!style) throw new Error('Unsupported Clip Style')
  let next = structuredClone(config)
  const overrides = (next.user_overrides || {}) as Record<string, any>
  const manual = overrides.manual_choices || {}
  const oldManualCrop = next.source_crop && manual.crop !== false && !overrides.style_owned_crop
  if (!manual.layout && !manual.crop && !oldManualCrop) {
    next = selectFormat(next, style.media_format as Format, width, height)
    next.user_overrides = { ...next.user_overrides, style_owned_crop: true, manual_choices: { ...manual, crop: false, layout: false } }
  }
  const updated = next.user_overrides as Record<string, any>
  next.layout = { ...next.layout, clip_style_preset_id: id, clipping_style: style.dynamic_layout as NonNullable<GenerationConfig['layout']>['clipping_style'], target_aspect_ratio: style.canvas_ratio, title_space: style.title_space as 'overlay' | 'reserved', render_profile: 'fast' }
  if (!manual.layout) {
    for (const [key,value] of Object.entries({side_inset:style.inset,corner_radius:style.corners,background:style.background})) {
      if (!manual[key]) updated[key] = value
    }
  }
  if (!manual.caption && !manual.font && !manual.caption_settings) {
    next.captions = { ...next.captions, preset_id:style.caption_preset, enabled:true }
    delete updated.caption_settings
    updated.positions = { ...updated.positions, caption:style.caption_position }
  }
  if (!manual.caption_placement && !(['caption','font','caption_settings','crop','layout'].some(key=>manual[key]) && !('caption_placement' in updated))) updated.caption_placement = style.caption_placement
  if (!manual.headline) {
    next.title_hook = { ...next.title_hook, enabled:true, mode:'generated',preset_id:style.headline }
    const top=previewGeometry(next,width||1920,height||1080).viewport.top/100
    updated.positions={...updated.positions,headline:{x:50,y:top>=.16?Math.max(8,Math.min(14,top*50)):12}}
  }
  return next
}
