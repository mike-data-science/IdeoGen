import type { Collection, CollectionItem } from './collectionWorkspace'
export type SourceState = 'DISCOVERED' | 'QUEUED' | 'DOWNLOADING' | 'DOWNLOADED' | 'INDEXING' | 'INDEXED' | 'ANALYZING' | 'READY' | 'WAITING_FOR_WORKER' | 'FAILED'
export type StageState = 'COMPLETE' | 'RUNNING' | 'WAITING' | 'FAILED'
export type SourceOperation = CollectionItem & {
  primary_state: SourceState; reason: string; progress: number | null; current_task: string
  flags: { media_available: boolean | null; transcript_ready: boolean | null; audio_ready: boolean | null; visual_ready: boolean | null; story_ready: boolean | null; match_ready: boolean; integrity_issue: boolean }
  stages: Record<'media' | 'transcript' | 'analysis' | 'index', { state: StageState }>
  modality_stages: Record<string, StageState | 'UNKNOWN'>
  worker_name?: string | null; acquisition_mode?: string | null
}
export type SourceSnapshot = { collection: Collection; items: SourceOperation[]; total: number; summary: Record<SourceState, number>; as_of: string; collection_status: string }
export type SourceDetail = { item: SourceOperation; technical: { record_id?: string; analysis_job_id?: string; canonical_url?: string; error?: { message?: string; code?: string }; artifact_refs?: Record<string, { sha256?: string }> } }
export type SourceFilter = 'All' | 'Ready' | 'Processing' | 'Downloading' | 'Waiting' | 'Failed'
export const sourceFilters: SourceFilter[] = ['All', 'Ready', 'Processing', 'Downloading', 'Waiting', 'Failed']
export function sourceGroup(state: SourceState): SourceFilter {
  if (state === 'INDEXED' || state === 'READY') return 'Ready'
  if (state === 'INDEXING' || state === 'ANALYZING') return 'Processing'
  if (state === 'DOWNLOADING') return 'Downloading'
  return state === 'FAILED' ? 'Failed' : 'Waiting'
}
export function sourceCounts(items: SourceOperation[]) {
  const counts: Record<SourceFilter, number> = { All: items.length, Ready: 0, Processing: 0, Downloading: 0, Waiting: 0, Failed: 0 }
  for (const item of items) counts[sourceGroup(item.primary_state)]++
  return counts
}
export function sourceList(items: SourceOperation[], filter: SourceFilter, sort: string) {
  const rank: Record<SourceState, number> = { DOWNLOADING: 0, ANALYZING: 1, INDEXING: 2, WAITING_FOR_WORKER: 3, FAILED: 4, QUEUED: 5, DOWNLOADED: 6, DISCOVERED: 7, INDEXED: 8, READY: 9 }
  return items.filter(item => filter === 'All' || sourceGroup(item.primary_state) === filter).sort((a, b) => {
    const difference = sort === 'title' ? (a.title || '').localeCompare(b.title || '') : sort === 'duration' ? (b.duration_s ?? -1) - (a.duration_s ?? -1) : sort === 'recent' ? (b.updated_at || '').localeCompare(a.updated_at || '') : rank[a.primary_state] - rank[b.primary_state]
    return difference || a.item_id.localeCompare(b.item_id)
  })
}
export const sourceStatusLabel = (state: SourceState) => ({ WAITING_FOR_WORKER: 'Waiting for laptop', DOWNLOADED: 'Downloaded', INDEXED: 'Indexed', READY: 'Ready', ANALYZING: 'Analyzing', INDEXING: 'Indexing', DOWNLOADING: 'Downloading', FAILED: 'Failed', QUEUED: 'Queued', DISCOVERED: 'Discovered' })[state]
