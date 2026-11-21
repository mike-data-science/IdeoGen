import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { ReviewDetailItem, ReviewStatus } from '../types'
import { dataset } from './dataset/client'
import { reviewLabel } from './VideoIntelligenceReview'

export default function VideoIntelligenceShortReview({ shortId, active, onReviewSaved }: { shortId: string; active: boolean; onReviewSaved?: () => void }) {
  const [item, setItem] = useState<ReviewDetailItem | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [verdict, setVerdict] = useState<Exclude<ReviewStatus, 'unreviewed'> | ''>('')
  const [tags, setTags] = useState<string[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState('')
  const [historyLimit, setHistoryLimit] = useState(10)
  const inFlight = useRef(false)
  useEffect(() => {
    let live = true
    setError('')
    api.videoIntelligenceReview(shortId).then(value => { if (live) setItem(value) })
      .catch(() => { if (live) setError('Review history could not load. Retry before saving a judgment.') })
    return () => { live = false }
  }, [shortId, retry])
  const save = async () => {
    if (!verdict || !item?.can_review || inFlight.current || error) return
    inFlight.current = true; setSaving(true); setNotice('')
    try {
      await dataset.review({ short_id: shortId, status: verdict, reason_tags: tags,
        issues: categories.map(category => ({ category })), note: note.trim() || null })
      setItem(previous => previous ? { ...previous, current_status: verdict, correction_required: verdict === 'needs_fix' } : previous)
      setNotice(verdict === 'needs_fix' ? 'Review saved. Correction needed; the short remains unchanged.' : `Review saved: ${reviewLabel(verdict)}. It leaves the attention queue; history remains available.`)
      setVerdict(''); setTags([]); setCategories([]); setNote(''); setRetry(n => n + 1); onReviewSaved?.()
    } catch { setError('Save could not be confirmed. Reload history before retrying to avoid appending twice.'); setItem(null) }
    finally { inFlight.current = false; setSaving(false) }
  }
  return <div hidden={!active} id={active ? 'vi-short-panel' : undefined} role="tabpanel" aria-labelledby="vi-short-tab-Review" className="vi-short-evidence-body vi-review-form">
    <h3>Human review</h3>{notice && <p role="status">{notice}</p>}
    {error ? <p role="alert">{error} <button className="pc-button" onClick={() => setRetry(n => n + 1)}>Reload review history</button></p> : !item ? <p role="status">Loading review history…</p> : <>
      <p><span className={`vi-verdict is-${item.current_status}`}>{reviewLabel(item.current_status)}</span> <span className="pc-meta">{item.review_count} recorded judgments</span></p>
      {item.correction_required && <p className="pc-body">Correction needed. An editor handoff is not available here yet.</p>}
      {!item.can_review && <p className="pc-body">{item.review_block_reason}. Existing judgments remain readable.</p>}
      <form onSubmit={event => { event.preventDefault(); void save() }}>
        <label>Judgment<select aria-label="Judgment" value={verdict} disabled={saving || !item.can_review} onChange={e => setVerdict(e.target.value as typeof verdict)}><option value="">Choose a judgment</option><option value="approved">Approved</option><option value="needs_fix">Needs fix</option><option value="rejected">Rejected</option></select></label>
        <details><summary>Reasons and issues (optional)</summary><label>Reason tags<select aria-label="Reason tags" multiple size={5} value={tags} disabled={saving || !item.can_review} onChange={e => setTags(Array.from(e.target.selectedOptions, option => option.value))}>{item.review_options.reason_tags.map(tag => <option value={tag} key={tag}>{reviewLabel(tag)}</option>)}</select></label><fieldset disabled={saving || !item.can_review}><legend>Issues requiring attention</legend>{item.review_options.issues.map(category => <label key={category}><input type="checkbox" checked={categories.includes(category)} onChange={e => setCategories(previous => e.target.checked ? [...previous, category] : previous.filter(value => value !== category))} />{reviewLabel(category)}</label>)}</fieldset></details>
        <label>Note (optional)<textarea aria-label="Note (optional)" value={note} disabled={saving || !item.can_review} onChange={e => setNote(e.target.value)} rows={3} /></label>
        <button className="pc-button pc-button--primary" disabled={saving || !item.can_review || !verdict}>{saving ? 'Saving review…' : 'Save review'}</button>
        <p className="pc-meta">Adds a new judgment. Earlier reviews, media and source mappings remain unchanged.</p>
      </form>
      <details><summary>Review history ({item.review_count})</summary><ol className="vi-review-history">{item.history.slice(-historyLimit).reverse().map((entry, index) => <li key={entry.label_id || `${entry.example_id}:${entry.position}`}><strong>{reviewLabel(entry.label.status)}</strong><small>{entry.label.created_at || 'Date not recorded'} · {entry.storage === 'embedded' ? 'Imported example judgment' : 'Appended judgment'}</small>{entry.label.reason_tags.length > 0 && <p>{entry.label.reason_tags.map(reviewLabel).join(' · ')}</p>}{entry.label.note && <p>{entry.label.note}</p>}{entry.label.issues.length > 0 && <details><summary>Recorded issues ({entry.label.issues.length})</summary><pre>{JSON.stringify(entry.label.issues, null, 2)}</pre></details>}<details><summary>Record location{index === 0 && entry.label_id === item.current_review?.label_id && entry.example_id === item.current_review?.example_id && entry.position === item.current_review?.position ? ' · current' : ''}</summary><p className="pc-meta">{entry.label_id || `${entry.example_id} / human_labels[${entry.position}]`}</p></details></li>)}</ol>{!item.review_count && <p className="pc-meta">No human judgments recorded.</p>}{item.review_count > historyLimit && <button className="pc-button" onClick={() => setHistoryLimit(n => n + 10)}>Show earlier reviews</button>}</details>
    </>}
  </div>
}
