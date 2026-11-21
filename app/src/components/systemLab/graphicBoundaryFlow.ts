export type Point=[number,number]
export const semanticChoices=[['GRAPHIC','Screen-added graphic'],['PHYSICAL_OBJECT','Physical scene object'],['SCENE_TEXT','Text physically in scene'],['PERSON','Person / body / clothing'],['BACKGROUND','Background / environment'],['MIXED','Mixed / overlapping'],['CANNOT_TELL','Cannot tell']] as const
export const maskChoices=[['MASK','Yes'],['DO_NOT_MASK','No'],['PARTIAL','Partially'],['UNKNOWN','Unknown']] as const
export const temporalChoices=[['SAME','Yes'],['DIFFERENT','No'],['PARTIAL','Partly'],['UNKNOWN','Unknown']] as const
export type QueueItem={candidate_id:string;title:string;split:string;state:string;semantic_class:string|null;confidence:string|null;scene_control?:boolean;mask_decision?:string|null;boundary_unknown?:boolean}
export function filterItem(item:QueueItem,filter:string){return filter==='Unreviewed'?item.state!=='COMPLETE':filter==='Graphics'?item.semantic_class==='GRAPHIC':filter==='Scene controls'?!!item.scene_control:filter==='Unknown'?item.semantic_class==='CANNOT_TELL'||item.mask_decision==='UNKNOWN'||!!item.boundary_unknown:filter==='Low confidence'?item.confidence==='LOW':true}
export function resumeItem(items:QueueItem[],saved:string|null){return items.find(i=>i.candidate_id===saved)?.candidate_id||items.find(i=>!['COMPLETE','SKIPPED'].includes(i.state))?.candidate_id||items.find(i=>i.state!=='COMPLETE')?.candidate_id||items[0]?.candidate_id||''}
export function boxPolygon([x,y,w,h]:number[]):Point[]{return [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]}
export function polygonBox(points:Point[]):number[]{const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]);return [Math.min(...xs),Math.min(...ys),Math.max(...xs)-Math.min(...xs),Math.max(...ys)-Math.min(...ys)]}
export function scalePolygon(points:Point[],factor:number):Point[]{const center=points.reduce((a,p)=>[a[0]+p[0]/points.length,a[1]+p[1]/points.length],[0,0]);return points.map(p=>[Math.max(0,Math.min(1,center[0]+(p[0]-center[0])*factor)),Math.max(0,Math.min(1,center[1]+(p[1]-center[1])*factor))])}
export function boundaryPayload(maskDecision:string,quality:string,polygon:Point[],action:string,outside:boolean){
 if(!['MASK','PARTIAL'].includes(maskDecision))return {boundary_type:'semantic_only',polygon:null,bbox:null,boundary_action:'UNKNOWN',outside_polygon:'UNKNOWN'}
 if(quality==='unknown')return {boundary_type:'unknown',polygon:null,bbox:null,boundary_action:'UNKNOWN',outside_polygon:'UNKNOWN'}
 return {boundary_type:quality,polygon:quality==='box_only'?null:polygon.map(p=>p.map(v=>Number(v.toFixed(6)))),bbox:quality==='box_only'?polygonBox(polygon):null,boundary_action:action,outside_polygon:outside?'SCENE_CHECKED':'UNKNOWN'}
}
export const clock=(ms:number)=>`${Math.floor(ms/60000).toString().padStart(2,'0')}:${((ms%60000)/1000).toFixed(3).padStart(6,'0')}`
export function footprintCounts(points:Point[],radii:Point[],polygon:Point[],bbox:number[],shape:number[]){
 const scale:Point=[512*shape[1]/Math.max(...shape.slice(0,2)),512*shape[0]/Math.max(...shape.slice(0,2))]
 const poly=polygon.map(p=>[p[0]*scale[0],p[1]*scale[1]] as Point),counts={inside:0,partial:0,outside:0,unknown:0}
 const [x,y,w,h]=bbox
 points.forEach((p,index)=>{const r=radii[index][0]*scale[0],q:Point=[p[0]*scale[0],p[1]*scale[1]]
  if(Math.min((p[0]-x)*scale[0],(x+w-p[0])*scale[0],(p[1]-y)*scale[1],(y+h-p[1])*scale[1])<r){counts.unknown++;return}
  let inside=false,distance=Infinity
  for(let i=0,j=poly.length-1;i<poly.length;j=i++){
   const a=poly[i],b=poly[j],vx=b[0]-a[0],vy=b[1]-a[1],t=Math.max(0,Math.min(1,((q[0]-a[0])*vx+(q[1]-a[1])*vy)/(vx*vx+vy*vy||1)))
   distance=Math.min(distance,Math.hypot(q[0]-a[0]-t*vx,q[1]-a[1]-t*vy))
   if((a[1]>q[1])!==(b[1]>q[1])&&q[0]<(b[0]-a[0])*(q[1]-a[1])/(b[1]-a[1])+a[0])inside=!inside
  }
  if(distance<=r)counts.partial++;else if(inside)counts.inside++;else counts.outside++
 });return counts
}
