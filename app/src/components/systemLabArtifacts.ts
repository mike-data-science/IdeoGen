export type LabSection = 'explore' | 'runs' | 'experiments' | 'models' | 'signals' | 'learn'
export type LabMode = 'system' | 'run' | 'moment'
export interface Box {x:number;y:number;width:number;height:number}
export interface EvidenceRecord {
 start_ms:number;end_ms:number;timestamp_ms?:number;type?:string;role?:string;text?:string;speaker?:string|number;
 confidence?:number|null;event_id?:string;region_id?:string;layout?:string;layout_state?:string;decision?:string;
 final_start_ms?:number;final_end_ms?:number;details?:Record<string,unknown>;evidence?:Record<string,unknown>[];id?:string;zone?:string;model_or_detector?:string;source_detector_labels?:string[];peak_probability?:number;bbox?:Box;source_start_ms?:number|null;source_end_ms?:number|null;scale_delta?:number;translation_x?:number;translation_y?:number;
 coverage_state?:string;motion_origin?:string;origin?:string;provenance?:string;verification_state?:string;evidence_refs?:unknown[];uncertainty?:string[];
}
export interface Transform {start_ms:number;end_ms:number;type:string;confidence:number|null;metrics:{scale?:number;center_delta?:number[];affine?:number[][];rotation_rad?:number;inlier_fraction?:number;inliers?:number;matches?:number}}
export interface RunSummary {
 id:string;project_id:string;project:string;kind:'REFERENCE'|'SOURCE'|'CREATE';title:string;duration_ms:number;run_id:string;
 run_label:string;status:string;recorded_at:number|string|null;runtime_ms:number|null;artifact_count:number;artifact_version:string;
 media_hash:string|null;thumbnail_url?:string|null;poster_url?:string|null;stage_artifacts:Record<string,boolean>
}
export interface RunDetail extends RunSummary {
 audio_observations?:EvidenceRecord[];match_support?:EvidenceRecord[];source_operations?:EvidenceRecord[];edit_timeline?:{duration_ms:number;canvas?:{width?:number;height?:number};tracks?:Record<string,unknown>};stage_runs:Record<string,{status:string;duration_ms:number|null}>;speech:EvidenceRecord[];words:EvidenceRecord[];
 faces?:EvidenceRecord[];waveform:[number,number][];flux:[number,number][];ocr:EvidenceRecord[];transforms:Transform[];
 tracks:Record<string,EvidenceRecord[]>;source:{id?:string|null;media_hash?:string|null;title?:string;duration_ms?:number};
 match:{verdict?:string;alignment_coverage?:number|null;confidence?:number|null;confidence_basis?:string;method?:string;schema_version?:string};
 artifact_refs:Record<string,string>;snapshot_note:string;versions:Record<string,string|null>
}
export interface ResearchProposal {id:string;name:string;category:string;status:string;purpose:string;use:string;cost:string;notes:string;competitor:string;could_help:string;evidence:{path:string;sha256:string}[];learning?:{input:string;measures:string;feeds:string;cannot_prove:string;node:string|null;recorded_example:string}|null}
export interface Catalog {proposals?:ResearchProposal[];schema_version:string;projects:{id:string;name:string}[];runs:RunSummary[];default_run_id:string|null;read_only:boolean}
export function time(ms:number) { const safe=Math.max(0,ms||0);return `${String(Math.floor(safe/60000)).padStart(2,'0')}:${(safe/1000%60).toFixed(1).padStart(4,'0')}` }
export function active(rows:EvidenceRecord[]|undefined,at:number){return (rows||[]).filter(r=>r.end_ms===r.start_ms?Math.abs(r.start_ms-at)<200:r.start_ms<=at&&r.end_ms>at)}
export function hasKnownEvidence(rows:EvidenceRecord[]|undefined,at:number){return active(rows,at).some(r=>![r.coverage_state,r.decision,r.provenance,r.layout_state,r.type].some(v=>v==='UNKNOWN'||v?.startsWith('UNKNOWN_')))}
export function nearest<T extends {start_ms:number}>(rows:T[]|undefined,at:number):T|undefined {return rows?.reduce<T|undefined>((best,r)=>!best||Math.abs(r.start_ms-at)<Math.abs(best.start_ms-at)?r:best,undefined)}
export function frameUrl(hash:string|null|undefined,at:number){return hash&&/^[a-f0-9]{64}$/.test(hash)?`/api/dataset/media/${hash}/frame?at_s=${(Math.max(0,at)/1000).toFixed(3)}`:null}
export function sourceTime(run:RunDetail|undefined,at:number){const span=active(run?.tracks.source,at).find(r=>(r.decision==='KEEP'||r.decision==='MOVE')&&r.source_start_ms!=null&&r.source_end_ms!=null);if(!span)return null;return span.source_start_ms!+(span.source_end_ms!-span.source_start_ms!)*(at-span.start_ms)/Math.max(1,span.end_ms-span.start_ms)}
export function waveformPath(points:[number,number][],duration:number,width=400,height=65){if(!points.length)return '';const max=Math.max(...points.map(p=>p[1]),.000001);return points.map(([t,v],i)=>`${i?'L':'M'}${(t/Math.max(1,duration)*width).toFixed(2)},${(height-4-v/max*(height-8)).toFixed(2)}`).join(' ')}
export function motionVector(transform:Transform|undefined){const m=transform?.metrics;return {scale:m?.scale??null,x:m?.center_delta?.[0]??null,y:m?.center_delta?.[1]??null,inliers:m?.inliers??null,ratio:m?.inlier_fraction??null}}
export const stageTracks:Record<string,string[]>={media:['speech'],asr:['speech'],speakers:['speech'],matching:['source'],reverse:['source'],text:['text'],layout:['layout'],motion:['motion'],sound:['audio'],audio:['audio'],scenes:['cuts'],fusion:['layout','visual','text'],canonical:['layout','visual'],multimodal:['layout','text','audio']}
export function nodeActive(run:RunDetail|undefined,id:string,at:number){if(!run?.stage_artifacts[id])return false;if(id==='media')return at>=0&&at<run.duration_ms;if(id==='audio'&&run.waveform.length)return at<=run.waveform[run.waveform.length-1][0];return (stageTracks[id]||[]).some(k=>hasKnownEvidence(run.tracks[k],at))}
export function readLabRoute(){const [raw,query]=location.hash.replace(/^#\/?system-lab\/?/,'').split('?');const aliases:Record<string,LabSection>={architecture:'explore',pipelines:'explore',technologies:'models',features:'signals',glossary:'learn',evolution:'learn'};const params=new URLSearchParams(query);return {section:aliases[raw]||(['explore','runs','experiments','models','signals','learn'].includes(raw)?raw as LabSection:'explore'),run:params.get('run'),node:params.get('node'),mode:(['system','run','moment'].includes(params.get('mode')||'')?params.get('mode'):'run') as LabMode,at:Math.max(0,Number(params.get('t'))||0)}}

export function dependencyOrder(ids:string[],edges:{source:string;target:string}[]){const remaining=[...ids],done:string[]=[];while(remaining.length){const next=remaining.find(id=>edges.filter(e=>e.target===id&&ids.includes(e.source)).every(e=>done.includes(e.source)))||remaining[0];done.push(next);remaining.splice(remaining.indexOf(next),1)}return done}

export function signalAvailability(id:string,run:RunDetail|undefined):'Recorded'|'Derived illustration'|'Illustrative'|'UNKNOWN'{if(!run)return 'Illustrative';const metrics=run.transforms||[];const known:Record<string,boolean>={words:!!run.words.length,scenes:!!run.tracks.cuts?.length,boxes:!!run.ocr.length,scale:metrics.some(t=>t.metrics.scale!=null),translation:metrics.some(t=>!!t.metrics.center_delta),inliers:metrics.some(t=>t.metrics.inlier_fraction!=null),flux:!!run.flux.length,rms:!!run.waveform.length,faces:!!run.faces?.length,layout:!!run.tracks.layout?.length,confidence:!!run.tracks.layout?.some(r=>r.confidence!=null),hash:!!run.media_hash,'source-spans':!!run.tracks.source?.some(r=>r.decision==='KEEP')};if(id==='flow')return metrics.some(t=>!!t.metrics.affine&&t.metrics.scale!=null&&t.metrics.center_delta?.length===2)?'Derived illustration':'UNKNOWN';return known[id]?'Recorded':'UNKNOWN'}

export function preciseTime(ms:number){const safe=Math.max(0,Math.floor(ms||0));return `${String(Math.floor(safe/60000)).padStart(2,'0')}:${String(Math.floor(safe/1000)%60).padStart(2,'0')}.${String(safe%1000).padStart(3,'0')}`}
export function recordedStage(run:RunDetail|undefined,id:string){return run?.stage_runs[({media:'ingest',audio:'events',speakers:'diarize'} as Record<string,string>)[id]||id]}
export function stageDisposition(run:RunDetail|undefined,id:string){const status=recordedStage(run,id)?.status?.toLowerCase();if(status&&['failed','error'].includes(status))return 'FAILED';if(status==='skipped')return 'SKIPPED';if(status==='not_applicable')return 'NOT_APPLICABLE';if(status&&['done','complete','completed','success'].includes(status))return 'EXECUTED';return run?.stage_artifacts[id]?'CACHED':'UNKNOWN'}
