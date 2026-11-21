import { useState } from 'react'
import type { CollectionItem } from './collectionWorkspace'
import { timecode } from './collectionWorkspace'
export function WorkspaceIcon({ type = 'play' }: { type?: 'play' | 'arrow' | 'close' | 'plus' | 'video' | 'warning' }) {
  const paths = { play: <path d="m9 6 10 6-10 6Z" />, arrow: <path d="M4 12h16m-6-6 6 6-6 6" />, close: <path d="m6 6 12 12M6 18 18 6" />, plus: <path d="M12 4v16M4 12h16" />, video: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="m10 9 5 3-5 3Z" /></>, warning: <><path d="m12 3 10 18H2Z" /><path d="M12 8v5m0 3v1" /></> }
  return <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[type]}</svg>
}
export function MediaPoster({ item, portrait = false, compact = false }: { item: CollectionItem; portrait?: boolean; compact?: boolean }) {
  const [failed, setFailed] = useState(false)
  return <div className={`vic-poster${portrait ? ' is-portrait' : ''}${compact ? ' is-compact' : ''}`}>
    {item.thumbnail && !failed ? <img src={item.thumbnail} alt="" loading="lazy" onError={() => setFailed(true)} /> : <div className="vic-poster-empty"><WorkspaceIcon type="video" /><span>Preview unavailable</span></div>}
    {!compact && <><span className="vic-play"><WorkspaceIcon /></span><span className="vic-duration">{item.duration_s == null ? 'Duration unknown' : timecode(item.duration_s)}</span></>}
  </div>
}
