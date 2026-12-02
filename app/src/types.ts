export interface PipelineEvent {
  event: string
  stage?: string
  fraction?: number
  message?: string
  job_id?: string
  ok?: boolean
  error?: string
  [key: string]: unknown
}

export interface LibraryItem {
  schema_version: 'library_item_v1'
  visibility_state: 'active' | 'archived'
  visibility_schema_version: 'library_visibility_v1'
  identity_id: string
  source_title: string
  creator: string | null
  creator_ids: string[]
  platform: string | null
  normalized_url: string | null
  platform_media_id: string | null
  duration_s: number | null
  thumbnail_url: string | null
  identity_state: 'verified' | 'probable' | 'unresolved' | 'conflict'
  identity_confidence: string
  match_methods: string[]
  match_evidence: Array<{ left: string; right: string; status: string; method: string; reason: string }>
  local_available: boolean
  local_media_refs: string[]
  durable_available: boolean
  durable_artifact_refs: string[]
  metadata_only: boolean
  media_sha256: string | null
  analyzer_job_ids: string[]
  latest_analysis_run: { analysis_run_id: string; status: string; completed_at: number | null } | null
  analysis_status: string
  source_analysis_status?: LibraryAnalysisStatus | null
  analysis_updated_at: number | null
  source_analysis_available: boolean
  transcript_available: boolean
  story_available: boolean
  visual_evidence_available: boolean
  audio_evidence_available: boolean
  dataset_source_ids: string[]
  short_count: number
  training_example_count: number
  review_count: number
  preference_count: number
  performance_record_count: number
  dataset_activity_at: number | null
  creator_catalog_ids: string[]
  creator_catalog_metadata: Array<{ creator_source_id: number | null; handle: string | null; display_name: string | null; download_status: string | null; analysis_status: string | null }>
  source_job_ids: string[]
  edit_timeline_refs: string[]
  project_ids: string[]
  library_source_ids: string[]
  long_form: boolean
  legacy_analyzer_hidden: boolean
  missing_evidence: string[]
  newest_at: number | null
}

export interface LibraryResponse {
  schema_version: 'video_intelligence_library_v1'
  count: number
  items: LibraryItem[]
}

export interface SourcePreview {
  normalized_url: string
  platform: 'youtube' | 'tiktok' | 'instagram'
  platform_media_id: string | null
  title: string | null
  creator: string | null
  duration_s: number | null
  thumbnail_url: string | null
  metadata_status: 'available' | 'unavailable'
  duplicate: { state: 'none' | 'already' | 'possible' | 'needs_media'; identity_id: string | null; title: string | null }
}

export interface SourceAddResult {
  status: 'added' | 'already'
  identity_id: string
}

export interface SourceIntakeStart {
  status: 'already' | 'downloading'
  identity_id?: string
  intake_id?: string
}

export interface SourceIntakeStatus {
  status: 'downloading' | 'probing' | 'saved' | 'failed'
  progress: number
  identity_id: string | null
  error: string | null
  message: string | null
  metadata_status: 'available' | 'unavailable'
}

export interface ReferenceSourceSpan {
  source_start_s: number
  source_end_s: number
  short_start_s?: number
  short_end_s?: number
  confidence?: number | null
  evidence_type: string
}
export interface ReferenceShort {
  short_id: string
  display_name: string
  display_title: string
  origin: string
  platform: string | null
  media_url: string | null
  thumbnail_url: string | null
  duration_s: number | null
  mapping_state: 'exact_known_generation' | 'verified_alignment' | 'partial_alignment' | 'unavailable'
  alignment_state: 'verified' | 'known_generation' | 'partial' | 'unavailable' | 'uncertain'
  source_mapping_method: 'reverse_edit' | 'edit_timeline' | 'generated_source_mapping' | 'imported_alignment' | 'unknown'
  confidence: number | null
  retained_source_spans: ReferenceSourceSpan[]
  verified_removed_spans: Array<ReferenceSourceSpan & { classification: string }>
  candidate_gaps: Array<ReferenceSourceSpan & { classification: string }>
  reordered_spans: ReferenceSourceSpan[]
  learning: { example: boolean; review: boolean; preference: boolean; performance: boolean }
  method: string | null
  abstentions: string[]
  provenance: Record<string, string | number | null>
}
export interface ReferenceShortOverlay {
  schema_version: 'reference_short_overlay_v1'
  identity_id: string
  shorts: ReferenceShort[]
}

export interface LibraryAudio {
  job_id: string | null
  artifacts: string[]
  groups: Array<{
    category: string
    events: Array<{ start_s: number | null; end_s: number | null; type: string; description: string; confidence: number | null; evidence_class: 'measured_signal' | 'detector_output' | 'interpreted_label'; method: string | null }>
  }>
}

export interface LibraryVisual {
  job_id: string | null
  artifact: string | null
  groups: Array<{
    category: string
    events: Array<{ start_s: number | null; end_s: number | null; type: string; description: string; confidence: number | null; method: string | null; status: string | null; thumbnail_url: string | null }>
  }>
}

export interface StoryUnit {
  semantic_unit_id?: string
  start_ms?: number
  end_ms?: number
  transcript?: string
  primary_story_role?: string
  secondary_roles?: string[]
  confidence?: number
  source?: string
}

export interface LibraryStory {
  job_id: string | null
  artifact: string | null
  status: string | null
  method: string | null
  semantic_units: StoryUnit[]
  story_segments: Array<{ story_id?: string; start_ms?: number; end_ms?: number; semantic_unit_ids?: string[]; topic_summary?: string; start_reason?: string; end_reason?: string; confidence?: number; source?: string }>
  hooks: Array<{ semantic_unit_id?: string | null; hook_types?: string[]; confidence?: number }>
  payoff_relationships: Array<{ story_id?: string; setup_unit_ids?: string[]; payoff_unit_id?: string; relationship?: string; confidence?: number }>
}

export interface LibraryTranscript {
  job_id: string | null
  artifact: string | null
  media_url: string | null
  segments: Array<{ start_s: number | null; end_s: number | null; speaker: string | null; text: string }>
}

