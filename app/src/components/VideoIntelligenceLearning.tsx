import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { LearningProjection, LearningRecord, LearningSection, LibraryItem, ReferenceIntakeStatus } from '../types'
import { duration, safeWebUrl } from './VideoIntelligenceLibrary'
import { reviewLabel } from './VideoIntelligenceReview'
import { intelligenceHash } from './videoIntelligenceRoute'
import VideoIntelligenceAddSource from './VideoIntelligenceAddSource'
import VideoIntelligenceReferenceIntake from './VideoIntelligenceReferenceIntake'
import BackupPanel from './BackupPanel'
import EditingProfilePanel from './EditingProfilePanel'
import './VideoIntelligenceLearning.css'

const counts = [['sources', 'Learning sources'], ['reference_shorts', 'Reference shorts'], ['training_examples', 'Training examples'], ['reviews', 'Human reviews'], ['preferences', 'Preference pairs'], ['performance', 'Performance records']] as const
const name = (value: string | undefined) => value ? value.replaceAll('_', ' ') : 'Unknown'
const humanTitle = (value?: string) => !value || /^(source_identity_|source_[a-f0-9]+$|[a-f0-9]{64}$)/.test(value) ? 'Untitled source video' : value
function Facts({ values }: { values: Record<string, unknown> }) {
  return <dl className="vi-learning-facts">{Object.entries(values).filter(([, value]) => value == null || typeof value !== 'object').map(([key, value]) => <div key={key}><dt>{name(key)}</dt><dd>{value == null ? 'Unknown' : typeof value === 'boolean' ? value ? 'Yes' : 'No' : String(value)}</dd></div>)}</dl>
}
function ShortLinks({ identity, short }: { identity: string | null; short?: string }) {
  if (!identity || !short) return <span className="pc-meta">Source context unresolved</span>
  const href = intelligenceHash('short', identity, short)
  const open = (review = false) => { const back = window.location.hash; window.location.hash = href; window.history.replaceState({ viShortReturn: back, viReviewFocus: review }, '', href) }
  return <div className="vi-learning-actions"><a className="pc-button" href={href} onClick={event => { if (!event.ctrlKey && !event.metaKey) { event.preventDefault(); open() } }}>Open Short Detail</a><a className="pc-button" href={href} onClick={event => { if (!event.ctrlKey && !event.metaKey) { event.preventDefault(); open(true) } }}>Review</a><a className="pc-button" href={intelligenceHash('compare', identity, undefined, { a: short })}>Compare</a></div>
}

