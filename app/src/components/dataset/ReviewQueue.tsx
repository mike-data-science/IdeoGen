import { useEffect, useMemo, useState } from 'react'
import { dataset } from './client'
import type { Short } from './types'
import { metric, pretty, reasonTags, time } from './types'

type Filter = 'pending' | 'needs_fix' | 'high_confidence' | 'all'
export default function ReviewQueue({ onOpen, onSaved }: { onOpen: (short: Short) => void; onSaved: () => void }) {
  const [rows, setRows] = useState<Short[]>([])
  const [filter, setFilter] = useState<Filter>('pending')
  const [selected, setSelected] = useState<string | null>(null)
  const [verdict, setVerdict] = useState('approved')
  const [reason, setReason] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const reload = () => dataset.reviewQueue().then(result => setRows(result.shorts)).catch(cause => setError(String(cause)))
  useEffect(() => { void reload() }, [])
  const visible = useMemo(() => rows.filter(s => filter === 'all' ? true :
    filter === 'pending' ? s.review_status === 'unreviewed' :
    filter === 'needs_fix' ? s.review_status === 'needs_fix' :
    s.review_status === 'unreviewed' && (s.alignment_confidence || 0) >= .75), [rows, filter])
  const save = async (shortId: string, status = verdict, quick = status === 'approved' && selected !== shortId) => {
    setError(''); setNotice('')
    try {
      await dataset.review({ short_id: shortId, status, reason_tags: !quick && reason ? [reason] : [], note: quick ? null : note.trim() || null })
      setSelected(null); setReason(''); setNote(''); setNotice(`Review saved for ${rows.find(s => s.short_id === shortId)?.display_title || 'short'}.`)
      await reload(); onSaved()
    } catch (cause) { setError(String(cause)) }
  }
  return <section><div className="dw-page-head"><div><small>HUMAN LABELS</small><h1>Review queue</h1><p>Fast, append-only review of the source evidence and edited shorts.</p></div><span className="dw-pill">{rows.filter(s => s.review_status === 'unreviewed').length} pending</span></div>
    {error && <div className="dw-error">{error}</div>}{notice && <div className="dw-success">{notice}</div>}
    <div className="dw-subnav">{([['pending', 'Pending'], ['needs_fix', 'Needs fix'], ['high_confidence', 'High-confidence unreviewed'], ['all', 'All']] as const).map(([key, label]) => <button key={key} className={filter === key ? 'active' : ''} onClick={() => setFilter(key)}>{label}</button>)}</div>
    <div className="dw-review-list">{visible.map(short => <div className="dw-review-row" key={short.short_id}><button className="dw-review-main" onClick={() => onOpen(short)}>{short.thumbnail_url ? <img src={short.thumbnail_url} loading="lazy" alt="Short thumbnail" /> : <div className="dw-review-placeholder">No local frame</div>}<span><b>{short.display_title || short.short_id}</b><small>{pretty(short.origin_detail || short.origin)} · {time(short.duration_s)} · {pretty(short.alignment_status)} alignment · {short.alignment_confidence == null ? 'confidence unknown' : `${Math.round(short.alignment_confidence * 100)}% confidence`}</small><small>Views {metric(short.performance?.views)} · {pretty(short.review_status)}</small></span></button><div className="dw-review-actions"><button onClick={() => void save(short.short_id, 'approved')}>Approve</button><button onClick={() => { setSelected(short.short_id); setVerdict('needs_fix') }}>Needs fix</button><button onClick={() => { setSelected(short.short_id); setVerdict('rejected') }}>Reject</button></div>{selected === short.short_id && <div className="dw-review-extra"><label>Verdict<select value={verdict} onChange={e => setVerdict(e.target.value)}><option value="approved">Approved</option><option value="needs_fix">Needs fix</option><option value="rejected">Rejected</option></select></label><label>Reason<select value={reason} onChange={e => setReason(e.target.value)}><option value="">No tag</option>{reasonTags.map(tag => <option value={tag} key={tag}>{pretty(tag)}</option>)}</select></label><label>Note<input value={note} onChange={e => setNote(e.target.value)} placeholder="Optional observation" /></label><button className="dw-primary" onClick={() => void save(short.short_id)}>Append review</button></div>}</div>)}{!visible.length && <p className="dw-empty">{filter === 'pending' ? 'Nothing awaiting review. New analyzed shorts will appear here.' : 'No shorts match this review filter.'}</p>}</div>
  </section>
}
