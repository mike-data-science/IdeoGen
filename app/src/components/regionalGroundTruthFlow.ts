/** Presentation mappings only. Visible content is independent of provenance. */
export type Decision={classification:string;regional_provenance:string;confidence:string;notes:string;visual_content?:string}
export const contentChoices=[['TALKING_HEAD','Talking head / speaker'],['SUPPORTING_FOOTAGE','B-roll / supporting footage'],['STILL_IMAGE','Still image'],['COMPOSED_LAYOUT','Split-screen / composed layout'],['GRAPHIC','Graphic / illustration'],['SCREEN_RECORDING','Screen recording'],['OTHER_VISUAL','Other visual'],['CANNOT_TELL','Cannot tell']]
export const blindOrigins=[['SOURCE','Clearly source-like'],['INSERTED','Clearly inserted'],['MIXED','Mixed'],['UNKNOWN','Cannot know yet']]
export const verifiedChoices=[['EXACT_SOURCE','Exact source'],['TRANSFORMED_SOURCE','Transformed source'],['SOURCE_NATIVE_LAYOUT','Source-native composition/layout'],['INSERTED_VISUAL','Inserted'],['MIXED_SOURCE_AND_INSERT','Mixed'],['UNKNOWN','Still unknown']]
export const blankDecision:Decision={classification:'',regional_provenance:'',confidence:'',notes:''}
export const chooseContent=(value:Decision,visual_content:string):Decision=>({...value,visual_content})
export function chooseBlindOrigin(value:Decision,origin:string):Decision{
 return {...value,classification:origin==='INSERTED'?'INSERTED_VISUAL':origin==='MIXED'?'MIXED_SOURCE_AND_INSERT':'UNKNOWN',regional_provenance:origin==='SOURCE'||origin==='INSERTED'?origin:'UNKNOWN'}
}
export function chooseVerified(value:Decision,classification:string):Decision{
 return {...value,classification,regional_provenance:['EXACT_SOURCE','TRANSFORMED_SOURCE','SOURCE_NATIVE_LAYOUT'].includes(classification)?'SOURCE':classification==='INSERTED_VISUAL'?'INSERTED':'UNKNOWN'}
}
export function blindOrigin(value:Decision){return value.classification==='MIXED_SOURCE_AND_INSERT'?'MIXED':value.regional_provenance}
export function blindReceipt(value:Decision){
 // Old source-specific labels remain visibly identifiable, never silently reinterpreted.
 const name=!value.visual_content&&value.classification!=='UNKNOWN'?verifiedChoices.find(([id])=>id===value.classification)?.[1]:blindOrigins.find(([id])=>id===blindOrigin(value))?.[1]
 return `${name||'Cannot know yet'} · ${value.confidence[0]+value.confidence.slice(1).toLowerCase()} confidence`
}
export function contextRole(at:number,target:number){return at<target?'Before':at>target?'After':'Target'}

export const contractVersion='regional_provenance_contract_v2'
export type Target={scope:string;bbox:number[]}
export type DecisionV2={schema_version:string;target:Target;pixel_provenance:string;provenance_confidence:string|null;composition:{scope:string;value:string;source_native:string};candidate_source_identity:string|null;candidate_source_time_result:string;legacy_semantics:boolean;notes:string}
export const provenanceChoices=[['EXACT_SOURCE','Exact source'],['TRANSFORMED_SOURCE','Transformed source'],['INSERTED','Inserted'],['MIXED_SOURCE_AND_INSERT','Mixed'],['UNKNOWN','Unknown']]
export const compositionChoices=[['FULL_FRAME','Full frame'],['SPLIT_SCREEN','Split screen'],['PICTURE_IN_PICTURE','Picture in picture'],['OVERLAY','Overlay'],['OTHER','Other'],['UNKNOWN','Unknown']]
export function blankV2(target:Target,source:string|null=null):DecisionV2{return {schema_version:contractVersion,target,pixel_provenance:'',provenance_confidence:'',composition:{scope:'FULL_FRAME',value:'',source_native:'UNKNOWN'},candidate_source_identity:source,candidate_source_time_result:'UNKNOWN',legacy_semantics:false,notes:''}}
export function chooseProvenance(d:DecisionV2,pixel_provenance:string){return {...d,pixel_provenance}}
export function chooseComposition(d:DecisionV2,value:string){return {...d,composition:{...d.composition,value}}}
export function chooseSourceTime(d:DecisionV2,candidate_source_time_result:string){return {...d,candidate_source_time_result}}
export function targetName(t:Target){return t.scope.replaceAll('_',' ')}
export function receiptV2(d:DecisionV2){return `${provenanceChoices.find(([id])=>id===d.pixel_provenance)?.[1]||'Unknown'} · ${d.provenance_confidence||'Unscoped legacy'} confidence${d.legacy_semantics?' · Legacy v1 view':''}`}
