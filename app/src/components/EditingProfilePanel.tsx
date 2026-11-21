import { useEffect, useRef, useState } from 'react'
import ObservationReview, { calibrationRequest, calibrationRoot } from './ObservationReview'
import { label, record, records, type Evidence } from './collectionWorkspace'

type Queue = { reference_id: string; population: string; title: string; prediction_counts: Record<string, number> }
type Calibration = { profiles: Evidence[]; queue: Queue[]; precision: { modalities: Record<string, Evidence>; history_record_count: number }; cross_reference_patterns: Evidence }
export default function EditingProfilePanel({reviewOnly=false}:{reviewOnly?:boolean}) {
  const [data, setData] = useState<Calibration | null>(null), [error, setError] = useState(''), [attempt, setAttempt] = useState(0), [referenceId, setReferenceId] = useState('')
  const video = useRef<HTMLVideoElement>(null)
  const [mediaAspectRatio, setMediaAspectRatio] = useState<number>()
  useEffect(() => setMediaAspectRatio(undefined), [referenceId])
  useEffect(() => { let live = true; setError(''); calibrationRequest('').then(r => { if (live) {setData(r);if(reviewOnly)setReferenceId(previous=>previous||r.queue.find((q:Queue)=>q.population==='DoubleCoverage')?.reference_id||r.queue[0]?.reference_id||'')} }).catch(e => { if (live) setError(e.message) }); return () => { live = false } }, [attempt,reviewOnly])
  const prof = data?.profiles.find(r => r.population === 'DoubleCoverage'), selected = data?.queue.find(r => r.reference_id === referenceId)
  const link = (ref: string) => { setReferenceId(ref); requestAnimationFrame(() => document.getElementById('cal-review-workspace')?.scrollIntoView({ behavior: 'auto', block: 'start' })) }
  return <section className="cal-learning" aria-label="Editing profile">
    <header><p className="pc-eyebrow">{reviewOnly?'Frozen reference queue':'Validated learning evidence'}</p><h2>{reviewOnly?'Reference style review':'Double Coverage editing profile'}</h2><button className="pc-button" onClick={() => setAttempt(n => n + 1)}>Refresh reviews</button></header>
    {error ? <p role="alert">{error}</p> : !data ? <p role="status">Loading calibration evidence…</p> : <>
      <div className="cal-learning-stats"><p><strong>{String(prof?.references_reviewed ?? 0)}</strong>References reviewed</p><p><strong>{String(prof?.validated_observations ?? 0)}</strong>Validated observations</p><p><strong>{data.queue.length}</strong>Frozen references ready</p></div>
      {reviewOnly?<p>Start with Layout and Caption/Text. Watch the selected moment, enter your reviewer name, then mark Correct, Partial, Wrong or Cannot verify.</p>:<><p>{prof?.status === 'VALIDATED_PATTERNS' ? 'Patterns below are limited to reviewed support in this sample.' : 'Insufficient reviewed evidence for repeatable editing preferences. Unreviewed predictions do not become learning rules.'}</p>
      <div className="cal-patterns">{['HOOK', 'PACING', 'CAPTIONS', 'MOTION', 'BROLL', 'LAYOUT', 'AUDIO', 'SOURCE_EDIT'].map(section => {
        const rules = records(record(prof?.sections)[section])
        return <section key={section}><h3>{label(section)}</h3>{!rules.length ? <p className="pc-meta">Insufficient evidence</p> : <ul>{rules.map((rule, i) => <li key={i}><strong>{label(String(rule.value))}</strong><p className="pc-meta">{label(String(rule.classification))} · {String(rule.support_count)} / {String(rule.sample_count)} supported · {String(rule.contradiction_count)} contradicted</p>{Array.isArray(rule.reference_ids) && rule.reference_ids.map(ref => <a key={String(ref)} href={'#cal-review-' + encodeURIComponent(String(ref))} onClick={e => { e.preventDefault(); link(String(ref)) }}>{data.queue.find(q => q.reference_id === ref)?.title || 'Reference'}</a>)}</li>)}</ul>}</section>
      })}</div>
      <details><summary>Detector precision · human labels only</summary><p>Strict precision = correct / (correct + partial + wrong). Unverifiable labels are excluded. Recall is unavailable.</p><dl className="vic-dna-summary">{Object.entries(data.precision.modalities).map(([mod, value]) => <div key={mod}><dt>{mod}</dt><dd>{value.precision == null ? 'Not measured' : `${Math.round(Number(value.precision) * 100)}% precision`} · {String(value.reviewed_predictions)} reviewed</dd></div>)}</dl></details>
      <details><summary>Cross-reference patterns · separate editing populations</summary><p>Anton, Boxer, Lacy and Double Coverage remain distinct. No universal profile is inferred.</p>{records(record(data.cross_reference_patterns).patterns).map((p, i) => <p key={i}>{label(String(p.field))} · {String(p.value)} · {label(String(p.classification))}</p>)}</details>
      </>}
      <label className="cal-queue-label">Review queue <select aria-label="Frozen reference" value={referenceId} onChange={e => setReferenceId(e.target.value)}><option value="">Choose a reference to review</option>{data.queue.map(row => <option key={row.reference_id} value={row.reference_id}>{row.population} · {row.title}</option>)}</select></label>
      {selected && <section id="cal-review-workspace" className="cal-review-workspace" aria-label="Frozen reference workspace"><div><h3>{selected.title}</h3><video key={referenceId} ref={video} controls playsInline preload="metadata" src={calibrationRoot + '/references/' + encodeURIComponent(referenceId) + '/media'} aria-label="Frozen reference video" onLoadedMetadata={event => setMediaAspectRatio(event.currentTarget.videoWidth / event.currentTarget.videoHeight)} /><p className="pc-meta">Original cached media · frozen Analyzer predictions</p></div><ObservationReview key={referenceId} referenceId={referenceId} requestedModality={reviewOnly?'Layout':undefined} mediaAspectRatio={mediaAspectRatio} onSeek={seconds => { if (video.current) video.current.currentTime = seconds }} /></section>}
    </>}
  </section>
}
