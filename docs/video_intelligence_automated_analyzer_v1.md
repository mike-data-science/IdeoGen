# Video Intelligence Automated Analyzer + Source Linking v1

Implemented 2026-10-14 over Master Architecture v2. Video Intelligence owns the UI and orchestration; existing jobs, SourceIdentity, Dataset Factory, Review, Reverse Edit and content-addressed ArtifactRefs retain ownership. CREATE, Editor Brain, selection, rendering and templates are untouched.

## Architecture

```mermaid
flowchart TD
    C[VI Analyze: collection inputs] --> D[Public platform adapter / cached catalog]
    D --> A[Existing acquisition / content hash dedupe]
    A --> F[Existing checkpointed analysis jobs: fast profile]
    F --> R[Signature retrieval: top 3]
    R --> M[Existing multi-span Reverse Edit alignment]
    M --> V{Exact / probable / ambiguous / no match}
    V --> E[Conditional existing deep Source Analysis]
    E --> K[ReferenceDNA / ReferenceTimeline / Dataset examples]
    K --> U[VI source-reference relationships / inspector / Review]
    S[(Existing jobs SQLite: collection checkpoints)] --- C
    O[(Dataset Registry + hash-addressed objects)] --- K
```

The collection worker orchestrates existing stage runners; it is not a new analysis engine. Its one OS resource lock serializes collection download/ASR/audio/visual/matching/deep work. Failures are saved per item. The CLI and HTTP endpoints share the same store and engine.

## Contracts

- `AnalysisCollectionV1`: ID, name, timestamps, inputs, policy, default profile, discovery diagnostics, status, statistics and provenance. Large evidence is referenced through ArtifactRefs, not embedded in collection state.
- `AnalyzerProfileV1`: same ingest/WhisperX ASR/diarization/PANNs stage schemas for all durations. Fast stages are ingest, ASR, diarization and events; scene observations/signatures and bounded visual grammar follow. Missing story structure in the fast pass uses the existing deterministic transcript-only semantic builder with `llm_client=None`; units retain their inferred/rule provenance. Deep uses the existing SourceAnalysisStage only when useful. No 180-second gate.
- Items: stable platform/URL or imported-media key; source/reference role; metadata reference; media hash; native Dataset record ID; SourceIdentity route; job/run IDs; evidence refs; coverage, errors and resumable state.
- `SourceMatchV1`: verdict, source ID where unambiguous, observed coverage, retrieval/temporal evidence, method and identity state. Confidence is alignment evidence, **not a calibrated probability**.
- `AudioObservationsV1`: existing intelligence plus SpeechRegions, MusicRegions, SFX/vocal events, transitions, energy and optional measured beat candidates. `AudioReferenceLibraryV1` is an optional documented contract, not a downloaded pack or an exact-recognition system.

Item states: DISCOVERED → DOWNLOADED → TRANSCRIBED → FAST_ANALYZED → MATCHED → DEEP_ANALYZED → REVERSE_ENGINEERED → COMPLETE; FAILED retains last successful state and artifacts. A speech-detector abstention remains unavailable and does not prevent sound/visual observations. Sources skip reference matching/reconstruction phases.

**COMPLETE means collection work finished, not every modality is known.** Coverage and `analysis.status: partial` remain visible. Historical imports explicitly record `effective_profile: historical_cached_import`; they are not falsely presented as current fully analyzed sources.

## Adapters and public access

| Input | Implementation / current live state |
| --- | --- |
| YouTube channel videos, Shorts, playlists | Existing yt-dlp paginated flat metadata; SUPPORTED on both configured accounts |
| YouTube query | Existing public search extractor, bounded 100 results unless explicit max-items; creator catalogs remain uncapped |
| Instagram creator/profile/reels | Existing profile extractor, `/reels/` normalized to profile enumeration; upstream marks extractor broken; real input returns RATE_LIMITED (429) |
| Instagram hashtag | Existing public tag extractor only with explicit platform; not validated live and not part of default collection |
| TikTok creator/profile | Existing public user extractor/pagination; fixture validated, real profile NOT_CONFIGURED |
| TikTok hashtag / platform-general search | UNSUPPORTED with current available tooling |
| Individual public YouTube/Instagram/TikTok URL | Existing acquisition; AUTH_REQUIRED on the tested full YouTube player URL |

