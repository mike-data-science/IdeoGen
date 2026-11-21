import { useMemo, useState } from 'react'
import type { EvidenceResource } from './useSourceEvidence'
import type { LibraryTranscript } from '../types'

const PAGE_SIZE = 100
const timecode = (seconds: number | null) => {
  if (seconds == null) return 'Time unknown'
  const whole = Math.floor(seconds)
  return `${Math.floor(whole / 3600) ? Math.floor(whole / 3600) + ':' : ''}${String(Math.floor(whole / 60) % 60).padStart(2, '0')}:${String(whole % 60).padStart(2, '0')}`
}

type Props = { resource: EvidenceResource<LibraryTranscript>; canSeek: boolean; onSeek: (seconds: number) => void }

export default function VideoIntelligenceTranscript({ resource, canSeek, onSeek }: Props) {
  const { data: transcript, loading, error, retry } = resource
  const [search, setSearch] = useState('')
  const [speaker, setSpeaker] = useState('')
  const [page, setPage] = useState(0)

  const speakers = useMemo(() => [...new Set((transcript?.segments || []).map(segment => segment.speaker)
    .filter((value): value is string => value != null))].sort(), [transcript])
  const matching = useMemo(() => (transcript?.segments || []).filter(segment =>
    (!speaker || segment.speaker === speaker) && segment.text.toLocaleLowerCase().includes(search.toLocaleLowerCase())),
  [transcript, speaker, search])
  const pages = Math.ceil(matching.length / PAGE_SIZE)
  const currentPage = Math.min(page, Math.max(0, pages - 1))
  const rows = matching.slice(currentPage * PAGE_SIZE, (currentPage + 1) * PAGE_SIZE)

  return <section className="vi-transcript" aria-labelledby="vi-transcript-title">
    <div className="vi-transcript-heading"><h2 id="vi-transcript-title" className="pc-section-title">Transcript</h2>{transcript && transcript.segments.length > 0 && <span className="pc-meta">{transcript.segments.length} segments</span>}</div>
    {loading ? <p className="pc-body" role="status">Loading transcript…</p>
      : error ? <div className="vi-analyze-notice" role="alert"><p>{error}</p><button className="pc-button" onClick={retry}>Retry transcript</button></div>
      : !transcript?.segments.length ? <p className="vi-transcript-empty pc-body">Transcript not available</p>
      : <>
        <div className="vi-transcript-controls"><label><span className="vi-sr-only">Search transcript</span><input type="search" placeholder="Search transcript" value={search} onChange={event => { setSearch(event.target.value); setPage(0) }} /></label>{speakers.length > 0 && <label><span>Speakers</span><select value={speaker} onChange={event => { setSpeaker(event.target.value); setPage(0) }}><option value="">All</option>{speakers.map(value => <option key={value} value={value}>{value}</option>)}</select></label>}<span className="pc-meta" role="status">{matching.length} {search || speaker ? 'matches' : 'segments'}</span></div>
        <div className="vi-transcript-scroll" key={`${currentPage}:${search}:${speaker}`} tabIndex={0} aria-label="Transcript segments"><ol>{rows.map((segment, index) => {
          const content = <><span className="vi-transcript-time">{timecode(segment.start_s)}</span><span className="vi-transcript-speech">{segment.speaker && <span className="vi-transcript-speaker">{segment.speaker}</span>}<span>{segment.text}</span></span></>
          return <li key={currentPage * PAGE_SIZE + index}>{canSeek && segment.start_s != null
            ? <button type="button" onClick={() => onSeek(segment.start_s!)} title={`Seek source to ${timecode(segment.start_s)}`}>{content}</button>
            : <div className="vi-transcript-row">{content}</div>}</li>
        })}</ol>{!matching.length && <p className="vi-transcript-empty pc-body">No transcript segments match your search.</p>}</div>
        {pages > 1 && <nav className="vi-transcript-pages" aria-label="Transcript pages"><button className="pc-button" disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button><span className="pc-meta">Page {currentPage + 1} of {pages}</span><button className="pc-button" disabled={currentPage + 1 >= pages} onClick={() => setPage(currentPage + 1)}>Next</button></nav>}
      </>}
  </section>
}
