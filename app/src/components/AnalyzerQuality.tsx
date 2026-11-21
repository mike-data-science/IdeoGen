import { useEffect, useRef, useState } from 'react'
import { MediaPoster } from './CollectionMedia'
import { label, timecode } from './collectionWorkspace'
import type { CollectionItem } from './collectionWorkspace'
export type AnalyzerQuality = {
  as_of: string; checked_references: number; unchecked_references: number; total_references: number
  source_catalog: { total: number; indexed: number; downloaded: number }
  outcomes: Record<string, number>; funnel: { id: string; count: number }[]
  coverage: Record<string, { counts: Record<string, number>; recorded_items: number; eligible_items: number; recorded_percent: number | null }>
  learning: Record<string, number | null>; bottlenecks: { count: number; label: string }[]
}
type Diagnostic = CollectionItem & { diagnostic: string; checked: boolean; verdict?: string; transcript_ready: boolean }
type Explanation = Diagnostic & { source: { title?: string; item_id: string } | null; asr_retrieval?: { method: string; windows: { start_ms: number; end_ms: number; text_score: number; ordered_phrase_score: number }[] } | null; reason: string; measurements: Record<string, number | null>; measurement_basis: Record<string, string>; missed_exact_gates: { metric: string; value: number | null; required: number }[]; coverage: Record<string, { state: string; basis: string }>; calibration_status: string | null; calibration_note?: string; limitations: string[] }
const stages: Record<string, string> = { references: 'References', transcript: 'Transcript ready', candidates: 'Candidates retrieved', aligned: 'Fine alignment attempted', probable: 'Probable', exact: 'Verified exact' }
const outcomes = ['EXACT', 'PROBABLE', 'AMBIGUOUS', 'NO_MATCH', 'WAITING_FOR_SOURCE', 'INSUFFICIENT_TRANSCRIPT', 'INSUFFICIENT_AUDIO', 'ALIGNMENT_FAILED', 'OTHER']
const outcomeLabel = (s: string) => s === 'OTHER' ? 'Other / not checked' : label(s)
const strength = (n: number | null) => n == null ? 'Unknown' : n >= .8 ? 'Strong' : n >= .5 ? 'Moderate' : n > 0 ? 'Weak' : 'No support'
const percent = (n: number | null) => n == null ? 'Unknown' : `${Math.round(n * 1000) / 10}%`
export function LearningReadiness({ data }: { data?: AnalyzerQuality }) {
  if (!data) return null
  const names: Record<string, string> = { presentation_reference: 'Presentation references', motion_reference: 'Motion references', broll_reference: 'B-roll references', verified_pairs: 'Verified source/edit pairs', human_reviewed: 'Human-reviewed references', performance_snapshots: 'Performance snapshots' }
  return <section className="viq-learning" aria-label="Ready for learning"><h3>Ready for learning</h3><div>{Object.entries(names).map(([key, name]) => <p key={key}><strong>{data.learning[key] ?? 'Unknown'}</strong><span>{name}</span></p>)}</div><small>Eligibility uses recorded trust rules. A downloaded or analyzed reference is not automatically approved.{(data.learning.eligibility_unknown ?? 0) > 0 && ` ${data.learning.eligibility_unknown} references have no eligibility projection yet.`}</small></section>
}
export function QualityOverview({ data }: { data?: AnalyzerQuality }) {
  if (!data) return null
  return <section className="viq-overview" aria-label="Analyzer coverage"><header><div><h2>Analysis coverage</h2><p>Recorded evidence · unknown stays unknown</p></div><span>{data.source_catalog.indexed} / {data.source_catalog.total} sources indexed</span></header>
    <div className="viq-coverage">{Object.entries(data.coverage).map(([name, value]) => <div key={name}><div><strong>{name}</strong><span>{value.recorded_percent == null ? 'Unknown' : `${value.recorded_percent}%`}</span></div>{value.recorded_percent == null ? <div className="viq-unknown" aria-label={`${name} coverage unknown`} /> : <progress value={value.recorded_items} max={Math.max(1, value.eligible_items)} aria-label={`${name} recorded evidence`} />}<small>{value.recorded_items} / {value.eligible_items} recorded · {value.counts.UNKNOWN} unknown · {value.counts.PARTIAL} partial</small></div>)}</div>
    <p className="viq-note">Percentages count videos with complete or partial evidence—not accuracy or a quality score. Partial observations do not establish absence of events.</p>
    <div className="viq-blockers"><h3>Biggest blockers</h3><ol>{data.bottlenecks.slice(0, 3).map(b => <li key={b.label}><strong>{b.count}</strong> {b.label}</li>)}</ol></div><LearningReadiness data={data} />
  </section>
}
export default function MatchDiagnostics({ cid, data, onInspect }: { cid: string; data?: AnalyzerQuality; onInspect: (item: CollectionItem) => void }) {
  const [stage, setStage] = useState('references'), [outcome, setOutcome] = useState(''), [offset, setOffset] = useState(0), [attempt, setAttempt] = useState(0)
  const [page, setPage] = useState<{ items: Diagnostic[]; total: number } | null>(null), [detail, setDetail] = useState<Explanation | null>(null), [error, setError] = useState(''), [loadingDetail, setLoadingDetail] = useState(false)
  const dialog = useRef<HTMLDialogElement>(null), pages = useRef(new Map<string, { items: Diagnostic[]; total: number }>()), details = useRef(new Map<string, Explanation>())
  const opener = useRef<HTMLElement | null>(null), [selected, setSelected] = useState<string | null>(null)
  const query = new URLSearchParams({ stage, offset: String(offset), limit: '12', ...(outcome ? { diagnostic: outcome } : {}) }).toString()
  useEffect(() => {
    let live = true; const key = cid + '?' + query; setError(''); setPage(null)
    const cached = pages.current.get(key); if (cached) { setPage(cached); return }
    fetch(`/api/video-intelligence/collections/${cid}/quality/references?${query}`).then(async r => { if (!r.ok) throw Error('Match diagnostics unavailable'); return r.json() }).then(value => { pages.current.set(key, value); if (live) setPage(value) }).catch(e => { if (live) setError(String(e)) })
    return () => { live = false }
  }, [cid, query, attempt])
  useEffect(() => {
    if (!selected) { dialog.current?.close(); return }
    let live = true; setError(''); setDetail(null); setLoadingDetail(true); dialog.current?.showModal()
    const cacheKey = cid + '/' + selected; const cached = details.current.get(cacheKey)
    if (cached) { setDetail(cached); setLoadingDetail(false); return }
    fetch(`/api/video-intelligence/collections/${cid}/quality/references/${encodeURIComponent(selected)}`).then(async r => { if (!r.ok) throw Error('Match explanation unavailable'); return r.json() }).then(value => { details.current.set(cacheKey, value); if (live) setDetail(value) }).catch(e => { if (live) setError(String(e)) }).finally(() => { if (live) setLoadingDetail(false) })
    return () => { live = false }
  }, [cid, selected])
  const close = () => { setSelected(null); requestAnimationFrame(() => opener.current?.focus()) }
  return <section className="viq-matches" aria-label="Match diagnostics">
    <header><div><h2>From reference to verified source</h2><p>{data?.checked_references ?? 'Unknown'} checked · {data?.unchecked_references ?? 'Unknown'} not checked · {data?.source_catalog.indexed ?? 'Unknown'} sources indexed</p></div><button className="pc-button" onClick={() => { pages.current.clear(); details.current.clear(); setAttempt(n => n + 1) }}>Refresh list</button></header>
    <div className="viq-funnel" aria-label="Match funnel">{data?.funnel.map(s => <button key={s.id} className={stage === s.id ? 'is-selected' : ''} aria-pressed={stage === s.id} onClick={() => { setStage(s.id); setOutcome(''); setOffset(0) }}><strong>{s.count}</strong><span>{stages[s.id]}</span></button>)}</div>
    <p className="viq-note">Fine alignment means attempted alignment. Probable and verified are separate outcomes.</p>
    <div className="viq-outcomes"><label>Outcome<select value={outcome} onChange={e => { setOutcome(e.target.value); setOffset(0) }}><option value="">All outcomes</option>{outcomes.map(s => <option key={s} value={s}>{outcomeLabel(s)} · {data?.outcomes[s] ?? 'Unknown'}</option>)}</select></label><span>{page?.total ?? '…'} references · list is a snapshot; refresh for live changes</span></div>
    {error && <p role="alert">{error}</p>}
    {!page ? <p role="status">Loading match diagnostics…</p> : !page.items.length ? <p className="viq-empty">No references in this stage. Unknown and unchecked items are not promoted to verified pairs.</p> : <div className="viq-reference-list">{page.items.map(r => <button className="viq-reference" key={r.item_id} onClick={event => { opener.current = event.currentTarget; setSelected(r.item_id) }}><MediaPoster item={r} compact /><span><strong>{r.title || 'Untitled reference'}</strong><small>{r.checked ? 'Matching checked' : 'Not checked'} · {r.transcript_ready ? 'Transcript recorded' : 'Transcript not ready'}</small></span><span className={'viq-state state-' + r.diagnostic}>{outcomeLabel(r.diagnostic)}</span></button>)}</div>}
    {page && page.total > 12 && <nav className="viq-pagination" aria-label="Diagnostic pages"><button className="pc-button" disabled={!offset} onClick={() => setOffset(n => Math.max(0, n - 12))}>Previous</button><span>{offset + 1}–{Math.min(offset + 12, page.total)} / {page.total}</span><button className="pc-button" disabled={offset + 12 >= page.total} onClick={() => setOffset(n => n + 12)}>Next</button></nav>}
    <dialog ref={dialog} className="viq-dialog" aria-labelledby="viq-detail-title" onCancel={close} onClose={() => setSelected(null)}><header><h2 id="viq-detail-title">Why this match?</h2><button className="pc-button" onClick={close}>Close</button></header>{loadingDetail ? <p role="status">Reading recorded match evidence…</p> : detail ? <>
      <div className="viq-detail-media"><MediaPoster item={detail} compact /><div><h3>{detail.title}</h3><span className="viq-state">{outcomeLabel(detail.diagnostic)}</span><p>Top source: <strong>{detail.source?.title || 'No source candidate retained'}</strong></p></div></div>
      {detail.asr_retrieval && <section aria-label="ASR retrieval"><h3>Transcript match · ASR first</h3>{detail.asr_retrieval.windows.length ? <p>Top source window: {timecode(detail.asr_retrieval.windows[0].start_ms / 1000)}–{timecode(detail.asr_retrieval.windows[0].end_ms / 1000)}{detail.asr_retrieval.windows.length > 1 && ` · ${detail.asr_retrieval.windows.length} source passages`}</p> : <p>No credible transcript window retrieved.</p>}</section>}
      <dl className="viq-signals">{[['text', 'Text similarity'], ['word', 'Word alignment'], ['audio', 'Audio alignment'], ['visual', 'Visual corroboration']].map(([key, name]) => <div key={key}><dt>{name}<small>{detail.measurement_basis[key]}</small></dt><dd>{strength(detail.measurements[key])}</dd></div>)}</dl>
      <p>{detail.reason}</p>{!!detail.missed_exact_gates.length && <div className="viq-gates"><h3>Exact gates not met</h3><p>{detail.missed_exact_gates.map(g => label(g.metric)).join(', ')}. Exact requires independent word and audio support.</p></div>}
      <details><summary>Analyzer coverage</summary><div className="viq-detail-coverage">{Object.entries(detail.coverage).map(([name, value]) => <p key={name}><strong>{name}</strong><span>{label(value.state)}</span></p>)}</div></details>
      <button className="pc-button" onClick={() => { close(); onInspect(detail) }}>Open video evidence</button>
      <details className="vic-technical"><summary>Technical details</summary><dl>{Object.entries(detail.measurements).map(([key,value]) => <div key={key}><dt>{label(key)}</dt><dd>{percent(value)}</dd></div>)}</dl>{detail.asr_retrieval?.windows.map((w,i) => <p key={i}>{timecode(w.start_ms / 1000)}–{timecode(w.end_ms / 1000)} · text {percent(w.text_score)} · ordered phrase {percent(w.ordered_phrase_score)}</p>)}{detail.calibration_status && <p>{detail.calibration_status} · {detail.calibration_note}</p>}{detail.limitations.map(s => <p key={s}>{s}</p>)}<p>Reference: {detail.item_id} · Recorded verdict: {detail.verdict || 'Not checked'}</p></details>
    </> : <p role="alert">{error || 'No explanation available'}</p>}</dialog>
  </section>
}
