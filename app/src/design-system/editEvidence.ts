export interface EditEvidence {
  duration_ms?: number
  retention_edit?: { audit?: { execution_status?: string; safety_status?: string } }
  edit_decisions?: { retained_ranges_ms?: Array<[number, number]>; removed_ranges?: Array<{ start_ms?: number; end_ms?: number }> }
  tracks?: {
    captions?: Array<{ style?: { name?: string } }>
    broll?: unknown[]
    sfx?: unknown[]
  }
  final_audio_loudness?: { after?: { input_i?: number; input_tp?: number }; target_lufs?: number }
  caption_corrections?: { applied?: Array<{start:number; end:number; original:string; replacement:string}> }
}

export function projectSourceTime(time: number, ranges: ReadonlyArray<readonly [number, number]>) {
  let elapsed = 0
  let next: { source: number; output: number } | undefined
  for (const [start, end] of ranges) {
    if (start <= time && time < end) return { time: elapsed + (time - start), retained: true }
    if (start >= time && (!next || start < next.source)) next = { source: start, output: elapsed }
    elapsed += end - start
  }
  return { time: next?.output ?? elapsed, retained: false }
}

export function sourceToOutputTime(time: number, rangeStart: number, timeline?: EditEvidence) {
  time = Number.isFinite(time) ? time : rangeStart
  const retained = retainedRanges(timeline)
  return retained ? projectSourceTime(time * 1000, retained).time / 1000 : Math.max(0, time - rangeStart)
}

export function sourceAtOutputTime(time: number, ranges: ReadonlyArray<readonly [number, number]>) {
  let remaining = time
  for (const [start, end] of ranges) {
    if (remaining < end - start) return start + remaining
    remaining -= end - start
  }
  return ranges.at(-1)?.[1] ?? 0
}

export function outputToSourceTime(time: number, rangeStart: number, timeline?: EditEvidence) {
  time = Math.max(0, Number.isFinite(time) ? time : 0)
  const retained = retainedRanges(timeline)
  return retained ? sourceAtOutputTime(time * 1000, retained) / 1000 : rangeStart + time
}

export function retainedRanges(timeline?: EditEvidence): Array<[number, number]> | undefined {
  const ranges = timeline?.edit_decisions?.retained_ranges_ms
  if (!Array.isArray(ranges) || !ranges.length || ranges.length > 10000 || !ranges.every(row => Array.isArray(row) && row.length === 2 && Number.isFinite(row[0]) && Number.isFinite(row[1]) && row[0] >= 0 && row[1] <= 366*86400*1000 && row[1] > row[0])) return undefined
  return ranges
}

export function isSourceTimeRetained(time: number, timeline?: EditEvidence) {
  const ranges = retainedRanges(timeline)
  return !ranges || ranges.some(([start, end]) => start <= time * 1000 && time * 1000 < end)
}

export interface TranscriptWord { word: string; start: number; end: number }
export interface TranscriptRow { start:number; end:number; text:string; removed:boolean; count:number; outputStart?:number; outputEnd?:number; rangeIndex?:number }
export function reviewTranscript(words: TranscriptWord[], start: number, end: number, timeline?: EditEvidence) {
  const groups: TranscriptRow[] = []
  if (!Array.isArray(words) || !Number.isFinite(start) || !Number.isFinite(end) || end <= start) return groups
  const retained = retainedRanges(timeline)
  const valid = words.filter(word => word && typeof word.word === 'string' && Number.isFinite(word.start) && Number.isFinite(word.end) && word.end > word.start && (word.start >= start || (retained && word.end > start)) && word.start < end).sort((a,b)=>a.start-b.start)
  const key = (a:number,b:number,text:string)=>`${a.toFixed(6)}:${b.toFixed(6)}:${text}`
  const counts = new Map<string,number>()
  for (const word of valid) { const anchor=key(word.start,word.end,word.word);counts.set(anchor,(counts.get(anchor)||0)+1) }
  // Only the applied corrections in the saved render document describe the MP4.
  // Draft corrections and stale/ambiguous source anchors never replace text here.
  const corrections = new Map<string,string>()
  const applied=timeline?.caption_corrections?.applied
  if(Array.isArray(applied) && applied.length<=500) for(const correction of applied) {
    if(!correction || !Number.isFinite(correction.start) || !Number.isFinite(correction.end) || typeof correction.original!=='string' || typeof correction.replacement!=='string')continue
    const anchor=key(correction.start,correction.end,correction.original)
    if(counts.get(anchor)===1) corrections.set(anchor,correction.replacement)
  }
  const offsets:number[]=[];let elapsed=0
  for(const [a,b] of retained || []) {offsets.push(elapsed);elapsed+=(b-a)/1000}
  for (const word of valid) {
    const midpoint=(word.start+word.end)*500
    const rangeIndex=retained?.findIndex(([a,b])=>a<=midpoint && midpoint<b) ?? 0
    const removed=rangeIndex<0
    const range=retained?.[rangeIndex]
    const outputStart=removed ? undefined : range ? offsets[rangeIndex]+Math.max(0,word.start-range[0]/1000) : Math.max(0,word.start-start)
    const outputEnd=removed ? undefined : range ? offsets[rangeIndex]+Math.min(word.end,range[1]/1000)-range[0]/1000 : Math.min(word.end,end)-start
    const text=corrections.get(key(word.start,word.end,word.word)) ?? word.word
    const previous = groups.at(-1)
    if (!previous || previous.count >= 11 || word.start - previous.end > 1.1 || removed !== previous.removed || rangeIndex !== previous.rangeIndex) groups.push({ start:word.start,end:word.end,text,removed,count:1,outputStart,outputEnd,rangeIndex })
    else { previous.end=Math.max(previous.end,word.end);previous.outputEnd=Math.max(previous.outputEnd || 0,outputEnd || 0);previous.text+=` ${text}`;previous.count+=1 }
  }
  return groups
}

export function formatClipTime(seconds: number, alwaysHours = false): string {
  const total = Number.isFinite(seconds) ? Math.floor(Math.max(0, seconds)) : 0
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor(total / 60) % 60
  const pad = (value: number) => String(value).padStart(2, '0')
  const clock = `${pad(minutes)}:${pad(total % 60)}`
  return hours || alwaysHours ? `${pad(hours)}:${clock}` : clock
}

function exportRows(rows:TranscriptRow[]) {
  return rows.filter(row=>!row.removed && typeof row.text==='string' && Number.isFinite(row.outputStart) && Number.isFinite(row.outputEnd) && row.outputEnd! > row.outputStart!)
    .slice().sort((a,b)=>a.outputStart!-b.outputStart!)
}

function plainCaption(text:string) {return text.replace(/[\u0000-\u001f\u007f-\u009f\u2028\u2029]+/g,' ').trim()}
export function transcriptText(rows:TranscriptRow[]) {
  return exportRows(rows)
    .map(row => `[${formatClipTime(row.outputStart!)}] ${plainCaption(row.text)}`)
    .join('\n')
}

export function transcriptSrt(rows:TranscriptRow[]) {
  const timestamp = (ms: number) => `${formatClipTime(Math.floor(ms / 1000), true)},${String(ms % 1000).padStart(3, '0')}`
  let index=0
  return exportRows(rows).flatMap(row=>{
    const start=Math.max(0,Math.round(row.outputStart!*1000)),end=Math.round(row.outputEnd!*1000)
    if(end<=start)return []
    const text=plainCaption(row.text).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
    return [`${++index}\n${timestamp(start)} --> ${timestamp(end)}\n${text}\n`]
  }).join('\n')
}
