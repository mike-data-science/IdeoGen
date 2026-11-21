import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { CompareChoice, CompareProjection, LibraryItem } from '../types'
import { dataset } from './dataset/client'
import { displayTitle, duration } from './VideoIntelligenceLibrary'
import { ReferenceShortFacts } from './VideoIntelligenceReferenceShort'
import { reviewLabel } from './VideoIntelligenceReview'
import { sourceTimeLabel } from './sourceTimeline'
import { intelligenceHash } from './videoIntelligenceRoute'
import './VideoIntelligenceCompare.css'

const choices: [CompareChoice, string][] = [['A>B', 'A better'], ['B>A', 'B better'], ['tie', 'Tie'], ['reject_both', 'Reject both']]
const labelChoice = (value: CompareChoice) => choices.find(([id]) => id === value)?.[1] || value
const sections = [['story_dna', 'Opening / story'], ['edit_dna', 'Edit structure'], ['visual_dna', 'Visual treatment'], ['caption_dna', 'Captions'], ['audio_dna', 'Audio']] as const

export default function VideoIntelligenceCompare({ identityId, a = '', b = '', onSelect, onPreferenceSaved }: { identityId: string; a?: string; b?: string; onPreferenceSaved?: () => void; onSelect: (a: string, b: string) => void }) {
  const [data, setData] = useState<CompareProjection | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [loading, setLoading] = useState(true)
  const [failedMedia, setFailedMedia] = useState<string[]>([])
  const [search, setSearch] = useState('')
  const [choice, setChoice] = useState<CompareChoice | ''>('')
  const [tags, setTags] = useState<string[]>([])
  const [notice, setNotice] = useState('')
  const [saving, setSaving] = useState(false)
  const [uncertainSave, setUncertainSave] = useState(false)
  const cache = useRef(new Map<string, CompareProjection>())
  const inFlight = useRef(false)
  const pairKey = a && b ? new URLSearchParams({ a, b }).toString() : ''
  useEffect(() => {
    let live = true
    setError(''); setLoading(true)
    const cached = cache.current.get(pairKey)
    const request = cached ? Promise.resolve(cached) : api.libraryCompare(identityId, a && b ? a : undefined, a && b ? b : undefined)
    request.then(value => { cache.current.set(pairKey, value); if (live) { setData(value); setLoading(false) } })
      .catch(error => {
        if (!live) return
        let detail = ''
        try { detail = JSON.parse(error.message).detail || '' } catch { /* A network failure has no structured detail. */ }
        setError(detail.startsWith('Cannot compare these edits in this mode') || detail === 'Choose two different shorts' ? detail : 'Comparison could not load. Retry to read cached evidence.')
        setLoading(false)
      })
    return () => { live = false }
  }, [identityId, pairKey, retry])
  useEffect(() => { setChoice(''); setTags([]); setNotice(''); setUncertainSave(false) }, [a, b])
  const reload = () => { cache.current.delete(pairKey); setRetry(value => value + 1); setUncertainSave(false) }
  const save = async () => {
    if (!choice || !data?.pair?.can_save || loading || error || uncertainSave || inFlight.current) return
    inFlight.current = true; setSaving(true)
    try {
      await dataset.preference({ short_a_id: a, short_b_id: b, outcome: choice, reason_tags: tags })
      onPreferenceSaved?.(); setNotice('Preference appended. Earlier decisions remain unchanged.'); setChoice(''); reload()
    } catch { setNotice('Save could not be confirmed. Reload history before deciding whether to retry.'); setUncertainSave(true) }
    finally { inFlight.current = false; setSaving(false) }
  }
  const pair = !loading && !error && a && b ? data?.pair : null
  const selected = (id: string) => data?.candidates.find(row => row.short_id === id)
  return <section className="vi-compare" aria-labelledby="vi-compare-title">
    <div className="vi-source-section-head"><div><h2 id="vi-compare-title">Compare edits</h2><p className="pc-meta">Same source. Evidence informs your judgment; it does not choose a winner.</p></div></div>
    {error && <p role="alert">{error} <button className="pc-button" onClick={reload}>Retry comparison</button></p>}
    {loading && <p role="status">Loading comparison…</p>}
    {data && <>
      {data.candidates.length < 2 && <p>{data.candidates.length ? 'Add another short from this source to compare.' : 'No reference shorts are linked to this source.'}</p>}
      {data.candidates.length > 6 && <label className="vi-compare-search">Find a short<input type="search" aria-label="Find a short" value={search} onChange={event => setSearch(event.target.value)} /></label>}
      {data.candidates.length >= 2 && <div className="vi-compare-viewers">{(['A', 'B'] as const).map(side => {
        const value = side === 'A' ? a : b, short = selected(value)
        const candidates = data.candidates.filter(row => row.short_id === value || row.display_title.toLowerCase().includes(search.toLowerCase()))
        return <article key={side}><label>Short {side}<select aria-label={`Short ${side}`} disabled={saving} value={value} onChange={event => onSelect(side === 'A' ? event.target.value : a, side === 'B' ? event.target.value : b)}><option value="">Choose a short</option>{value && !selected(value) && <option value={value}>Short not linked to this source</option>}{candidates.map(row => <option key={row.short_id} value={row.short_id} disabled={row.short_id === (side === 'A' ? b : a)}>{row.display_title}</option>)}</select></label>
          <div className="vi-compare-video">{short?.media_url && !failedMedia.includes(short.short_id) ? <video key={short.short_id} aria-label={`Short ${side} player`} controls preload="metadata" poster={short.thumbnail_url || undefined} src={short.media_url} onError={() => setFailedMedia(previous => previous.includes(short.short_id) ? previous : [...previous, short.short_id])} /> : <p>{short ? 'Media unavailable' : 'Choose a short to preview'}</p>}</div>
          {short && <><h3>{short.display_title}</h3><p className="pc-meta">{reviewLabel(short.origin)} · {reviewLabel(short.short_type)} · {duration(short.duration_s)} · {reviewLabel(short.current_status)}</p><p className="pc-meta">Visual: {short.evidence_availability.visual === 'available' ? 'Recorded' : 'Unknown'} · Captions: {short.evidence_availability.caption === 'available' ? 'Recorded' : 'Unknown'} · Audio: {short.evidence_availability.audio === 'available' ? 'Recorded' : 'Unknown'} · Performance: {short.performance_available ? 'Recorded' : 'Not recorded'}</p><ReferenceShortFacts short={short} />{short.retained_source_spans.length > 0 && <details><summary>Retained source ranges</summary><ul>{short.retained_source_spans.map((span, index) => <li key={index}>{sourceTimeLabel(span.source_start_s)}–{sourceTimeLabel(span.source_end_s)}{span.short_start_s != null && span.short_end_s != null ? ` · Short ${sourceTimeLabel(span.short_start_s)}–${sourceTimeLabel(span.short_end_s)}` : ''}</li>)}</ul></details>}<a className="pc-button" href={intelligenceHash('short', identityId, short.short_id)}>Inspect short</a></>}
        </article>
      })}</div>}
      {pair && <>
        <section className="vi-compare-observed"><h3>Observed evidence</h3><p className="pc-meta">Story: {pair.story_compatibility === 'unknown' ? 'Unknown — equivalence has not been established.' : pair.story_compatibility === 'different' ? 'Different known stories. Inspect only; saving is blocked.' : 'Same recorded story.'}</p>
          {sections.map(([key, label]) => <details key={key}><summary>{label}</summary><div className="vi-compare-evidence">{([pair.a, pair.b]).map((side, index) => <div key={side.short_id}><strong>{index ? 'B' : 'A'}</strong>{side.evidence[key] != null ? <pre>{JSON.stringify(side.evidence[key], null, 2)}</pre> : <p className="pc-meta">Unknown / not recorded</p>}</div>)}</div></details>)}
          <details><summary>Performance context</summary><p className="pc-meta">Raw measurements, not proof that one edit is better.</p><div className="vi-compare-evidence">{[pair.a, pair.b].map((side, index) => <div key={side.short_id}><strong>{index ? 'B' : 'A'}</strong>{side.performance.length ? <pre>{JSON.stringify(side.performance, null, 2)}</pre> : <p className="pc-meta">No performance records available.</p>}</div>)}</div></details>
        </section>
        <section className="vi-compare-judgment"><h3>Which edit do you prefer?</h3>{!pair.can_save && <p role="status">{pair.save_block_reason}. Inspection remains available.</p>}<div className="vi-compare-choices">{choices.filter(([id]) => data.options.outcomes.includes(id)).map(([id, label]) => <button className="pc-button" key={id} aria-pressed={choice === id} disabled={!pair.can_save || saving || uncertainSave} onClick={() => { setChoice(id); setNotice('') }}>{label}</button>)}<button className="pc-button" disabled={saving} onClick={() => { setChoice(''); setTags([]); setNotice('Cannot compare: no preference was recorded.') }}>Cannot compare</button></div>
          <details><summary>Why? Optional reasons</summary><div className="vi-compare-reasons">{data.options.reason_tags.map(tag => <label key={tag}><input type="checkbox" disabled={saving} checked={tags.includes(tag)} onChange={event => setTags(previous => event.target.checked ? [...previous, tag] : previous.filter(value => value !== tag))} />{reviewLabel(tag)}</label>)}</div></details>
          <button className="pc-button pc-button--primary" disabled={!choice || !pair.can_save || saving || uncertainSave} onClick={() => void save()}>{saving ? 'Saving…' : 'Save preference'}</button>{uncertainSave && <button className="pc-button" onClick={reload}>Reload preference history</button>}{notice && <p role="status">{notice}</p>}
        </section>
        <details className="vi-compare-history"><summary>Preference history ({pair.preference_count}){pair.latest_preference ? ` · Latest: ${labelChoice(pair.latest_preference.display_outcome)}` : ''}</summary>{!pair.preference_count && <p className="pc-meta">No previous decisions for this pair.</p>}<ol>{pair.history.slice().reverse().map(record => <li key={record.preference_id}><strong>{labelChoice(record.display_outcome)}</strong><p className="pc-meta">{record.created_at || 'Date not recorded'} · {record.reason_tags.map(reviewLabel).join(' · ')}</p><details><summary>Provenance</summary><pre>{JSON.stringify(record.provenance, null, 2)}</pre></details></li>)}</ol></details>
      </>}
    </>}
  </section>
}

export function CompareSourceChooser() {
  const [items, setItems] = useState<LibraryItem[] | null>(null)
  const [error, setError] = useState(false)
  useEffect(() => { let live = true; api.videoIntelligenceLibrary('all').then(result => { if (live) setItems(result.items.filter(item => item.short_count >= 2)) }).catch(() => { if (live) setError(true) }); return () => { live = false } }, [])
  return <section className="vi-workspace"><h1 className="pc-page-title">Compare edits</h1><p>Choose a source to compare its shorts.</p>{error ? <p role="alert">Sources could not load. <a href={intelligenceHash('library')}>Open Library</a></p> : !items ? <p role="status">Loading sources…</p> : <ul>{items.map(item => <li key={item.identity_id}><a href={intelligenceHash('compare', item.identity_id)}>{displayTitle(item)} · {item.short_count} shorts</a></li>)}</ul>}{items?.length === 0 && <p>No sources with multiple shorts are available yet.</p>}</section>
}
