import { useEffect, useState } from 'react'
import { label, record, timecode, type Evidence } from './collectionWorkspace'
import './ObservationReview.css'
import ReferenceStylePreview, { type ReferenceStyleBlueprint } from './ReferenceStylePreview'
export const calibrationRoot = '/api/video-intelligence/learning/calibration'
export async function calibrationRequest(path: string, body?: unknown) {
  const response = await fetch(calibrationRoot + path, body === undefined ? undefined : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!response.ok) throw new Error(response.status === 404 ? 'This reference is not in the frozen review set.' : 'Review evidence could not load or save. Reload and check the frozen prediction.')
  return response.json()
}
type Observation = { observation_id: string; modality: string; prediction: Evidence; prediction_sha256: string; prediction_confidence: number | null; label: string; review?: Evidence | null }
type ReviewDetail = { baseline: { baseline_id: string; reference_id: string; title: string; duration_ms: number }; observations: Observation[]; style_blueprint?: ReferenceStyleBlueprint }
const modalities = ['Motion', 'B-roll', 'Caption/Text', 'Music', 'SFX', 'Layout', 'Source/Edit operations']
const causes = ['scene-boundary confusion', 'camera motion vs editorial motion', 'OCR duplication', 'caption/headline confusion', 'visual mismatch mistaken for B-roll', 'audio transient misclassified', 'music/speech overlap', 'layout false positive', 'source alignment uncertainty', 'other']
const predictionFields: Record<string, string[]> = { Motion: ['type', 'target', 'motion_origin'], 'B-roll': ['mode', 'origin', 'semantic_type', 'status'], 'Caption/Text': ['role', 'zone', 'line_count', 'word_count', 'behavior', 'active_word_highlighting'], Music: ['speech_overlap_ratio', 'music_only', 'tempo_bpm'], SFX: ['type', 'subtype', 'source_change'], Layout: ['layout', 'dominant_face_count', 'subject_count'], 'Source/Edit operations': ['type', 'verification_state', 'source_change'] }
export default function ObservationReview({ referenceId, onSeek, seekTime, requestedModality, mediaAspectRatio }: { referenceId: string; onSeek: (seconds: number) => void; seekTime?: number | null; requestedModality?: string; mediaAspectRatio?: number }) {
  const [data, setData] = useState<ReviewDetail | null>(null), [error, setError] = useState(''), [attempt, setAttempt] = useState(0)
  const [modality, setModality] = useState('Motion'), [selectedId, setSelectedId] = useState(''), [page, setPage] = useState(0)
  const [reviewer, setReviewer] = useState(() => localStorage.getItem('ideogen-reviewer-name') || '')
  const [pending, setPending] = useState(''), [corrected, setCorrected] = useState(''), [start, setStart] = useState(''), [end, setEnd] = useState(''), [notes, setNotes] = useState(''), [cause, setCause] = useState('other'), [saving, setSaving] = useState(false), [message, setMessage] = useState('')
  useEffect(() => { let live = true; setData(null); setError(''); calibrationRequest('/references/' + encodeURIComponent(referenceId)).then(value => { if (live) setData(value) }).catch(e => { if (live) setError(e.message) }); return () => { live = false } }, [referenceId, attempt])
  useEffect(() => { if (requestedModality && modalities.includes(requestedModality)) { setModality(requestedModality); setPage(0) } }, [requestedModality])
  const rows = data?.observations.filter(r => r.modality === modality) || [], selected = rows.find(r => r.observation_id === selectedId) || rows[0]
  useEffect(() => { setPending(''); setNotes(''); setMessage(''); setCause('other'); if (selected) { setCorrected(selected.label); setStart(String(Number(selected.prediction.start_ms) / 1000)); setEnd(String(Number(selected.prediction.end_ms) / 1000)) } }, [selected?.observation_id, referenceId])
  useEffect(() => {
    if (seekTime == null || !data) return
    const eligible = data.observations.filter(r => r.modality === modality)
    const closest = eligible.reduce<Observation | undefined>((best, r) => !best || Math.abs(Number(r.prediction.start_ms) / 1000 - seekTime) < Math.abs(Number(best.prediction.start_ms) / 1000 - seekTime) ? r : best, undefined)
    if (closest) setSelectedId(closest.observation_id)
  }, [seekTime, modality, data?.baseline.baseline_id])
  const save = async (verdict: string) => {
    if (!data || !selected || saving) return
    setSaving(true); setError(''); setMessage('')
    try {
      const corrections = ['INCORRECT', 'PARTIAL'].includes(verdict)
      const changedTime = corrections && (Number(start) * 1000 !== selected.prediction.start_ms || Number(end) * 1000 !== selected.prediction.end_ms)
      const review = await calibrationRequest('/references/' + encodeURIComponent(referenceId) + '/reviews', { baseline_id: data.baseline.baseline_id, observation_id: selected.observation_id, prediction_sha256: selected.prediction_sha256, human_verdict: verdict, reviewer: reviewer.trim(), notes,
        corrected_label: corrections && corrected !== selected.label ? corrected : null,
        corrected_start_ms: changedTime ? Math.round(Number(start) * 1000) : null, corrected_end_ms: changedTime ? Math.round(Number(end) * 1000) : null,
        false_positive_cause: verdict === 'INCORRECT' ? cause : null })
      localStorage.setItem('ideogen-reviewer-name', reviewer.trim())
      setData(previous => previous ? { ...previous, style_blueprint: undefined, observations: previous.observations.map(r => r.observation_id === selected.observation_id ? { ...r, review } : r) } : previous)
      setPending(''); setMessage('Judgment saved. Earlier reviews and Analyzer output are preserved.')
      try { setData(await calibrationRequest('/references/' + encodeURIComponent(referenceId))) }
      catch { setError('Judgment saved. Reload to update the reference style preview.') }
    } catch (e) { setError(e instanceof Error ? e.message : 'Review could not save.') } finally { setSaving(false) }
  }
  return <section className="cal-review" aria-label="Observation review">
    <h3>Review frozen observations</h3><p className="pc-meta">Observation judgments do not approve the whole reference. Partial corrections remain separate from confirmed learning evidence.</p>
    {error && <p role="alert">{error} <button className="pc-button" onClick={() => setAttempt(n => n + 1)}>Reload review</button></p>}
    {!data ? !error && <p role="status">Loading frozen predictions…</p> : <>
      {data.style_blueprint && <ReferenceStylePreview blueprint={data.style_blueprint} onSeek={onSeek} mediaAspectRatio={mediaAspectRatio} />}
      <label>Modality <select aria-label="Modality" value={modality} onChange={e => { setModality(e.target.value); setSelectedId(''); setPage(0) }}>{modalities.map(m => <option key={m}>{m}</option>)}</select></label>
      <p className="pc-meta">{rows.filter(r => r.review).length} / {rows.length} reviewed predictions</p>
      <div className="cal-observation-list" aria-label="Review predictions">{rows.slice(page * 20, page * 20 + 20).map(r => <button key={r.observation_id} className="cal-observation" aria-pressed={r.observation_id === selected?.observation_id} onClick={() => { setSelectedId(r.observation_id); onSeek(Number(r.prediction.start_ms) / 1000) }}><span>{timecode(Number(r.prediction.start_ms) / 1000)} · {label(r.label)}</span><small>{r.review ? label(String(r.review.human_verdict)) : 'Unreviewed'}</small></button>)}</div>
      {rows.length > 20 && <div className="vic-pagination"><button disabled={!page} onClick={() => setPage(n => n - 1)}>Previous</button><span>{page + 1} / {Math.ceil(rows.length / 20)}</span><button disabled={(page + 1) * 20 >= rows.length} onClick={() => setPage(n => n + 1)}>Next</button></div>}
      {selected ? <div className="cal-review-form"><strong>{label(selected.label)}</strong><button className="vic-text-link" onClick={() => onSeek(Number(selected.prediction.start_ms) / 1000)}>{timecode(Number(selected.prediction.start_ms) / 1000)} – {timecode(Number(selected.prediction.end_ms) / 1000)} · Seek video</button><p>{selected.prediction_confidence == null ? 'Confidence unknown' : `${Math.round(selected.prediction_confidence * 100)}% detector confidence · not human certainty`}</p>
        {typeof selected.prediction.text === 'string' && <p>{selected.prediction.text}</p>}
        <dl className="vic-dna-summary">{(predictionFields[modality] || []).map(field => <div key={field}><dt>{label(field)}</dt><dd>{selected.prediction[field] == null ? 'Unknown' : typeof selected.prediction[field] === 'boolean' ? selected.prediction[field] ? 'Yes' : 'No' : String(selected.prediction[field])}</dd></div>)}</dl>
        {selected.prediction.source_span != null && <p>Source: {timecode(Number(record(selected.prediction.source_span).start_ms) / 1000)} – {timecode(Number(record(selected.prediction.source_span).end_ms) / 1000)}. Verify omissions against the paired source; final-only playback cannot establish them.</p>}
        <details><summary>Supporting evidence</summary><ul>{(Array.isArray(selected.prediction.evidence_refs) ? selected.prediction.evidence_refs : []).slice(0, 6).map((r, i) => <li key={i}>{typeof r === 'string' ? r : String(record(r).kind || 'Recorded artifact')}</li>)}</ul></details>
        <label>Reviewer name <input maxLength={120} value={reviewer} onChange={e => setReviewer(e.target.value)} autoComplete="name" /></label>
        <label>Notes <textarea maxLength={2000} value={notes} onChange={e => setNotes(e.target.value)} /></label>
        <div className="cal-review-actions">{[['CORRECT', '✓ Correct'], ['PARTIAL', '~ Partial'], ['INCORRECT', '✕ Wrong'], ['UNVERIFIABLE', '? Cannot verify']].map(([verdict, text]) => <button className="pc-button" key={verdict} disabled={saving || !reviewer.trim()} onClick={() => ['PARTIAL', 'INCORRECT'].includes(verdict) ? setPending(verdict) : void save(verdict)}>{text}</button>)}</div>
        {pending && <fieldset><legend>{label(pending)} · optional correction</legend><label>Corrected type <input maxLength={120} value={corrected} onChange={e => setCorrected(e.target.value)} /></label><div className="cal-time-fields"><label>Start seconds <input type="number" min="0" max={data.baseline.duration_ms / 1000} step="0.001" value={start} onChange={e => setStart(e.target.value)} /></label><label>End seconds <input type="number" min="0" max={data.baseline.duration_ms / 1000} step="0.001" value={end} onChange={e => setEnd(e.target.value)} /></label></div>{pending === 'INCORRECT' && <label>Cause <select value={cause} onChange={e => setCause(e.target.value)}>{causes.map(c => <option key={c}>{c}</option>)}</select></label>}<button className="pc-button primary" disabled={saving || !reviewer.trim() || start === '' || end === '' || Number(end) < Number(start)} onClick={() => void save(pending)}>Save judgment</button><button className="pc-button" onClick={() => setPending('')}>Cancel</button></fieldset>}
        {selected.review && <p className="pc-meta">Latest: {label(String(selected.review.human_verdict))} · {String(selected.review.reviewer)} · {String(selected.review.reviewed_at)}</p>}
        {message && <p role="status">{message}</p>}
      </div> : <p>No frozen predictions in this modality. Unknown is not absence.</p>}
    </>}
  </section>
}
