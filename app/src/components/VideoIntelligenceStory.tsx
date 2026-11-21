import { useState } from 'react'
import type { EvidenceResource } from './useSourceEvidence'
import type { LibraryStory, StoryUnit } from '../types'

const PAGE_SIZE = 50
const timecode = (milliseconds?: number) => {
  if (milliseconds == null || !Number.isFinite(milliseconds) || milliseconds < 0) return 'Unknown'
  const seconds = Math.floor(milliseconds / 1000)
  return `${Math.floor(seconds / 3600) ? Math.floor(seconds / 3600) + ':' : ''}${String(Math.floor(seconds / 60) % 60).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`
}
const label = (value?: string) => value ? value.replaceAll('_', ' ') : 'Unknown'
const confidence = (value?: number) => typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 1 ? `Confidence ${Math.round(value * 100)}%` : null

type Props = { resource: EvidenceResource<LibraryStory>; canSeek: boolean; onSeek: (seconds: number) => void }

export default function VideoIntelligenceStory({ resource, canSeek, onSeek }: Props) {
  const { data: story, loading, error, retry } = resource
  const [view, setView] = useState<'stories' | 'units'>('stories')
  const [page, setPage] = useState(0)
  const [expanded, setExpanded] = useState<Set<number>>(new Set())
  const [limits, setLimits] = useState<Record<number, number>>({})

  const renderUnit = (unit: StoryUnit, index: number) => {
    const hooks = story?.hooks.filter(hook => !!unit.semantic_unit_id && hook.semantic_unit_id === unit.semantic_unit_id).flatMap(hook => hook.hook_types || []) || []
    const relations = story?.payoff_relationships.filter(relation => !!unit.semantic_unit_id && (relation.payoff_unit_id === unit.semantic_unit_id || relation.setup_unit_ids?.includes(unit.semantic_unit_id))).map(relation => relation.relationship).filter(Boolean) || []
    const content = <><span className="vi-story-unit-meta"><strong>{label(unit.primary_story_role)}</strong><span>{timecode(unit.start_ms)}–{timecode(unit.end_ms)}</span>{confidence(unit.confidence) && <span>{confidence(unit.confidence)}</span>}</span><span className="vi-story-text">{unit.transcript || 'Source text unavailable'}</span>{unit.secondary_roles?.length ? <span className="pc-meta">Also: {unit.secondary_roles.map(value => label(value)).join(' · ')}</span> : null}{hooks.length > 0 && <span className="pc-meta">Hook types: {[...new Set(hooks)].map(value => label(value)).join(' · ')}</span>}{relations.length > 0 && <span className="pc-meta">{[...new Set(relations)].map(value => label(value)).join(' · ')}</span>}</>
    return <li key={unit.semantic_unit_id || index}>{canSeek && typeof unit.start_ms === 'number' && Number.isFinite(unit.start_ms) && unit.start_ms >= 0
      ? <button className="vi-story-unit" onClick={() => onSeek(unit.start_ms! / 1000)} title={`Seek source to ${timecode(unit.start_ms)}`}>{content}</button>
      : <div className="vi-story-unit">{content}</div>}</li>
  }
  const stories = story?.story_segments || []
  const units = story?.semantic_units || []
  const mode = stories.length ? view : 'units'
  const size = mode === 'stories' ? 10 : PAGE_SIZE
  const pages = Math.ceil((mode === 'stories' ? stories.length : units.length) / size)
  const currentPage = Math.min(page, Math.max(0, pages - 1))

  return <section className="vi-story" aria-labelledby="vi-story-title">
    <div className="vi-transcript-heading"><h2 id="vi-story-title" className="pc-section-title">Story</h2>{story && (units.length > 0 || stories.length > 0) && <span className="pc-meta">{stories.length} story segments · {units.length} semantic units</span>}</div>
    {loading ? <p className="pc-body" role="status">Loading story analysis…</p>
      : error ? <div className="vi-analyze-notice" role="alert"><p>{error}</p><button className="pc-button" onClick={retry}>Retry story</button></div>
      : !stories.length && !units.length ? <p className="vi-transcript-empty pc-body">Story analysis not available</p>
      : <>
        <div className="vi-story-toolbar">{stories.length > 0 && units.length > 0 && <div role="group" aria-label="Story display"><button className="pc-button" aria-pressed={mode === 'stories'} onClick={() => { setView('stories'); setPage(0) }}>Story view</button><button className="pc-button" aria-pressed={mode === 'units'} onClick={() => { setView('units'); setPage(0) }}>Semantic units</button></div>}<span className="pc-meta">{story?.status === 'limited' ? 'Limited analysis · ' : ''}{story?.method && `Method: ${story.method}`}</span></div>
        {mode === 'units' ? <div className="vi-story-scroll" key={currentPage} tabIndex={0} aria-label="Semantic units"><ol className="vi-story-units">{units.slice(currentPage * size, (currentPage + 1) * size).map(renderUnit)}</ol></div>
          : <div className="vi-story-groups">{stories.slice(currentPage * size, (currentPage + 1) * size).map((segment, offset) => {
            const index = currentPage * size + offset
            const grouped = units.filter(unit => !!unit.semantic_unit_id && segment.semantic_unit_ids?.includes(unit.semantic_unit_id))
            const limit = limits[index] || PAGE_SIZE
            return <details key={segment.story_id || index} open={expanded.has(index)} onToggle={event => { const open = event.currentTarget.open; setExpanded(previous => { if (previous.has(index) === open) return previous; const next = new Set(previous); open ? next.add(index) : next.delete(index); return next }) }}>
              <summary><span className="vi-story-group-label">Story segment {index + 1}<span className="pc-meta">{timecode(segment.start_ms)}–{timecode(segment.end_ms)}{confidence(segment.confidence) && ` · ${confidence(segment.confidence)}`}</span></span><span className="vi-story-excerpt">{grouped[0]?.transcript || 'Source text unavailable'}</span></summary>
              {expanded.has(index) && <><div className="vi-story-boundary pc-meta">{segment.start_reason && `Start: ${label(segment.start_reason)}`}{segment.end_reason && ` · End: ${label(segment.end_reason)}`}<button className="pc-button" disabled={!canSeek || segment.start_ms == null || !Number.isFinite(segment.start_ms) || segment.start_ms < 0} onClick={() => onSeek(segment.start_ms! / 1000)}>Seek to story</button></div><ol className="vi-story-units">{grouped.slice(0, limit).map(renderUnit)}</ol>{!grouped.length && <p className="vi-transcript-empty pc-body">Semantic units not available for this story segment.</p>}{grouped.length > limit && <button className="pc-button" onClick={() => setLimits(previous => ({ ...previous, [index]: limit + PAGE_SIZE }))}>Show more units</button>}</>}
            </details>
          })}</div>}
        {pages > 1 && <nav className="vi-transcript-pages" aria-label="Story pages"><button className="pc-button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button><span className="pc-meta">Page {currentPage + 1} of {pages}</span><button className="pc-button" disabled={currentPage + 1 >= pages} onClick={() => setPage(currentPage + 1)}>Next</button></nav>}
      </>}
  </section>
}
