import {useEffect,useState} from 'react'
import {templateFor,fitTemplateHook,type Template} from '../creativeTemplates'
import {centeredCrop,CROP_RATIOS} from '../sourceCrop'
import CroppedMediaPreview from './CroppedMediaPreview'
export default function TemplatePreview({id,rules,src,width,height,headline='Your business reaches 300M users monthly',caption='300 million people',logo,typographyOnly=false}:{id:string,typographyOnly?:boolean,rules?:Template,src:string,width:number,height:number,headline?:string,caption?:string,logo?:{src:string,x:number,y:number,size:number}}) {
 const t=rules||templateFor(id),hook=t.hook,media=t.media,cap=t.caption
 const isDylan = !typographyOnly && (t.id === 'dylan_dna' || (t as any).clipping_style === 'split_broll')
 const aspect=(media as typeof media & {aspect_ratio?:number}).aspect_ratio||CROP_RATIOS[media.ratio]||9/16
 const cw=Math.min(1,height*aspect/width),ch=Math.min(1,width*cw/aspect/height)
 const crop=rules?{crop_version:1 as const,preset:'free' as const,x:(1-cw)/2,y:(1-ch)/2,width:cw,height:ch,rotation_deg:0 as const}:centeredCrop(width,height,media.ratio)
 const [fontsReady,setFontsReady]=useState(false)
 useEffect(()=>{let active=true;document.fonts.ready.then(()=>{if(active)setFontsReady(true)});return()=>{active=false}},[])
 const fit=fitTemplateHook(headline,hook);void fontsReady
 let index=0
 return <div className="cs-template-preview" data-template={t.id} style={{background:t.background}}>
  {isDylan && (
   <div className="cs-template-broll-zone" style={{position:'absolute',top:0,left:0,width:'100%',height:'40%',background:'linear-gradient(180deg, #1a2233 0%, #0e1422 100%)',display:'flex',alignItems:'center',justifyContent:'center',borderBottom:'1px solid rgba(255,255,255,0.12)',zIndex:1}}>
    <span style={{padding:'2px 8px',borderRadius:4,background:'rgba(255,255,255,0.18)',fontSize:'8cqw',fontWeight:800,letterSpacing:'0.06em',color:'#cbd5e1',textTransform:'uppercase'}}>B-Roll (40%)</span>
   </div>
  )}
  <div className="cs-template-media" style={{left:`${media.left*100}%`,top:`${media.top*100}%`,width:`${media.width*100}%`,height:`${media.height*100}%`,borderRadius:`${media.radius*media.width*100}cqw`}}>
   <CroppedMediaPreview src={src} video={false} width={width} height={height} crop={crop} frameRatio={aspect} fit={isDylan ? 'cover' : 'contain'} onDimensions={()=>{}} />
  </div>
  {headline&&<div className="cs-template-hook" style={{left:`${hook.x*100}%`,top:`${hook.y*100}%`,maxWidth:`${hook.max_width*100}%`,fontFamily:hook.font,fontSize:`${fit.size/1080*100}cqw`,lineHeight:1.2,color:hook.fill,background:(!isDylan&&!(hook as any).per_line_card&&hook.card)?'#ffffff':'transparent',borderRadius:(!isDylan&&!(hook as any).per_line_card&&hook.card)?`${(hook.card_radius||0)/1080*100}cqw`:0,padding:(!isDylan&&!(hook as any).per_line_card&&hook.card)?`${(hook.card_padding||0)/1080*100}cqw`:0,boxShadow:(!isDylan&&!(hook as any).per_line_card&&hook.card)?'0 4px 14px rgba(0,0,0,0.35)':undefined,zIndex:3,display:'flex',flexDirection:'column',alignItems:'center',gap:'0.2cqw'}}>{fit.lines.map((line,i)=><span key={i} style={{display:'inline-block',background:(isDylan||(hook as any).per_line_card)&&hook.card?'#ffffff':'transparent',borderRadius:(isDylan||(hook as any).per_line_card)&&hook.card?`${(hook.card_radius||0)/1080*100}cqw`:0,padding:(isDylan||(hook as any).per_line_card)&&hook.card?`${(hook.card_padding||0)/1080*100*0.45}cqw ${(hook.card_padding||0)/1080*100*0.8}cqw`:0,boxShadow:(isDylan||(hook as any).per_line_card)&&hook.card?'0 3px 12px rgba(0,0,0,0.3)':undefined}}>{line.split(' ').map((word,n)=><span key={n} style={{color:index++<hook.accent_words?hook.accent:hook.fill}}>{word}{n<line.split(' ').length-1?' ':''}</span>)}</span>)}</div>}
  {caption&&<div className="cs-template-caption" style={{left:`${cap.x*100}%`,top:`${cap.y*100}%`,fontFamily:cap.font,fontSize:`${cap.size/1080*100}cqw`,color:cap.color,textTransform:cap.uppercase?'uppercase':'none',textShadow:(cap as any).shadow?'0 2px 8px rgba(0,0,0,0.9)':undefined,zIndex:3}}>{caption.split(' ').slice(0,cap.max_words).map((word,i)=><span key={i} style={{color:i===0?cap.accent:cap.color}}>{word}{' '}</span>)}</div>}
  {logo&&<img src={logo.src} alt="Logo" className="cs-template-logo" style={{left:`${logo.x}%`,top:`${logo.y}%`,width:`${logo.size*16}%`,zIndex:4}}/>}
 </div>
}
