import type { Clip, JobResults, JobSummary, LoopOverview, LoopPlatform, ProjectLifecycle } from '../types'
import { DEFAULT_CAPTION_PRESET } from '../creativePresets'
import { correctedCaption, type CaptionCorrection } from '../components/captionCorrections'
import { projectSourceTime } from '../design-system/editEvidence'

const now = Math.floor(Date.now() / 1000)
export const sampleProjects = [
  { key: 'conversation', title: 'The conversation worth having', category: 'Podcast', poster: 'interview-source.webp', portrait: 'interview-vertical.webp', clips: ['The advice nobody gives you', 'Start before you feel ready', 'A different way to think about success', 'The small decision that changes everything'] },
  { key: 'gaming', title: 'One stream. A hundred good moments.', category: 'Gaming', poster: 'gaming-source.webp', portrait: 'gaming-split.webp', clips: ['The comeback nobody saw coming', 'One more round', 'Wait for the final play'] },
  { key: 'football', title: 'More than a beautiful game', category: 'Sports', poster: 'football-source.webp', portrait: 'football-edit.webp', clips: ['The moment the game changed', 'Watch the space, not the ball', 'One touch. A completely different game.'] },
  { key: 'story', title: 'Stories that stay with you', category: 'Storytelling', poster: 'story.webp', portrait: 'story.webp', clips: ['It started with a simple question', 'The part of the story you missed', 'Sometimes the smallest things matter most'] },
  { key: 'creative', title: 'Make something worth sharing', category: 'Creative', poster: 'kinetic.webp', portrait: 'kinetic.webp', clips: ['Your next idea is already here', 'Keep the good part', 'Make room for something different'] },
  { key: 'interview', title: 'Behind the next big idea', category: 'Interview', poster: 'interview-hook.webp', portrait: 'interview-payoff.webp', clips: ['A better question changes everything', 'What happens after the first yes', 'The lesson that took ten years'] },
] as const
export const sampleId = (key: string) => `demo-${key}`
export const sampleProject = (id: string) => sampleProjects.find(project => sampleId(project.key) === id)
export const sampleVideo = (id: string, source = false) => `/demo-media/${sampleProject(id)?.key || 'conversation'}-${source ? 'source' : 'clip'}.mp4`
export const samplePoster = (id: string, vertical = false) => `/showcase-media/frames/${sampleProject(id)?.[vertical ? 'portrait' : 'poster'] || 'interview-source.webp'}`

export function demoJobs(): JobSummary[] {
  return sampleProjects.map((project, index) => ({
    id: sampleId(project.key), title: project.title, source: `https://example.com/demo/${project.key}`,
    ingested: true, rendered: true, completed: true, status: 'done', clip_count: project.clips.length,
    duration_sec: 120, thumbnail_url: samplePoster(sampleId(project.key)),
    created_at: now - index * 86400, completed_stages: ['ingest', 'asr', 'candidates', 'score', 'camera', 'render'],
  }))
}

const passage = 'The most useful thing I learned was to start with one small idea. You do not need a perfect plan. You need a moment that makes somebody stop, think, and feel something. That is where the story begins. Keep the part that matters and let the rest go.'
export function demoWords(index: number) {
  return passage.split(' ').map((word, i, words) => ({ word, start: index * 30 + i * 30 / words.length, end: index * 30 + (i + .85) * 30 / words.length, speaker: i < 25 ? 0 : 1 }))
}

export function demoResults(id: string): JobResults {
  const project = sampleProject(id) || sampleProjects[0]
  const clips: Clip[] = project.clips.map((headline, index) => ({
    start: index * 30, end: (index + 1) * 30, headline, hook_line: headline,
    summary: `${headline}. An illustrative, pre-filled moment for exploring the clip review and editor. No AI analysis was run.`,
    score: 94 - index * 7, best_platform: index % 2 ? 'reels' : 'shorts',
    platform_scores: { reels: 91 - index * 5, tiktok: 94 - index * 6, shorts: 96 - index * 7 },
    subscores: { hook: 9.2 - index * .4, curiosity_gap: 8.8, value: 8.6, funniness: 7.2, shock: 6.7, pacing: 9, payoff: 8.7 },
    adjustments: [], signals_fired: ['clear_hook', 'self_contained', 'emotional_turn'], signals_missing: [], confidence: 'demo',
    why_it_hits: ['A clear opening gives the moment context.', 'A complete thought makes the ending easy to follow.'],
    risk_flags: ['Illustrative demo scores, not real analysis.'], story_angle: 'One idea, one clear takeaway',
    arousal_pct: .76, heatmap_pct: .82, curve_score: .88, music: null,
  }))
  return {
    job_id: id, dir: '/demo-media', cached_source_available: true,
    ingest: { title: project.title, media_path: sampleVideo(id, true), probe: { duration_sec: 120, width: 960, height: 540 }, heatmap: null },
    score: { clips, llm_mode: 'demo', model: 'Illustrative sample data', scored_count: clips.length },
    render: { caption_preset: DEFAULT_CAPTION_PRESET, emoji_ok: false, outputs: clips.map((clip, index) => ({ clip: index, path: sampleVideo(id), thumbnail_path: samplePoster(id, true), score: clip.score, best_platform: clip.best_platform, duration: 30, words: 51, event_tags: 3 })) },
    events: { counts: { scene_cut: 3, speech: 4 }, timeline: [], arousal_source: 'demo' },
    candidates: { count: clips.length, effective_weights: {}, heatmap_present: false },
  }
}

