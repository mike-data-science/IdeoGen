import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import type { RepairLineageProjection, RepairRequestInfo } from '../types'
import { intelligenceHash } from './videoIntelligenceRoute'

const label = (value: string) => value.replaceAll('_', ' ')
export default function VideoIntelligenceRepairLineage({ identity, shortId, reviewVersion }: { identity: string; shortId: string; reviewVersion: number }) {
  const [data, setData] = useState<RepairLineageProjection | null>(null)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [form, setForm] = useState(false)
  const [dimensions, setDimensions] = useState<string[]>([])
  const [tags, setTags] = useState<string[]>([])
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState('')
  const requestId = useRef('')
  const inFlight = useRef(false)
  useEffect(() => {
    let live = true
    setError('')
    api.libraryRepairLineage(identity, shortId).then(result => { if (live) setData(result) })
      .catch(() => { if (live) { setData(null); setError('Version history unavailable. No lineage can be established.'); } })
    return () => { live = false }
  }, [identity, shortId, reviewVersion, retry])
  const start = () => { requestId.current = `repair_${crypto.randomUUID()}`; setDimensions([]); setTags([]); setNote(''); setNotice(''); setForm(true) }
  const save = async () => {
    if (!data?.triggering_review_id || !dimensions.length || inFlight.current || (dimensions.includes('other') && !note.trim())) return
    inFlight.current = true; setSaving(true); setNotice('')
    try {
      await api.libraryCreateRepair(identity, shortId, { repair_request_id: requestId.current, triggering_review_id: data.triggering_review_id,
        requested_changes: dimensions.map(dimension => ({ dimension })), reason_tags: tags, note: note.trim() || null })
      setForm(false); setNotice('Repair requested. The original short is unchanged; no correction has been generated.'); setRetry(n => n + 1)
    } catch { setNotice('Request could not be confirmed. Retry with this form to check the same request; it will not append twice.'); }
    finally { inFlight.current = false; setSaving(false) }
  }
  const toggle = (values: string[], value: string) => values.includes(value) ? values.filter(entry => entry !== value) : [...values, value]
  const history = (request: RepairRequestInfo) => <details key={request.current.repair_request_id}><summary>{label(request.current.status)} · {request.current.requested_changes.map(change => label(change.dimension)).join(', ')}</summary>
    <p className="pc-meta">Requested from a recorded Needs Fix review. {request.current.reason_tags.map(label).join(' · ')}</p>
    {request.current.note && <p>{request.current.note}</p>}
    <ol>{request.history.map(row => <li key={row.repair_record_id}>{label(row.status)} · <time dateTime={row.created_at}>{new Date(row.created_at).toLocaleString()}</time></li>)}</ol>
  </details>
  return <section className="vi-repair-lineage" aria-label="Version history">
    <div className="vi-repair-heading"><h3>Version history</h3>{data?.can_request && !form && <button className="pc-button" onClick={start}>Create repair request</button>}</div>
    {notice && <p role="status">{notice}</p>}
    {error ? <p role="alert">{error} <button className="pc-button" onClick={() => setRetry(n => n + 1)}>Retry history</button></p> : !data ? <p className="pc-meta" role="status">Loading version history…</p> : <>
      {data.lineage ? <details><summary>{data.lineage.parent ? `Corrected version · generation ${data.lineage.depth}` : 'Original'} · {data.requests.length} repair request{data.requests.length === 1 ? '' : 's'}</summary>
        {data.lineage.parent && <p>Parent: <a href={intelligenceHash('short', identity, data.lineage.parent.short_id)}>{data.lineage.parent.display_title || 'Original short'}</a> · Root: <a href={intelligenceHash('short', identity, data.lineage.root.short_id)}>{data.lineage.root.display_title || 'Lineage original'}</a></p>}
        {data.lineage.children.map(child => <p key={child.short.short_id}><a href={intelligenceHash('short', identity, child.short.short_id)}>{child.short.display_title || `Corrected version · generation ${child.depth}`}</a></p>)}
        {data.incoming_request && history(data.incoming_request)}{data.requests.map(history)}
        <p className="pc-meta">Successor registration records lineage; approval and preference remain separate human judgments.</p>
      </details> : <p className="pc-meta">No correction lineage recorded.</p>}
      {form && <form className="vi-repair-form" onSubmit={event => { event.preventDefault(); void save() }}>
        <fieldset disabled={saving}><legend>Requested changes</legend><div className="vi-repair-options">{data.request_options.dimensions.map((value, index) => <label key={value}><input autoFocus={index === 0} type="checkbox" checked={dimensions.includes(value)} onChange={() => setDimensions(toggle(dimensions, value))} />{label(value)}</label>)}</div></fieldset>
        <details><summary>Reason tags (optional)</summary><div className="vi-repair-options">{data.request_options.reason_tags.map(value => <label key={value}><input type="checkbox" disabled={saving} checked={tags.includes(value)} onChange={() => setTags(toggle(tags, value))} />{label(value)}</label>)}</div></details>
        <label>Correction note{dimensions.includes('other') ? ' (required for Other)' : ' (optional)'}<textarea disabled={saving} value={note} onChange={event => setNote(event.target.value)} rows={2} /></label>
        <p className="pc-meta">Creates a request only. Media, analysis, reviews and editing plans remain unchanged.</p>
        <div className="vi-repair-heading"><button className="pc-button is-primary" disabled={saving || !dimensions.length || dimensions.includes('other') && !note.trim()}>{saving ? 'Saving…' : 'Save repair request'}</button><button type="button" className="pc-button" disabled={saving} onClick={() => setForm(false)}>Cancel</button></div>
      </form>}
    </>}
  </section>
}