export interface SourceRemovalCheck {
  schema_version: 'source_removal_v1'
  identity_id: string
  classifications: string[]
  removable: boolean
  relationships: Array<{ kind: string; label: string; count: number }>
  local_media: Array<{ path: string; size_bytes: number | null }>
  reasons: string[]
}

export interface LibraryAnalysisStatus {
  schema_version?: 'source_analysis_status_v1'
  source_identity_id?: string
  analysis_state?: 'never_analyzed' | 'queued' | 'running' | 'complete' | 'partial' | 'failed' | 'interrupted' | 'unknown'
  current_run?: SourceAnalysisRun | null
  latest_run?: SourceAnalysisRun | null
  latest_successful_run?: SourceAnalysisRun | null
  dna_run?: SourceAnalysisRun | null
  dna_run_id?: string | null
  dna_schema_version?: number | null
  dna_created_at?: number | null
  evidence_availability?: Record<'transcript' | 'story' | 'visual' | 'audio' | 'dna', 'available' | 'missing' | 'failed' | 'unknown'>
  can_analyze?: boolean
  can_retry?: boolean
  has_usable_previous_analysis?: boolean
  status: 'queued' | 'running' | 'completed' | 'failed' | 'not_analyzed' | 'unknown'
  evidence_states?: Record<'transcript' | 'story' | 'visual' | 'audio', 'available' | 'not_yet' | 'analyzing' | 'failed' | 'unknown'>
  job_id: string | null
  current_stage: string | null
  progress: number | null
  error_summary: string | null
  profile?: 'video_intelligence_analysis_v1'
  evidence: {
    media: boolean
    transcript: boolean
    diarization: boolean
    audio: boolean
    source_analysis: boolean
    story: boolean
    visual: boolean
  } | null
}

export interface SourceAnalysisRun {
  analysis_run_id: string
  job_id: string
  status: string
  created_at: number
  completed_at: number | null
  artifact_path: string | null
  schema_version: number
}

export interface IntelligenceItem {
  label: string; value: string; evidence_class: 'observed' | 'inferred' | 'human' | 'generated' | 'unknown'
  confidence: number | null; source: string | null; method: string | null; artifact: string | null
  inspect: 'Transcript' | 'Story' | 'Visual' | 'Audio'
}
export interface IntelligenceGroup { label: string; items: IntelligenceItem[] }
export interface SourceIntelligence {
  schema_version: 'source_intelligence_runs_v1'
  source_identity_id: string
  status: LibraryAnalysisStatus
  summary_origin: 'persisted_dna' | 'cached_evidence'
  summary: IntelligenceGroup[]
  limitations: string[]
  retry_supported: boolean
  runs: Array<SourceAnalysisRun & {
    analyzer_version: string; pipeline_version: string; config_fingerprint: string | null
    duration_s: number | null; dna_availability: 'available' | 'missing' | 'unknown'
    evidence_availability: Record<'transcript' | 'story' | 'visual' | 'audio', 'available' | 'missing' | 'unknown'>
    summary: IntelligenceGroup[]; provenance: Record<string, Record<string, string | number | null>>
    stage_states: Array<{ stage: string; status: string }>; stage_state_scope: string
    failure: { summary: string; stage: string | null } | null
  }>
}

export interface Adjustment {
  rule: string
  factor: number
  reason: string
}

export interface MusicBrief {
  genre: string
  instruments: string[]
  mood: string
  theme: string
  energy: string
  bpm_range: string
  duck_intensity: string
  mood_prior?: string
  alternatives: { genre: string; mood: string; bpm_range: string }[]
}

export interface Clip {
  start: number
  end: number
  score: number
  best_platform: string
  platform_scores: Record<string, number>
  subscores: Record<string, number>
  adjustments: Adjustment[]
  signals_fired: string[]
  signals_missing: string[]
  confidence: string
  summary: string
  headline?: string
  hook_line?: string
  story_angle?: string
  why_it_hits?: string[]
  risk_flags?: string[]
  candidate_types?: string[]
  arousal_pct: number
  heatmap_pct: number | null
  curve_score: number
  music: MusicBrief | null
  t1_raw?: Record<string, unknown>
}

export interface RenderOutput {
  edit_timeline?: string
  thumbnail_path?: string
  media_url?: string | null
  thumbnail_url?: string | null
  clip: number
  source_clip_index?: number
  template_id?: string | null
  output_variant_id?: string
  path: string
  score: number
  best_platform: string
  duration: number
  words: number
  event_tags: number
}

export interface JobResults {
  clipping_evidence?: { chapter_map?: Record<string, unknown> } | null
  cached_source_available?: boolean
  job_id: string
  dir: string
  ingest: {
    media_path?: string
    media_url?: string | null
    title: string
    heatmap: unknown[] | null
    probe: { duration_sec: number; width: number; height: number }
  } | null
  score: { clips: Clip[]; llm_mode: string; model: string; scored_count: number } | null
  render: { outputs: RenderOutput[]; emoji_ok: boolean; caption_preset: string } | null
  events: { counts: Record<string, number>; timeline: unknown[]; arousal_source: string } | null
  candidates: { count: number; effective_weights: Record<string, number>; heatmap_present: boolean } | null
}

export interface JobSummary {
  id: string
  title: string | null
  ingested: boolean
  rendered: boolean
  clip_count: number
  duration_sec?: number | null
  thumbnail_url?: string | null
  source?: string
  views?: number | null
  status?: string
  current_stage?: string | null
  stage_progress?: number | null
  completed_stages?: string[]
  pipeline_stages?: Array<{ id: string; label: string }>
  completed?: boolean
  error?: string | null
  created_at?: number
}

export interface ProjectLifecycleStage {
  id: string
  label: string
  state: 'completed' | 'active' | 'waiting' | 'failed' | 'skipped'
  progress?: number | null
  message?: string | null
  runtime_sec?: number | null
  error?: string | null
}

export interface ProjectLifecycle {
  job_id: string
  title: string | null
  source: string
  thumbnail_url?: string | null
  status: string
  current_stage?: string | null
  progress?: number | null
  clip_count: number
  rendered: boolean
  error?: string | null
  stages: ProjectLifecycleStage[]
}

