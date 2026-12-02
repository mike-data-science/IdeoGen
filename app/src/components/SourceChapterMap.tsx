import type { JobResults } from '../types'
import './SourceChapterMap.css'

function rows(value: unknown): Array<Record<string, unknown>> {
  return Array.isArray(value) ? value.filter((item): item is Record<string,unknown> => !!item && typeof item==='object') : []
}
function time(ms: number) { const seconds=Math.floor(ms/1000); return `${Math.floor(seconds/60)}:${String(seconds%60).padStart(2,'0')}` }

export default function SourceChapterMap({results,onOpen}:{results:JobResults;onOpen:(index:number)=>void}) {
  const map=results.clipping_evidence?.chapter_map
  if(!map) return null
  const groups=[['Chapters',rows(map.chapters)],['Local events',rows(map.event_windows)],['Control windows',rows(map.control_windows)]] as const
  return <details className="source-chapter-map workspace-panel">
    <summary>Source map <span>{rows(map.chapters).length} chapters</span></summary>
    <p>Navigation estimates from existing evidence. Events and control windows remain visible outside the chapter ranking.</p>
    <div className="source-map-groups">{groups.map(([label,items])=><section key={label}><h3>{label}</h3>{items.length ? items.slice(0,120).map((item,index)=>{
      const start=Number(item.start_ms),end=Number(item.end_ms)
      if(!Number.isFinite(start)||!Number.isFinite(end)||end<=start) return null
      const title=String(item.title || item.topic_summary || item.label || `${label==='Chapters'?'Chapter':'Window'} ${index+1}`)
      const matching=results.render?.outputs.find(output=>{
        const clip=results.score?.clips[output.source_clip_index ?? output.clip]
        return clip && clip.start*1000<end && clip.end*1000>start
      })
      return <article key={index}><span>{time(start)}–{time(end)}</span><strong>{title}</strong>{matching && <button className="workspace-action" onClick={()=>onOpen(matching.clip)}>Open matching clip</button>}</article>
    }):<p>No existing evidence.</p>}</section>)}</div>
  </details>
}
