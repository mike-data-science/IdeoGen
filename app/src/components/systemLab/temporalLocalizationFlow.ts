export const temporalMethods:Record<string,string>={SSCD_ONLY:'A · SSCD timing only',ORB_COARSE_FINE:'B · ORB coarse → fine',SSCD_COARSE_ORB_FINE:'C · SSCD coarse → ORB fine',RECORDED_PRIOR_ORB:'D · Recorded-prior ORB',PRIOR_ONLY_CONTROL:'Control · Prior only, no visual proof'}
export function temporalSeconds(value:number|null|undefined){return value==null?'UNKNOWN':(value/1000).toFixed(3)+'s'}
export function temporalTruthVisible(evaluated:boolean,reveal:boolean){return evaluated&&reveal}
export function temporalPoints(rows:{timestamp_ms:number;score:number|null}[]){
 const samples=rows.filter(r=>r.score!=null&&Number.isFinite(r.score)) as {timestamp_ms:number;score:number}[]
 if(!samples.length)return {samples:[],minTime:0,maxTime:0,minScore:0,maxScore:0}
 const minTime=Math.min(...samples.map(r=>r.timestamp_ms)),maxTime=Math.max(...samples.map(r=>r.timestamp_ms)),minScore=Math.min(...samples.map(r=>r.score)),maxScore=Math.max(...samples.map(r=>r.score))
 return {samples:samples.map(r=>({...r,x:20+960*(r.timestamp_ms-minTime)/Math.max(1,maxTime-minTime),y:180-160*(r.score-minScore)/Math.max(.000001,maxScore-minScore)})),minTime,maxTime,minScore,maxScore}
}