Discovery states: SUPPORTED, AUTH_REQUIRED, RATE_LIMITED, UNSUPPORTED, FAILED. Historical AVAILABLE diagnostics remain readable. NOT_CONFIGURED / NOT_DISCOVERED are preview-only facts. No cookies, browser sessions, implicit yt-dlp config, private access, proxy escalation or retries through platform denials are used by metadata discovery. Individual public-only acquisition ignores implicit yt-dlp config too; existing authenticated CREATE callers keep their original behavior. The adapter delegates pagination to existing extractors rather than adding a second scraper. An upstream extractor being present does not prove live public access works.

Every platform metadata snapshot is content-addressed and timestamped. Rediscovery retains history and previously completed job/evidence state, but creator-ID conflicts preserve the old record and surface CONFLICT. Stable IDs include platform. Cached URL matching checks platform plus ID; matching an Instagram/TikTok item ID to a YouTube job is forbidden. Probable source relationships are never merged.

## Source catalog and caches

SourceRecord and ShortRecord are existing Dataset Factory contracts. Exact media SHA-256 deduplication reuses native records; stable platform/URL keys dedupe discovery. Titles/durations/probable links do not merge identities. Canonical SourceIdentity mapping is projected from native records; no new identity system. New native sources enter Library before intake aliases exist. Compatible cached source jobs receive a collection-owned job link so Source Workspace resolves their evidence without changing the original job or rerunning models.

Downloaded references are registered after matching so new exact pairs have the correct native source relationship. Existing unpaired historical records are not rewritten to force a relationship; collection match evidence remains inspectable.

Compatible checkpoints, cached scene boundaries and prior collection artifacts are reused. Foreign cached jobs are read-only; new/continued analysis uses collection-owned research jobs. ASR artifacts are byte-bound through existing ingestion timing provenance. Portable ASR copies and stage versions permit reuse after recovery. Failed ASR does not invent transcript words. Deep analysis creates existing AnalysisRun records and uses existing duration-independent Video DNA persistence; old successful runs are preserved.

## Analysis and coverage

Every item records transcript/audio/scene/visual/text/motion/B-roll/source-match coverage. Transcript ratio describes observed speech time, not word accuracy. Missing detectors and wholly unknown transform/layout observations are UNKNOWN. Completed matching updates source-match coverage independently. Geometry-only text is PARTIAL. No detected event is not an assertion that no event exists.

Fast visual grammar reuses OpenCV ORB/RANSAC, cached faces/OCR and scene boundaries. It emits supported/candidate/unknown layouts, transforms, text tracks and pattern interrupts with sparse coverage. Full videos are sampled with the existing bounded budget. This is not full-frame semantic/VLM analysis.

Audio reuses PANNs AudioSet, RMS/flux/dynamics, ASR speech and existing music/SFX/ducking inference. Laughter remains a detected vocal event, not proof of an inserted effect. Music-only measured flux can produce inexpensive librosa beat candidates; speech/music mixtures or missing signal evidence abstain. Exact SFX identity, licensed asset matching and separation remain optional/unavailable. Existing cached intelligence is normalized rather than replaced.

Deep is selected for exact/ambiguous references, their exact linked sources, human-requested or selected training items. The inspector’s explicit **Analyze deeper** action queues that existing path and retains the previous ReferenceDNA artifact. SourceAnalysisStage retains its existing bounded visual/OCR/face/semantic implementation. Newly completed deep evidence refreshes the observational grammar/audio projection and coverage from that evidence, without another semantic call. No heavy new model is installed and no full-source VLM pass is added.

