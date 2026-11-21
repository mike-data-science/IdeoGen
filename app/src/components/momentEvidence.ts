import type { SourceTrack } from './sourceTimeline'

export function momentEvidence(tracks: SourceTrack[], time: number) {
  return tracks.map(track => ({ name: track.name, event: track.events.find(event =>
    event.end > event.start ? time >= event.start && time < event.end : Math.abs(time - event.start) <= .5) || null }))
}
