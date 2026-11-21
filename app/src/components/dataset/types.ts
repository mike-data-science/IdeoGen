export type Range = [number, number]
export type Span = { source_s: Range; output_s: Range; decision: 'KEEP' | 'MOVE' | 'UNKNOWN'; confidence: number | null; evidence_refs: string[] }
export type Gap = { source_s: Range; classification: string; confidence: number | null; evidence_refs: string[] }
export type Alignment = { status: string; method?: string; aligned_spans: Span[]; gaps: Gap[]; abstentions: string[] }
export type TimedEvent = { kind: string; output_s: Range | null; source_s?: Range | null; confidence: number | null; detail?: Record<string, unknown>; evidence_refs?: string[] }
export type Short = {
  short_id: string; source_id?: string; title?: string; display_title?: string; opening_text?: string | null;
  origin: string; origin_detail?: string | null; platform?: string | null; duration_s?: number;
  media?: { sha256: string }; media_url?: string | null; thumbnail_url?: string | null; example_id?: string | null;
  story_id?: string | null;
  alignment_status?: string; alignment_confidence?: number | null; hook_type?: string | null;
  story_roles?: string[]; review_status?: string; performance?: Record<string, unknown> | null; status?: string;
  url?: string | null; creator?: Record<string, unknown>;
}
export type BatchSummary = { batch_id: string; source_id: string; collection_name?: string; short_count: number; status: string; created_at: string; virtual?: boolean }
export type BatchDetail = {
  manifest: { batch_id: string; source_id: string; collection_name?: string; source_title?: string; source_sha256?: string | null; status: string; notes?: string; shorts: Array<{ media?: string | null }>; virtual?: boolean };
  source: { source_id: string; display_title: string; duration_s: number; media_url?: string | null; media?: { sha256: string } };
  shorts: Short[];
}
export type DNA = {
  story_dna: { roles: Record<string, string[]>; opening_type?: string | null; confidence?: number | null; evidence_refs?: string[] } | null;
  story_units?: Array<{ semantic_unit_id: string; start_ms: number; end_ms: number; text?: string; transcript_text?: string; primary_story_role?: string }>;
  source_transcript_snippets?: Array<{ source_s: Range; text: string }>;
  story_beats?: Array<{ id?: string; role?: string; text?: string; transcript?: string; source_start_ms?: number | null; source_end_ms?: number | null; final_start_ms?: number | null; final_end_ms?: number | null; confidence?: number | null }>;
  edit_dna: Array<{ operation: string; source_s: Range | null; output_s: Range | null; confidence: number | null; reason?: string; evidence_refs?: string[] }>;
  visual_dna: { framing: Array<{ output_s: Range; crop_box: [number, number, number, number]; speaker_id?: string | null; confidence: number | null; reason?: string }>;
    motion: TimedEvent[]; cuts: TimedEvent[]; graphics: TimedEvent[]; broll: TimedEvent[]; transitions: TimedEvent[]; unknown: string[] } | null;
  audio_dna: { speech: TimedEvent[]; pauses: TimedEvent[]; music: TimedEvent[]; sfx: TimedEvent[]; speaker_switches: TimedEvent[]; unknown: string[] } | null;
  caption_dna: { words_per_phrase?: number | null; position?: { x: number; y: number } | null; alignment?: string | null;
    base_color?: string | null; active_color?: string | null; background?: string | null; font_class?: string;
    font_family?: string | null; font_weight_class?: string | null; size?: number | null; stroke_width?: number | null;
    shadow?: number | null; active_word_emphasis?: boolean | null; animation_mode?: string | null; evidence_refs?: string[] } | null;
  multimodal_events: Array<{ time_s: number; semantic_role: string | null; visual: string[]; caption: string[]; audio: string[]; confidence: Record<string, number | null>; evidence_refs?: string[] }>;
}
export type Home = {
  summary: Record<string, number>;
  workflow: { unanalyzed: number; pending_review: number; needs_fix: number; unresolved_alignment: number };
  sources: Array<{ source_id: string; display_title: string; duration_s: number; media_available: boolean }>;
  batches: BatchSummary[];
  backup: { snapshot_id?: string; status: string; snapshot_created_at?: string; verified_at?: string; can_create?: boolean };
}
export type BuildStatus = {
  phase: 'not_started' | 'running' | 'finished' | 'failed' | 'interrupted'; stage: string; error?: string;
  shorts: Record<string, { stage: string; status: string; warning?: string; alignment_status?: string;
    visual_dna?: boolean; audio_dna?: boolean; caption_dna?: boolean }>;
  summary?: { shorts_ingested: number; status: string; shorts: Array<{ short_id: string; evidence_status?: string }> };
}
export const pretty = (value: string | null | undefined) => value ? value.replaceAll('_', ' ').replace(/\b\w/g, c => c.toUpperCase()) : 'Unknown'
export const time = (value: number | null | undefined) => value == null || !Number.isFinite(value) ? '—' : `${Math.floor(value / 60)}:${String(Math.floor(value % 60)).padStart(2, '0')}.${Math.floor(value % 1 * 10)}`
export const metric = (value: unknown) => typeof value === 'number' ? value.toLocaleString() : '—'
export const frameUrl = (short: Short, at: number) => short.media?.sha256 ? `/api/dataset/media/${short.media.sha256}/frame?at_s=${Math.max(0, Math.min(at, (short.duration_s || at + 1) - .01)).toFixed(2)}` : null
export const reasonTags = ['stronger_hook', 'weaker_hook', 'less_setup', 'better_context', 'better_payoff', 'better_ending', 'better_pacing', 'natural_join', 'better_framing', 'better_visual_rhythm', 'accurate_captions', 'better_caption_style', 'natural_audio', 'bad_audio_join']
export type BackupPlanV2 = { object_count: number; total_bytes: number; already_remote: number | null; missing_remote: number | null; bytes_to_upload: number | null; fatal_count: number; excluded_count: number; pending_count: number }
export type BackupRunV2View = { backup_id: string; status: string; backend: 'azure' | 'local'; created_at: string; snapshot_id: string | null; object_count: number; total_bytes: number; uploaded_objects: number; reused_objects: number; uploaded_bytes: number; reused_bytes: number; requires_upload_approval: boolean; excluded_count?: number; pending_count?: number; restore_verified: boolean; restore_checked_at?: string; dry_run?: BackupPlanV2; errors: Array<{ code: string; message: string }> }
export type BackupConnectionV2 = { connected: boolean; status: string; container_display?: string | null }
export type BackupStatusV2 = { schema_version: 'backup_status_v2'; phase: string; latest_run: BackupRunV2View | null; latest_verified: BackupRunV2View | null; history: BackupRunV2View[]; connection: BackupConnectionV2; can_create: boolean; local_export_configured: boolean; legacy: { status?: string; scope: string } }

