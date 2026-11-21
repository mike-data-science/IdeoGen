import { useState } from 'react'
import type { ReferenceShort } from '../types'
import { duration } from './VideoIntelligenceLibrary'
import { ReferenceShortFacts, ReferenceShortActions } from './VideoIntelligenceReferenceShort'

type Props = { shorts: ReferenceShort[] | null; error: string; onInspect: (short: ReferenceShort) => void }
export default function VideoIntelligenceSourceShorts({ shorts, error, onInspect }: Props) {
  const [page, setPage] = useState(0)
  return <section className="vi-source-shorts-panel" aria-labelledby="vi-shorts-title"><div className="vi-source-section-head"><h2 id="vi-shorts-title">Reference shorts</h2><span className="pc-meta">{shorts?.length ?? '…'} linked to this source</span></div>
    {error ? <p role="alert">{error}</p> : !shorts ? <p role="status">Loading reference shorts…</p> : !shorts.length ? <p className="pc-body">No linked reference shorts.</p> : <>
      <ul className="vi-source-shorts">{shorts.slice(page * 6, (page + 1) * 6).map(short => <li key={short.short_id}>
        <div className="vi-short-thumbnail">{short.thumbnail_url ? <img src={short.thumbnail_url} alt="" loading="lazy" /> : <span>Preview unavailable</span>}</div>
        <div className="vi-short-info"><strong>{short.display_title}</strong><span>{short.origin} · {duration(short.duration_s)}</span><ReferenceShortFacts short={short} /><ReferenceShortActions short={short} onInspect={onInspect} /></div>
      </li>)}</ul>{shorts.length > 6 && <nav className="vi-transcript-pages" aria-label="Reference short pages"><button className="pc-button" disabled={page === 0} onClick={() => setPage(value => value - 1)}>Previous</button><span className="pc-meta">Page {page + 1} of {Math.ceil(shorts.length / 6)}</span><button className="pc-button" disabled={(page + 1) * 6 >= shorts.length} onClick={() => setPage(value => value + 1)}>Next</button></nav>}
    </>}
  </section>
}
