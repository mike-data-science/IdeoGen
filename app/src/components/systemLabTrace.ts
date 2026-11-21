import type { EvidenceRecord, RunDetail } from './systemLabArtifacts'

export type EvidenceState = 'RECORDED'|'DERIVED'|'UNKNOWN'|'ILLUSTRATIVE'
export interface TraceFact {
 id:string;node:string;lane:string;label:string;state:EvidenceState;start_ms:number;end_ms:number;
 record:EvidenceRecord;values:[string,string][];artifact?:string;implementation:string;uncertainty:string[];
}
const unknown=(r:EvidenceRecord)=>[r.coverage_state,r.provenance,r.origin,r.layout_state,r.layout,r.type,r.decision].some(v=>v==='UNKNOWN'||v?.startsWith('UNKNOWN_'))
const label=(r:EvidenceRecord,fallback:string)=>r.text||r.type||r.role||r.layout_state||r.layout||r.decision||r.provenance||r.origin||fallback
const display=(v:unknown)=>typeof v==='object'?JSON.stringify(v,(_,n)=>typeof n==='number'&&Number.isFinite(n)?Number(n.toPrecision(6)):n):typeof v==='number'&&Number.isFinite(v)?String(Number(v.toPrecision(6))):String(v)
const fields=['zone','capitalization','line_count','word_count','size_class','active_word_highlighting','background_box','stroke','shadow','behavior','persistence','speech_lexical_overlap','font_family_candidate','primary_color','highlight_color','bbox','source_detector_labels','peak_probability','scale_delta','translation_x','translation_y','rotation_delta','inlier_ratio','motion_origin','audio_origin','verification_state']

/** A run-local index; point events have a labelled 200ms inspection window, never a continuous state. */
export function buildTraceIndex(run:RunDetail|undefined){
 const facts:TraceFact[]=[]
 if(run){
  if(run.media_hash)facts.push({id:`${run.id}:media:${run.media_hash}`,node:'media',lane:'media',label:'Registered media identity',state:'RECORDED',start_ms:0,end_ms:run.duration_ms,record:{start_ms:0,end_ms:run.duration_ms},values:[],artifact:run.media_hash,implementation:'Registered media / bounded still access',uncertainty:['Recorded file identity does not guarantee current frame availability.']})
  const add=(rows:EvidenceRecord[]|undefined,node:string,lane:string,state:EvidenceState,artifactKey:string,method:string)=>rows?.forEach((r,i)=>{
   if(!Number.isFinite(r.start_ms)||!Number.isFinite(r.end_ms)||r.end_ms<r.start_ms)return
   const values=fields.flatMap(k=>{const v=(r as unknown as Record<string,unknown>)[k];return v==null?[]:[[k,display(v)] as [string,string]]})
   if(node==='text')values.push(['Exact font','UNKNOWN'])
   facts.push({id:`${run.id}:${artifactKey}:${r.event_id||r.region_id||r.id||i}:${r.start_ms}:${r.end_ms}`,node,lane,label:label(r,lane),state:unknown(r)?'UNKNOWN':state,start_ms:r.start_ms,end_ms:r.end_ms,record:r,values,artifact:run.artifact_refs[artifactKey]||run.artifact_refs[artifactKey.replace(/^input_/,'')],implementation:r.model_or_detector||method||'Not recorded',uncertainty:[...(r.uncertainty||[]),...(r.end_ms===r.start_ms?['Point event; ±200ms inspection window, not interval coverage.']:[])]})
  })
  add(run.speech,'asr','speech','RECORDED','input_asr',run.versions.asr||'ASR model not recorded')
  add(run.ocr,'text','ocr','RECORDED','result',run.versions.text||'Cached OCR / geometry')
  add(run.tracks.text,'text','text','DERIVED','canonical_v1_1','Canonical caption coverage projection')
  add(run.tracks.layout,'layout','layout','DERIVED','canonical_v1_1','Canonical layout projection')
  add(run.tracks.motion,'motion','motion','DERIVED','canonical_v1_1','Saved semantic motion interpretation')
  add(run.tracks.visual,'canonical','visual','DERIVED','canonical_v1_1','Canonical visual provenance hypothesis')
  add(run.tracks.audio,'sound','audio','DERIVED','canonical_v1_1','Saved audio event / music-bed fusion')
  add(run.audio_observations,'audio','audio-class','RECORDED','input_events','Audio detector not recorded')
  add(run.source_operations,'reverse','source-operations','DERIVED','canonical_v1_1','Canonical narrative operations')
  add(run.tracks.source,'matching','source','DERIVED','reverse_alignment',run.match.method||'Saved source alignment')
  add(run.tracks.cuts,'scenes','cuts','DERIVED','timeline','Saved scene boundaries')
  run.transforms.forEach((t,i)=>{
   const values:[string,string][]=[];const m=t.metrics
   for(const [key,v] of Object.entries(m))if(v!=null)values.push([key,display(v)])
   // This is arithmetic over a saved scale, not a second detector measurement.
   if(m.scale!=null)values.push(['scale_delta (scale − 1)',(m.scale-1).toFixed(6)])
   facts.push({id:`${run.id}:transform:${i}:${t.start_ms}`,node:'motion',lane:'transform',label:'Measured transform',state:'RECORDED',start_ms:t.start_ms,end_ms:t.end_ms,record:{...t},values,artifact:run.artifact_refs.input_visual_grammar,implementation:run.versions.motion||'Cached affine transform',uncertainty:['Transform describes this saved window only. It does not prove editorial origin.']})
  })
 }
 facts.sort((a,b)=>a.start_ms-b.start_ms||a.id.localeCompare(b.id))
 const ends:number[]=[];facts.forEach((f,i)=>ends.push(Math.max(ends[i-1]??-Infinity,f.end_ms===f.start_ms?f.end_ms+200:f.end_ms)))
 const byId=new Map(facts.map(f=>[f.id,f]))
 return {facts,byId,at(time:number){
  // Prefix-max ends make interval lookup bounded by overlapping evidence, including long tracks.
  let lo=0,hi=facts.length;while(lo<hi){const mid=(lo+hi)>>>1;if(facts[mid].start_ms<=time+200)lo=mid+1;else hi=mid}
  const result:TraceFact[]=[]
  for(let i=lo-1;i>=0&&ends[i]>time;i--){const f=facts[i];if(f.end_ms===f.start_ms?Math.abs(time-f.start_ms)<200:f.start_ms<=time&&time<f.end_ms)result.push(f)}
  return result.reverse()
 }}
}
export type TraceIndex=ReturnType<typeof buildTraceIndex>