## Matching and trust

1. Existing signature retrieval combines ordered transcript trigrams, spectral fingerprints and available speaker evidence; shortlist top 3.
2. Existing Reverse Edit aligns retained source speech/audio across multiple KEEP/MOVE spans.
3. Exact promotion requires ≥90% accepted temporal coverage and independently ≥85% transcript and audio-supported coverage, with ≥10 percentage-point separation from another viable source. Otherwise probable/ambiguous/no match. These are conservative source-identity gates, not clip-quality thresholds.
4. Existing transcript gap validation distinguishes verified_removed_gap, transcript_conflicted_gap and unresolved_gap. Gaps are never promoted merely because they occur between retained spans.

Exact pairing is distinct from professional trust. Tier A and positive retention/selection guidance still require existing explicit approval, professional attestation, canonical verified identity and reviewed operation-specific evidence. Generated or manual-folder origin is not professional verification. Final-only/probable references cannot expose source removals as fact or positively teach KEEP/REMOVE/MOVE.

Exact new native pairs reuse `build_example_from_artifacts`; unreviewed examples stay unreviewed. No generated judgment or approval is appended. ReferenceDNA/ReferenceTimeline remain their existing versioned contracts. Motion/B-roll candidates do not become verified observations.

## UI

Inside Video Intelligence: **Library · Discover · Analyze · Review · Compare · Learning**.

- `#video-intelligence/analyze`: collection list/create form.
- `#video-intelligence/collections/{collection_id}`: saved progress, metadata discovery, dry run, start/pause/resume/retry; source/reference/matched/unmatched/probable views and platform/state/match/trust/creator/media filters applied before pagination.
- Existing `#video-intelligence/source/{identity}/analyze` remains source-contextual.

Sources show linked reference titles; references show their exact parent where verified. Probable matches remain separate. Relationship counts span the collection, not only the current page. Source links use the existing canonical Library identity when available.

One inline inspector caches evidence on first opening. Overview, Story, Transcript, Visual, Audio, Motion, B-roll, Source match, Reverse engineering and Reference DNA panels share the cache. Technical objects are collapsed; large lists are bounded. Review opens the existing global VI Review experience. No new major sidebar product, renderer or duplicate Dataset UI.

Polling belongs to the collection parent only, every 2.5 seconds while QUEUED/RUNNING, and stops on terminal state/error/pause. Playback, panel switches and reopening unchanged evidence do not refetch. Collection IDs survive canonical hash normalization and Back/Forward.

## Resumption and portability

Collection tables live in the existing jobs DB. Backend startup drains saved QUEUED/RUNNING collections. OS locking prevents two collection workers from executing stages simultaneously. Pausing takes effect between stages/items; it does not kill an active decoder/model. Retry retains successful artifacts. A failed item never discards siblings.

Canonical: Dataset JSONL, human reviews/preferences/examples/performance, collection/job/run metadata, byte-addressed evidence and media. Back up **jobs DB + job artifacts + entire Dataset registry including objects + SourceIdentity index + Library intake records + collection snapshot**. Git owns contracts/code/examples, not media durability. Cached media is hard-linked into local hash-addressed storage where possible; records do not embed media. Local content addressing is not remote protection.

`local_cache_index_v1.jsonl` is regenerable. `snapshot` exports collection/item metadata plus checksum inventory; `restore-metadata` verifies restored object hashes, recreates local asset locators and refuses conflicting existing records. Restore native Dataset records with existing Dataset backup tooling, restore jobs/artifacts, copy protected objects, then restore collection metadata. Pending expensive evidence may be recomputed when compatible checkpoints genuinely cannot be restored. Model caches are regenerable from the existing approved model stack. For an isolated analysis runtime, set `IDEOGEN_HOME` and use its jobs DB. A custom metadata-only `--db` cannot write analysis jobs to a different production DB.

