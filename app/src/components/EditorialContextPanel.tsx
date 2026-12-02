import { useEffect, useRef, useState } from 'react'
import { isDemoMode } from '../demo/transport'
import { safeUserMessage } from '../design-system/redesign'
import './EditorialContextPanel.css'

export type EditorialNoteKind = 'fact' | 'glossary' | 'inside_joke' | 'unverified'

export interface EditorialContextNote {
  id?: string | number
  text?: string
  kind?: EditorialNoteKind | string
  source_url?: string | null
  source_quote?: string | null
  observed_at?: number | string | null
  approved?: boolean
  expires_at?: number | string | null
}

export interface EditorialAssessment {
  status?: unknown
  concerns?: unknown
  fan_relevance?: unknown
  provenance?: unknown
  [key: string]: unknown
}

export interface EditorialContextPanelProps {
  transcriptExcerpt?: string
  excerpt?: string
  transcript?: string
  summary?: string
  defaultCreatorId?: string
}

function dateToUtcSeconds(value: string): number | null {
  const trimmed = value.trim()
  if (!trimmed) return null
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed)
  if (match) {
    const ms = Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3]))
    return Number.isFinite(ms) ? Math.floor(ms / 1000) : null
  }
  const parsed = Date.parse(trimmed)
  return Number.isFinite(parsed) ? Math.floor(parsed / 1000) : null
}

function formatUtcDate(value: number | string | null | undefined): string | null {
  if (value === null || value === undefined || value === '') return null
  const num = typeof value === 'number' ? value : Number(value)
  if (Number.isFinite(num) && num > 0) {
    const ms = num > 1e12 ? num : num * 1000
    const date=new Date(ms)
    return Number.isFinite(date.getTime()) ? date.toISOString().slice(0,10) : null
  }
  return typeof value === 'string' ? value : null
}

function formatTextField(value: unknown, fallback = 'Unknown'): string {
  if (typeof value === 'string' && value.trim()) return value.trim().replaceAll('_', ' ')
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (value && typeof value === 'object') {
    const record = value as Record<string, unknown>
    const parts = [record.label, record.status, record.level, record.summary, record.reason, record.source, record.mode]
      .filter((item): item is string => typeof item === 'string' && item.trim().length > 0)
    if (parts.length > 0) return parts.join(' · ')
  }
  return fallback
}

function normalizeConcerns(value: unknown): string[] | null {
  if (Array.isArray(value)) {
    return value
      .map((item) => {
        if (typeof item === 'string') return item.trim()
        if (item && typeof item === 'object') {
          const rec = item as Record<string, unknown>
          const text = rec.message ?? rec.concern ?? rec.reason ?? rec.text ?? rec.detail ?? rec.label
          return typeof text === 'string' ? text.trim() : ''
        }
        return ''
      })
      .filter(Boolean)
  }
  if (typeof value === 'string' && value.trim()) return [value.trim()]
  return null
}