export default function VideoIntelligenceLearning({ identity = null, source, onChanged, revision = 0, intakeId }: { intakeId?: string; identity?: string | null; source?: LibraryItem; onChanged?: () => void; revision?: number }) {
  const [section, setSection] = useState<LearningSection>(intakeId ? 'intakes' : identity ? 'shorts' : 'overview')
  const [offset, setOffset] = useState(0), [attempt, setAttempt] = useState(0)
  const [cache, setCache] = useState<Record<string, LearningProjection>>({})
  const [healthOpen, setHealthOpen] = useState(() => !identity && new URLSearchParams(window.location.hash.split('?')[1] || '').get('panel') === 'backups')
  const [error, setError] = useState('')
  const [savedDraft, setSavedDraft] = useState<LearningRecord | null>(null)
  const [pendingDraft, setPendingDraft] = useState(identity ? new URLSearchParams(window.location.hash.split('?')[1] || '').get('intake') : null)
  const [modal, setModal] = useState(false), [batchId, setBatchId] = useState<string | null>(null)
  const [intake, setIntake] = useState<ReferenceIntakeStatus | null>(null), [intakeError, setIntakeError] = useState('')
  const [intakeAttempt, setIntakeAttempt] = useState(0)
  const resumeInFlight = useRef(false)
  const [resuming, setResuming] = useState(false)
  const [intakeLimit, setIntakeLimit] = useState(20)
  const onChangedRef = useRef(onChanged); onChangedRef.current = onChanged
  const lastRevision = useRef(revision)
  useEffect(() => { if (lastRevision.current !== revision) { lastRevision.current = revision; setCache({}); setAttempt(n => n + 1) } }, [revision])
  const key = `${section}:${offset}`
  const value = cache[key]
  const latest = value || Object.values(cache)[0]
  useEffect(() => {
    if (healthOpen || cache[key]) return
    let live = true
    setError('')
    api.learning(identity, section, offset, intakeId).then(response => { if (live) setCache(previous => ({ ...previous, [key]: response })) })
      .catch(() => { if (live) setError('Learning records could not load. Existing evidence remains unchanged.') })
    return () => { live = false }
  }, [identity, section, offset, attempt, intakeId, healthOpen])
  useEffect(() => {
    const sync = () => setHealthOpen(!identity && new URLSearchParams(window.location.hash.split('?')[1] || '').get('panel') === 'backups')
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [identity])
  useEffect(() => {
    if (!identity || !batchId) return
    let live = true, timer: number | undefined
    const poll = async () => {
      try {
        const result = await api.referenceIntake(identity, batchId)
        if (!live) return
        setIntake(result); setIntakeError('')
        if (result.phase === 'running') timer = window.setTimeout(() => void poll(), 1500)
        else { setCache({}); setAttempt(n => n + 1); onChangedRef.current?.() }
      } catch { if (live) setIntakeError('Intake status could not load. Reload status before retrying.') }
    }
    void poll()
    return () => { live = false; window.clearTimeout(timer) }
  }, [identity, batchId, intakeAttempt])
  const reload = () => { setCache({}); setAttempt(n => n + 1) }
  const choose = (next: LearningSection) => { setSection(next); setOffset(0); setHealthOpen(false); if (!identity) window.location.hash = intelligenceHash('learning') }
  const sections: [LearningSection, string][] = identity ? [['shorts', 'References'], ['examples', 'Examples'], ['reviews', 'Human feedback'], ['preferences', 'Preferences'], ['performance', 'Performance'], ['intakes', 'Intakes']] : [['overview', 'Overview'], ['sources', 'Sources'], ['reviews', 'Feedback']]
  const Heading = identity ? 'h2' : 'h1'
  const reviewAction = (row: LearningRecord) => <ShortLinks identity={identity || row.source_identity || null} short={row.short_id} />
  return <section className="vi-learning" aria-labelledby="vi-learning-title">
    <header className="vi-learning-header"><div>{!identity && <p className="pc-eyebrow">Video Intelligence / Learning</p>}<Heading id="vi-learning-title" className="pc-page-title">{intakeId ? 'Saved reference intake' : identity ? 'Source learning' : 'Learning from real edits'}</Heading><p className="pc-body">Evidence, human judgment and platform performance remain distinct. No training is triggered here.</p></div>{identity && <button className="pc-button pc-button--primary" disabled={!source?.local_available} onClick={() => setModal(true)}>Add reference shorts</button>}</header>
    {identity && !source?.local_available && <p className="pc-meta">Download the source before adding reference shorts.</p>}
    {!intakeId && latest && <><dl className="vi-learning-counts">{counts.map(([field, label]) => <div key={field}><dt>{label}</dt><dd>{latest.counts[field]}</dd></div>)}</dl><p className="vi-learning-attention"><a href="#video-intelligence/review">{latest.counts.needs_review} unreviewed · {latest.counts.needs_fix} need correction</a><span>{latest.counts.missing_performance} shorts without performance records</span></p></>}
    {intakeId ? <a className="pc-button" href="#video-intelligence/learning">Back to Learning</a> : <nav className="vi-learning-tabs" aria-label="Learning sections">{sections.map(([field, label]) => <button className="pc-button" aria-current={!healthOpen && section === field ? 'page' : undefined} key={field} onClick={() => choose(field)}>{label}</button>)}{!identity && <button className="pc-button" aria-current={healthOpen ? 'page' : undefined} onClick={() => { setHealthOpen(true); window.location.hash = '#video-intelligence/learning?panel=backups' }}>Backups</button>}</nav>}
    {identity && pendingDraft && <section className="vi-learning-intake"><h2>Continue saved reference intake</h2><p>Attach the saved reference list to this source and build evidence. Existing source identities will not be merged.</p><button className="pc-button" disabled={resuming || !source?.local_available} onClick={async () => { if (resumeInFlight.current) return; resumeInFlight.current = true; setResuming(true); try { const result = await api.attachReferenceIntake(identity, pendingDraft); setBatchId(result.batch_id); setIntake(result); setPendingDraft(null); window.history.replaceState(window.history.state, '', intelligenceHash('learning', identity)) } catch { setIntakeError('Saved intake could not attach. Check that its source URL or recorded media matches this source.') } finally { resumeInFlight.current = false; setResuming(false) } }}>Attach & build evidence</button></section>}
    {intake && <section className="vi-learning-intake" aria-label="Reference intake progress"><h2>Reference intake · {name(intake.phase)}</h2><ul>{Object.entries(intake.shorts).slice(0, intakeLimit).map(([id, row]) => <li key={id}><span>{row.title || 'Reference short'}</span><strong>{row.status === 'existing' ? 'Existing reference' : row.status === 'possible_match' ? 'Possible existing reference — not merged' : name(row.status)}</strong>{row.message && <small>{row.message}</small>}</li>)}</ul>{Object.keys(intake.shorts).length > intakeLimit && <button className="pc-button" onClick={() => setIntakeLimit(n => n + 20)}>Show more intake results</button>}{intake.message && <p>{intake.message}</p>}{['failed', 'partial', 'interrupted'].includes(intake.phase) && <button className="pc-button" disabled={resuming} onClick={async () => { if (identity && batchId && !resumeInFlight.current) { resumeInFlight.current = true; setResuming(true); try { await api.resumeReferenceIntake(identity, batchId); setIntakeAttempt(n => n + 1) } catch { setIntakeError('Intake could not resume. Check source media and status.') } finally { resumeInFlight.current = false; setResuming(false) } } }}>Resume intake</button>}</section>}
    {intakeError && <p role="alert">{intakeError} {batchId && <button className="pc-button" onClick={() => setIntakeAttempt(n => n + 1)}>Reload intake status</button>}</p>}
    {!identity && !healthOpen && section === 'overview' && <EditingProfilePanel />}
    {healthOpen ? <BackupPanel /> : error ? <p role="alert">{error} <button className="pc-button" onClick={reload}>Reload learning</button></p> : !value ? <p role="status">Loading learning records…</p> : section === 'overview' ? <section className="vi-learning-overview"><h2>Human feedback</h2><Facts values={Object.fromEntries(Object.entries(value.review_status_counts).map(([state, total]) => [reviewLabel(state), total]))} /><p>Sources organize evidence from references, examples and feedback. Reviews do not automatically become training examples.</p><button className="pc-button" onClick={() => choose('sources')}>Browse learning sources</button><a className="pc-button" href="#video-intelligence/review">Open Review queue</a><a className="pc-button" href="#video-intelligence/compare">Open Compare</a><div className="vi-learning-actions">{(['examples', 'preferences', 'performance'] as LearningSection[]).map(field => <button key={field} className="pc-button" onClick={() => choose(field)}>Browse {name(field)}</button>)}</div><details><summary>Saved source groups and intake drafts</summary><p>{value.counts.source_groups} stored source groups, including saved intake drafts.</p><button className="pc-button" onClick={() => choose('intakes')}>Inspect intake drafts</button></details></section> : <>
      <h2>{sections.find(([id]) => id === section)?.[1] || ({ examples: 'Training examples', preferences: 'Preferences', performance: 'Platform performance', intakes: 'Saved intake drafts' } as Partial<Record<LearningSection, string>>)[section]} <span className="pc-meta">{value.total} records</span></h2>
      {!value.items.length && <p className="pc-body">{section === 'performance' ? 'No performance records. Missing metrics are unknown, not zero.' : `No ${section === 'shorts' ? 'reference shorts' : section} recorded in this scope.`}</p>}
      <ul className="vi-learning-records">{value.items.map((row, index) => <li key={row.short_id && section === 'shorts' ? row.short_id : section === 'reviews' ? `review:${index}` : row.example_id || row.preference_id || row.performance_id || row.batch_id || row.label_id || `${row.source_id}:${index}`}>
        {section === 'sources' ? <><div className="vi-learning-source-image">{row.thumbnail_url && <img src={row.thumbnail_url} alt="" loading="lazy" onError={event => { event.currentTarget.hidden = true }} />}<span>Source preview unavailable</span></div><div><h3>{humanTitle(row.title)}</h3><p>{duration(row.duration_s ?? null)} · {row.short_count} shorts · {row.example_count} examples · {row.review_count} judgments{row.visibility === 'archived' ? ' · Archived' : ''}</p>{row.identity_id ? <a className="pc-button" href={intelligenceHash('learning', row.identity_id)}>Open source learning</a> : <p className="pc-meta">Source identity unresolved; no probable match is used.</p>}</div></> : section === 'shorts' ? <><div className="vi-learning-short-image">{row.thumbnail_url && <img src={row.thumbnail_url} alt="" loading="lazy" onError={event => { event.currentTarget.hidden = true }} />}<span>Preview unavailable</span></div><div><h3>{row.display_title || 'Reference short'}</h3><p>{name(row.origin)} · {name(row.platform || undefined)} · {duration(row.duration_s ?? null)}</p><p>{reviewLabel(row.current_status || 'unreviewed')} · {name(row.alignment_state)} mapping · {row.example_count} examples · Performance {row.performance_available ? 'recorded' : 'not recorded'}</p>{row.current_review?.label.note && <p>{row.current_review.label.note}</p>}{row.correction_required && <p>Correction needed. A repair request is explicit; this judgment does not edit media.</p>}{reviewAction(row)}</div></> : section === 'examples' ? <div><h3>{row.title || 'Reference example'}</h3><p>{name(row.alignment_state)} mapping · Human review: {reviewLabel(row.review_status || 'unknown')}</p><Facts values={row.evidence || {}} />{reviewAction(row)}<details><summary>Technical example and provenance</summary><p>{row.example_id}</p><Facts values={{ source: row.source_id, created: row.created_at, ...row.provenance }} /></details></div> : section === 'reviews' ? <div><h3>{row.title || 'Reference short'} · {reviewLabel(row.label?.status || 'unknown')}</h3><p className="pc-meta">{row.label?.created_at || 'Date unknown'}{row.current ? ' · Current judgment' : ' · Earlier judgment'}</p><p>{row.label?.reason_tags.map(reviewLabel).join(' · ')}</p>{row.label?.note && <p>{row.label.note}</p>}{row.label?.issues.length ? <details><summary>Recorded issues ({row.label.issues.length})</summary>{row.label.issues.map((issue, n) => <Facts key={n} values={issue} />)}</details> : null}{reviewAction(row)}<details><summary>Record location</summary><p>{row.label_id || `Embedded in ${row.example_id}`}</p></details></div> : section === 'preferences' ? <div><h3>{row.title_a} / {row.title_b}</h3><p>Human preference: <strong>{row.outcome}</strong>{row.current ? ' · Latest for this pair' : ' · Earlier preference'}</p><p>{row.reason_tags?.map(reviewLabel).join(' · ')}</p><p className="pc-meta">{row.created_at || 'Date unknown'}</p>{(identity || row.source_identity) && <a className="pc-button" href={intelligenceHash('compare', identity || row.source_identity || null, undefined, { a: row.short_a_id, b: row.short_b_id })}>Open Compare</a>}<details><summary>Recorded provenance</summary><p>{row.preference_id}</p><Facts values={row.provenance || {}} /></details></div> : section === 'performance' ? <div><h3>{row.title || 'Reference short'} · Platform performance</h3><p className="pc-meta">{name(row.platform || undefined)} · Collected {row.collected_at || 'Unknown'} · Uploaded {row.uploaded_at || 'Unknown'}</p><Facts values={Object.fromEntries(['views', 'likes', 'comments', 'shares', 'saves', 'followers_at_post', 'avg_watch_time_s', 'completion_rate'].map(field => [field, row[field as keyof LearningRecord]]))} /><p className="pc-meta">Raw platform context; more views do not establish a better edit.</p>{reviewAction(row)}</div> : <div><h3>{humanTitle(row.title)}</h3><p>{row.short_count} reference entries · {name(row.status)}</p>{row.identity_id ? <><a className="pc-button" href={intelligenceHash('learning', row.identity_id)}>Open source learning</a>{identity && <button className="pc-button" onClick={() => { setBatchId(row.batch_id!); setIntakeAttempt(n => n + 1) }}>Inspect intake status</button>}</> : <><p className="pc-meta">Saved draft has no verified Library source yet. Add/download its source before explicitly attaching the saved references.</p><button className="pc-button" onClick={() => setSavedDraft(row)}>Continue saved intake</button></>}{safeWebUrl(row.source_url || null) && <a className="pc-button" href={safeWebUrl(row.source_url || null)!} target="_blank" rel="noreferrer">Open original source</a>}<details><summary>Technical intake metadata</summary><Facts values={{ batch: row.batch_id, source: row.source_id, created: row.created_at }} /></details></div>}
      </li>)}</ul>{value.total > value.limit && <nav className="vi-learning-pages" aria-label="Learning record pages"><button className="pc-button" disabled={offset === 0} onClick={() => setOffset(n => Math.max(0, n - value.limit))}>Previous</button><span>Page {Math.floor(offset / value.limit) + 1} of {Math.ceil(value.total / value.limit)}</span><button className="pc-button" disabled={offset + value.limit >= value.total} onClick={() => setOffset(n => n + value.limit)}>Next</button></nav>}
    </>}
    {savedDraft && <VideoIntelligenceAddSource key={savedDraft.batch_id} open initialUrl={safeWebUrl(savedDraft.source_url || null) || ''} initialTitle={savedDraft.title} onClose={() => setSavedDraft(null)} onAdded={id => { window.location.hash = `${intelligenceHash('learning', id)}?intake=${encodeURIComponent(savedDraft.batch_id!)}`; setSavedDraft(null) }} onOpenExisting={id => { window.location.hash = `${intelligenceHash('learning', id)}?intake=${encodeURIComponent(savedDraft.batch_id!)}`; setSavedDraft(null) }} />}
    {identity && modal && <VideoIntelligenceReferenceIntake identity={identity} onClose={() => setModal(false)} onStarted={result => { setBatchId(result.batch_id); setIntake(result); setIntakeAttempt(n => n + 1); setModal(false) }} />}
  </section>
}
