import { useEffect, useState } from 'react'
import { api } from '../api'
import type { ReviewItem, ReviewQueueResponse } from '../types'
import { duration } from './VideoIntelligenceLibrary'
import './VideoIntelligenceReview.css'
import TeachIdeogen from './TeachIdeogen'

export const reviewLabel = (value: string) => ({ unreviewed: 'Unreviewed', needs_fix: 'Needs fix', approved: 'Approved', rejected: 'Rejected', known_generation: 'Known generation', verified: 'Verified alignment', partial: 'Partial alignment', uncertain: 'Uncertain mapping', unavailable: 'Mapping unavailable' }[value] || value.replaceAll('_', ' '))
const storageKey = 'ideogen-review-view-v1'
function savedView() {
  try { return JSON.parse(sessionStorage.getItem(storageKey) || '{}') }
  catch { return {} }
}

export default function VideoIntelligenceReview({ onOpen,observations=false }: { onOpen: (item: ReviewItem) => void; observations?:boolean }) {
  const [initial] = useState(savedView)
  const [status, setStatus] = useState(initial.status || 'attention')
  const [origin, setOrigin] = useState(initial.origin || '')
  const [alignment, setAlignment] = useState(initial.alignment || '')
  const [visibility, setVisibility] = useState(initial.visibility || 'active')
  const [result, setResult] = useState<ReviewQueueResponse | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [retry, setRetry] = useState(0)
  const [limit, setLimit] = useState(30)
  const query = new URLSearchParams({ status, visibility, ...(origin ? { origin } : {}), ...(alignment ? { alignment } : {}) }).toString()
  useEffect(() => {
    if (observations) return
    let active = true
    setLoading(true); setError(''); setLimit(30)
    api.videoIntelligenceReviews(query).then(value => {
      if (!active) return
      setResult(value)
      requestAnimationFrame(() => document.querySelector('.new-main')?.scrollTo({ top: initial.scroll || 0 }))
    }).catch(() => { if (active) setError('Review queue could not load. Retry to read the current records.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [query, retry, observations])
  const open = (item: ReviewItem) => {
    try { sessionStorage.setItem(storageKey, JSON.stringify({ status, origin, alignment, visibility, scroll: document.querySelector('.new-main')?.scrollTop || 0 })) } catch { /* Storage may be disabled; navigation still works. */ }
    onOpen(item)
  }
  const modes = <nav className="vi-review-modes" aria-label="Review type"><a className="pc-button" aria-current={!observations?'page':undefined} href="#video-intelligence/review">Short approvals</a><a className="pc-button" aria-current={observations?'page':undefined} href="#video-intelligence/review?mode=observations">Teach IDEOGEN</a></nav>
  if (observations) return <section className="vi-review">{modes}<TeachIdeogen /></section>
  return <section className="vi-review" aria-labelledby="vi-review-title">
    <header><div><p className="pc-eyebrow">Video Intelligence / Review</p><h1 className="pc-page-title" id="vi-review-title">Review queue</h1><p className="pc-body">Inspect a short, then record your judgment.</p></div>{result && <p className="pc-meta">{result.status_counts.unreviewed} unreviewed · {result.status_counts.needs_fix} need fixing</p>}</header>
    {modes}
    <p className="pc-body">Learning a reference style? Open <a href="#video-intelligence/review?mode=observations">Teach IDEOGEN</a> to confirm how professional videos were edited.</p>
    <div className="vi-review-filters">
      <label>Status<select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}><option value="attention">Needs attention</option><option value="unreviewed">Unreviewed</option><option value="needs_fix">Needs fix</option><option value="approved">Approved</option><option value="rejected">Rejected</option><option value="all">All reviews</option></select></label>
      <label>Origin<select aria-label="Origin" value={origin} onChange={e => setOrigin(e.target.value)}><option value="">All origins</option>{['human', 'opus', 'vizard', 'submagic', 'ideogen', 'unknown'].map(value => <option value={value} key={value}>{value === 'ideogen' ? 'IDEOGEN' : reviewLabel(value)}</option>)}</select></label>
      <label>Mapping<select aria-label="Mapping" value={alignment} onChange={e => setAlignment(e.target.value)}><option value="">All mappings</option>{['verified', 'known_generation', 'partial', 'uncertain', 'unavailable'].map(value => <option key={value} value={value}>{reviewLabel(value)}</option>)}</select></label>
      <label className="vi-review-archive"><input aria-label="Include archived sources" type="checkbox" checked={visibility === 'all'} onChange={e => setVisibility(e.target.checked ? 'all' : 'active')} />Include archived sources</label>
    </div>
    {error ? (
      <div
        role="alert"
        style={{
          padding: '36px 24px',
          margin: '20px 0',
          background: 'linear-gradient(180deg, #151515, #0d0d0d)',
          border: '1px solid #282828',
          borderRadius: '20px',
          boxShadow: 'inset 0 1px 0 rgba(255, 255, 255, 0.06), inset 0 -1px 0 rgba(0, 0, 0, 0.4), 0 8px 24px rgba(0, 0, 0, 0.24)',
          textAlign: 'center',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          gap: '12px'
        }}
      >
        <span style={{ fontSize: '28px' }}>◈</span>
        <h3 style={{ fontSize: '18px', fontWeight: 700, color: '#EDEDED', margin: 0 }}>Review queue could not load</h3>
        <p style={{ fontSize: '14px', color: '#8E8E93', maxWidth: '440px', lineHeight: 1.5, margin: 0 }}>
          {error}
        </p>
        <button
          className="pc-button--primary"
          onClick={() => setRetry(n => n + 1)}
          style={{
            marginTop: '6px',
            height: '44px',
            padding: '0 24px',
            borderRadius: '9999px',
            background: '#FFFFFF',
            color: '#000000',
            fontWeight: 700,
            fontSize: '13.5px',
            border: '1px solid #E4E4E7',
            borderBottom: '2px solid #A1A1AA',
            cursor: 'pointer'
          }}
        >
          Retry queue
        </button>
      </div>
    ) : loading ? <p role="status">Loading reviews…</p> : result && <>
      <p className="pc-meta" role="status">{result.count} shorts{status === 'attention' ? ' needing attention' : ' in this view'} · Needs fix appears first</p>
      <div className="vi-review-list">{result.items.slice(0, limit).map(item => <article key={item.short_id} className="vi-review-row">
        <div className="vi-review-preview"><span>Preview unavailable</span>{item.thumbnail_url ? <img src={item.thumbnail_url} alt="" loading="lazy" onError={e => { e.currentTarget.hidden = true }} /> : null}</div>
        <div className="vi-review-info"><h2 className="pc-card-title">{item.display_title}</h2><p>{/^(source_identity_|[a-f0-9]{32,}$)/.test(item.source_title) ? 'Untitled source' : item.source_title}</p><p className="pc-meta">{item.origin === 'ideogen' ? 'IDEOGEN' : reviewLabel(item.origin)} · {reviewLabel(item.short_type)} · {duration(item.duration_s)}{item.platform ? ` · ${item.platform}` : ''}</p>
          <div className="vi-review-states"><span className={`vi-verdict is-${item.current_status}`}>{reviewLabel(item.current_status)}</span><span>{reviewLabel(item.alignment_state)}</span>{item.review_count > 0 && <span>{item.review_count} recorded judgments</span>}</div>
          <p className="pc-meta">{item.correction_required ? 'Correction needed. This judgment does not change the short.' : 'Review applies to this exact short; earlier judgments remain.'}</p>
          {!item.media_url && <p className="pc-meta">Short media unavailable</p>}<p className="pc-meta">Short evidence: {Object.values(item.evidence_availability).every(value => value === 'available') ? 'Available' : Object.values(item.evidence_availability).some(value => value === 'available') ? 'Partial' : 'Unknown'} · {Object.values(item.evidence_availability).filter(value => value === 'available').length} of 5 categories resolved</p>
          {!item.can_review && <p className="pc-meta">{item.review_block_reason}</p>}
        </div>
        <button className="pc-button" disabled={!item.source_identity} onClick={() => open(item)}>{item.can_review ? 'Review short' : 'Inspect short'}</button>
      </article>)}</div>
      {!result.items.length && <div className="vi-review-empty"><h2 className="pc-section-title">{status === 'attention' ? 'Nothing needs attention' : 'No shorts match these filters'}</h2><p className="pc-body">Approved and rejected shorts remain available in All reviews.</p></div>}
      {result.items.length > limit && <button className="pc-button" onClick={() => setLimit(n => n + 30)}>Show more shorts</button>}
    </>}
  </section>
}