export interface SetupState {
  has_gemini_key: boolean
  onboarded: boolean
}

export type VideoRegion = [number, number, number, number] // normalized x, y, width, height
export type GamingSplitConfig =
  | { mode: 'facecam_game'; facecam: VideoRegion; game_crop?: VideoRegion; top_share?: number; adaptive_fit?: boolean; gameplay_view?: 'center' | 'full' | 'crop' }
  | { mode: 'source_gameplay'; gameplay_asset: string; gameplay_start_s?: number; source_crop?: VideoRegion; top_share?: number }

export interface GenerationConfig {
  target_clip_count?: number | null
  source_crop?: import("./sourceCrop").SourceCrop
  config_version?: number
  style_profile_id?: string
  clip_length?: { min_seconds?: number | null; max_seconds?: number | null }
  layout?: {
    gaming_split?: GamingSplitConfig
    layout_behavior?: 'automatic' | 'speaker' | 'split' | 'broll_full' | 'return_to_speaker'
    template_id?: string
    learned_template_id?: string
    clip_style_preset_id?: string
    title_space?: 'overlay' | 'reserved'
    preset_id?: string | null
    target_aspect_ratio?: string | null
    clipping_style?: 'auto' | 'talking_head' | 'podcast_dynamic' | 'split_broll' | 'educational'
    render_profile?: 'fast' | 'legacy'
    content_aspect_ratio?: string | null
    frame_aspect_ratio?: string
    fit_mode?: "contain" | "cover"
    content_bbox?: Record<string, number> | null
    background_mode?: string | null
    title_placement_relation?: string | null
    custom_overrides?: Record<string, unknown>
  }
  captions?: {
    preset_id?: string | null
    enabled?: boolean
    fill?: 'white' | 'yellow' | 'cyan'
    [key: string]: unknown
  }
  title_hook?: {
    mode?: 'none' | 'generated' | 'manual' | 'profile_default'
    manual_text?: string | null
    preset_id?: string | null
    placement?: string | null
    enabled?: boolean
    [key: string]: unknown
  }
  broll?: {
    mode?: 'off' | 'conservative' | 'balanced' | 'aggressive'
    presentation?: 'replace' | 'overlay' | 'mixed'
    [key: string]: unknown
  }
  sfx?: {
    mode?: 'off' | 'minimal' | 'balanced' | 'punchy'
    [key: string]: unknown
  }
  music?: {
    mode?: 'off' | 'low' | 'medium'
    [key: string]: unknown
  }
  camera?: {
    speaker_change?: 'cut' | 'pan' | 'locked'
    pan_duration_s?: number
    deadzone_frac?: number
    punch?: { enabled?: boolean; intensity?: number; [key: string]: unknown }
    zoom_lock_per_scene?: boolean
    [key: string]: unknown
  }
  transitions?: { mode?: 'none' | 'minimal' | 'profile_default' | 'custom'; [key: string]: unknown }
  user_overrides?: Record<string, unknown>
  [key: string]: unknown
}

export interface EditStyleProfile {
  id: string
  name: string
  scope: 'global' | 'creator' | 'page/account' | 'client' | 'custom'
  description: string | null
  config_version: number
  config: GenerationConfig
  is_active: boolean
  is_default: boolean
  created_at: number
  updated_at: number
}

export interface AnalyzerVideoSummary {
  job_id: string
  status: string
  created_at: number
  analyzed_at: number | null
  duration_sec: number
  job_mode: 'clipping' | 'research'
  scoring_status: 'available' | 'unavailable'
  source: {
    title: string | null
    type: string | null
    platform: string | null
    source_url: string | null
    video_url: string | null
    thumbnail_url: string | null
  }
  model: string | null
  scene_count: number | null
  speaker_count: number | null
  audio_event_count: number | null
  candidate_count: number | null
  scored_count: number | null
}

export interface AnalyzerWord {
  word: string
  start: number
  end: number
  score?: number
  speaker?: number
}

export interface AnalyzerSegment {
  start: number
  end: number
  text: string
  speaker?: number
  words?: AnalyzerWord[]
}

export interface AnalyzerCandidate extends Partial<Clip> {
  start: number
  end: number
  t1_raw?: Record<string, unknown>
  transcript?: string
}

export interface AnalyzerBBox { x: number; y: number; width: number; height: number }

export interface AnalyzerTextTrack {
  id: string; start: number; end: number; text: string; confidence: number
  bbox: AnalyzerBBox; center_x: number; center_y: number; relative_size: number; height_ratio: number
  line_count: number; duration: number; sample_hits: number
  classification: 'title_hook' | 'subtitles/captions' | 'label' | 'CTA' | 'watermark/username' | 'other'
  classification_confidence: number; canvas_position: 'top' | 'upper_middle' | 'center' | 'lower_middle' | 'bottom'
  content_relation: 'above_content' | 'overlay_top' | 'overlay_center' | 'overlay_bottom' | 'below_content' | 'outside_content'
  provenance: { detector: string; version: string | null }
}

export interface AnalyzerTimedEvidence {
  start: number; end: number; confidence: number; type?: string; face_count?: number
  [key: string]: unknown
}

export interface AnalyzerVisualUnit {
  id: string; start_ms: number; end_ms: number
  visual_type: 'talking_head' | 'b_roll' | 'screenshot' | 'screen_recording' | 'meme_or_graphic' | 'environment' | 'mixed' | 'uncertain'
  confidence: number; visual_subject: string | null
  relation_to_speech: { type: 'speaker_visible' | 'illustrates_speech' | 'demonstrates_speech' | 'contextual_cutaway' | 'unrelated_or_unclear' | 'no_speech'; confidence: number }
  source_shot_ids: string[]; representative_frame_refs: string[]
}

export interface AnalyzerFeature<T> {
  source: 'detector' | 'llm' | 'derived' | 'human'; confidence: number | null
  status: 'raw' | 'interpreted' | 'corrected' | 'unavailable'
  evidence: Record<string, unknown>; model_or_detector: string | null; value: T
}

