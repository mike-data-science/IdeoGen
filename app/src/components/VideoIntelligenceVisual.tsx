import { useState } from 'react'
import type { EvidenceResource } from './useSourceEvidence'
import type { LibraryVisual } from '../types'

const PAGE_SIZE = 50
const timecode = (value: number | null) => {
  if (value == null) return 'Time unknown'
  const seconds = Math.floor(value)
  return `${Math.floor(seconds / 3600) ? Math.floor(seconds / 3600) + ':' : ''}${String(Math.floor(seconds / 60) % 60).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}
const label = (value: string) => value.replaceAll('_', ' ')
type Props = { resource: EvidenceResource<LibraryVisual>; canSeek: boolean; onSeek: (seconds: number) => void }

export default function VideoIntelligenceVisual({ resource, canSeek, onSeek }: Props) {
  const { data: visual, loading, error, retry } = resource
  const [expanded, setExpanded] = useState<Set<string>>(new Set())
  const [pages, setPages] = useState<Record<string, number>>({})

  return <section className="vi-visual" aria-labelledby="vi-visual-title">
    <div className="vi-transcript-heading"><h2 id="vi-visual-title" className="pc-section-title">Visual evidence</h2>{visual?.groups.length ? <span className="pc-meta">{visual.groups.reduce((count, group) => count + group.events.length, 0)} observations</span> : null}</div>
    {loading ? <p className="pc-body" role="status">Loading visual evidence…</p>
      : error ? <div className="vi-analyze-notice" role="alert"><p>{error}</p><button className="pc-button" onClick={retry}>Retry visual evidence</button></div>
      : !visual?.groups.length ? <p className="vi-transcript-empty pc-body">Visual evidence not available</p>
      : <div className="vi-story-groups">{visual.groups.map(group => {
        const totalPages = Math.ceil(group.events.length / PAGE_SIZE)
        const page = Math.min(pages[group.category] || 0, totalPages - 1)
        return <details key={group.category} open={expanded.has(group.category)} onToggle={event => { const open = event.currentTarget.open; setExpanded(previous => { if (previous.has(group.category) === open) return previous; const next = new Set(previous); open ? next.add(group.category) : next.delete(group.category); return next }) }}>
          <summary><span className="vi-story-group-label">{group.category}<span className="pc-meta">{group.events.length} observations</span></span></summary>
          {expanded.has(group.category) && <>
            <div className="vi-visual-scroll" key={page} tabIndex={0} aria-label={`${group.category} observations`}><ol className="vi-story-units">{group.events.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE).map((event, index) => {
              const content = <>{event.thumbnail_url && <img className="vi-visual-frame" src={event.thumbnail_url} alt="Cached source frame" loading="lazy" onError={error => { error.currentTarget.hidden = true }} />}<span className="vi-story-unit-meta"><strong>{label(event.type)}</strong><span>{timecode(event.start_s)}{event.end_s != null && event.end_s !== event.start_s && `–${timecode(event.end_s)}`}</span>{event.confidence != null && <span>Confidence {Math.round(event.confidence * 100)}%</span>}</span><span className="vi-story-text">{event.description}</span>{(event.status || event.method) && <span className="pc-meta">{[event.status && label(event.status), event.method].filter(Boolean).join(' · ')}</span>}</>
              return <li key={index}>{canSeek && event.start_s != null
                ? <button className="vi-story-unit" onClick={() => onSeek(event.start_s!)} title={`Seek source to ${timecode(event.start_s)}`}>{content}</button>
                : <div className="vi-story-unit">{content}</div>}</li>
            })}</ol></div>
            {totalPages > 1 && <nav className="vi-transcript-pages vi-visual-pages" aria-label={`${group.category} pages`}><button className="pc-button" disabled={page === 0} onClick={() => setPages(previous => ({ ...previous, [group.category]: page - 1 }))}>Previous</button><span className="pc-meta">Page {page + 1} of {totalPages}</span><button className="pc-button" disabled={page + 1 >= totalPages} onClick={() => setPages(previous => ({ ...previous, [group.category]: page + 1 }))}>Next</button></nav>}
          </>}
        </details>
      })}</div>}
  </section>
}
