import { EvidencePreview, Frame, Wave, human, Metrics } from './SystemLabEvidence'
import { preciseTime, sourceTime } from './systemLabArtifacts'
import type { RunDetail } from './systemLabArtifacts'
import { sampleAt, sourceSupport } from './systemLabTrace'
import type { TraceFact } from './systemLabTrace'

export function FactState({state}:{state:TraceFact['state']}){return <span className={`sl-trace-state state-${state.toLowerCase()}`}>{state}</span>}
export function CursorFacts({run,at,facts,onSelect}:{run:RunDetail;at:number;facts:TraceFact[];onSelect:(f:TraceFact)=>void}){
 const groups:[string,string[]][]=[['Speech',['speech']],['Motion',['motion','transform']],['Layout',['layout']],['Text / captions',['ocr','text']],['Audio',['audio','audio-class']],['Source',['source']],['Visual origin',['visual']]]
 const boxes=facts.filter(f=>f.lane==='ocr'&&f.record.bbox).map(f=>f.record.bbox!)
 const rms=sampleAt(run.waveform,at),flux=sampleAt(run.flux,at),st=sourceTime(run,at)
 return <div className="sl-trace-moment" data-cursor-ms={Math.round(at)}>
  <Frame run={run} at={at} boxes={boxes}/>
  <div className="sl-trace-facts">{groups.map(([name,lanes])=>{const rows=facts.filter(f=>lanes.includes(f.lane));return <section key={name}><header>{name}<small>{rows.length||''}</small></header>{rows.length?rows.slice(0,3).map(f=><button key={f.id} onClick={()=>onSelect(f)} data-fact-id={f.id}><span>{f.record.text||human(f.label)}</span><FactState state={f.state}/>{f.lane==='transform'&&<small>{f.values.filter(([k])=>['scale','scale_delta (scale − 1)','inlier_fraction'].includes(k)).map(([k,v])=>`${k}: ${v}`).join(' · ')}</small>}{f.lane==='source'&&<small>{st!=null?`Source ${preciseTime(st)} · ${human(run.match.verdict||'UNKNOWN')}`:'Source time UNKNOWN'}</small>}{f.lane==='ocr'&&<small>{f.record.zone||'Position UNKNOWN'} · Exact font UNKNOWN</small>}</button>):<div className="sl-trace-gap"><FactState state="UNKNOWN"/><span>No recorded evidence at cursor</span></div>}{rows.length>3&&<details className="sl2-proof"><summary>{rows.length-3} more facts at cursor</summary>{rows.slice(3).map(f=><button key={f.id} onClick={()=>onSelect(f)} data-fact-id={f.id}><span>{f.record.text||human(f.label)}</span><FactState state={f.state}/></button>)}</details>}</section>})}</div>
  {(rms||flux)&&<div className="sl-trace-signals"><Wave run={run} at={at}/><Metrics values={[...(rms?[[`RMS · sample ${preciseTime(rms[0])}`,String(rms[1])] as [string,string]]:[]),...(flux?[[`Spectral flux · ${preciseTime(flux[0])}`,String(flux[1])] as [string,string]]:[])]}/></div>}
  <small>Saved snapshot · UNKNOWN does not mean absent. Select a fact to trace its dependencies.</small>
 </div>
}
export function FactInspector({fact,run,at,onBack}:{fact:TraceFact;run:RunDetail;at:number;onBack:()=>void}){
 const transform=fact.node==='motion'?run.transforms.find(t=>t.start_ms<=at&&at<t.end_ms):undefined
 const support=sourceSupport(run,at)
 const components=support?.evidence||[]
 const channels:[string,(kind:string)=>boolean][]=[['ASR',k=>k.includes('asr')&&!k.includes('agreement')],['Vocal / audio',k=>k.includes('vocal')],['Raw / spectral audio',k=>k.includes('audio_spectral')],['Visual / local feature',k=>k.includes('visual')],['Temporal agreement',k=>k.includes('offset_agreement')]]
 const corroboration:[string,string][]=channels.map(([name,accept])=>{
  const evidence=components.filter(e=>accept(String(e.kind)))
  const values=evidence.flatMap(e=>Object.entries(e).filter(([key,v])=>typeof v==='number'&&['matched_words','exact_words','fuzzy_words','local_score','mean_cosine','matched_frames','max_offset_delta_ms'].includes(key)).map(([key,v])=>`${key.replaceAll('_',' ')} ${v}`))
  return [name,evidence.length?values.join(' · ')||'Recorded support; see artifact':'UNKNOWN']
 })
 return <div className="sl-trace-inspect" data-selected-fact={fact.id}>
  <button className="sl-trace-back" onClick={onBack}>← All evidence at cursor</button>
  <FactState state={fact.state}/><h3>{fact.record.text||human(fact.label)}</h3><code>{preciseTime(fact.start_ms)} → {preciseTime(fact.end_ms)}</code>
  {['motion','matching','text'].includes(fact.node)&&<div className="sl-trace-fact-preview"><EvidencePreview id={fact.node} run={run} at={at} mini/>{transform&&<small>Pair window {preciseTime(transform.start_ms)}–{preciseTime(transform.end_ms)}. Event fields below describe the selected event span.</small>}</div>}
  {!(fact.end_ms===fact.start_ms?Math.abs(at-fact.start_ms)<200:fact.start_ms<=at&&at<fact.end_ms)&&<small className="sl-trace-window-note">Selected event window; not active at the current cursor.</small>}
  <Metrics values={[["Produced by",human(fact.node)],['Interpretation',fact.state==='RECORDED'?'Saved detector signal':fact.state==='DERIVED'?'Saved inference / projection':'Insufficient evidence'],...(fact.record.confidence!=null?[["Saved confidence",String(fact.record.confidence)] as [string,string]]:[])]}/>
  {fact.values.length>0&&<><h4>{fact.lane==='transform'?'Measured signals':'Saved fields'}</h4><Metrics values={fact.values.filter(([key])=>!['affine','rotation_rad','spatial_span_px'].includes(key))}/></>}
  {fact.node==='motion'&&<div className="sl-trace-relation"><span>Saved scale / translation</span><i>↓</i><span>{fact.lane==='transform'?'No editorial interpretation implied':human(fact.label)}</span><small>Motion origin: {fact.record.motion_origin||'UNKNOWN'}</small></div>}
  {fact.node==='matching'&&<><Metrics values={[["Run-level verdict",run.match.verdict||'UNKNOWN'],['Candidate source',run.source.title||run.source.id||'UNKNOWN'],['Source at cursor',sourceTime(run,at)!=null?preciseTime(sourceTime(run,at)!):'UNKNOWN'],['Source window',fact.record.source_start_ms!=null&&fact.record.source_end_ms!=null?`${preciseTime(fact.record.source_start_ms)} → ${preciseTime(fact.record.source_end_ms)}`:'UNKNOWN'],['Visual provenance','UNKNOWN']]}/><details className="sl2-proof"><summary>Independent corroboration at cursor</summary><Metrics values={corroboration}/><small>Stored scores are not calibrated probabilities or visual proof.</small></details></>}
  <details className="sl2-proof"><summary>Implementation & artifact</summary><p>{fact.implementation}</p><code>{fact.artifact||'Artifact identity not recorded'}</code><Metrics values={fact.values.filter(([key])=>['affine','rotation_rad','spatial_span_px'].includes(key))}/><h4>Input evidence</h4><pre>{JSON.stringify(fact.record.evidence_refs||fact.record.evidence||[],null,2)}</pre><h4>Output</h4><span>{fact.lane} · {fact.record.text||human(fact.label)}</span></details>
  <div className="sl-trace-uncertainty"><h4>Uncertainty</h4>{fact.uncertainty.length?fact.uncertainty.map((u,i)=><p key={i}>{u}</p>):<p>No additional limitation recorded. This is not human verification.</p>}</div>
 </div>
}
