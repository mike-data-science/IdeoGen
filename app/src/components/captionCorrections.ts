export interface CaptionCorrection { start:number; end:number; original:string; replacement:string }
export interface CaptionWord { word:string; start:number; end:number }
const controls=/[\p{Cc}\p{Cs}\u2028\u2029]/u
const sourceLimit=366*86400
export function tryCaptionAnchor(word:CaptionWord) {
  if(!word || typeof word.word!=='string' || !word.word || Array.from(word.word).length>400 || controls.test(word.word) ||
    !Number.isFinite(word.start) || !Number.isFinite(word.end) || word.start<0 || word.end>sourceLimit || word.start>=word.end) return undefined
  const start=word.start.toFixed(6), end=word.end.toFixed(6)
  if(Number(start)>=Number(end)) return undefined
  return `${start}:${end}:${word.word}`
}
export function captionAnchor(word:CaptionWord) {
  const anchor=tryCaptionAnchor(word)
  if(anchor===undefined) throw new Error('This source word has invalid text or timing.')
  return anchor
}
export function correctedCaption(word:CaptionWord, corrections:CaptionCorrection[]) {
  const anchor=tryCaptionAnchor(word)
  if(anchor===undefined) return word?.word ?? ''
  return corrections.find(c=>tryCaptionAnchor({start:c.start,end:c.end,word:c.original})===anchor)?.replacement || word.word
}
export function replaceCaptionCorrection(corrections:CaptionCorrection[], word:CaptionWord, text:string) {
  const anchor=captionAnchor(word)
  if(!Array.isArray(corrections) || corrections.length>500) throw new Error('Use at most 500 caption corrections per clip.')
  if(typeof text!=='string')throw new Error('Use 1–80 characters on one line.')
  const replacement=text.trim()
  const remaining=corrections.filter(c=>captionAnchor({start:c.start,end:c.end,word:c.original})!==anchor)
  if (text===word.word)return remaining
  if (!replacement || Array.from(text).length>80 || controls.test(text)) throw new Error('Use 1–80 characters on one line.')
  if(replacement===word.word)return remaining
  if(remaining.length>=500)throw new Error('Use at most 500 caption corrections per clip.')
  return [...remaining,{start:word.start,end:word.end,original:word.word,replacement}]
}
