import type { LearningProjection, LearningSection, DatasetHealth, ReferenceIntakeStatus } from './types'
import type { JobResults, JobSummary, ProjectLifecycle, LoopOverview, SetupState, SyncSummary, Campaign, CampaignFull, CampaignVideo, CampaignClip, CampaignMoment, AnalyzerVideoSummary, AnalyzerVideoDetail, CreatorPerformanceLabel, CreatorSelectionReason, CreatorSource, CreatorSourceDetail, CreatorSourceVideo, QueueSelectedResult, ResearchQueueItem, EditStyleProfile, GenerationConfig, LibraryItem, LibraryResponse, SourcePreview, SourceAddResult, SourceIntakeStart, SourceIntakeStatus, LibraryAnalysisStatus, SourceIntelligence, LibraryTranscript, LibraryStory, LibraryVisual, LibraryAudio, SourceRemovalCheck, ReferenceShortOverlay, ReferenceShortDetail } from './types'

import type { CreatorLookup, CatalogLibraryResult, CreatorCatalog, CreatorCatalogList, RepairLineageProjection, RepairRequestRecord, CompareProjection, ReviewDetailItem, ReviewQueueResponse, GoldClipsResponse } from './types'
import { isDemoMode } from './demo/transport'
import { sampleProject, sampleVideo } from './demo/data'

const API = '/api'

export class ClipEditConflict extends Error {}

async function writeJSON<T>(method: 'POST' | 'PUT', path: string, body?: unknown, editRevision?: string): Promise<T> {
  const res = await fetch(`${API}${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', ...(editRevision ? { 'If-Match': editRevision } : {}) },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (res.status === 412 && editRevision) throw new ClipEditConflict('This clip changed in another editor.')
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

const post = <T = unknown>(path: string, body?: unknown) => writeJSON<T>('POST', path, body)
const put = <T = unknown>(path: string, body: unknown, editRevision?: string) =>
  writeJSON<T>('PUT', path, body, editRevision)

async function get<T = unknown>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`)
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}


/* ---- WebSocket event bus (replaces Tauri's listen/emit) ---- */

type EventCallback = (payload: unknown) => void
const _listeners: Map<string, Set<EventCallback>> = new Map()
let _ws: WebSocket | null = null
let _wsReconnectTimer: ReturnType<typeof setTimeout> | null = null

function _ensureWs() {
  if (isDemoMode()) return
  if (_ws && (_ws.readyState === WebSocket.OPEN || _ws.readyState === WebSocket.CONNECTING)) return
  
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const host = window.location.host
  // If running via Vite dev server, vite.config.ts proxies /ws
  // If running in production, it will connect to the same origin
  const wsUrl = `${protocol}//${host}/ws`
  
  _ws = new WebSocket(wsUrl)
  _ws.onmessage = (ev) => {
    try {
      const data = JSON.parse(ev.data)
      // broadcast to all 'pipeline-event' listeners
      const cbs = _listeners.get('pipeline-event')
      if (cbs) cbs.forEach((cb) => cb({ payload: data }))
    } catch { /* ignore non-JSON */ }
  }
  _ws.onclose = () => {
    if (_wsReconnectTimer) clearTimeout(_wsReconnectTimer)
    _wsReconnectTimer = setTimeout(_ensureWs, 2000)
  }
  _ws.onerror = () => _ws?.close()
}

export function listen<T = unknown>(
  event: string,
  callback: (ev: { payload: T }) => void,
): Promise<() => void> {
  _ensureWs()
  if (!_listeners.has(event)) _listeners.set(event, new Set())
  const cbs = _listeners.get(event)!
  const cb = callback as EventCallback
  cbs.add(cb)
  return Promise.resolve(() => { cbs.delete(cb) })
}

/* ---- file URL helper ---- */