export interface AnalyzerCaptionTrack {
  id: string; start_ms: number; end_ms: number; text: string; bbox: AnalyzerBBox; line_count: number
  confidence: number | null; role: 'caption' | 'emphasized_caption'
  transcript_alignment: { status: string; similarity: number | null; transcript_reference: { start: number; end: number; text: string } | null }
  visual_unit_ids: string[]
}

export interface AnalyzerCaptionEmphasis {
  start_ms: number; end_ms: number; emphasized_text: string
  emphasis_type: 'color_highlight' | 'size_emphasis' | 'isolated_word' | 'style_change' | 'possible_scale_pop' | 'unknown_emphasis'
  confidence: number; caption_track_id: string
}

export interface AnalyzerAudioSegment {
  id: string; start_ms: number; end_ms: number
  type: 'speech' | 'music' | 'sfx' | 'ambience' | 'silence' | 'mixed' | 'uncertain'
  subtype: string | null; confidence: number
}

export interface AnalyzerSfxEvent {
  id: string; start_ms: number; end_ms: number; type: 'sfx'; subtype: string | null
  confidence: number; energy_peak: number | null; source_detector_labels: string[]
}

export interface AnalyzerSourceEditingEvent {
  id: string; type: string; subtype?: string; timestamp_ms?: number
  start_ms: number; end_ms: number; confidence: number
  source: 'detector' | 'llm' | 'derived' | 'human'
  status: 'raw' | 'interpreted' | 'corrected' | 'unavailable'
  evidence: Record<string, unknown>
}

export interface AnalyzerSourceEditing {
  schema_version: number; status: string
  cuts: AnalyzerFeature<AnalyzerSourceEditingEvent[]>
  shots: AnalyzerFeature<AnalyzerSourceEditingEvent[]>
  transitions: AnalyzerFeature<AnalyzerSourceEditingEvent[]>
  reframes: AnalyzerFeature<AnalyzerSourceEditingEvent[]>
  zooms: AnalyzerFeature<AnalyzerSourceEditingEvent[]>
  pattern_interrupts: AnalyzerFeature<AnalyzerSourceEditingEvent[]>
  cross_modal_relationships: Array<Record<string, unknown>>
  metrics: Record<string, unknown>; capabilities: Record<string, unknown>
  evidence: Record<string, unknown>; provenance: Record<string, unknown>; limitations: string[]
}

export interface AnalyzerSemanticUnit {
  semantic_unit_id: string; start_ms: number; end_ms: number; speaker_ids: string[]
  transcript: string; semantic_summary: string; primary_story_role: string; secondary_roles: string[]
  confidence: number; source: 'detector' | 'llm' | 'derived' | 'human'
  status: 'raw' | 'interpreted' | 'corrected' | 'unavailable'; references: Record<string, string[]>
}

export interface AnalyzerStorySegment {
  story_id: string; start_ms: number; end_ms: number; semantic_unit_ids: string[]
  topic_summary: string; start_reason: string; end_reason: string; confidence: number
  completeness: {
    setup_complete: boolean; claim_complete: boolean; payoff_present: boolean
    conclusion_present: boolean; unresolved: boolean; next_topic_started: boolean
    likely_semantic_end_ms: number
  }
}

export interface AnalyzerSpeechStory {
  schema_version: number; status: string
  transcript: AnalyzerFeature<Record<string, unknown>>; speaker_structure: AnalyzerFeature<Record<string, unknown>>
  semantic_units: AnalyzerFeature<AnalyzerSemanticUnit[]>; story_segments: AnalyzerFeature<AnalyzerStorySegment[]>
  story_beats: AnalyzerFeature<AnalyzerStorySegment[]>
  hooks: AnalyzerFeature<Array<{ id: string; start_ms: number; end_ms: number; semantic_unit_id: string | null; hook_types: string[] }>>
  speech_signals: AnalyzerFeature<Array<Record<string, unknown>>>
  payoff_relationships: AnalyzerFeature<Array<Record<string, unknown>>>
  structural_metrics: Record<string, number | null>; evidence: Record<string, unknown>
  provenance: Record<string, unknown>; limitations: string[]
}

export type CreatorPerformanceLabel = 'strong' | 'average' | 'weak' | 'unclassified'
export type CreatorSelectionReason = 'creator_relative_strong' | 'creator_relative_average' | 'creator_relative_weak' | 'top_views' | 'manual' | 'editing_reference'
export type ResearchQueueStatus = 'queued' | 'claimed_by_worker' | 'downloading' | 'uploading' | 'uploaded' | 'waiting_for_analysis' | 'analyzing' | 'completed' | 'failed' | 'cancelled'

export interface CreatorSourceVideo {
  id: number; platform: 'youtube'; external_video_id: string; creator_source_id: number
  canonical_url: string; title: string | null; published_at: number | null; duration_sec: number | null
  views: number | null; likes: number | null; comments: number | null; thumbnail_url: string | null
  first_seen_at: number; last_metadata_refresh_at: number; download_status: string; analysis_status: string
  analysis_job_id: string | null; derived_performance_label: CreatorPerformanceLabel
  manual_performance_label: CreatorPerformanceLabel | null; performance_label: CreatorPerformanceLabel
  performance_metric: string | null; is_reference: boolean; is_editing_reference: boolean
  tab_origin: string | null; content_type: 'video' | 'short' | null
  selected_for_analysis: boolean; selected_at: number | null; selection_reason: CreatorSelectionReason | null
  research_queue_item_id: number | null; research_queue_status: ResearchQueueStatus | null
}

export interface CreatorSource {
  id: number; platform: 'youtube'; external_creator_id: string | null; handle: string | null
  display_name: string | null; canonical_channel_url: string; thumbnail_url: string | null
  subscriber_count: number | null; first_seen_at: number; last_refreshed_at: number; video_count?: number
}

export interface CreatorSourceDetail extends CreatorSource {
  videos: CreatorSourceVideo[]
  selection_summary: { selected: number; strong: number; average: number; weak: number; manual_reference: number }
}

