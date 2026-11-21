import document from '../../pipeline/ideogen_pipeline/templates_v1.json'
import type {GenerationConfig} from './types'
import {centeredCrop} from './sourceCrop'
export const TEMPLATES=document.templates
export type Template=typeof TEMPLATES[number]
export function templateIdForConfig(config:GenerationConfig) {
  if(config.layout?.template_id)return config.layout.template_id
  if(config.layout?.clip_style_preset_id==='automatic')return 'ideogen'
  const ratio=(config.source_crop?.preset!=='free'?config.source_crop?.preset:null)||config.layout?.frame_aspect_ratio||({ideogen_clean:'9:16',ideogen_portrait:'3:4',educational:'3:4'} as Record<string,string>)[config.layout?.clip_style_preset_id||'']
  return ratio==='9:16'?'mid_card_overlay':ratio==='3:4'?'minimal_punch':'bold_black_header'
}
export function templateFor(id:string):Template {return TEMPLATES.find(t=>t.id===id)||TEMPLATES[0]}
export function applyTemplate(config:GenerationConfig,id:string,width=1920,height=1080):GenerationConfig {
  const t=templateFor(id),next=structuredClone(config),overrides=next.user_overrides as Record<string,any>||{}
  if(next.layout)delete next.layout.learned_template_id
  const clippingStyle = (t as any).clipping_style || (id === 'dylan_dna' ? 'split_broll' : 'talking_head')
  next.layout={...next.layout,template_id:id,target_aspect_ratio:'9:16',frame_aspect_ratio:t.media.ratio,fit_mode:'contain',title_space:'overlay',render_profile:'fast',clipping_style:clippingStyle}
  next.source_crop=centeredCrop(width,height,t.media.ratio)
  next.captions={...next.captions,preset_id:t.caption.preset,fill:'white'}
  next.title_hook={...next.title_hook,preset_id:t.hook.card?'boxed':'clean',font:t.hook.font,size:t.hook.size,fill:t.hook.fill}
  const manual=overrides.manual_choices||{},settings=overrides.caption_settings||{},fields=overrides.caption_settings_manual_fields||[]
  next.user_overrides={...overrides,background:t.background,side_inset:t.media.left*100,style_owned_crop:true,source_crop_pending:false,positions:{...overrides.positions,headline:{x:t.hook.x*100,y:t.hook.y*100},caption:{x:t.caption.x*100,y:t.caption.y*100}},scales:{...overrides.scales,headline:1,caption:1},caption_settings:{...Object.fromEntries(Object.entries(settings).filter(([k])=>fields.includes(k)||k==='font'&&manual.font)),autoPosition:false}}
  delete (next.user_overrides as Record<string,any>).caption_placement
  return next
}
export function fitTemplateHook(text:string,hook:Template['hook']) {
  const isTitle = (hook as any).casing === 'title';
  const rawTokens = text.split(/\s+/).filter(Boolean);
  const tokens = hook.uppercase
    ? rawTokens.map(w => w.toUpperCase())
    : isTitle
    ? rawTokens.map(w => (w.length <= 4 && w.toUpperCase() === w) || /\d/.test(w) ? w : w.charAt(0).toUpperCase() + w.slice(1).toLowerCase())
    : rawTokens;
  const canvas=window.document.createElement('canvas'),ctx=canvas.getContext('2d')!
  let lines:string[]=[]
  for(let size=hook.size;size>=24;size--){ctx.font=`700 ${size}px "${hook.font}"`;lines=[];let line:string[]=[]
    for(const token of tokens){if(line.length&&ctx.measureText([...line,token].join(' ')).width>1080*hook.max_width){lines.push(line.join(' '));line=[]}line.push(token)}if(line.length)lines.push(line.join(' '))
    if(lines.length<=hook.max_lines&&lines.length*size*1.2<=1920*hook.max_height-2*('card_padding' in hook?hook.card_padding||0:0)&&lines.every(l=>ctx.measureText(l).width<=1080*hook.max_width))return {lines,size}
  }
  lines=lines.slice(0,hook.max_lines);if(lines.length)lines[lines.length-1]=lines[lines.length-1].replace(/[ .]+$/,'')+'…'
  lines=lines.map(l=>{while(l&&ctx.measureText(l).width>1080*hook.max_width)l=l.length>1?l.slice(0,-2)+'…':'';return l})
  return {lines,size:24}
}
