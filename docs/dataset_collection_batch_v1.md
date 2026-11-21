# Dataset Collection Batch v1 + Dataset Explorer v1

The local-first batch manifest is `dataset_batch_v1`. It groups one source and any number of shorts, each with a stable ID, origin (`human`, `opus`, `vizard`, `submagic`, `ideogen`, `unknown`), optional platform/performance/creator metadata, local media path or future URL, and status. URLs are references only; v1 does not download them. A batch may be partial. The registry's source, short, example, human-label, preference and performance JSONL files remain append-only.

From `/data/IDEOGEN` (or another checkout), with `PYTHONPATH` pointing to `pipeline`:

```bash
export PYTHONPATH=/data/IDEOGEN/pipeline
.venv/bin/python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset batch-create --batch-id interview_01 --source-id interview_01_source --source-media /absolute/path/source.mp4
.venv/bin/python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset batch-add-short --batch-id interview_01 --short-id interview_01_human_01 --media /absolute/path/short_01.mp4 --origin human --platform instagram --views 1000
.venv/bin/python -m ideogen_pipeline.dataset_factory.cli --registry data/dataset_registry/ideogen_dataset batch-build --batch-id interview_01 --generate-asr
```

Repeat `batch-add-short` for the actual short count. `--generate-asr` is opt-in and uses the existing IDEOGEN ASR path; omit it to use only cached ASR and other available evidence. Optional `--source-job-dir`, `--vocal-isolation`, and `--local-visual` reuse existing Reverse Edit preparation. A source job's ASR, diarization, semantic timeline, scenes, and camera artifacts are linked only after its ingest media hash matches the batch source; these artifacts are never rerun per short. For a first batch, build after all files are added; cached source signatures/ASR are shared by the Reverse Edit analyzer across shorts. No Best Clip or normal rendering path is changed.

The batch files live under `registry/batches/<batch_id>/`: `manifest_v1.json`, `batch_summary.json`, `batch_summary.md`, and `analysis/<short_id>/reverse_edit_analysis_v1.json`. Heavy media stays at its original path; portable registry records use SHA-256 artifact references and the local cache index resolves them. New Azure backup snapshots include batch metadata and Reverse Edit JSON. Existing verified snapshots remain immutable; a newly built batch requires a new backup and verification.

`batch-build` creates one partial or full `TrainingExample` per locally available short, preserves unresolved Reverse Edit spans and candidate gaps, and appends raw performance metadata only when supplied. Missing detectors produce explicit unknown fields, not fabricated visual, caption, audio, or story decisions. Existing source artifacts (ASR, diarization, semantic timeline, scenes, camera) are linked through `SourceRecord`; the build does not rerun them per short. Short preparation and exact-source alignment use the existing Reverse Edit analyzer. URL-only shorts stay pending.

The Dataset Explorer is in the app's Dataset navigation. Its API is read-mostly under `/api/dataset`: `home`, `batches`, `batches/{id}`, `sources/{id}`, `shorts/{id}`, `examples/{id}`, `shorts/{id}/alignment`, `shorts/{id}/dna`, and SHA-verified `media/{digest}` (plus thumbnail). `POST /reviews` and `POST /preferences` append new human records; they never rewrite old labels. The current already-imported source and three IDEOGEN shorts appear as a virtual “Existing collection” without fabricating a batch manifest or competitor data. The detail page shows dual players, synchronized seeking on trusted alignment spans, source/output tracks, DNA panels, raw performance, and review/preference controls. Unknown or missing evidence is displayed explicitly. “Open in Editor” is not active yet; the stable short ID is the future handoff key.

For the first real batch, inspect the batch summary and each alignment before using any inferred cuts as ground truth. Reverse Edit candidate gaps are not verified removals unless a validated-gap artifact says so. Neither views nor edit patterns are turned into a quality score.
