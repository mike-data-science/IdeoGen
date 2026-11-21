import type { AnalyzerQuality } from './AnalyzerQuality'
export type Evidence = Record<string, unknown>
export type Alignment = { retained: { source_start_ms: number; source_end_ms: number; final_start_ms: number; final_end_ms: number; decision: string }[]; verified_removed: { source_start_ms: number; source_end_ms: number }[]; retained_count: number; verified_removed_count: number; unresolved_count: number }
export type CollectionItem = { acquisition_analysis_pending?: boolean; waiting_for_sources?: boolean; alignment?: Alignment; source_spans?: Alignment['retained']; item_id: string; updated_at?: string; title?: string; role: string; state: string; platform?: string; creator?: string; duration_s?: number | null; thumbnail?: string | null; media?: unknown; media_available?: boolean; artifact_refs?: Record<string, unknown>; coverage?: Record<string, { status: string }>; analysis?: unknown; source_identity_id?: string; record_id?: string; linked_reference_count?: number; linked_references?: CollectionItem[]; matched_source?: CollectionItem; matched_source_id?: string; match?: { verdict: string; alignment_coverage?: number }; error?: { code?: string; message: string }; cache?: { job_id?: string }; trust_tier?: string }
export type Preview = { platforms: Record<string, { status: string; references: number | null; sources: number | null }>; social_items_discovered: number; youtube_long_form_discovered: number; already_cached: number; already_transcribed: number; already_analyzed: number; need_download: number; estimated_source_hours: number; discovery_complete: boolean }
export type Collection = { scheduling_cursor?: number; integrity_summary?: { repaired: number; needs_attention: number }; quality?: AnalyzerQuality; collection_id: string; name: string; created_at?: string; status: string; inputs: { value: string; role: string; kind: string }[]; preview?: Preview; statistics: Record<string, number>; summary?: { sources: number; references: number; matched_pairs: number; probable: number; platforms: string[]; covers: CollectionItem[]; issues: { platform: string; status: string; count: number; details?: string; action: string }[]; progress: { id: string; label: string; done: number; total: number | null }[] } }
export type Detail = { item: CollectionItem; evidence: Evidence; alignment: Alignment }
export type WorkspaceView = 'Overview' | 'Sources' | 'References' | 'Matches' | 'Insights'
export const views: WorkspaceView[] = ['Overview', 'Sources', 'References', 'Matches', 'Insights']
export const panels = ['Story', 'Transcript', 'Visual', 'Audio', 'Motion', 'B-roll', 'Source match', 'Reverse engineering', 'DNA'] as const
export const active = (status?: string) => status === 'RUNNING' || status === 'QUEUED'
export const label = (value: string | undefined) => value ? value.replaceAll('_', ' ').toLowerCase().replace(/^./, c => c.toUpperCase()) : 'Unknown'
export const platformName = (value?: string) => ({ youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok' })[value || ''] || 'Local video'
export const record = (value: unknown): Evidence => value && typeof value === 'object' && !Array.isArray(value) ? value as Evidence : {}
export const records = (value: unknown): Evidence[] => Array.isArray(value) ? value.filter(v => v && typeof v === 'object') as Evidence[] : []
export const number = (value: unknown): number | null => typeof value === 'number' && Number.isFinite(value) ? value : null
export const known = (value: number | null | undefined) => value == null ? 'Unknown' : value.toLocaleString()
export function timecode(seconds: number | null | undefined) { if (seconds == null || !Number.isFinite(seconds)) return 'Unknown duration'; const total = Math.round(seconds); return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}` }
export function hours(value: number) { const minutes = Math.round(value * 60); return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, '0')}m` }
export function matchLabel(item: CollectionItem) { if (item.waiting_for_sources) return 'Waiting for sources'; return ({ EXACT_SOURCE: 'Exact', PROBABLE_SOURCE: 'Probable', AMBIGUOUS: 'Ambiguous', NO_MATCH: 'Unmatched' })[item.match?.verdict || ''] || 'Awaiting match' }
export function readWorkspace(hash: string): { view: WorkspaceView; itemId: string | null } { const p = new URLSearchParams(hash.split('?')[1] || ''); return { view: views.find(v => v.toLowerCase() === p.get('view')) || 'Overview', itemId: p.get('item') } }
export function workspaceHash(cid: string, view: WorkspaceView, itemId?: string | null) { const params = new URLSearchParams(); if (view !== 'Overview') params.set('view', view.toLowerCase()); if (itemId) params.set('item', itemId); return `#video-intelligence/collections/${encodeURIComponent(cid)}${params.size ? '?' + params : ''}` }
export type TimelineEvent = { id: string; track: string; start: number; end: number; text: string; confidence: number | null; uncertain: boolean; raw: Evidence }
export function evidenceEvents(evidence: Evidence): TimelineEvent[] {
  const result: TimelineEvent[] = [], observed = record(evidence.observations), grammar = record(evidence.visual_grammar), dna = record(evidence.reference_dna), audio = record(evidence.audio)
  const push = (track: string, items: Evidence[], text: (r: Evidence) => string) => items.forEach((r, i) => {
    const start = number(r.start_ms) ?? number(r.timestamp_ms) ?? (number(r.start) == null ? null : Number(r.start) * 1000)
    const end = number(r.end_ms) ?? (number(r.end) == null ? start : Number(r.end) * 1000)
    if (start == null || end == null || start < 0 || end < start) return
    const confidence = number(r.confidence)
    result.push({ id: `${track}-${String(r.id || r.event_id || i)}`, track, start: start / 1000, end: end / 1000, text: text(r), confidence, uncertain: ['candidate','unknown','CANDIDATE','SUPPORTED','UNKNOWN'].includes(String(r.status || r.verification_state)) || (confidence != null && confidence < .75), raw: r })
  })
  const v2 = record(evidence.multimodal_v2), tracks = record(record(v2.timeline).tracks)
  if (Object.keys(tracks).length) {
    for (const [name, track] of [['story','Story'],['speech','Speech'],['music','Music'],['sfx','SFX'],['caption','Captions'],['graphics','Text/Graphics'],['motion','Motion'],['broll','B-roll'],['scene','Cuts'],['layout','Visual']] as const)
      push(track, records(tracks[name]), r => String(r.text || (track === 'Story' ? r.role || r.primary_story_role : null) || (track === 'B-roll' ? `${label(String(r.mode))} · ${label(String(r.semantic_type))}` : r.type || r.layout || track)))
    push('Operations',records(record(v2.operations).operations),r => label(String(r.type || 'unknown')))
    return result.sort((a,b) => a.start - b.start || a.track.localeCompare(b.track) || a.id.localeCompare(b.id))
  }
  push('Story', records(record(observed.story_semantics).semantic_units), r => String(r.semantic_summary || r.primary_story_role || 'Story unit'))
  push('Speech', records(record(evidence.transcript).segments), r => String(r.text || 'Speech'))
  push('Music', records(audio.music_regions || audio.music_segments), () => 'Background music observation')
  push('SFX', records(audio.sfx_events), r => label(String(r.subtype || r.type || 'Audio event')))
  push('Captions', records(record(observed.caption_system).caption_tracks), r => String(r.text || 'Caption observation'))
  push('Motion', records(grammar.motion_observations || record(dna.motion).observations || record(observed.source_editing).motion_events), r => label(String(r.type || 'Unknown motion')))
  push('B-roll', records(grammar.broll_observations || record(dna.broll).observations), r => `${label(String(r.mode || 'unknown'))} · ${label(String(r.semantic_relation || 'unknown'))}`)
  const cuts = Array.isArray(grammar.cuts_ms) ? grammar.cuts_ms.map(ms => ({ start_ms: ms, end_ms: ms })) : records(record(observed.source_editing).cuts)
  push('Cuts', cuts, () => 'Shot boundary')
  const seen = new Set<string>()
  return result.sort((a, b) => a.start - b.start || a.track.localeCompare(b.track) || a.id.localeCompare(b.id)).filter(r => { const key = `${r.track}:${r.start}:${r.end}:${r.text}`; if (seen.has(key)) return false; seen.add(key); return true })
}
export function insightValue(value: unknown, suffix = '') { const n = number(record(value).value); return n == null ? 'Unknown' : `${n}${suffix}` }
export function referenceInputKind(value: string): 'creator' | 'url' {
  try {
    const url = new URL(value), path = url.pathname.replace(/\/$/, '')
    if (/(^|\.)youtube\.com$/.test(url.hostname) && /^\/(?:@[^/]+|(?:channel|c|user)\/[^/]+)(?:\/(?:shorts|videos))?$/.test(path)) return 'creator'
    if (/(^|\.)instagram\.com$/.test(url.hostname) && /^\/[^/]+(?:\/reels)?$/.test(path) && !/^\/(?:p|reel|explore)(?:\/|$)/.test(path)) return 'creator'
    if (/(^|\.)tiktok\.com$/.test(url.hostname) && /^\/@[^/]+$/.test(path)) return 'creator'
  } catch { /* Backend validation remains authoritative. */ }
  return 'url'
}