**Azure tooling is retained unchanged. Its existing Dataset-only backup does not alone protect collection jobs DB / collection artifacts.** Include the additional inventory/object and jobs boundary in operator backups; no remote restore/durability claim was made in this task.

## Cached acceptance

Artifacts: `artifacts/automated_analyzer_v1/acceptance.json` and `gold_import_manifest.json`.

The isolated registry contains 3 full sources, 5 references (Anton manual02, Boxer manual01, Lacy manual03, Submagic7 final-only, one cached DoubleCoverageCity short), 3 recorded-pair training examples and two append-only metadata performance snapshots from the cached social item. Zero human judgments were fabricated. Collection records, native records, reverse artifacts and ReferenceDNA survive a new process/store instance.

| Reference | Imported known pair | Fresh signature retrieval / alignment | Coverage |
| --- | --- | --- | --- |
| Anton manual02 | Exact byte-bound historical pair | PROBABLE_SOURCE | 79.90% |
| Boxer manual01 | Exact byte-bound historical pair | PROBABLE_SOURCE | 98.96% |
| Lacy manual03 | Exact byte-bound historical pair | PROBABLE_SOURCE | 83.85% |
| Submagic7 | Final-only retained | EXACT_SOURCE hypothesis in separate read-only evaluation | 99.77% |
| Cached DoubleCoverageCity Lacy short | No asserted pair | PROBABLE_SOURCE | 94.76% |

Fresh evaluation does not rewrite imported winners/pair evidence. Near-complete coverage alone is insufficient for exact promotion: independent evidence is required. Submagic source discovery does not manufacture professional provenance or approval. The cached Double Coverage item reused all compatible analysis stages; zero ASR/source/model runs and its real job artifacts remained unchanged. Native real Dataset JSONL remained hash-identical; write validation used isolated registry/DB only.

## Double Coverage real metadata dry run — 2026-10-14

Prepared **DRAFT** collection `analysis_collection_928f7302bcae4be9`; not queued or started. `examples/doublecoverage_collection_v1.json` uses:

- User-confirmed Instagram `https://www.instagram.com/doublecoverage/reels/`. Older publisher feed points to `doubl3coverage`; the user's correction wins, and the two profiles are not merged. Current public metadata request: HTTP 429 / RATE_LIMITED; posts and reels counts **unknown**, not zero.
- User-confirmed full YouTube `@DOUBL3COVERAGEPODCAST`, independently verified by live catalog channel ID `UCf1q6dhccWr6eQEcFFnJSbA`. Official Shorts are another tab of this verified channel.
- Existing cached `@DoubleCoverageCity`, independently verified channel `UC93P8P7FgETAOqCiTCI1f_Q`; preserved as a separate reference account, not silently collapsed into the official creator.
- No guessed TikTok account. NOT_CONFIGURED until a verified URL is supplied.

| Scope | Real count |
| --- | ---: |
| Official YouTube Shorts | 157 |
| DoubleCoverageCity Shorts | 22 |
| YouTube full sources | 32 |
| Total discovered | 211 |
| Cached media / compatible ASR / compatible historical source analysis | 22 / 22 / 22 |
| Need download / ASR | 189 / 189 |
| Need current fast projection / match / reverse engineering | 211 / 179 / 179 |
| Known full-source duration | 85,564s = 23.768 hours |
| Unknown remaining durations | 157 references |

The 22 historical analyses can be reused, but still need the collection's current signature/grammar/artifact projection; `already_analyzed` does not claim all current modalities are complete. Current collection statistics count newly acquired/processed records separately from historical cached work. Shorts membership is determined by Shorts URL/catalog signals; source videos by the videos/live catalog, with dimensions + duration only as fallback. Unsupported type stays UNKNOWN. Classification does not introduce an analysis-duration gate.

