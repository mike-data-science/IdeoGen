import { useEffect, useState } from 'react'
import { dataset } from './client'
import type { Alignment, BatchDetail, DNA, Short } from './types'
import { metric, pretty, reasonTags, time } from './types'

type Evidence = { short: Short; alignment: Alignment; dna: DNA }
const fallbackDNA: DNA = { story_dna: null, edit_dna: [], visual_dna: null, caption_dna: null, audio_dna: null, multimodal_events: [] }
const fallbackAlignment: Alignment = { status: 'unavailable', aligned_spans: [], gaps: [], abstentions: [] }

export default function Comparison({ batch, initialA, initialB, onSaved }: {
  batch: BatchDetail; initialA?: string; initialB?: string; onSaved: () => void;
}) {
  const [aId, setAId] = useState(initialA || batch.shorts[0]?.short_id || '')
  const [bId, setBId] = useState(initialB || batch.shorts.find(s => s.short_id !== aId)?.short_id || '')
  const [a, setA] = useState<Evidence | null>(null)
  const [b, setB] = useState<Evidence | null>(null)
  const [outcome, setOutcome] = useState('A>B')
  const [tags, setTags] = useState<string[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const compatible = (x: Short, y: Short) => !x.story_id || !y.story_id || x.story_id === y.story_id
  useEffect(() => {
    let live = true
    const get = (shortId: string) => shortId ? Promise.all([dataset.short(shortId), dataset.alignment(shortId), dataset.dna(shortId)])
      .then(([short, alignment, dna]) => ({ short, alignment, dna })) : Promise.resolve(null)
    Promise.all([get(aId), get(bId)]).then(([left, right]) => {
      if (live) { setA(left); setB(right) }
    }).catch(cause => { if (live) setError(String(cause)) })
    return () => { live = false }
  }, [aId, bId])
  const compare = async () => {
    setError(''); setNotice('')
    if (!a || !b || a.short.short_id === b.short.short_id) return
    if (!compatible(a.short, b.short)) { setError('Choose shorts from the same known story.'); return }
    try {
      await dataset.preference({ short_a_id: a.short.short_id, short_b_id: b.short.short_id,
        outcome, reason_tags: tags })
      setNotice('Preference appended. The original examples and past preferences were not changed.')
      onSaved()
    } catch (cause) { setError(String(cause)) }
  }
  const summary = (item: Evidence | null) => {
    const short = item?.short
    const alignment = item?.alignment || fallbackAlignment
    const dna = item?.dna || fallbackDNA
    return {
      opening: short?.opening_text || (short?.hook_type ? pretty(short.hook_type) : 'Unknown'),
      duration: time(short?.duration_s),
      retained: alignment.aligned_spans.filter(s => s.decision !== 'UNKNOWN').length,
      removed: alignment.gaps.filter(g => g.classification === 'verified_removed_gap').length,
      candidates: alignment.gaps.filter(g => g.classification !== 'verified_removed_gap').length,
      cuts: dna.visual_dna?.cuts.length ?? null,
      story: Object.keys(dna.story_dna?.roles || {}).map(pretty).join(', ') || 'Unknown',
      visual: dna.visual_dna ? `${dna.visual_dna.framing.length} framing · ${dna.visual_dna.motion.length} motion` : 'Unknown',
      captions: dna.caption_dna?.font_family || pretty(dna.caption_dna?.font_class),
      audio: dna.audio_dna ? `${dna.audio_dna.music.length} music · ${dna.audio_dna.sfx.length} SFX` : 'Unknown',
      views: metric(short?.performance?.views), review: pretty(short?.review_status),
    }
  }
  const left = summary(a), right = summary(b)
  const keys = [['Opening / hook', 'opening'], ['Duration', 'duration'], ['Retained source spans', 'retained'],
    ['Verified removals', 'removed'], ['Candidate gaps', 'candidates'], ['Observed visual cuts', 'cuts'],
    ['Story roles', 'story'], ['Visual DNA', 'visual'], ['Caption style', 'captions'], ['Audio DNA', 'audio'],
    ['Raw views', 'views'], ['Review', 'review']] as const
  return <section className="dw-compare"><div className="dw-page-head"><div><small>COMPARISONS</small><h1>Compare two edits</h1><p>Same source; same known story when available. Save a human preference, not a quality score.</p></div></div>
    {error && <div className="dw-error" role="alert">{error}</div>}{notice && <div className="dw-success">{notice}</div>}
    {batch.shorts.length < 2 ? <p className="dw-empty">Add at least two shorts from this source to compare.</p> : <>
      <div className="dw-compare-players">{([['A', aId, setAId, a], ['B', bId, setBId, b]] as const).map(([label, value, change, item]) => <div className="dw-panel" key={label}><div className="dw-panel-head"><b>Short {label}</b><select value={value} onChange={e => change(e.target.value)}>{batch.shorts.filter(s => label === 'A' || !a || s.short_id !== aId && compatible(a.short, s)).map(s => <option key={s.short_id} value={s.short_id}>{s.display_title || s.title || s.short_id}</option>)}</select></div>{item?.short.media_url ? <video controls preload="metadata" src={item.short.media_url} /> : <div className="dw-video-missing">Media unavailable locally</div>}<p>{item?.short.display_title || 'Choose a short'} <span className="dw-pill">{pretty(item?.short.origin_detail || item?.short.origin)}</span></p></div>)}</div>
      <div className="dw-panel"><div className="dw-panel-head"><b>Evidence comparison</b><small>Missing evidence remains unknown</small></div><div className="dw-comparison-table"><div className="heading"><b>Signal</b><b>Short A</b><b>Short B</b></div>{keys.map(([label, key]) => <div key={key}><span>{label}</span><strong>{left[key] ?? 'Unknown'}</strong><strong>{right[key] ?? 'Unknown'}</strong></div>)}</div></div>
      <div className="dw-panel dw-preference"><div className="dw-panel-head"><b>Your preference</b><small>Appended as a new Dataset Factory Preference record</small></div><div className="dw-choice-row">{[['A>B', 'A better'], ['B>A', 'B better'], ['tie', 'Tie'], ['reject_both', 'Reject both']].map(([value, label]) => <button key={value} className={outcome === value ? 'active' : ''} onClick={() => setOutcome(value)}>{label}</button>)}</div><div className="dw-reason-list">{reasonTags.map(tag => <label key={tag}><input type="checkbox" checked={tags.includes(tag)} onChange={e => setTags(current => e.target.checked ? [...current, tag] : current.filter(x => x !== tag))} />{pretty(tag)}</label>)}</div><button className="dw-primary" disabled={!a || !b || aId === bId || !compatible(a.short, b.short)} onClick={() => void compare()}>Save preference</button></div>
    </>}
  </section>
}