function kindLabel(kind: string | undefined): string {
  if (!kind) return 'Unverified'
  return kind.replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function EditorialContextPanel({
  transcriptExcerpt,
  excerpt,
  transcript,
  summary,
  defaultCreatorId = '',
}: EditorialContextPanelProps) {
  const demo = isDemoMode()
  const excerptText = (transcriptExcerpt ?? excerpt ?? transcript ?? summary ?? '').trim()

  const [creatorId, setCreatorId] = useState(defaultCreatorId)
  const [asOfDate, setAsOfDate] = useState('')
  const [expiresDate, setExpiresDate] = useState('')
  const [kind, setKind] = useState<EditorialNoteKind>('fact')
  const [noteText, setNoteText] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [sourceQuote, setSourceQuote] = useState('')
  const [approved, setApproved] = useState(false)

  const [notes, setNotes] = useState<EditorialContextNote[]>([])
  const [assessment, setAssessment] = useState<EditorialAssessment | null>(null)
  const [loadingNotes, setLoadingNotes] = useState(false)
  const [savingNote, setSavingNote] = useState(false)
  const [assessing, setAssessing] = useState(false)
  const [error, setError] = useState('')
  const [statusMessage, setStatusMessage] = useState('')

  const requestSeqRef = useRef(0)
  const abortRef = useRef<AbortController | null>(null)

  useEffect(() => {
    return () => {
      abortRef.current?.abort()
    }
  }, [])

  function handleCreatorChange(nextValue: string) {
    requestSeqRef.current += 1
    abortRef.current?.abort()
    abortRef.current = null
    setCreatorId(nextValue)
    setLoadingNotes(false)
    setSavingNote(false)
    setAssessing(false)
    setNotes([])
    setAssessment(null)
    setNoteText('')
    setSourceQuote('')
    setSourceUrl('')
    setApproved(false)
    setExpiresDate('')
    setError('')
    setStatusMessage('')
  }

  function nextRequest() {
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    requestSeqRef.current += 1
    return { seq: requestSeqRef.current, signal: controller.signal }
  }

  async function handleLoadNotes() {
    if (demo) return
    const trimmedCreator = creatorId.trim()
    if (!trimmedCreator) {
      setError('Enter an explicit creator identifier before loading notes.')
      return
    }
    const { seq, signal } = nextRequest()
    setLoadingNotes(true)
    setError('')
    setStatusMessage('')
    try {
      const response = await fetch(`/api/editorial-context/creators/${encodeURIComponent(trimmedCreator)}/notes`, {
        method: 'GET',
        signal,
      })
      if (!response.ok) throw new Error(await response.text())
      const payload = (await response.json()) as { notes?: EditorialContextNote[] }
      if (seq !== requestSeqRef.current || signal.aborted) return
      const loaded = Array.isArray(payload?.notes) ? payload.notes : []
      setNotes(loaded)
      setStatusMessage(loaded.length ? `Loaded ${loaded.length} context note${loaded.length === 1 ? '' : 's'}.` : 'No saved notes for this creator yet.')
    } catch (err) {
      if (seq !== requestSeqRef.current || signal.aborted) return
      setError(safeUserMessage(err instanceof Error ? err.message : null, 'Could not load creator context notes.'))
    } finally {
      if (seq === requestSeqRef.current && !signal.aborted) setLoadingNotes(false)
    }
  }

  async function handleAssess() {
    if (demo) return
    const trimmedCreator = creatorId.trim()
    if (!trimmedCreator) {
      setError('Enter an explicit creator identifier before assessing context.')
      return
    }
    const asOfSeconds = dateToUtcSeconds(asOfDate)
    if (asOfSeconds === null) {
      setError('Select a valid source / as-of date before assessing context.')
      return
    }
    if (!excerptText) {
      setError('No transcript excerpt is available to assess.')
      return
    }
    const { seq, signal } = nextRequest()
    setAssessing(true)
    setError('')
    setStatusMessage('')
    try {
      const response = await fetch('/api/editorial-context/assess', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          creator_id: trimmedCreator,
          transcript: excerptText,
          as_of: asOfSeconds,
        }),
        signal,
      })
      if (!response.ok) throw new Error(await response.text())
      const payload = (await response.json()) as { assessment?: EditorialAssessment; notes?: EditorialContextNote[] }
      if (seq !== requestSeqRef.current || signal.aborted) return
      const nextAssessment =
        payload && typeof payload.assessment === 'object' && payload.assessment !== null
          ? payload.assessment
          : (payload as unknown as EditorialAssessment)
      setAssessment(nextAssessment ?? {})
      if (Array.isArray(payload?.notes)) setNotes(payload.notes)
      setStatusMessage('Editorial context assessment updated.')
    } catch (err) {
      if (seq !== requestSeqRef.current || signal.aborted) return
      setError(safeUserMessage(err instanceof Error ? err.message : null, 'Could not assess editorial context.'))
    } finally {
      if (seq === requestSeqRef.current && !signal.aborted) setAssessing(false)
    }
  }

  async function handleSaveNote(event: React.FormEvent) {
    event.preventDefault()
    if (demo) return
    const trimmedCreator = creatorId.trim()
    if (!trimmedCreator) {
      setError('Enter an explicit creator identifier before saving a note.')
      return
    }
    const observedSeconds = dateToUtcSeconds(asOfDate)
    if (observedSeconds === null) {
      setError('Select a valid source / observed date before saving a note.')
      return
    }
    const trimmedText = noteText.trim()
    if (!trimmedText) {
      setError('Enter context note text before saving.')
      return
    }
    const rawSource = sourceUrl.trim()
    const resolvedSource = rawSource || (approved ? 'manual:editor' : '')
    if (!resolvedSource) {
      setError('Provide an evidence source URL, or mark the note editor-approved to allow manual:editor.')
      return
    }
    if (resolvedSource === 'manual:editor' && !approved) {
      setError('manual:editor source is allowed only when the note is explicitly marked editor-approved.')
      return
    }
    const expiresSeconds = expiresDate.trim() ? dateToUtcSeconds(expiresDate) : null
    if (expiresDate.trim() && expiresSeconds === null) {
      setError('Enter a valid expiration date or leave it blank.')
      return
    }

    const { seq, signal } = nextRequest()
    setSavingNote(true)
    setError('')
    setStatusMessage('')
    const newNoteBody = {
      text: trimmedText,
      kind,
      source_url: resolvedSource,
      source_quote: sourceQuote.trim(),
      observed_at: observedSeconds,
      approved,
      expires_at: expiresSeconds,
    }
    try {
      const response = await fetch(`/api/editorial-context/creators/${encodeURIComponent(trimmedCreator)}/notes`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newNoteBody),
        signal,
      })
      if (!response.ok) throw new Error(await response.text())
      const payload = (await response.json().catch(() => ({}))) as {
        notes?: EditorialContextNote[]
        note?: EditorialContextNote
      }
      if (seq !== requestSeqRef.current || signal.aborted) return
      if (Array.isArray(payload?.notes)) {
        setNotes(payload.notes)
      } else if (payload?.note && typeof payload.note === 'object') {
        setNotes((prev) => [payload.note!, ...prev])
      } else {
        setNotes((prev) => [newNoteBody, ...prev])
      }
      setNoteText('')
      setSourceQuote('')
      setStatusMessage('Creator context note saved.')
    } catch (err) {
      if (seq !== requestSeqRef.current || signal.aborted) return
      setError(safeUserMessage(err instanceof Error ? err.message : null, 'Could not save creator context note.'))
    } finally {
      if (seq === requestSeqRef.current && !signal.aborted) setSavingNote(false)
    }
  }

  async function revokeNote(note: EditorialContextNote) {
    if (demo || note.id === undefined) return
    const { seq, signal } = nextRequest()
    setSavingNote(true)
    setError('')
    try {
      const response=await fetch(`/api/editorial-context/creators/${encodeURIComponent(creatorId.trim())}/notes/${encodeURIComponent(String(note.id))}/revoke`,{method:'POST',signal})
      if(!response.ok) throw new Error(await response.text())
      if(seq !== requestSeqRef.current || signal.aborted) return
      setNotes(previous=>previous.map(item=>item.id===note.id ? {...item,approved:false} : item))
      setAssessment(null)
      setStatusMessage('Approval revoked. Evidence is retained.')
    } catch(error) {
      if(seq === requestSeqRef.current && !signal.aborted) setError(safeUserMessage(error instanceof Error ? error.message : null,'Could not revoke approval.'))
    } finally {
      if(seq === requestSeqRef.current && !signal.aborted) setSavingNote(false)
    }
  }

  const busy = loadingNotes || savingNote || assessing
  const statusText = assessment ? formatTextField(assessment.status, 'Unknown') : 'Unknown'
  const fanRelevanceText = assessment ? formatTextField(assessment.fan_relevance, 'Unknown') : 'Unknown'
  const provenanceText = assessment && assessment.provenance !== undefined ? formatTextField(assessment.provenance, 'Unknown') : null
  const concernsList = assessment ? normalizeConcerns(assessment.concerns) : null

  return (
    <details className="editorial-context-panel">
      <summary className="editorial-context-summary">
        <span className="editorial-context-summary-title">
          <i className="editorial-context-summary-dot" aria-hidden="true" />
          Editorial context &amp; creator memory
        </span>
        <span className="editorial-context-summary-badge">
          {demo ? 'Unavailable in demo' : notes.length > 0 ? `${notes.length} note${notes.length === 1 ? '' : 's'}` : 'Manual notes'}
        </span>
      </summary>

      <div className="editorial-context-body">
        {demo && (
          <p className="ecp-demo-note" role="note">
            Editorial context memory is unavailable in demo mode. Save, load, and assessment actions are disabled and no API requests are sent.
          </p>
        )}

        <div className="ecp-excerpt-box">
          <div className="ecp-excerpt-head">
            <span className="ecp-section-label">Transcript excerpt</span>
            <span className="ecp-memory-guard">Manual notes only · subtitle edits never auto-save to global memory</span>
          </div>
          <p className="ecp-excerpt-text">{excerptText || 'No transcript excerpt available for this clip.'}</p>
        </div>

        <div className="ecp-grid-2">
          <div className="ecp-field">
            <label htmlFor="ecp-creator-id">Creator identifier (required)</label>
            <input
              id="ecp-creator-id"
              type="text"
              placeholder="e.g. creator_handle or channel ID"
              value={creatorId}
              disabled={demo}
              onChange={(event) => handleCreatorChange(event.target.value)}
            />
          </div>
          <div className="ecp-field">
            <label htmlFor="ecp-as-of-date">Source / as-of date (required)</label>
            <input
              id="ecp-as-of-date"
              type="date"
              value={asOfDate}
              disabled={demo}
              onChange={(event) => {
                requestSeqRef.current += 1
                abortRef.current?.abort()
                setAsOfDate(event.target.value)
                setAssessment(null)
                setLoadingNotes(false)
                setSavingNote(false)
                setAssessing(false)
                setStatusMessage('')
                setError('')
              }}
            />
          </div>
        </div>

        <div className="ecp-toolbar">
          <button
            type="button"
            className="ecp-btn-secondary"
            disabled={demo || busy}
            onClick={() => void handleLoadNotes()}
          >
            {loadingNotes ? 'Loading notes…' : 'Load notes'}
          </button>
          <button
            type="button"
            className="ecp-btn-primary"
            disabled={demo || busy}
            onClick={() => void handleAssess()}
          >
            {assessing ? 'Assessing…' : 'Assess context'}
          </button>
        </div>

        {error && <p className="ecp-error" role="alert">{error}</p>}
        {statusMessage && !error && <p className="ecp-status" role="status">{statusMessage}</p>}

        {assessment && (
          <section className="ecp-assessment-card" aria-label="Editorial context assessment">
            <span className="ecp-section-label">Context assessment</span>
            <div className="ecp-assessment-grid">
              <div className="ecp-metric">
                <span>Status</span>
                <strong>{statusText}</strong>
              </div>
              <div className="ecp-metric">
                <span>Fan relevance</span>
                <strong>{fanRelevanceText}</strong>
              </div>
            </div>
            <div className="ecp-concerns">
              <span>Concerns</span>
              {concernsList === null ? (
                <p>Unknown</p>
              ) : concernsList.length === 0 ? (
                <p>No context concerns flagged.</p>
              ) : (
                <ul>
                  {concernsList.map((concern, idx) => (
                    <li key={`${idx}-${concern}`}>{concern}</li>
                  ))}
                </ul>
              )}
            </div>
            {provenanceText && (
              <div className="ecp-note-meta">
                <span>Provenance: {provenanceText}</span>
              </div>
            )}
          </section>
        )}

        <form className="ecp-form" onSubmit={(event) => void handleSaveNote(event)}>
          <span className="ecp-section-label">Add manual creator note</span>
          <div className="ecp-grid-2">
            <div className="ecp-field">
              <label htmlFor="ecp-note-kind">Note kind</label>
              <select
                id="ecp-note-kind"
                value={kind}
                disabled={demo || busy}
                onChange={(event) => setKind(event.target.value as EditorialNoteKind)}
              >
                <option value="fact">Fact</option>
                <option value="glossary">Glossary</option>
                <option value="inside_joke">Inside joke</option>
                <option value="unverified">Unverified</option>
              </select>
            </div>
            <div className="ecp-field">
              <label htmlFor="ecp-expires-date">Expires date (optional)</label>
              <input
                id="ecp-expires-date"
                type="date"
                value={expiresDate}
                disabled={demo || busy}
                onChange={(event) => setExpiresDate(event.target.value)}
              />
            </div>
          </div>

          <div className="ecp-field">
            <label htmlFor="ecp-note-text">Context note</label>
            <textarea
              id="ecp-note-text"
              placeholder="Document verified lore, recurring terminology, or factual background…"
              value={noteText}
              disabled={demo || busy}
              onChange={(event) => setNoteText(event.target.value)}
            />
          </div>

          <div className="ecp-grid-2">
            <div className="ecp-field">
              <label htmlFor="ecp-source-url">Evidence source URL</label>
              <input
                id="ecp-source-url"
                type="text"
                placeholder={approved ? 'https://… or leave blank for manual:editor' : 'https://… (required unless editor-approved)'}
                value={sourceUrl}
                disabled={demo || busy}
                onChange={(event) => setSourceUrl(event.target.value)}
              />
            </div>
            <div className="ecp-field">
              <label htmlFor="ecp-source-quote">Supporting quote</label>
              <input
                id="ecp-source-quote"
                type="text"
                placeholder="Direct quote or reference excerpt"
                value={sourceQuote}
                disabled={demo || busy}
                onChange={(event) => setSourceQuote(event.target.value)}
              />
            </div>
          </div>

          <label className="ecp-checkbox-row" htmlFor="ecp-editor-approved">
            <input
              id="ecp-editor-approved"
              type="checkbox"
              checked={approved}
              disabled={demo || busy}
              onChange={(event) => setApproved(event.target.checked)}
            />
            <span>
              Mark as editor-approved
              <small className="ecp-checkbox-hint">
                Allows manual:editor as the source when no external URL is provided.
              </small>
            </span>
          </label>

          <div className="ecp-toolbar">
            <button type="submit" className="ecp-btn-primary" disabled={demo || busy}>
              {savingNote ? 'Saving note…' : 'Save context note'}
            </button>
          </div>
        </form>

        <section className="ecp-notes-section" aria-label="Saved creator context notes">
          <div className="ecp-notes-head">
            <span className="ecp-section-label">Creator notes</span>
            <span className="ecp-notes-count">{notes.length} loaded</span>
          </div>
          {notes.length === 0 ? (
            <p className="ecp-notes-empty">No creator notes loaded.</p>
          ) : (
            <div className="ecp-notes-list">
              {notes.map((note, index) => {
                const observedLabel = formatUtcDate(note.observed_at)
                const expiresLabel = formatUtcDate(note.expires_at)
                return (
                  <article className="ecp-note-card" key={note.id ?? `${note.kind}-${index}`}>
                    <div className="ecp-note-badges">
                      <span className="ecp-badge ecp-badge-kind">{kindLabel(note.kind)}</span>
                      <span className={`ecp-badge ${note.approved ? 'ecp-badge-approved' : 'ecp-badge-unapproved'}`}>
                        {note.approved ? 'Editor-approved' : 'Unapproved'}
                      </span>
                    </div>
                    <p className="ecp-note-text">{note.text || 'No note text provided.'}</p>
                    {note.approved && note.id !== undefined && <button type="button" className="ecp-btn-secondary" disabled={demo || busy} onClick={()=>void revokeNote(note)}>Revoke approval</button>}
                    {note.source_quote && <blockquote className="ecp-note-quote">“{note.source_quote}”</blockquote>}
                    <div className="ecp-note-meta">
                      <span>Source: {note.source_url || 'Unspecified'}</span>
                      {observedLabel && <span>Observed: {observedLabel}</span>}
                      {expiresLabel && <span>Expires: {expiresLabel}</span>}
                    </div>
                  </article>
                )
              })}
            </div>
          )}
        </section>
      </div>
    </details>
  )
}

export default EditorialContextPanel