export interface ResearchQueueItem {
  id: number; creator_video_id: number; creator_source_id: number; platform: 'youtube'
  external_video_id: string; canonical_url: string; catalog_title: string | null
  creator_handle: string | null; creator_display_name: string | null; source_metadata: Record<string, unknown>
  status: ResearchQueueStatus; created_at: number; started_at: number | null; completed_at: number | null
  updated_at: number; failure_reason: string | null; job_id: string | null
  analysis_status: string | null; analysis_error: string | null; progress_stage: string | null
}

export interface QueueSelectedResult {
  queued_count: number; skipped_already_queued: number; skipped_already_analyzed: number
  errors: Array<{ creator_video_id: number; error: string }>; queue_item_ids: number[]
}

export interface AnalyzerVideoDetail {
  analysis_run: {
    analysis_run_id: string; job_id: string; creator_video_id: number | null; source_identity: string | null
    analyzer_version: string; schema_version: number; pipeline_version: string | null; config_fingerprint: string | null
    status: string; artifact_path: string | null; started_at: number | null; completed_at: number | null
    created_at: number | null; error: string | null
  }
  analyzer_version: string
  video_dna: {
    source: Record<string, unknown>; provenance: Record<string, unknown>
    speech_story: AnalyzerSpeechStory; text_system: {
      title_hooks: AnalyzerFeature<Array<Record<string, unknown>>>; text_blocks: AnalyzerFeature<Array<Record<string, unknown>>>
      caption_tracks: AnalyzerFeature<AnalyzerCaptionTrack[]>; emphasis_events: AnalyzerFeature<AnalyzerCaptionEmphasis[]>
      overlays: Array<Record<string, unknown>>; caption_metrics: { captions_present?: boolean; caption_coverage_ratio?: number; caption_event_count?: number; emphasis_event_count?: number }
      caption_evidence: Record<string, unknown>; caption_provenance: Record<string, unknown>; caption_limitations: string[]
      caption_style: { status: string; reason: string }
    }; layout: Record<string, unknown>
    visual: {
      status: string; visual_units: AnalyzerFeature<AnalyzerVisualUnit[]>; b_roll_segments: AnalyzerFeature<Array<Record<string, unknown>>>
      objects_entities_summary: Array<{ label: string; confidence: number; unit_count: number }>
      scene_environment_summary: Array<{ label: string; confidence: number; unit_count: number }>
      actions_summary: Array<{ label: string; confidence: number; unit_count: number }>
      ratios_statistics: {
        talking_head_ratio?: number; b_roll_ratio?: number; screenshot_or_graphic_ratio?: number
        visual_change_rate_per_minute?: number; shot_count?: number; median_shot_duration_sec?: number; average_shot_duration_sec?: number
      }
      evidence: Record<string, unknown>; provenance: Record<string, unknown>; limitations: string[]
      observations: AnalyzerFeature<AnalyzerTimedEvidence[]>; scene_markers: AnalyzerFeature<number[]>
      object_action_understanding: { status: string; reason: string }; b_roll_detection: { status: string; reason: string }
    }
    source_editing: AnalyzerSourceEditing; audio: {
      status: string; audio_segments: AnalyzerFeature<AnalyzerAudioSegment[]>
      music_segments: AnalyzerFeature<Array<Record<string, unknown>>>; sfx_events: AnalyzerFeature<AnalyzerSfxEvent[]>
      dynamics: Record<string, unknown>; ducking_events: Array<{ id: string; start_ms: number; end_ms: number; confidence: number; type: string }>
      cross_modal_relationships: Array<{ relation_type: string; audio_event_id: string; target_type: string; target_id_reference: string; delta_ms: number; confidence: number }>
      metrics: { speech_coverage_ratio?: number; music_coverage_ratio?: number; silence_ratio?: number; sfx_event_count?: number; probable_ducking_event_count?: number }
      provenance: Record<string, unknown>; evidence: Record<string, unknown>; limitations: string[]
      events: AnalyzerFeature<Array<Record<string, unknown>>>; signal_summaries: Array<Record<string, unknown>>
      music_segmentation: { status: string; reason: string }; sound_effect_detection: { status: string; reason: string }
      audio_dynamics: { status: string; reason: string }; cross_modal_audio_alignment: { status: string; reason: string }
    }
    performance: Record<string, unknown>; uncertainty: Record<string, unknown>; human_corrections: Record<string, unknown>
  }
  job: AnalyzerVideoSummary & { error: string | null }
  source: AnalyzerVideoSummary['source'] & { probe: Record<string, number | string | boolean | null>; heatmap_available: boolean }
  transcript: { language: string | null; model: string | null; word_count: number | null; segments: AnalyzerSegment[] }
  speakers: { count: number | null; turns: Array<{ speaker: number; start: number; end: number }> }
  scenes: { timestamps: number[]; count: number | null; detector_outcome: string | null; detector_error: string | null }
  audio: {
    events: Array<{ type: string; start: number; end: number; confidence?: number; sources?: string[] }>
    counts: Record<string, number>
    arousal_source: string | null
    curves: Array<{ name: string; values: number[]; sample_count: number; grid_sec: number | null; min: number | null; max: number | null; mean: number | null }>
    audio_intelligence: Record<string, unknown> | null
    source_editing: Record<string, unknown> | null
    story_semantics: Record<string, unknown> | null
    detector_benchmark: Record<string, number>
  }
  source_analysis: {
    available: boolean
    text_tracks: AnalyzerTextTrack[]
    text_blocks: Array<{
      id: string; text: string; start: number; end: number; bbox: AnalyzerBBox; line_count: number
      confidence: number; canvas_position: string; content_relation: string; source_track_ids: string[]
      lines: Array<{ track_id: string; text: string; start: number; end: number; bbox: AnalyzerBBox; confidence: number }>
    }>
    title_hook_candidates: Array<{
      track_id: string; text: string; start: number; end: number; confidence: number
      classification: 'title_hook'; bbox: AnalyzerBBox; canvas_position: string; content_relation: string
      evidence: Record<string, unknown>; provenance: Record<string, unknown>
    }>
    source_layout: null | {
      canvas_aspect_ratio: number; primary_content_bbox: AnalyzerBBox; primary_content_aspect_ratio: number
      layout_mode: string; approximate_shape: string; rounded_corners: boolean; split_screen: boolean
      background_relationship: string; confidence: number; provenance: Record<string, unknown>
    }
    layout_signature: Record<string, unknown> | null
    visual_observations: AnalyzerTimedEvidence[]
    visual_understanding: Record<string, unknown> | null
    caption_system: Record<string, unknown> | null
    audio_intelligence: Record<string, unknown> | null
    source_editing_evidence: {
      shot_cuts: AnalyzerTimedEvidence[]; visual_change_density_per_minute: number | null
      layout_changes: AnalyzerTimedEvidence[]; b_roll_candidates: AnalyzerTimedEvidence[]; provenance: Record<string, unknown>
    }
    runtime: {
      ocr_sec: number | null; layout_sec: number | null; visual_sampling_sec: number | null
      sample_count: number | null; device: string | null; onnx_providers: string[]; artifact_size_bytes: number | null
      visual_semantic_sec: number | null; visual_semantic_sample_count: number | null
      visual_semantic_inference_batches: number | null; visual_semantic_peak_gpu_memory_bytes: number | null
      audio_intelligence_sec: number | null
      story_semantics_sec: number | null
    }
    provenance: Record<string, unknown>
  }
  candidate_analysis: { candidate_count: number | null; scored_count: number | null; clips: AnalyzerCandidate[] }
  generated_edit: {
    camera_settings: Record<string, unknown>
    camera_stats: Array<{ clip: number; tracks: number; switch_cuts: number; shot_cuts: number; punches: number }>
    device: string | null
    trajectories: Array<{
      clip: number; clip_start: number; clip_end: number; fps: number | null; frame_count: number; cuts: number[]
      punches: Array<{ start: number; end: number; source_start: number; source_end: number; trigger: string }>
      meta: Record<string, unknown>; crop_summary: { min_width: number | null; max_width: number | null }
    }>
    render: {
      outputs: Array<RenderOutput & { url: string | null }>
      caption_preset: string | null; caption_color: string | null; captions_burned: boolean | null
      acceleration: Record<string, string>
    }
  }
  provenance: {
    llm_mode: string | null; model: string | null
    llm_generation: { thinking_enabled?: boolean | null; generation_options?: Record<string, unknown> }
    scoring_config_version: number | null; asr_model: string | null; asr_device: string | null
    diarization_device: string | null; event_device: string | null
  }
  qa: Array<{
    id: number; start_sec: number; end_sec: number; target_type: string
    original: unknown; corrected: unknown; note: string | null; created_at: number
  }>
}

