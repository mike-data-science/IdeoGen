export type RetrievalTruthQuery={
 query_id:string;title:string;edited_timestamp_ms:number;edited_region:{type:string;bbox:number[]};image_url:string|null;
 split:string;state:string;truth_level?:string;source_video_id?:string|null;source_window_start_ms?:number|null;source_window_end_ms?:number|null;
 exact_source_timestamp_ms?:number|null;timestamp_tolerance_ms?:number|null;region_relation?:string;evidence_basis?:string;independence?:string;
 eligible_metrics?:Record<string,boolean>;uncertainty?:string[];leakage_flags?:string[];
 leakage_inspector?:{status:string;candidate_artifacts:{path:string;sha256:string}[];truth_artifacts:{path:string;sha256:string}[]};
}
export const truthMetrics=[['source_video_recall','VIDEO'],['source_window_recall','WINDOW'],['timestamp_error','TIMESTAMP'],['region_source_recall','REGION']] as const
export function truthView(q:RetrievalTruthQuery){
 const sealed=q.split==='HOLDOUT'
 return {sealed,level:sealed?'SEALED':q.truth_level?.split('_')[0]||'UNKNOWN',
  relation:sealed?'HOLDOUT TRUTH SEALED':q.truth_level?.startsWith('T4')?'VERIFIED POINT':q.truth_level?.startsWith('T3')?'VERIFIED WINDOW':q.truth_level?.startsWith('T2')?'APPROXIMATE WINDOW':q.truth_level?.startsWith('T1')?'KNOWN SOURCE':'UNKNOWN',
  metrics:truthMetrics.map(([key,name])=>({key,name,eligible:sealed?null:q.eligible_metrics?.[key]??null}))}
}
