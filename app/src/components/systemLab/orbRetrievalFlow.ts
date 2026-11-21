export type OrbCandidate={candidate_source_id:string;candidate_timestamp_ms:number;score:number;good_match_count:number;query_descriptor_count:number;candidate_descriptor_count:number}
export type OrbVerification={candidate_source_id:string;candidate_timestamp_ms:number;accepted:boolean;inliers:number|null;inlier_ratio:number|null;reason:string}
export function verificationFor(c:OrbCandidate,rows:OrbVerification[]){return rows.find(v=>v.candidate_source_id===c.candidate_source_id&&v.candidate_timestamp_ms===c.candidate_timestamp_ms)}
export function orbMetric(v:number|null|undefined){return v==null?'UNKNOWN':(100*v).toFixed(1)+'%'}
export function candidatePreview(c:OrbCandidate,previews:Record<string,{sha256:string}>){const p=previews[c.candidate_source_id+'@'+c.candidate_timestamp_ms];return p?'/api/system-lab/visual-retrieval-v1/orb-frames/'+p.sha256:null}
export function mayRevealTruth(evaluated:boolean,requested:boolean){return evaluated&&requested}