export function demoLifecycle(id: string): ProjectLifecycle {
  const job = demoJobs().find(item => item.id === id) || demoJobs()[0]
  return {
    job_id: id, title: job.title, source: job.source!, thumbnail_url: job.thumbnail_url,
    status: 'done', progress: 1, clip_count: job.clip_count, rendered: true,
    stages: ['Prepare source', 'Transcribe audio', 'Choose moments', 'Score clips', 'Frame the video', 'Render clips'].map((label, i) => ({ id: ['ingest', 'asr', 'candidates', 'score', 'camera', 'render'][i], label, state: 'completed', progress: 1, message: 'Pre-filled sample. No processing was performed.', runtime_sec: 12 + i * 3 })),
  }
}

type SampleBounds = { start: number; end: number; cut_policy?: string; retained_ranges?: number[][] | null }

export function demoPausePreview(edit: SampleBounds) {
  const ranges = edit.cut_policy === 'inherit' && edit.retained_ranges?.length
    ? edit.retained_ranges : [[edit.start, edit.end]]
  return { ranges, cuts: [] }
}

export function demoFramingPreview(edit: SampleBounds) {
  return { trajectory: { fps: 25, frames: [[328, 0, 304, 540]],
    source_start: edit.start, source_end: edit.end, clock: 'source' } }
}

export function demoCaptionPreview(index: number, edit: SampleBounds & { caption_corrections?: CaptionCorrection[] }) {
  const ranges = demoPausePreview(edit).ranges.map(([start, end]) => [start, end] as const)
  const cues = demoWords(index).flatMap(word => {
    const range = ranges.find(([start, end]) => word.start < end && word.end > start)
    if (!range) return []
    const start = projectSourceTime(Math.max(word.start, range[0]), ranges).time
    const end = start + (Math.min(word.end, range[1]) - Math.max(word.start, range[0]))
    return [{ start, end, words: [correctedCaption(word, edit.caption_corrections ?? [])], active: null }]
  })
  return { style: null, cues }
}

export function demoEditContext(id: string, index: number, savedEdit?: unknown) {
  const start = index * 30, end = start + 30
  const edit = (savedEdit as SampleBounds | undefined) || {
    start, end, caption_preset: DEFAULT_CAPTION_PRESET, camera_mode: 'locked',
    remove_dead_space: true, disabled_cuts: [], kept_pauses: [], overlays: [],
  }
  return {
    ok: true, window: { start: Math.max(0, start - 5), end: Math.min(120, end + 5) }, media_path: sampleVideo(id, true),
    probe: { width: 960, height: 540 }, trajectory: null,
    edit, pause_preview: demoPausePreview(edit),
    words: demoWords(index), rms: Array.from({ length: 1200 }, (_, i) => .2 + Math.abs(Math.sin(i * .27) * Math.cos(i * .043)) * .6), rms_grid: .1,
    events: [{ type: 'scene_cut', start: start + 8, end: start + 8.1 }, { type: 'speech', start, end }], auto_cuts: [],
    run_caption_preset: DEFAULT_CAPTION_PRESET, edit_timeline: { duration_ms: 30000, edit_decisions:{retained_ranges_ms:[[start*1000,end*1000]]}, editorial_decisions: { callouts_scheduled: [], sfx_scheduled: [] }, overlay_track: [], sfx_track: [], music_track: [] },
  }
}