All creator posts are collected by default (`max_items: null`). Older explicit limits remain readable. Optional CLI `create --max-items N --since YYYY-MM-DD --platform youtube` writes a debug/safety policy; these are not ordinary UI requirements. Unknown dates survive a since filter. YouTube search is bounded because it is not a complete creator catalog.

Public catalog metadata succeeds, but the individual full-source player probe `SZxNb2SkDiw` returned **AUTH_REQUIRED: sign in to confirm you're not a bot**. This task neither bypassed it nor validated mass download. Live collection scope remains incomplete while Instagram is blocked and TikTok is unconfigured. Available YouTube items can proceed independently once the operator approves and public media access permits it.

Artifacts: `artifacts/automated_analyzer_real_collection_v1/{identities,dry_run,discovered_items,portability_manifest,data_safety,restore_verification}.json`. No media downloads, ASR, source-analysis or semantic calls ran.

## Collection preview and matching timing

Video Intelligence → Analyze → Double Coverage displays Social references (per-platform numbers or explicit unknown), Full sources, known source hours, cached/transcribed/analyzed counts and planned work **before Start analysis**. Creator inputs accept multiple profile URLs, one per line. No count setting was added. Parent collection/detail owns the compact preview; no child preview requests/polling. DRAFT and terminal states do not poll; active state retains existing single polling loop and stops after loading final item state. Inspector responses cache the returned item version even when opened via a relationship link without a version, preventing a repeat fetch.

`SourceMatchV1.timing`: retrieval_ms, alignment_ms, candidate_count, alignment_count, top_k. Retrieval is bounded to 3 by the default profile (validated range 1–20); alignment still uses existing confidence gates, not every catalog source. No thresholds changed. Timing is measured in the actual matching function and retained in the saved item summary/artifact.

## Portability readiness

Collection metadata/items are in the existing jobs SQLite. Platform snapshots and future analysis/match/DNA/timeline artifacts are Dataset ArtifactRefs in `objects/<hash prefix>/<hash>`. Native source/short/example/review/preference/performance records remain Dataset Factory JSONLs. `snapshot` includes collection/items, object inventory, native registry checksums, SourceIdentity and Library intake/visibility records plus hashes, and the JSON-artifact dependency inventory for cached jobs. Cached ingest sample hashes are explicitly **sample hashes**, not full media SHA-256; full acquisition registers verified content-addressed media.

Backup together: snapshot JSON; native Dataset JSONLs (including human_labels/preferences/performance), objects, jobs DB + required job folders/media, SourceIdentity/Library files. SourceIdentity/intake payloads are included for portability but operator restore must put those files back at their configured locations; `restore-metadata` restores collection tables after existing Dataset objects/registry are restored. Git contains code/config/docs, not the canonical media/knowledge store. Missing generated projections are regenerable; human judgments are not.

Local verification restored this DRAFT's 211 metadata records and content objects into a fresh isolated SQLite/registry. The prior Anton/Boxer/Lacy migrated acceptance registry also restored using the same contract and preserved native record checksums; it remains an explicitly isolated acceptance registry, not an unrequested second import into the real Dataset. **No current remote backup was verified.** Readiness: LOCAL_EXPORT_READY_REMOTE_BACKUP_REQUIRED. Existing Dataset Azure backups alone do not automatically include newly created collection tables/SourceIdentity/cache dependencies. The exported inventory is not a promise of VM durability.

## Commands

Run from `/data/IDEOGEN`. The first command below is the real externally fetching run; it was **not executed**. The prepared DRAFT has already completed metadata discovery, so Start downloads/analyzes/matches/reverses/persists that saved scope using checkpoint resume. Blocked discovery inputs remain explicit diagnostics; rerun Discover metadata later when public access is restored. Unavailable individual items fail independently.

