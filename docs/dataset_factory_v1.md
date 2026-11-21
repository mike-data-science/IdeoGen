# IDEOGEN Dataset Factory v1

The unit of learning is one source plus one finished short. `TrainingExample` records what is evidenced about story selection, source spans, cuts, framing, captions, audio, and review. Human, Opus, Vizard, Submagic, IDEOGEN, and unknown origins share the same contract. An origin is provenance, never a quality label.

## Contracts and evidence

The typed contracts live in `pipeline/ideogen_pipeline/dataset_factory/contracts.py`. Registry rows carry explicit schema versions and full SHA-256 logical references (`artifact:sha256:<hash>`). Large transcripts and media remain referenced artifacts. Unknown evidence stays null or empty. `TrainingExample` contains `SourceAlignment`, `StoryDNA`, explicit `EditOperation` rows, `VisualDNA`, `AudioDNA`, `CaptionDNA`, synchronized `MultimodalEvent` rows, optional performance references, and human labels. `PerformanceRecord` stores raw platform statistics; no viral score or fixed normalization formula exists.

`Reverse Edit` accepted spans import as inferred alignment. Its raw removed ranges import as `candidate_gap`. A matching validated-gap artifact may promote only `verified_removed_gap`; conflicted and unresolved gaps remain non-removal evidence. A generated EditTimeline supplies a separate `known_generation` mapping and executed cut operations. These are not transcript-verified Reverse Edit gaps. Weak source matches abstain.

Visual DNA records normalized crop segments, cuts, motion, graphics, B-roll and transitions when supported. Audio DNA records source speech, pauses, speaker changes, music and SFX where existing analysis supports them. Multimodal events share output time and separate semantic, visual, caption and audio evidence. Caption DNA records grouping, timing reference, position, colors, font class, casing and emphasis without requiring exact font detection. No new detectors run during import.

Review decisions are labels only for the short they reviewed. A pending packet is not a human verdict. Preferences are separate paired records with explicit reason tags and evidence. Human edit logs preserve `AI_PLAN → HUMAN_OPERATIONS → FINAL_PLAN` with source/output ranges and before/after values; editor UI is outside v1.

## Registry and CLI

`data/dataset_registry/ideogen_dataset/` holds append-only JSONL metadata: sources, shorts, training examples, preferences, human labels, human edit logs, and performance. Duplicate IDs or repeated media hashes in a collection are rejected. Referenced source and short IDs are checked. The local registry is a staging copy; see `dataset_backup_strategy_v1.md` for durable storage.

The optional `local_cache_index_v1.jsonl` resolves logical artifact hashes to files on this VM after verifying bytes. It is ignored by Git and omitted from portable snapshots. Training records work without it once object storage is configured.

Run from the repository with `PYTHONPATH=pipeline`:

```bash
python -m ideogen_pipeline.dataset_factory.cli --registry /path/to/registry ingest-source --source-id source_1 --media /path/source.mp4 --asr /path/asr.json
python -m ideogen_pipeline.dataset_factory.cli --registry /path/to/registry ingest-short --short-id short_1 --source-id source_1 --origin human --media /path/short.mp4
python -m ideogen_pipeline.dataset_factory.cli --registry /path/to/registry build-example --source-id source_1 --short-id short_1 --reverse-edit /path/reverse_edit.json --validated-gaps /path/validated.json
```

`import-generated-job` reads an existing normal job, EditTimeline, render, validation and review packet. It does not score, transcribe, align, or render. A future upload path can accept a source URL plus short URLs, download/cache with consent, establish source compatibility, run Reverse Edit, then call the same import adapter. No downloader is included here.

`SourceShortFinder` is a future source-only interface: input source identity, title, creator and transcript fingerprints; output candidate URL, platform, source-match confidence and raw performance metadata. Candidates require identity verification before training. It is not implemented in v1.

## Splits and future learning

The deterministic split helper hashes **source ID**, so all stories and variants from that source stay in one train/validation/test split. This prevents source and story leakage. Versioned split manifests can be frozen before training.

Future target tables: story preference/ranking; semantic-unit KEEP/REMOVE/COMPRESS/HOOK policy; edit-plan pair preference; presentation operation policy conditioned on semantic and visual/audio state; and relative performance conditioned on creator/platform. No model is trained here. Human, competitor and IDEOGEN edits can be compared within the same source/story without treating competitor outputs as ground truth. Unmatched topics must not be paired.

Portfolio size is dynamic: sources may yield different numbers of viable stories, clips and style variants. No fixed short count or padding rule exists. Deduplication, confidence and review decide which records are useful.
