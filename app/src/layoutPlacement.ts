import config from '../../pipeline/ideogen_pipeline/layout_placements_v1.json'
export type CaptionPlacement = 'center' | 'near_end' | 'end'
export type Alignment = 'start' | 'center' | 'end'
export function captionPosition(placement: CaptionPlacement, rect: {left:number;top:number;width:number;height:number}, height=.09) {
  const y=rect.top/100,h=rect.height/100,bottom=y+h
  let target=placement==='center'?y+h/2+height/2:bottom-.025
  let limit=1-config.safe.bottom
  if(placement==='end'&&bottom+height+.04<=1-config.safe.footer_bottom){target=bottom+height+.025;limit=1-config.safe.footer_bottom}
  return {x:rect.left+rect.width/2,y:Math.max(config.safe.top+height,Math.min(limit,target))*100}
}
export function logoPosition(vertical: Alignment='start', horizontal: Alignment='end', scale=1, aspect=1) {
  const width=Math.min(Math.min(2,Math.max(.15,scale))*.16,.3*aspect*16/9),height=Math.min(.3,width/aspect*9/16)
  const coordinate=(alignment:Alignment,low:number,high:number)=>100*(alignment==='start'?low:alignment==='end'?high:.5)
  return {x:coordinate(horizontal,.04+width/2,.96-width/2),y:coordinate(vertical,config.safe.top+height/2,1-config.safe.bottom-height/2)}
}
