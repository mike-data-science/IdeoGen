import { useMemo, useState } from 'react'
import { formatClipTime as clock, retainedRanges, reviewTranscript, transcriptSrt, transcriptText, type EditEvidence, type TranscriptWord } from '../design-system/editEvidence'

export function ReviewTranscriptPanel({words,start,end,timeline,currentSourceTime,onSeek}:{
  words:TranscriptWord[];start:number;end:number;timeline?:EditEvidence;currentSourceTime?:number;
  onSeek:(outputTime:number,sourceTime:number)=>void
}) {
  const [query,setQuery]=useState('')
  const [showRemoved,setShowRemoved]=useState(false)
  const rows=useMemo(()=>reviewTranscript(words,start,end,timeline),[words,start,end,timeline])
  const visible=rows.filter(row=>(showRemoved || !row.removed) && row.text.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
  const canExport=rows.some(row=>!row.removed)
  function download(format:'txt'|'srt') {
    const text=format==='srt'?transcriptSrt(rows):transcriptText(rows)
    const url=URL.createObjectURL(new Blob([text],{type:format==='srt'?'application/x-subrip;charset=utf-8':'text/plain;charset=utf-8'}))
    const link=document.createElement('a')
    link.href=url;link.download=`clip-transcript.${format}`;link.click()
    setTimeout(()=>URL.revokeObjectURL(url),1000)
  }
  return <section className="review-transcript">
    <div className="review-section-head"><div><p className="review-section-label">TRANSCRIPT</p><span>Source timestamps · click to seek in the edited clip</span></div><b>{visible.length} segments</b></div>
    {rows.length>0 && <div className="review-transcript-tools">
      <input type="search" aria-label="Search transcript" placeholder="Find a word or phrase" value={query} onChange={event=>setQuery(event.target.value)} />
      <button type="button" onClick={()=>download('txt')} disabled={!canExport}>Save transcript</button>
      <button type="button" onClick={()=>download('srt')} disabled={!canExport}>Download SRT</button>
      {rows.some(row=>row.removed) && <label><input type="checkbox" checked={showRemoved} onChange={event=>setShowRemoved(event.target.checked)} />Show removed words</label>}
    </div>}
    <p className="review-transcript-note">{retainedRanges(timeline)?'Playback follows the saved cuts. Exports use edited-clip timestamps.':'Saved cut mapping is unavailable. Transcript timing assumes a continuous source clip.'}</p>
    <div className="transcript-list">{visible.length?visible.map((row,index)=><button type="button"
      className={row.removed?'removed':currentSourceTime!==undefined && currentSourceTime>=row.start && currentSourceTime<row.end?'active':''}
      disabled={row.removed} key={`${row.start}:${index}`} onClick={()=>onSeek(row.outputStart ?? 0,row.start)}>
      <time>{clock(row.start)}</time><span>{row.text}</span>{row.removed && <small>Removed</small>}
    </button>):<p>{rows.length?'No matching words. Try a different search.':'No timestamped transcript is available for this clip.'}</p>}</div>
  </section>
}