/* ---------- the Instagram loop ---------- */

export interface LoopMetrics {
  views?: number | null
  reach?: number | null
  likes?: number | null
  comments?: number | null
  saved?: number | null
  shares?: number | null
  reposts?: number | null
  total_interactions?: number | null
  ig_reels_avg_watch_time?: number | null
  ig_reels_video_view_total_time?: number | null
  reels_skip_rate?: number | null
}

export interface LoopLinked {
  job_id: string
  clip_index: number
  media_id: string | null
  link_source: string
  linked_at: number
  score: number
  reels_score: number
  config_version: number
  subscores: Record<string, number> | null
  adjustments: Adjustment[] | null
  signals_fired: string[] | null
  signals_missing: string[] | null
  summary: string
  clip_duration: number | null
  clip_thumb: string | null
  ig_thumb: string | null
  permalink: string | null
  caption: string | null
  posted_at: number | null
  media_deleted: boolean
  media_age_hours: number | null
  settling: boolean
  metrics: LoopMetrics | null
  snapshots: { age_hours: number | null; views: number | null }[]
  snapshot_count: number
}

export interface LoopSuggestion {
  media_id: string
  job_id: string
  clip_index: number
  confidence: number
  clip_summary: string
  clip_duration: number | null
  clip_thumb: string | null
  clip_reels_score: number | null
}

export interface LoopUnlinked {
  media_id: string
  thumb: string | null
  permalink: string | null
  caption: string
  posted_at: number | null
  duration_s: number | null
  copyright_flagged: boolean
  suggestion: LoopSuggestion | null
}

export interface LoopClip {
  job_id: string
  clip_index: number
  summary: string
  duration: number | null
  reels_score: number | null
  thumb: string | null
  linked: boolean
}

export interface CalibrationVersion {
  version: number
  constants: Record<string, number>
  fitted_from_n?: number | null
  spearman_rho?: number | null
  pairwise_acc?: number | null
  note?: string | null
  created_at?: number | null
}

export interface LoopReport {
  pairs: number
  ready: boolean
  note?: string
  spearman_rho?: number | null
  pairwise_accuracy?: number | null
  kendall_tau?: number | null
}

export type LoopPlatform = 'instagram' | 'youtube' | 'tiktok'

export interface LoopOverview {
  platform?: LoopPlatform
  connected: boolean
  username: string | null
  channel_url?: string | null
  last_synced_at: number | null
  linked: LoopLinked[]
  unlinked: LoopUnlinked[]
  clip_library: LoopClip[]
  report: LoopReport
  calibration: {
    active: CalibrationVersion
    history: CalibrationVersion[]
    qualifying_outcomes: number
    recomputable_outcomes: number
    threshold: number
  }
}

export interface SyncSummary {
  ok: boolean
  error?: string
  username?: string
  new_media?: number
  thumbs_cached?: number
  snapshots_pulled?: number
  tombstoned?: number
  fit?: { applied: boolean; version?: number; reason?: string }
}

/* ---------- Campaigns & Analytics ---------- */

export interface Campaign {
  id: string
  name: string
  description: string
  rules: string
  created_at: number
  video_count?: number
  clip_count?: number
  moment_count?: number
}

export interface CampaignVideo {
  id: number
  campaign_id: string
  video_url: string
  job_id: string | null
  title: string | null
  channel: string | null
  duration_sec: number | null
  channel_subscribers: number | null
  added_at: number
  has_transcript?: number
  views?: number
  has_ingest?: boolean
  has_asr?: boolean
  width?: number
  height?: number
  media_url?: string
}

