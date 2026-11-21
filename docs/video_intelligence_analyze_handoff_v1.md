# Video Intelligence Analyze Source handoff v1

**Analyze source** is an explicit Library action. It starts or reuses a lightweight `research` job against an existing local media file. Research jobs are excluded from the normal Projects list. The URL is not downloaded again, and no clip generation starts.

## Profile

`video_intelligence_analysis_v1` reuses the current research stage sequence, in order:

1. `IngestStage` — probe and 16 kHz analysis audio; for a Library item this reads the saved local file.
2. `AsrStage` — transcript and aligned words.
3. `DiarizeStage` — speaker turns and enriched transcript.
4. `EventsStage` — audio events and curves.
5. `SourceAnalysisStage` — sparse visual/OCR evidence, layout, audio intelligence, and story semantics. Research mode also attempts sparse visual semantics.

The profile excludes `CandidatesStage`, semantic compression, safe edit execution, `ScoreStage`, camera/render stages, captions rendering, Retention Planner, and clip outputs. Optional detectors inside Source Analysis may abstain or report unavailable evidence; Library displays availability from actual checkpoints. A completed job needs current ingest, transcript, diarization, and source-analysis checkpoints. Audio events and specific visual/story fields are reported separately rather than invented.

## API and identity

`POST /api/video-intelligence/library/{identity_id}/analyze` starts or resumes analysis; `GET /api/video-intelligence/library/{identity_id}/analysis-status` returns `queued`, `running`, `completed`, or `failed`, job ID, current stage, progress when this process has it, a short error summary, and evidence flags. Duplicate calls reuse an active job. A compatible completed analysis job is reused even when created elsewhere in the existing pipeline. An incomplete unrelated job is not silently resumed or duplicated.

New jobs keep their own subsystem ID. Their provenance names the Library source record and profile. The read-only SourceIdentity projection adds an explicit verified link to the job on the next Library read. No Dataset or Analyzer IDs are rewritten. File-backed research jobs can resume from stage checkpoints after a failed run or server restart; transient progress is process-local. Restarted runs are reported as interrupted until the user explicitly resumes them.

There is no 180-second analysis cutoff. The legacy Analyzer **list and detail projection** still hides sources over 180 seconds; Library retains their evidence flags and analysis status. A short completed research job can open its existing Analyzer detail. The future unified Analyze workspace should show long-form evidence and detailed stage outputs directly.

## Real smoke (2026-10-09)

The 10.495-second public TikTok Library source created one research job and ran Ingest, then ASR stopped because the source has no detected speech. Library shows the linked failed job and only the ingest evidence; no score, candidate, render, clip MP4, or Project was created. A second, already analyzed non-Gold Library source reused its compatible completed job without creating a new job or changing its artifacts. That source exposes transcript, story, visual, and audio evidence through Library. A new analysis run that reaches Source Analysis on a speech-bearing Library upload remains to be validated with real media.