```bash
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli start analysis_collection_928f7302bcae4be9
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli pause analysis_collection_928f7302bcae4be9
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli resume analysis_collection_928f7302bcae4be9
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli status analysis_collection_928f7302bcae4be9
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli retry analysis_collection_928f7302bcae4be9
# Metadata only; never downloads:
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli discover analysis_collection_928f7302bcae4be9 --refresh
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli dry-run analysis_collection_928f7302bcae4be9
PYTHONPATH=pipeline:. .venv/bin/python -m ideogen_pipeline.video_intelligence.automated.cli snapshot --output collection_snapshot.json
```

Pause is cooperative at item/stage boundaries. Resume/retry keep completed work; a held collection resource slot leaves another worker queued. Concurrent unrelated CREATE workloads remain an operator scheduling concern.

## Technology choices

| Technology | Decision | Reason |
| --- | --- | --- |
| PySceneDetect | ALREADY HAVE | Current classical boundaries and cached reuse |
| OpenCV ORB/RANSAC | ALREADY HAVE | Existing temporal transform/visual corroboration |
| RapidOCR + cached faces/layout | ALREADY HAVE | Existing bounded SourceAnalysisStage; no extra detector stack |
| PANNs/AudioSet | ALREADY HAVE | Existing music, vocal and SFX-class evidence |
| librosa | ALREADY HAVE | RMS/flux and conditional inexpensive beat estimates |
| Demucs | ALREADY HAVE (optional) | Existing vocal-isolation path; not a collection-wide prerequisite |
| TransNetV2 | PROTOTYPE | Research recommends a held-out detector comparison first; no installation here |
| AutoShot | NOT NEEDED | No evidence yet justifies a parallel scene detector |
| PaddleOCR/docTR | NOT NEEDED | Existing RapidOCR first |
| Beat This | NOT NEEDED | No installed model or measured need; retain uncertainty |
| CLIP/SigLIP | PROTOTYPE | No suitable registered cached model found; evaluate a licensed small corpus before adding a flagged model |

Decisions reuse the saved Claude/Gemini/Perplexity synthesis. No new embedding model, VLM, vector service or dependency was installed.

## Limitations / real-world gates

- Instagram public access currently returns 429 and the installed upstream profile extractor is marked broken; no workaround was fabricated. TikTok identity remains unconfigured.
- Real metadata catalogs are validated; actual individual YouTube media access returned AUTH_REQUIRED. Large downloads and fresh/deep collection analysis still require operator approval and valid public access.
- Exact-match thresholds are conservative and not calibrated recall/precision estimates. The real examples demonstrate abstention, not universal matching accuracy.
- Motion/text/B-roll are sparse candidates; OCR/face absence is unknown. Exact SFX identity and arbitrary After Effects reconstruction are unavailable.
- Collection resource execution is serialized. It does not impose a new global GPU scheduler on unrelated Create/legacy workers; operators must avoid competing workloads on T4.
- Remote object upload/VM restore and newly computed deep model stages were not run. The source-model calls in the cache acceptance test were explicitly forbidden.

## Validation

Focused backend checks: 126 passed (collection orchestration, SourceIdentity, visual grammar, reverse engineering, ReferenceDNA). Frontend route checks: 9 passed. Production browser validation verifies source/reference links, inspector caching, terminal polling (including active→terminal final-item refresh), readable control contrast, Back/Forward, keyboard focus and a 390px layout. Production build passes with the existing chunk-size advisory. No full suite, new models, external downloads or CREATE renders ran. `git diff --check` still reports pre-existing whitespace outside this task; task files are clean.

### Real-collection follow-up validation

62 focused backend checks passed, 4 route checks and 3 production-preview browser checks passed, production frontend build passed. Browser checks use GET-only read servers and verify metadata preview counts/unknowns, inspector caching, active→terminal polling, Back/Forward and 390/900/1440px layouts. Global diff check finds only prior Studio/scoring whitespace; this task’s files pass. Native real Dataset, SourceIdentity, jobs, AnalysisRuns and creator catalog were hash/row-identical; only the regenerable local cache locator index gained metadata-object entries. Nothing staged or committed.