export interface CampaignClip {
  id: number
  campaign_id: string
  role: 'mine' | 'competitor'
  job_id?: string
  clip_index?: number
  source_video_url?: string
  clip_url?: string
  title?: string
  platform?: string
  posted_at?: number
  
  hook_text?: string
  hook_type?: string
  hook_template?: string
  transcript_excerpt?: string
  start_sec?: number
  end_sec?: number
  duration_sec?: number
  
  views?: number
  likes?: number
  comments?: number
  shares?: number
  watch_time_pct?: number
  avg_view_duration_sec?: number
  ctr?: number
  impressions?: number
  retention_3s?: number
  retention_5s?: number
  swipe_away_pct?: number
  
  channel_subscribers?: number
  views_per_subscriber?: number
  
  predicted_score?: number
  hook_score?: number
  funniness_score?: number
  shock_score?: number
  curiosity_score?: number
  value_score?: number
  
  notes?: string
  raw_metrics_json?: string
  updated_at?: number
  thumbnail_path?: string
  hook_text_overlay?: string
  audio_hook?: string
  audio_transcript_json?: string
  traffic_source?: string
}

export interface ClipAnalytics {
  views?: number
  likes?: number
  watch_time_pct?: number
  avg_view_duration_sec?: number
  impressions?: number
  ctr?: number
}

export interface CampaignMoment {
  id: number
  campaign_id: string
  video_url: string
  start_sec: number
  end_sec: number
  transcript_text: string
  word_count: number
  
  sentence_count: number
  avg_sentence_length: number
  question_density: number
  specificity_score: number
  controversy_score: number
  emotional_arc_type: string
  first_person_ratio: number
  imperative_density: number
  dialogue_ratio: number
  incomplete_thought: number
  
  hook_text: string
  hook_type: string
  hook_template: string
  hook_density_score: number
  first_word_quality: number
  time_to_curiosity: number
  
  payoff_density: number
  middle_energy: number
  drop_off_risk: number
  energy_shape: string
  
  llm_hook_score: number
  llm_funniness: number
  llm_shock: number
  llm_curiosity_gap: number
  llm_value_score: number
  llm_summary: string
  llm_self_contained: number
  llm_hook_type: string
  
  sim_to_top_clips: number
  predicted_virality: number
  recommendation_score: number
  uncertainty: number
  feedback_adjustment?: number
  
  has_clip: number
  clip_views?: number
  clip_role?: string
  analyzed_at: number
}

export interface CampaignFull extends Campaign {
  videos: CampaignVideo[]
  clips: CampaignClip[]
  moments: CampaignMoment[]
}

export type ReferenceShortDetail = {
  schema_version: 'reference_short_detail_v1'
  short_id: string
  example_id: string | null
  evidence: Record<'story_dna' | 'edit_dna' | 'visual_dna' | 'caption_dna' | 'audio_dna', unknown>
  caption_words: { start_ms: number; end_ms: number; text: string }[]
  reviews: unknown[]
  performance?: unknown[]
  provenance: unknown
}

export type ReviewStatus = 'unreviewed' | 'approved' | 'needs_fix' | 'rejected'
export type ReviewHistoryEntry = {
  label_id: string | null; example_id: string | null; position: number | null; storage: 'standalone' | 'embedded'
  label: { status: Exclude<ReviewStatus, 'unreviewed'>; reason_tags: string[]; issues: { category: string; severity?: string; timestamp_s?: number; note?: string }[]; note?: string | null; created_at: string; evidence_ref?: unknown }
}
export type ReviewItem = {
  schema_version: 'review_item_v1'; short_id: string; display_title: string; short_type: string; origin: string; platform: string | null
  source_id: string | null; source_identity: string | null; source_title: string; source_thumbnail_url: string | null; source_media_url: string | null; source_visibility: string
  media_url: string | null; thumbnail_url: string | null; duration_s: number | null; alignment_state: string; alignment_confidence: number | null
  current_status: ReviewStatus; current_review: ReviewHistoryEntry | null; review_count: number; previous_review_count: number; history: ReviewHistoryEntry[]
  evidence_availability: Record<'story' | 'edit' | 'visual' | 'caption' | 'audio', 'available' | 'unknown'>
  performance_available: boolean; created_at: string | null; correction_required: boolean; can_review: boolean; review_block_reason: string | null
}
export type ReviewQueueResponse = { schema_version: 'review_queue_v1'; items: ReviewItem[]; count: number; total: number; status_counts: Record<ReviewStatus, number> }
export type ReviewDetailItem = ReviewItem & { review_options: { verdicts: Exclude<ReviewStatus, 'unreviewed'>[]; reason_tags: string[]; issues: string[] } }

export type CompareChoice = 'A>B' | 'B>A' | 'tie' | 'reject_both'
export type CompareCandidate = ReferenceShort & {
  short_type: string; current_status: ReviewStatus; evidence_availability: Partial<ReviewItem['evidence_availability']>; performance_available: boolean
}
export type CompareSide = CompareCandidate & { story_id: string | null; evidence: ReferenceShortDetail['evidence']; caption_words: ReferenceShortDetail['caption_words']; evidence_provenance: unknown; performance: unknown[] }
export type ComparePreference = { preference_id: string; short_a_id: string; short_b_id: string; outcome: CompareChoice; display_outcome: CompareChoice; reason_tags: string[]; created_at: string; provenance: unknown }
export type CompareProjection = {
  schema_version: 'compare_projection_v1'; identity_id: string; candidates: CompareCandidate[]
  options: { outcomes: CompareChoice[]; reason_tags: string[] }
  pair: { a: CompareSide; b: CompareSide; story_compatibility: 'compatible' | 'different' | 'unknown'; can_save: boolean; save_block_reason: string | null; preference_count: number; history: ComparePreference[]; latest_preference: ComparePreference | null } | null
}


