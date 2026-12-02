import { useState } from 'react'
import { tryCaptionAnchor, correctedCaption, replaceCaptionCorrection, type CaptionCorrection, type CaptionWord } from './captionCorrections'

export default function CaptionCorrectionPanel({words,corrections,onChange,onSeek,disabled}:{words:CaptionWord[];corrections:CaptionCorrection[];onChange:(value:CaptionCorrection[])=>void;onSeek:(time:number)=>void;disabled:boolean}) {
  const [query,setQuery]=useState('')
  const [selectedAnchor,setSelectedAnchor]=useState<string>()
  const [replacement,setReplacement]=useState('')
  const [message,setMessage]=useState('')
  const sourceWords=new Map<string, CaptionWord | null>()
  for(const word of words) {
    const anchor=tryCaptionAnchor(word)
    if(anchor!==undefined) sourceWords.set(anchor,sourceWords.has(anchor)?null:word)
  }
  const search=query.trim().toLocaleLowerCase()
  const matches=Array.from(sourceWords).filter((entry):entry is [string,CaptionWord]=>
    entry[1]!==null && `${entry[1].word} ${correctedCaption(entry[1],corrections)}`.toLocaleLowerCase().includes(search))
  const selected=selectedAnchor?sourceWords.get(selectedAnchor):null
  const stale=corrections.filter(c=>!sourceWords.get(tryCaptionAnchor({start:c.start,end:c.end,word:c.original}) ?? ''))
  function select(anchor:string,word:CaptionWord) {setSelectedAnchor(anchor);setReplacement(correctedCaption(word,corrections));setMessage('')}
  function apply() {
    if(!selected)return
    try {onChange(replaceCaptionCorrection(corrections,selected,replacement));setMessage('Caption text updated. Render the clip to update the video.')}
    catch(error){setMessage(error instanceof Error?error.message:'Could not update the caption.')}
  }
  return <details className="caption-correction-panel">
    <summary>Edit caption text <span>{corrections.length ? `${corrections.length} corrections` : 'Names & spelling'}</span></summary>
    <p>Correct a word without retranscribing. Source audio and word timing stay unchanged.</p>
    <label>Find a caption word<input type="search" aria-label="Find a caption word" value={query} onChange={event=>setQuery(event.target.value)} placeholder="Search names or words" /></label>
    <div className="caption-word-picker">{matches.slice(0,80).map(([anchor,word])=><div key={anchor}><button disabled={disabled} aria-pressed={selectedAnchor===anchor} onClick={()=>select(anchor,word)}>{correctedCaption(word,corrections)}</button><button disabled={disabled} aria-label={`Preview word at ${word.start.toFixed(2)} seconds`} onClick={()=>onSeek(word.start)}>{word.start.toFixed(2)}s</button></div>)}</div>
    {!matches.length && <p>No matching caption words.</p>}
    {matches.length>80 && <p>Showing 80 words. Search to narrow the list.</p>}
    {selected && <div className="caption-word-edit"><p>Original: <b>{selected.word}</b> · {selected.start.toFixed(2)}s</p><label>Replacement text<input aria-label="Replacement text" maxLength={160} value={replacement} disabled={disabled} onChange={event=>setReplacement(event.target.value)} /></label><div><button disabled={disabled || !replacement.trim()} onClick={apply}>Apply caption correction</button><button disabled={disabled} onClick={()=>{onChange(replaceCaptionCorrection(corrections,selected,selected.word));setReplacement(selected.word);setMessage('Original caption restored.')}}>Restore original word</button></div></div>}
    {stale.length>0 && <p>{stale.length} saved corrections are outside this source range or no longer match. They will not change unrelated words.</p>}
    {message && <p role="status">{message}</p>}
  </details>
}