export function sampleAt(points:[number,number][],at:number){
 let lo=0,hi=points.length;while(lo<hi){const mid=(lo+hi)>>>1;if(points[mid][0]<at)lo=mid+1;else hi=mid}
 const pair=[points[lo-1],points[lo]].filter(Boolean).sort((a,b)=>Math.abs(a[0]-at)-Math.abs(b[0]-at))[0]
 const spacing=points.length>1?(points[points.length-1][0]-points[0][0])/(points.length-1):0
 return pair&&Math.abs(pair[0]-at)<=Math.min(1000,Math.max(150,spacing*.6))?pair:null
}
export function sourceSupport(run:RunDetail,at:number){return (run.match_support||[]).find(r=>(r.final_start_ms??r.start_ms)<=at&&at<(r.final_end_ms??r.end_ms))}
export function traceCursor(start:number,elapsed:number,speed:number,duration:number){return Math.min(Math.max(0,duration-1),Math.max(0,Math.round(start+elapsed*speed)))}
export function frameSample(at:number){return Math.max(0,Math.round(at/500)*500)}

/** Highlight only real registry edges; this is dependency lineage, never an execution trace. */
export function evidencePath(node:string,edges:{id:string;source:string;target:string}[]){
 const path=(from:string,to:string)=>{const queue:[string,string[]][]=[[from,[]]],seen=new Set<string>();while(queue.length){const [id,route]=queue.shift()!;if(id===to)return route;if(seen.has(id))continue;seen.add(id);edges.filter(e=>e.source===id).forEach(e=>queue.push([e.target,[...route,e.id]]))}return []}
 return new Set([...path('media',node),...path(node,node==='matching'?'reverse':node==='canonical'?'review':'canonical')])
}

export function factForRecord(index:TraceIndex,lane:string,row:EvidenceRecord){return index.facts.find(f=>f.lane===lane&&(f.record===row||f.start_ms===row.start_ms&&f.end_ms===row.end_ms&&JSON.stringify(f.record)===JSON.stringify(row)))}
