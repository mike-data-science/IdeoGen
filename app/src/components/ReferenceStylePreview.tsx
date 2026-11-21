import { label, timecode } from './collectionWorkspace'
import './ReferenceStylePreview.css'
type Box = { x: number; y: number; width: number; height: number }
type Observation = { state: string; label: string | null; bbox: Box | null; zone?: string; line_count?: number; start_ms?: number; end_ms?: number }
export type ReferenceStyleBlueprint = {
  blueprint_id: string; execution_enabled: false; framing: Observation; caption: Observation; headline: Observation
  review: { confirmed: number; unreviewed: number; held: number }; event_count: number
  events: { observation_id: string; type: string; modality: string; start_ms: number; end_ms: number; state: string }[]
}
export default function ReferenceStylePreview({ blueprint, onSeek, mediaAspectRatio }: { blueprint: ReferenceStyleBlueprint; onSeek: (seconds: number) => void; mediaAspectRatio?: number }) {
  const parts: [string, Observation][] = [['Media region', blueprint.framing], ['Captions', blueprint.caption], ['Headline', blueprint.headline]]
  const aspect = mediaAspectRatio && Number.isFinite(mediaAspectRatio) && mediaAspectRatio > 0 ? mediaAspectRatio : null
  return <details className="cal-style-preview"><summary>Reference framing & edit style</summary>
    <p className="pc-meta">One reference · observed composition, not a creator-wide rule. Unreviewed detections stay separate from learned preferences.</p>
    <div className="cal-style-body"><figure><div className="cal-style-map" style={{ aspectRatio: aspect || 1 }} role="img" aria-label={`Normalized reference composition map; ${aspect ? 'aspect ratio from video metadata' : 'aspect ratio unknown'}; exact typography is not inferred`}>
      {parts.map(([name, p], i) => p.bbox && <div key={name} title={name} className={`cal-style-box part-${i} ${p.state === 'HUMAN_CONFIRMED' ? 'is-confirmed' : ''}`} style={{ left: `${p.bbox.x * 100}%`, top: `${p.bbox.y * 100}%`, width: `${p.bbox.width * 100}%`, height: `${p.bbox.height * 100}%` }} />)}
      {!parts.some(([, p]) => p.bbox) && <span>Geometry unknown</span>}
    </div><figcaption>Normalized frame map · dashed = unreviewed · solid = confirmed. {aspect ? 'Aspect ratio from video metadata.' : 'Aspect ratio unknown.'} Exact font and corner radius remain unknown.</figcaption></figure>
    <dl>{parts.map(([name, p], i) => <div key={name}><dt><span className={`cal-style-key part-${i}`} />{name}</dt><dd>{p.label ? label(p.zone || p.label) : 'Unknown'}{p.line_count != null && ` · ${p.line_count} ${p.line_count === 1 ? 'line' : 'lines'}`}<small>{p.state === 'HUMAN_CONFIRMED' ? 'Human confirmed' : p.state === 'UNKNOWN' ? 'No usable observation' : 'Needs review'}</small>{p.start_ms != null && <button className="vic-text-link" onClick={() => onSeek(p.start_ms! / 1000)}>See at {timecode(p.start_ms / 1000)}</button>}</dd></div>)}</dl></div>
    <p className="pc-meta">{blueprint.review.confirmed} confirmed · {blueprint.review.unreviewed} unreviewed · {blueprint.review.held} held apart</p>
    <div className="cal-style-events" aria-label="Observed edit style events">{blueprint.events.slice(0, 8).map(event => <button key={event.observation_id} onClick={() => onSeek(event.start_ms / 1000)}><time>{timecode(event.start_ms / 1000)}</time><span>{label(event.type)}<small>{event.modality} · {event.state === 'HUMAN_CONFIRMED' ? 'Confirmed' : 'Unreviewed'}</small></span></button>)}</div>
    <p className="pc-meta">{blueprint.event_count ? `Showing ${Math.min(8, blueprint.events.length)} of ${blueprint.event_count} observed events. Use the review queue below for the full set.` : 'No usable events in this frozen evidence. This does not establish that the video has no edits.'} Preview only; this does not change generated clips.</p>
  </details>
}