export function demoOverview(platform: LoopPlatform): LoopOverview {
  const factor = platform === 'youtube' ? 1 : platform === 'tiktok' ? 1.5 : .7
  return {
    platform, connected: true, username: 'ideogen_demo', channel_url: 'https://example.com/demo-channel', last_synced_at: now,
    linked: sampleProjects.slice(0, 4).map((project, i) => ({
      job_id: sampleId(project.key), clip_index: 0, media_id: `sample-${platform}-${i}`, link_source: 'demo', linked_at: now - 86400,
      score: 94 - i * 3, reels_score: 94 - i * 3, config_version: 1, subscores: {}, adjustments: [], signals_fired: [], signals_missing: [],
      summary: project.clips[0], clip_duration: 30, clip_thumb: samplePoster(sampleId(project.key), true), ig_thumb: samplePoster(sampleId(project.key), true),
      permalink: null, caption: project.clips[0], posted_at: now - (i + 1) * 86400, media_deleted: false, media_age_hours: (i + 1) * 24, settling: false,
      metrics: { views: Math.round((48200 - i * 8100) * factor), likes: 2140 - i * 290, comments: 143 - i * 23, shares: 297 - i * 31, saved: 185 - i * 21, reach: 52000 - i * 8000, engagement_rate: .067 },
      snapshots: [6, 12, 24, 48].map((age, j) => ({ age_hours: age, views: Math.round((48200 - i * 8100) * factor * (j + 1) / 4) })), snapshot_count: 4,
    })),
    unlinked: [], clip_library: sampleProjects.map(project => ({ job_id: sampleId(project.key), clip_index: 0, summary: project.clips[0], duration: 30, reels_score: 94, thumb: samplePoster(sampleId(project.key), true), linked: true })),
    report: { pairs: 4, ready: false, note: 'Simulated sample metrics for design preview.' },
    calibration: { active: { version: 1, constants: {}, note: 'Demo only' }, history: [], qualifying_outcomes: 0, recomputable_outcomes: 0, threshold: 30 },
  }
}

export function demoCampaigns() {
  return [
    { id: 'demo-stories', name: 'Good stories, great clips', description: 'Conversations and ideas worth sharing.', rules: 'Sample campaign for design preview.', created_at: now, video_count: 3, clip_count: 10, moment_count: 10 },
    { id: 'demo-play', name: 'Made for the highlight reel', description: 'Gaming and sports moments, ready to review.', rules: 'Illustrative sample clips.', created_at: now - 86400, video_count: 3, clip_count: 9, moment_count: 9 },
  ]
}

export function demoCampaign(id: string) {
  return { ...(demoCampaigns().find(item => item.id === id) || demoCampaigns()[0]),
    videos: sampleProjects.slice(id === 'demo-play' ? 1 : 0, id === 'demo-play' ? 4 : 3).map((project, i) => ({ id: i, campaign_id: id, job_id: sampleId(project.key), title: project.title, video_url: `https://example.com/demo/${project.key}`, channel: 'Sample creator', duration_sec: 120, channel_subscribers: 25000, added_at: now, thumbnail_path: samplePoster(sampleId(project.key)), transcript_excerpt: passage, clip_count: project.clips.length })), clips: [], moments: [],
  }
}

export function demoLibrary() {
  return { schema_version: 'video_intelligence_library_v1', count: sampleProjects.length, items: sampleProjects.map(project => ({
    schema_version: 'library_item_v1', visibility_state: 'active', visibility_schema_version: 'library_visibility_v1', identity_id: sampleId(project.key),
    source_title: project.title, creator: 'Sample creator', creator_ids: [], platform: 'youtube', normalized_url: `https://example.com/demo/${project.key}`, platform_media_id: null,
    duration_s: 120, thumbnail_url: samplePoster(sampleId(project.key)), identity_state: 'verified', identity_confidence: 'demo', match_methods: [], match_evidence: [],
    local_available: true, local_media_refs: [sampleVideo(sampleId(project.key), true)], durable_available: false, durable_artifact_refs: [], metadata_only: false, media_sha256: null,
    analyzer_job_ids: [sampleId(project.key)], latest_analysis_run: { analysis_run_id: 'sample-run', status: 'completed', completed_at: now },
    analysis_status: 'completed', analysis_updated_at: now, source_analysis_available: true, transcript_available: true, story_available: false, visual_evidence_available: false, audio_evidence_available: false,
    dataset_source_ids: [], short_count: 0, training_example_count: 0, review_count: 0, preference_count: 0, performance_record_count: 0, dataset_activity_at: now,
    creator_catalog_ids: [], creator_catalog_metadata: [], source_job_ids: [sampleId(project.key)], edit_timeline_refs: [], project_ids: [sampleId(project.key)], library_source_ids: [], long_form: true, legacy_analyzer_hidden: false, missing_evidence: ['Demo dataset: no real analysis'], newest_at: now,
  })) }
}
