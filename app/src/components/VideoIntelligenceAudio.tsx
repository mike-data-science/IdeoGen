import { useState } from 'react'
import type { EvidenceResource } from './useSourceEvidence'
import type { LibraryAudio } from '../types'

const PAGE_SIZE = 50
const timecode = (value: number | null) => {
  if (value == null) return 'Time unknown'
  const seconds = Math.floor(value)
  return `${Math.floor(seconds / 3600) ? Math.floor(seconds / 3600) + ':' : ''}${String(Math.floor(seconds / 60) % 60).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}
const label = (value: string) => value.replaceAll('_', ' ')
type Props = { resource: EvidenceResource<LibraryAudio>; canSeek: boolean; onSeek: (seconds: number) => void }

export default function VideoIntelligenceAudio({ resource, canSeek, onSeek }: Props) {
  const { data: audio, loading, error, retry } = resource
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const [pages, setPages] = useState<Record<string, number>>({})

  return <section className="vi-audio" aria-labelledby="vi-audio-title">
    <div className="vi-transcript-heading"><h2 id="vi-audio-title" className="pc-section-title">Audio evidence</h2>{audio?.groups.length ? <span className="pc-meta">{audio.groups.reduce((count, group) => count + group.events.length, 0)} observations</span> : null}</div>
    {loading ? <p className="pc-body" role="status">Loading audio evidence…</p>
      : error ? <div className="vi-analyze-notice" role="alert"><p>{error}</p><button className="pc-button" onClick={retry}>Retry audio evidence</button></div>
      : !audio?.groups.length ? <p className="vi-transcript-empty pc-body">Audio evidence not available</p>
      : <div className="vi-story-groups">{audio.groups.map(group => {
        const totalPages = Math.ceil(group.events.length / PAGE_SIZE)
        const page = Math.min(pages[group.category] || 0, totalPages - 1)
        return <details key={group.category} open={expanded.has(group.category)} onToggle={event => { const open = event.currentTarget.open; setExpanded(previous => { if (previous.has(group.category) === open) return previous; const next = new Set(previous); open ? next.add(group.category) : next.delete(group.category); return next }) }}>
          <summary><span className="vi-story-group-label">{group.category}<span className="pc-meta">{group.events.length} observations</span></span></summary>
          {expanded.has(group.category) && <>
            <div className="vi-audio-scroll" key={page} tabIndex={0} aria-label={`${group.category} observations`}><ol className="vi-story-units">{group.events.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((event, index) => {
              const content = <><span className="vi-story-unit-meta"><strong>{label(event.type)}</strong><span className="vi-audio-class">{label(event.evidence_class)}</span><span>{timecode(event.start_s)}{event.end_s != null && event.end_s !== event.start_s && `–${timecode(event.end_s)}`}</span>{event.confidence != null && <span>Confidence {Math.round(event.confidence * 100)}%</span>}</span><span className="vi-story-text">{event.description}</span>{event.method && <span className="pc-meta">{event.method}</span>}</>
              return <li key={index}>{canSeek && event.start_s != null
                ? <button className="vi-story-unit" onClick={() => onSeek(event.start_s!)} title={`Seek source to ${timecode(event.start_s)}`}>{content}</button>
                : <div className="vi-story-unit">{content}</div>}</li>
            })}</ol></div>
            {totalPages > 1 && <nav className="vi-transcript-pages vi-audio-pages" aria-label={`${group.category} pages`}><button className="pc-button" disabled={page === 0} onClick={() => setPages(previous => ({ ...previous, [group.category]: page - 1 }))}>Previous</button><span className="pc-meta">Page {page + 1} of {totalPages}</span><button className="pc-button" disabled={page + 1 >= totalPages} onClick={() => setPages(previous => ({ ...previous, [group.category]: page + 1 }))}>Next</button></nav>}
          </>}
        </details>
      })}</div>}
  </section>
}
