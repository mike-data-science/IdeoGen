import type {Template} from '../creativeTemplates'
import TemplatePreview from './TemplatePreview'
import './LearnedStyles.css'

export type LearnedStyle = {
 template_id:string;profile_id:string;name:string;population:string;source_references:string[];execution_enabled:boolean;
 rules:Template;preview_rules:Template;field_states:Record<string,Record<string,string>>;warnings:string[]
}
export const referenceMedia=(style:LearnedStyle)=>`/api/video-intelligence/learning/calibration/references/${encodeURIComponent(style.source_references[0])}/media`

export function LearnedStyleCards({styles,selected,onSelect,onRefresh,loading,error}:{styles:LearnedStyle[],selected?:string,onSelect:(style:LearnedStyle)=>void,onRefresh:()=>void,loading:boolean,error:string|null}){
 return <section className="cs-learned-styles" aria-label="Learned styles"><div className="cs-row-heading"><div><span>LEARNED STYLES</span><h3>From your references</h3></div><button type="button" disabled={loading} onClick={onRefresh}>{loading?'Refreshing…':'Refresh from reviews'}</button></div>
 {error&&<p role="alert">{error}</p>}{!styles.length&&!loading&&<p>No learned styles yet. Review references in Video Intelligence to build one.</p>}
 <div className="cs-learned-grid">{styles.map(style=><button type="button" key={style.template_id} aria-pressed={selected===style.template_id} onClick={()=>onSelect(style)}>
  <video src={referenceMedia(style)+'#t=0.1'} muted playsInline preload="metadata" aria-label={style.name+' reference'}/><strong>{style.name}</strong>
  <small>{style.source_references.length} references · {style.execution_enabled?'Ready to apply':'Preview · needs review'}</small>
 </button>)}</div><a href="/#video-intelligence/review?mode=observations" target="_blank" rel="noreferrer">Review reference evidence ↗</a></section>
}

export function LearnedStyleComparison({style,src,width,height,headline,caption}:{style:LearnedStyle,src:string,width:number,height:number,headline:string,caption:string}){
 return <div className="cs-learned-comparison"><div><span>REFERENCE</span><video controls muted playsInline preload="auto" onLoadedMetadata={e=>{e.currentTarget.currentTime=.1}} src={referenceMedia(style)+'#t=0.1'} /></div>
 <div><span>NEW CLIP PREVIEW</span><TemplatePreview id={style.template_id} rules={style.execution_enabled?style.rules:style.preview_rules} src={src} width={width} height={height} headline={headline} caption={caption}/></div>
 <p>{style.execution_enabled?'Reviewed properties transfer automatically. Unknown details use IDEOGEN defaults.':'Unreviewed style exploration. Confirm reference observations before applying in CREATE.'} Face tracking resolves from the new clip’s cached evidence at generation.</p></div>
}