export interface RepairRequestRecord {
  schema_version: 'repair_request_v1'
  repair_record_id: string
  repair_request_id: string
  revision: number
  previous_record_id: string | null
  source_identity: string
  source_id: string
  parent_short_id: string
  triggering_review_id: string
  created_at: string
  status: 'requested' | 'fulfilled' | 'cancelled'
  requested_changes: { dimension: string; note: string | null }[]
  reason_tags: string[]
  note: string | null
  successor_short_id: string | null
  lineage_root_short_id: string | null
  lineage_depth: number | null
  edit_log_id: string | null
}
export interface RepairRequestInfo {
  current: RepairRequestRecord
  history: RepairRequestRecord[]
  triggering_review: { label: { status: string; note?: string | null } }
}
export interface RepairLineageProjection {
  schema_version: 'repair_lineage_projection_v1'
  short_id: string
  source_identity: string
  current_review_status: ReviewStatus
  can_request: boolean
  triggering_review_id: string | null
  request_options: { dimensions: string[]; reason_tags: string[] }
  lineage: null | {
    current: { short_id: string; display_title: string | null }
    parent: { short_id: string; display_title: string | null } | null
    root: { short_id: string; display_title: string | null }
    depth: number
    status: string
    children: { short: { short_id: string; display_title: string | null }; repair_request_id: string; depth: number }[]
  }
  incoming_request: RepairRequestInfo | null
  requests: RepairRequestInfo[]
}

export interface CreatorCatalogVideo {
  selected_for_analysis?: boolean
  derived_performance_label?: CreatorPerformanceLabel
  manual_performance_label?: CreatorPerformanceLabel | null
  performance_label?: CreatorPerformanceLabel
  is_reference?: boolean
  is_editing_reference?: boolean
  performance_metric?: string | null
  id: number
  title: string | null
  platform: string | null
  external_video_id: string | null
  canonical_url: string | null
  thumbnail_url: string | null
  duration_sec: number | null
  published_at: number | null
  first_seen_at: number | null
  views: number | null
  likes: number | null
  comments: number | null
  content_type: string | null
  source_identity: string | null
  identity_state: 'verified' | 'probable' | 'unresolved' | 'conflict'
  analysis_status: string
  analysis_available: boolean
  local_available: boolean | null
  visibility_state: string | null
  possible_sources: { identity_id: string; state: string; method?: string; reason?: string }[]
}
export interface CreatorCatalog {
  schema_version: 'creator_catalog_projection_v1'
  id: number
  platform: string | null
  handle: string | null
  display_name: string | null
  canonical_channel_url: string | null
  thumbnail_url: string | null
  subscriber_count: number | null
  last_refreshed_at: number | null
  video_count: number
  analyzed_count: number
  local_media_count: number
  library_count: number
  search_titles?: string[]
  videos?: CreatorCatalogVideo[]
}
export interface CreatorCatalogList { schema_version: 'creator_catalog_projection_v1'; creators: CreatorCatalog[] }

export interface CreatorLookup {
  state: 'existing' | 'not_in_catalog'
  platform: string
  normalized_source: string
  handle?: string | null
  creator: CreatorCatalog | null
}
export interface CatalogLibraryResult {
  media_state?: 'available' | 'metadata_only' | 'unknown'
  analysis_state?: string
  source_route?: string | null
  video_id: number
  state: 'already_in_library' | 'added' | 'possible_match' | 'could_not_resolve'
  identity_id: string | null
  message?: string
}

export type LearningSection = 'overview' | 'sources' | 'shorts' | 'examples' | 'reviews' | 'preferences' | 'performance' | 'intakes'
export type LearningRecord = Partial<ReviewItem> & {
  title?: string; identity_id?: string | null; thumbnail_url?: string | null; visibility?: string
  short_count?: number; example_count?: number; example_id?: string; evidence?: Record<string, string>
  alignment_state?: string; review_status?: string; provenance?: Record<string, unknown>
  current?: boolean; label?: ReviewHistoryEntry['label']; label_id?: string | null; storage?: string
  preference_id?: string; short_a_id?: string; short_b_id?: string; title_a?: string; title_b?: string; outcome?: string; reason_tags?: string[]
  performance_id?: string; collected_at?: string; uploaded_at?: string | null
  views?: number | null; likes?: number | null; comments?: number | null; shares?: number | null; saves?: number | null
  followers_at_post?: number | null; avg_watch_time_s?: number | null; completion_rate?: number | null
  batch_id?: string; status?: string; source_url?: string | null
}
export type LearningProjection = { schema_version: 'learning_projection_v1'; source_identity: string | null
  counts: Record<string, number>; review_status_counts: Record<ReviewStatus, number>; section: LearningSection
  items: LearningRecord[]; total: number; offset: number; limit: number }
export type DatasetHealth = { snapshot_id: string | null; recorded_backup_status: string; snapshot_created_at: string | null
  coverage: { collection: string; matches_snapshot: boolean | null }[]; changed_collections: number | null; verification_scope: string }
export type ReferenceIntakeStatus = { batch_id: string; phase: string; stage?: string; message?: string
  shorts: Record<string, { short_id?: string; title?: string; status: string; stage?: string; message?: string }> }

export interface ResearchActivity {
  schema_version: 'research_activity_v1'; total: number; active_count: number; offset: number; limit: number;
  items: Array<{ id: number; catalog_title: string | null; creator_display_name: string | null; creator_handle: string | null; status: string; current_stage: string | null; source_route: string | null; can_retry: boolean; failure_summary: string | null; created_at: number }>
}

export interface GoldDatasetClip {
  clip_id: string
  origin: string
  duration_s: number
  opening: Record<string, unknown>
  retention_passages: Array<Record<string, unknown>>
}

export interface GoldDatasetSummary {
  dataset: string
  clips: GoldDatasetClip[]
}

export interface DylanReferenceClip {
  id: string
  title: string
  video_url: string
  preview_img: string
  source_url: string
  features: string
}

export interface RetentionRuleAdvice {
  title: string
  description: string
}

export interface GoldClipsResponse {
  status: string
  datasets: GoldDatasetSummary[]
  dylan_references: DylanReferenceClip[]
  retention_rules: RetentionRuleAdvice[]
  dna_summary: {
    version: string
    cross_dataset_rules: string[]
  }
}