function fileUrl(absolutePath: string): string {
  if (isDemoMode() && /^\/(?:demo-media|showcase-media)\//.test(absolutePath)) return absolutePath
  // Convert an absolute filesystem path to a /media/ URL.
  // The backend serves files from IDEOGEN_HOME at /media/.
  // Paths look like: .../.ideogen/jobs/<id>/render_0.mp4
  const markers = ['.ideogen/', '.ideogen\\']
  for (const marker of markers) {
    const idx = absolutePath.indexOf(marker)
    if (idx !== -1) {
      const relative = absolutePath.slice(idx + marker.length).replace(/\\/g, '/')
      return `/media/${relative}`
    }
  }
  // fallback: try to use the path as-is
  return `/media/${absolutePath.replace(/\\/g, '/')}`
}

function overlayImageUrl(jobId: string, clipIndex: number, overlay: { id: string; image_path: string; source: string },
                         draft = false) {
  if (!overlay.image_path) return undefined
  if (isDemoMode()) return fileUrl(overlay.image_path)
  const query = new URLSearchParams({ overlay_id: overlay.id })
  if (draft) {
    query.set('draft_ref', overlay.image_path)
    if (overlay.source === 'upload') query.set('imported', 'true')
  }
  return `/api/jobs/${encodeURIComponent(jobId)}/clips/${clipIndex}/overlay-image?${query}`
}

function sourceMediaUrl(source?: { media_url?: string | null; media_path?: string } | null, projectDir?: string) {
  if (source?.media_url !== undefined) return source.media_url ?? undefined
  const path = source?.media_path
  if (!path) return undefined
  const legacyPath = projectDir && !/^(?:[/\\]|[a-z]:)/i.test(path) ? `${projectDir}/${path}` : path
  return fileUrl(legacyPath)
}

function originalClipUrl(output: { media_url?: string | null; path: string }) {
  return sourceMediaUrl({ media_url: output.media_url, media_path: output.path })
}

function clipPosterUrl(output: { thumbnail_url?: string | null; thumbnail_path?: string }) {
  return sourceMediaUrl({ media_url: output.thumbnail_url, media_path: output.thumbnail_path })
}

/* ---- API object ---- */

export const api = {
  learnedStyles: () => get<{styles:import('./components/LearnedStyles').LearnedStyle[]}>('/video-intelligence/learning/calibration/styles'),
  rebuildLearnedStyles: () => post<{styles:import('./components/LearnedStyles').LearnedStyle[]}>('/video-intelligence/learning/calibration/styles/rebuild'),
  resolveLegacyIntelligence: (route: import('./components/videoIntelligenceRoute').LegacyRoute) => get<{ state: string; destination: string | null; message: string }>(`/video-intelligence/legacy/resolve?${new URLSearchParams({ kind: route.kind || 'source', record_id: route.recordId || '', ...(route.contextId ? { context_id: route.contextId } : {}), ...(route.a ? { a: route.a } : {}), ...(route.b ? { b: route.b } : {}) })}`),
  researchActivity: (offset = 0) => get<import('./types').ResearchActivity>(`/video-intelligence/research-activity?offset=${offset}`),

  learning: (identity: string | null, section: LearningSection, offset = 0, batchId?: string) => get<LearningProjection>(`${identity ? '/video-intelligence/library/' + encodeURIComponent(identity) : '/video-intelligence'}/learning?section=${section}&offset=${offset}${batchId ? '&batch_id=' + encodeURIComponent(batchId) : ''}`),
  datasetHealth: () => get<DatasetHealth>('/video-intelligence/learning/health'),
  addReferenceUrls: (identity: string, body: unknown) => post<ReferenceIntakeStatus>(`/video-intelligence/library/${encodeURIComponent(identity)}/reference-intakes`, body),
  referenceIntake: (identity: string, batch: string) => get<ReferenceIntakeStatus>(`/video-intelligence/library/${encodeURIComponent(identity)}/reference-intakes/${encodeURIComponent(batch)}`),
  attachReferenceIntake: (identity: string, batch: string): Promise<ReferenceIntakeStatus> =>
    post<ReferenceIntakeStatus>(`/video-intelligence/library/${encodeURIComponent(identity)}/reference-intakes/${encodeURIComponent(batch)}/attach`),
  resumeReferenceIntake: (identity: string, batch: string) => post<ReferenceIntakeStatus>(`/video-intelligence/library/${encodeURIComponent(identity)}/reference-intakes/${encodeURIComponent(batch)}/resume`),
  uploadReferences: async (identity: string, items: unknown[], files: File[], options: unknown = {}) => {
    const form = new FormData(); form.append('items', JSON.stringify(items)); form.append('options', JSON.stringify(options)); files.forEach(file => form.append('files', file, file.name))
    const response = await fetch(`/api/video-intelligence/library/${encodeURIComponent(identity)}/reference-intakes/upload`, { method: 'POST', body: form })
    if (!response.ok) throw new Error(await response.text())
    return response.json() as Promise<ReferenceIntakeStatus>
  },

  lookupCreator: (source: string) => post<CreatorLookup>('/video-intelligence/creators/lookup', { source }),
  addCreator: (source: string) => post<{ state: string; creator_id: number; video_count?: number }>('/video-intelligence/creators', { source }),
  refreshCreatorCatalog: (id: string) => post<{ state: string; creator_id: number; video_count: number }>(`/video-intelligence/creators/${encodeURIComponent(id)}/refresh`),
  addCatalogToLibrary: (id: string, videoIds: number[]) => post<{ results: CatalogLibraryResult[] }>(`/video-intelligence/creators/${encodeURIComponent(id)}/library`, { video_ids: videoIds }),
  videoIntelligenceCreators: () => get<CreatorCatalogList>('/video-intelligence/creators'),
  videoIntelligenceCreator: (id: string) => get<CreatorCatalog>(`/video-intelligence/creators/${encodeURIComponent(id)}`),
  videoIntelligenceLibrary: (visibility: 'active' | 'archived' | 'all' = 'active') => get<LibraryResponse>(`/video-intelligence/library?visibility=${visibility}`),
  videoIntelligenceItem: (identityId: string) => get<LibraryItem>(`/video-intelligence/library/${encodeURIComponent(identityId)}`),
  libraryCompare: (identityId: string, a?: string, b?: string) => get<CompareProjection>(`/video-intelligence/library/${encodeURIComponent(identityId)}/compare${a && b ? '?' + new URLSearchParams({ short_a: a, short_b: b }) : ''}`),
  libraryReferenceDetail: (identityId: string, shortId: string) => get<ReferenceShortDetail>(`/video-intelligence/library/${encodeURIComponent(identityId)}/reference-shorts/${encodeURIComponent(shortId)}`),
  libraryRepairLineage: (identity: string, short: string) => get<RepairLineageProjection>(`/video-intelligence/library/${encodeURIComponent(identity)}/reference-shorts/${encodeURIComponent(short)}/lineage`),
  libraryCreateRepair: (identity: string, short: string, body: { repair_request_id: string; triggering_review_id: string; requested_changes: { dimension: string }[]; reason_tags: string[]; note: string | null }) => post<RepairRequestRecord>(`/video-intelligence/library/${encodeURIComponent(identity)}/reference-shorts/${encodeURIComponent(short)}/repair-requests`, body),
  videoIntelligenceReviews: (query: string) => get<ReviewQueueResponse>(`/video-intelligence/review?${query}`),
  videoIntelligenceReview: (shortId: string) => get<ReviewDetailItem>(`/video-intelligence/review/${encodeURIComponent(shortId)}`),
  libraryReferenceShorts: (identityId: string) => get<ReferenceShortOverlay>(`/video-intelligence/library/${encodeURIComponent(identityId)}/reference-shorts`),
  libraryAudio: (identityId: string) => get<LibraryAudio>(`/video-intelligence/library/${encodeURIComponent(identityId)}/audio`),
  libraryVisual: (identityId: string) => get<LibraryVisual>(`/video-intelligence/library/${encodeURIComponent(identityId)}/visual`),
  libraryStory: (identityId: string) => get<LibraryStory>(`/video-intelligence/library/${encodeURIComponent(identityId)}/story`),
  libraryTranscript: (identityId: string) => get<LibraryTranscript>(`/video-intelligence/library/${encodeURIComponent(identityId)}/transcript`),
  analyzeLibrarySource: (identityId: string) => post<LibraryAnalysisStatus>(`/video-intelligence/library/${encodeURIComponent(identityId)}/analyze`),
  archiveLibrarySource: (identityId: string) => post<{ visibility_state: 'archived' }>(`/video-intelligence/library/${encodeURIComponent(identityId)}/archive`),
  restoreLibrarySource: (identityId: string) => post<{ visibility_state: 'active' }>(`/video-intelligence/library/${encodeURIComponent(identityId)}/restore`),
  librarySourceRemovalCheck: (identityId: string) => get<SourceRemovalCheck>(`/video-intelligence/library/${encodeURIComponent(identityId)}/removal-check`),
  removeLibrarySource: (identityId: string) => post<{ status: 'removed'; identity_id: string }>(`/video-intelligence/library/${encodeURIComponent(identityId)}/remove`, { confirmed: true }),
  librarySourceIntelligence: (identityId: string) => get<SourceIntelligence>(`/video-intelligence/library/${encodeURIComponent(identityId)}/intelligence`),
  retryLibraryAnalysis: (identityId: string) => post<LibraryAnalysisStatus>(`/video-intelligence/library/${encodeURIComponent(identityId)}/retry`),
  libraryAnalysisStatus: (identityId: string) => get<LibraryAnalysisStatus>(`/video-intelligence/library/${encodeURIComponent(identityId)}/analysis-status`),
  previewLibrarySource: (url: string) => post<SourcePreview>('/video-intelligence/sources/preview', { url }),
  addLibrarySource: (url: string, allowProbable = false) => post<SourceIntakeStart>('/video-intelligence/sources', { url, allow_probable: allowProbable }),
  acquireLibrarySource: (identityId: string) => post<SourceIntakeStart>(`/video-intelligence/library/${encodeURIComponent(identityId)}/acquire`),
  librarySourceIntake: (intakeId: string) => get<SourceIntakeStatus>(`/video-intelligence/sources/intakes/${encodeURIComponent(intakeId)}`),
  uploadLibrarySource: async (file: File, title: string, creator: string): Promise<SourceAddResult> => {
    const form = new FormData()
    form.append('file', file)
    form.append('title', title)
    form.append('creator', creator)
    const response = await fetch(`${API}/video-intelligence/sources/upload`, { method: 'POST', body: form })
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      throw new Error(body.detail || 'Could not add this file to Library.')
    }
    return response.json()
  },
  uploadVideo: async (file: File, llm: string, gemini_model: string, captions: string, asr_model: string, generation_config?: GenerationConfig) => {
    const formData = new FormData()
    formData.append('video', file)
    formData.append('llm', llm)
    formData.append('gemini_model', gemini_model)
    formData.append('captions', captions)
    formData.append('asr_model', asr_model)
    if (generation_config) formData.append('generation_config', JSON.stringify(generation_config))
    const res = await fetch(`${API}/jobs/upload`, {
      method: 'POST',
      body: formData,
    })
    if (!res.ok) throw new Error(await res.text())
    return res.json()
  },
  runJob: (source: string, llm: string, gemini_model: string, captions: string, asr_model: string, caption_color?: string, generation_config?: GenerationConfig) =>
    post<{ ok: boolean; job_id: string }>('/jobs', { source, llm, gemini_model, captions, asr_model, caption_color, generation_config }),
  listStyleProfiles: () => get<{ profiles: EditStyleProfile[] }>('/style-profiles'),
  getStyleProfile: (profileId: string) => get<EditStyleProfile>(`/style-profiles/${encodeURIComponent(profileId)}`),
  getGenerationConfig: (jobId: string) => get<{ job_id: string; config: GenerationConfig; resolved_config: GenerationConfig }>(`/jobs/${encodeURIComponent(jobId)}/generation-config`),
  saveGenerationConfig: (jobId: string, config: GenerationConfig) => put(`/jobs/${encodeURIComponent(jobId)}/generation-config`, config),
  previewGenerationConfig: (jobId: string, config?: GenerationConfig) => post<{ resolved_config: GenerationConfig }>(`/jobs/${encodeURIComponent(jobId)}/generation-config/preview`, config),
  resumeJob: (jobId: string, llm?: string, gemini_model?: string, captions?: string, camera?: string, asr_model?: string) =>
    post<void>(`/jobs/${jobId}/resume`, { llm, gemini_model, captions, camera, asr_model }),
  jobResults: (jobId: string) => get<JobResults>(`/jobs/${jobId}/results`),
  jobLifecycle: (jobId: string) => get<ProjectLifecycle>(`/jobs/${encodeURIComponent(jobId)}/lifecycle`),
  listJobs: () => get<JobSummary[]>('/jobs'),
  previewUrl: (jobId: string, clipIndex: number, revision = 0) =>
    isDemoMode() && sampleProject(jobId) ? sampleVideo(jobId) : `${API}/jobs/${encodeURIComponent(jobId)}/clips/${clipIndex}/preview?v=${revision}`,
  downloadUrl: (jobId: string, clipIndex: number) =>
    isDemoMode() && sampleProject(jobId) ? sampleVideo(jobId) : `${API}/jobs/${encodeURIComponent(jobId)}/clips/${clipIndex}/download`,
  saveGeminiKey: (key: string) => post<boolean>('/settings/gemini-key', { key }),
  savePexelsKey: (key: string) => post<boolean>('/settings/pexels-key', { key }),
  setupState: () => get<SetupState>('/setup'),
  checkOllama: () => get<{ running: boolean; models: string[] }>('/ollama/status'),
  listAnalyzerVideos: () => get<AnalyzerVideoSummary[]>('/analyzer/videos'),
  analyzerVideo: (jobId: string) => get<AnalyzerVideoDetail>(`/analyzer/videos/${encodeURIComponent(jobId)}`),
  listCreatorSources: () => get<CreatorSource[]>('/analyzer/sources'),
  addCreatorSource: (source: string) => post<CreatorSourceDetail>('/analyzer/sources', { source }),
  refreshCreatorSource: (id: number) => post<CreatorSourceDetail>(`/analyzer/sources/${id}/refresh`),
  creatorSource: (id: number) => get<CreatorSourceDetail>(`/analyzer/sources/${id}`),
  setCreatorVideoPerformance: (id: number, label: CreatorPerformanceLabel | null) => put<CreatorSourceVideo>(`/analyzer/source-videos/${id}/performance`, { label }),
  setCreatorVideoReferences: (id: number, reference?: boolean, editing_reference?: boolean) => put<CreatorSourceVideo>(`/analyzer/source-videos/${id}/references`, { reference, editing_reference }),
  setCreatorSelection: (creatorId: number, videoIds: number[], selected: boolean, reason: CreatorSelectionReason | null = null) => put<CreatorSourceDetail>(`/analyzer/sources/${creatorId}/selection`, { video_ids: videoIds, selected, reason }),
  clearCreatorSelection: (creatorId: number) => post<CreatorSourceDetail>(`/analyzer/sources/${creatorId}/selection/clear`),
  autoSelectCreatorSample: (creatorId: number) => post<CreatorSourceDetail>(`/analyzer/sources/${creatorId}/selection/auto`),
  queueSelectedCreatorVideos: (creatorId: number) => post<QueueSelectedResult>(`/analyzer/sources/${creatorId}/research-queue`),
  listResearchQueue: () => get<ResearchQueueItem[]>('/analyzer/research-queue'),
  retryResearchQueueItem: (itemId: number) => post<ResearchQueueItem>(`/analyzer/research-queue/${itemId}/retry`),
  exportClip: (jobId: string, clipIndex: number, title?: string) => {
    // Trigger a browser download
    const params = new URLSearchParams()
    if (title) params.set('title', title)
    const url = isDemoMode() && sampleProject(jobId) ? sampleVideo(jobId) : `${API}/jobs/${jobId}/clips/${clipIndex}/download?${params}`
    const a = document.createElement('a')
    a.href = url
    a.download = `${title || 'clip'}.mp4`
    a.click()
    return Promise.resolve(url)
  },

  // Edit commands
  editTool: <T = unknown>(jobId: string, editCmd: string, body?: Record<string, unknown>) =>
    post<T>(`/jobs/${jobId}/edit/${editCmd}`, body),
  runEditRender: (jobId: string, clipIndex: number, revision?: string) =>
    writeJSON('POST', `/jobs/${jobId}/clips/${clipIndex}/render`, undefined, revision),
  submitClipFeedback: (jobId: string, clipIndex: number, label: 'approved' | 'rejected' | 'neutral', reason?: string) =>
    post<{ ok: boolean; feedback: Record<string, unknown> }>(`/jobs/${jobId}/clips/${clipIndex}/feedback`, { label, reason }),
  saveClipEdits: (jobId: string, edits: Record<string, unknown>, revision?: string) =>
    put<{ ok: boolean; edit_revision?: string }>(`/jobs/${jobId}/edits`, edits, revision),

  // Instagram
  igStatus: () => get<{ connected: boolean; username?: string }>('/instagram/status'),
  igConnect: async (appId: string, appSecret: string): Promise<{ ok: boolean; username?: string }> => {
    // Reserve a tab during the click so popup blockers do not block OAuth later.
    const approval = window.open('about:blank', '_blank')
    if (!approval) throw new Error('Allow popups for Ideogen, then try Connect again.')
    approval.opener = null
    let completed = false
    try {
      const res = await fetch(`${API}/instagram/connect`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ appId, appSecret }),
      })
      if (!res.ok || !res.body) throw new Error('Could not start Instagram connection. Try again.')
      const reader = res.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      try {
        while (true) {
          const { value, done } = await reader.read()
          buffer += decoder.decode(value, { stream: !done })
          const lines = buffer.split('\n')
          buffer = lines.pop() ?? ''
          for (const line of lines) {
            if (!line.trim()) continue
            const event = JSON.parse(line) as { authorization_url?: string; ok?: boolean; username?: string; error?: string }
            if (event.authorization_url) {
              const url = new URL(event.authorization_url)
              if (url.origin !== 'https://www.instagram.com' || url.pathname !== '/oauth/authorize') {
                throw new Error('Invalid Instagram authorization address.')
              }
              if (approval.closed) throw new Error('Approval tab was closed. Try Connect again.')
              approval.location.href = url.href
            }
            if (event.error) throw new Error(event.error)
            if (event.ok) {
              completed = true
              return { ok: true, username: event.username }
            }
          }
          if (done) throw new Error('Instagram connection ended before approval completed. Try again.')
        }
      } finally {
        await reader.cancel()
        reader.releaseLock()
      }
    } finally {
      if (!completed && !approval.closed) approval.close()
    }
  },
  igSync: () => post<SyncSummary>('/instagram/sync'),
  igOverview: () => get<LoopOverview>('/instagram/overview'),
  igLink: (jobId: string, clip: number, mediaId: string, source: 'manual' | 'match_confirmed', platform?: 'instagram' | 'youtube' | 'tiktok') =>
    post<{ ok: boolean }>('/instagram/link', { job_id: jobId, clip, media_id: mediaId, source, platform }),
  igUnlink: (mediaId: string) =>
    post<{ ok: boolean }>('/instagram/unlink', { media_id: mediaId }),
  igReject: (mediaId: string, jobId: string, clip: number) =>
    post<{ ok: boolean }>('/instagram/reject', { media_id: mediaId, job_id: jobId, clip }),
  loopStatus: (platform: 'instagram' | 'youtube' | 'tiktok') =>
    get<{ connected: boolean; username?: string; channel_url?: string }>(`/loop/${platform}/status`),
  loopConnect: (platform: 'youtube' | 'tiktok', channel: string) =>
    post<{ ok: boolean; username?: string; channel_url?: string }>(`/loop/${platform}/connect`, { channel }),
  loopDisconnect: (platform: 'instagram' | 'youtube' | 'tiktok') =>
    post<{ ok: boolean }>(`/loop/${platform}/disconnect`),
  loopSync: (platform: 'instagram' | 'youtube' | 'tiktok') =>
    post<SyncSummary>(`/loop/${platform}/sync`),
  loopOverview: (platform: 'instagram' | 'youtube' | 'tiktok') =>
    get<LoopOverview>(`/loop/${platform}/overview`),

  // Campaigns
  listCampaigns: () => get<Campaign[]>('/campaigns'),
  createCampaign: (name: string, description?: string, rules?: string) =>
    post<Campaign>('/campaigns', { name, description, rules }),
  getCampaign: (id: string) => get<CampaignFull>(`/campaigns/${id}`),
    refreshCampaignVideo: (campaignId: string, videoId: number) =>
      post<{ ok: boolean; job_id: string; message: string }>(`/campaigns/${campaignId}/videos/${videoId}/refresh`),
  updateCampaign: (id: string, name?: string, description?: string, rules?: string) =>
    put<{ ok: boolean }>(`/campaigns/${id}`, { name, description, rules }),
  deleteCampaign: (id: string) =>
    fetch(`${API}/campaigns/${id}`, { method: 'DELETE' }).then(r => r.json()),
    
  addCampaignVideo: (id: string, url: string) =>
    post<CampaignVideo>(`/campaigns/${id}/videos`, { url }),
  deleteCampaignVideo: (campaignId: string, videoId: number) =>
    fetch(`${API}/campaigns/${campaignId}/videos/${videoId}`, { method: 'DELETE' }).then(r => r.json()),
    
  getCampaignTranscripts: (id: string, q?: string) => {
    const params = new URLSearchParams()
    if (q) params.set('q', q)
    return get<unknown[]>(`/campaigns/${id}/transcripts?${params}`)
  },
    
  addCampaignClip: (id: string, clip: Partial<CampaignClip>) =>
    post<CampaignClip>(`/campaigns/${id}/clips`, clip),
  updateCampaignClip: (campaignId: string, clipId: number, clip: Partial<CampaignClip>) =>
    put<{ ok: boolean }>(`/campaigns/${campaignId}/clips/${clipId}`, clip),
  deleteCampaignClip: (campaignId: string, clipId: number) =>
    fetch(`${API}/campaigns/${campaignId}/clips/${clipId}`, { method: 'DELETE' }).then(r => r.json()),
    
  analyzeClip: (id: string, url: string, role: 'mine' | 'competitor' = 'competitor', settings?: { download: boolean; transcribe: boolean; analyze: boolean }) =>
    post<{ ok: boolean; message: string }>(`/campaigns/${id}/clips/analyze`, { url, role, settings }),
    
  importAnalyticsCsv: (id: string, file: File) => {
    return file.text().then(text => 
      fetch(`${API}/campaigns/${id}/clips/import-csv`, {
        method: 'POST',
        headers: { 'Content-Type': 'text/csv' },
        body: text
      }).then(r => r.json())
    )
  },
    
  analyzeCampaign: (id: string, options?: { llm_mode?: string, gemini_model?: string, video_urls?: string[] }) =>
    post<{ ok: boolean }>(`/campaigns/${id}/analyze`, options || {}),
  getCampaignMoments: (id: string, unclipped?: boolean) => {
    const params = new URLSearchParams()
    if (unclipped) params.set('unclipped', 'true')
    return get<CampaignMoment[]>(`/campaigns/${id}/moments?${params}`)
  },
  getCampaignHooks: (id: string) =>
    get<unknown[]>(`/campaigns/${id}/hooks`),
  getCampaignInsights: (id: string) =>
    get<{ feature_weights: Record<string, number>; feedback: { total: number; approvals: number; rejections: number; net: number } }>(`/campaigns/${id}/insights`),
    
  // Analyzer
  getVideoRanking: (id: string) =>
    get<Array<{ video_url: string; clip_potential: number; total_score: number }>>(`/campaigns/${id}/analyzer/video-ranking`),
  getHookRecommendations: (id: string) =>
    get<{ recommendation: string; visual_score: number; audio_score: number }>(`/campaigns/${id}/analyzer/hook-recommendations`),
  getCompetitorMatches: (campaignId: string, videoUrl: string) =>
    get<Array<{ clip_url: string; competitor_text: string; visual_hook: string; matched_in_video: string; start_sec: number; end_sec: number; confidence: number }>>(`/campaigns/${campaignId}/competitor-matches?video_url=${encodeURIComponent(videoUrl)}`),
  improveHook: (campaignId: string, matched_transcript: string, competitor_visual_hook: string) =>
    post<{ visual_hooks: string[], audio_hooks: string[] }>(`/campaigns/${campaignId}/analyzer/improve-hook`, { matched_transcript, competitor_visual_hook }),
  searchHashtag: (campaignId: string, hashtag: string) =>
    post<{ ok: boolean, message: string }>(`/campaigns/${campaignId}/hashtag-search`, { hashtag }),

  getGoldClips: () =>
    get<GoldClipsResponse>('/gold-clips'),

  deleteJob: async (jobId: string) => {
    const response = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`, { method: 'DELETE' })
    if (!response.ok) throw new Error(await response.text())
    return response.json()
  },

  fileUrl,
  overlayImageUrl,
  sourceMediaUrl,
  originalClipUrl,
  clipPosterUrl,
}
