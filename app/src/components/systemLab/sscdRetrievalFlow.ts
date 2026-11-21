export type ComparisonRow={query_id:string;outcome:string;orb_rank:number|null;sscd_rank:number|null}
export function comparisonVisible(evaluated:boolean,revealed:boolean){return evaluated&&revealed}
export function matchesComparison(id:string,filter:string,rows:ComparisonRow[],failures:{query_id:string;flags:string[]}[],revealed:boolean){
 if(filter==='ALL')return true
 if(!revealed)return false
 if(filter==='BRANDING')return id==='item_daae936108145d7d744825a1'
 if(filter==='TIMING')return failures.some(r=>r.query_id===id&&r.flags.includes('CORRECT_SOURCE_WRONG_TIME'))
 return rows.some(r=>r.query_id===id&&r.outcome===filter)
}
export function sscdPreview(candidate:{candidate_source_id:string;candidate_timestamp_ms:number},previews:Record<string,{sha256:string}>,method:string){
 const hash=previews[candidate.candidate_source_id+'@'+candidate.candidate_timestamp_ms]?.sha256
 return hash?'/api/system-lab/visual-retrieval-v1/'+(method==='SSCD'?'sscd':'orb')+'-frames/'+hash:null
}
