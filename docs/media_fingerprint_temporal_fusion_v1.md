# Media Fingerprint + Temporal Fusion v1

## Scope and checkpoint

The existing Analyzer, source matcher, source decisions and frozen calibration baselines remain authoritative. This is an observational enrichment and review projection, not an edit executor. No ASR, diarization, Reverse Edit, model, download, or whole-collection run is invoked.

Before implementation a branch, `checkpoint/pre-media-fingerprint-v1`, was created at `9c8266a`. A private checkpoint lives in `.ideogen/checkpoints/pre-media-fingerprint-v1/`: complete-history Git bundle, binary tracked working-tree patch, untracked source/tests/docs/config archive, research/skills archive, classified manifest and checksums. Bundle verification passed. No commit was forced: mixed feature changes, thousands of generated files and modified tracked `cookies.txt` made a blind checkpoint unsafe. These files are private (directory 0700, files 0600); the patch contains the tracked cookie change. Never publish this checkpoint. It is local preservation, not an off-VM backup; copy it securely before VM replacement. Generated media and canonical object storage remain in their existing locations.

## Architecture

```mermaid
flowchart TD
  C[Existing cached ASR / audio signatures] --> F[MediaFingerprintLayerV1]
  M[Cached media / bounded sparse frames] --> F
  F --> O[VisualOriginMapV1]
  V[Existing scene / layout / text / motion / music evidence] --> T[TemporalFusionEngineV1]
  O --> T
  T --> R[Coherent regions + child events + style tracks]
  R --> H[Teach IDEOGEN: aggregate review targets]
  V --> D[Technical evidence: original detections]
```

`media_fingerprint.py` reuses cached transcript words and 250ms spectral vectors. Its visual baseline is a 63-bit DCT perceptual hash of full/center/top/bottom views, with texture checks. This is **not PDQ**, robust arbitrary-crop matching, or a cryptographic visual identity. Full media SHA-256 remains canonical identity. Existing accepted local ORB/RANSAC evidence can corroborate source visuals at its actual recorded times.

Uniform reference sampling uses one FFmpeg streaming decode at 1fps. Nearby requested source timestamps are grouped into bounded windows and decoded once per window, avoiding a full long-form decode and avoiding a GOP seek per individual frame. FFmpeg also avoids this VM's OpenCV AV1 decoder failure. Decode failure is not a valid empty fingerprint index. Partial sampling is explicit; timing is approximate at the sampling interval. No sampled frame images are persisted by the index.

### Contracts and storage

- **MediaFingerprintV1**: media hash/id, interval, fingerprint type/version, payload ArtifactRef, stage key and provenance. Large vectors/words are outside main records.
- **KnownVisualAssetV1**: fingerprint candidate identity, first seen, idempotent usage/source refs, duration and original asset content hash UNKNOWN until independently known. Exact fingerprint observations can share an entry. Similar fingerprints return COPY_CANDIDATE; they never merge media/source identities. No semantic descriptions are generated. Asset lookup is bounded to 20 returned candidates and uses the existing local index; it is a linear baseline.
- **VisualOriginMapV1**: SOURCE_VISUAL / INSERTED_VISUAL / MIXED_LAYOUT / UNKNOWN. A sparse perceptual match is supporting evidence, not independent human verification. Source visuals may also use existing accepted ORB evidence, only inside its bounded final-video interval. Visual mismatch requires both a verified pair, ASR evidence and **local** source/reference spectral continuity before it supports insertion. A few matched audio frames somewhere in a broad KEEP span cannot establish continuous audio throughout that span. Mismatch alone is insufficient. UNKNOWN is preserved.
- **EditingRegionV1**: ID, times, type, visual origin, layout, child events, confidence, refs and uncertainty. Source regions require supporting origin evidence. Layout and visual-replacement regions may coexist with retained source narrative.
- **CaptionTrackV2**: one caption grammar group per reference; explicit active intervals, placement/bbox distributions, line count, case, phrase timing/cadence, dynamic styles, approximate geometry size, highlighting/background/stroke/shadow evidence, font shortlist/UNKNOWN. This is a style group, not proof that text exists continuously or that all fragments are the same object. Non-caption tracks group by role and zone, retaining active intervals and evidence.
- **MusicRegionV2**: observed spans, speech overlap, energy behavior and uncertainty. Speech is not a split boundary. Gaps up to 1s may bridge neighboring music evidence; up to 2s requires shared background-music labels. This does not identify the same recording or prove music in every gap.

New `media_knowledge_v1.jsonl` rows in the existing Dataset Registry reference CAS artifacts for fingerprints, known-asset snapshots and fusion results. The existing registry backup manifest discovers these refs. Local stage keys and lookup JSON files are regenerable indices; CAS knowledge records are portable. Source/short/review/collection records are not rewritten. Canonical storage means durable, not human-confirmed: these new observational records remain unreviewed evidence.

## Fusion rules

B-roll seed intervals require combined cached evidence. A seed can extend through the same observed full-visual layout when speech continues; a return to speaker layout ends that extension. Different adjacent scenes do not fuse merely because they are close. Origin-supported continuous insertion can bridge a short internal gap. Parent regions retain cuts and layout events instead of treating every scene as a new B-roll occurrence.

Layout states are FULL_SPEAKER, FULL_VISUAL, FRAMED, SPLIT_VERTICAL, SPLIT_HORIZONTAL, PIP, IMAGE_FULL and UNKNOWN. Short UNKNOWN dropouts require equal adjoining states. Repeated pane seams may bridge short missing detections only with matching boundary geometry and no positive speaker evidence. Such inferred continuity remains a reviewable uncertainty. Panel geometry carries times; internal cuts do not automatically imply a full-canvas layout exit. This is not semantic panel-object tracking.

Taxonomy separates EDIT_TRANSITION (CUT etc.), CAMERA_OR_EDITORIAL_MOTION, LAYOUT_EVENT and GRAPHIC_EVENT. CUT is excluded from the primary Motion queue. Cached affine fits require sufficient inliers, spatial support, limited rotation and conservative scale/translation deltas. Supported fast scale changes can be PUNCH_IN; translations can be directional REFRAME. Physical camera versus editorial cause remains UNKNOWN. Static or failed fits do not become motion.

KEEP/REMOVE/MOVE values and verification states are unchanged. Enriched KEEP operations reference visual children; a visual replacement is never converted into a source-narrative removal.

## Fonts and technology choices

Only existing bundled Anton, Archivo Black, Inter Bold and Montserrat Black fonts are sampled with Pillow. Text crops with cached OCR can be compared with synthetic glyph masks. Shape IoU returns an uncalibrated shortlist, not an exact font assertion. Exact font, unsupported color/emphasis and animation remain UNKNOWN. Geometry variation alone is not proof of an active-word pop.

Reuse ASR, spectral signatures and OpenCV/ORB. Prototype local pHash instead of adding PDQ bindings. Chromaprint is redundant for this aligned-speech baseline; vPDQ and TMK add dependencies without measured gain here. SSCD is deferred, disabled and not installed; no CLIP duplicate detector, embedding weights or model calls are introduced. Primary technology sources: [Chromaprint](https://acoustid.org/chromaprint), [vPDQ](https://github.com/facebook/ThreatExchange/blob/main/vpdq/README.md), [SSCD](https://github.com/facebookresearch/sscd-copy-detection). Decisions are in `technology_audit.json`; these are dependency decisions, not claims of measured superiority over unrun models.

## Review integration and compatibility

Teach IDEOGEN requests `projection=regions`; legacy API defaults still return raw observations. Categories are Layout, Captions, Text & graphics, Motion, B-roll / inserted visuals, Audio and Source edits. Region duration, child-event summary and caption-fragment count are visible. Original detections load only when requested under Technical details. Reviewer identity, verdicts and append-only persistence are unchanged.

Aggregate observation IDs are separate from raw IDs and hash the complete aggregate prediction. No child review is inherited as aggregate approval; aggregate approval never automatically approves raw children. Existing raw reviews remain attached to the frozen baseline. Explicitly confirmed aggregate evidence can enter the validated view. Unreviewed aggregates cannot become hard CREATE rules; no learned style is activated. Existing full-inventory cadence learning gates still require the original evidence inventory, avoiding fabricated completeness from one aggregate confirmation.

## Real validation and measurements

Twelve frozen references were used: Double Coverage ×9 and Anton/Boxer/Lacy. Frozen ArtifactRefs are hash-verified before reading. Existing collection items, source/short records and calibration/review JSONLs were checked unchanged; only new media knowledge and cache records were appended.

- **993 raw observations → 186 aggregate review items**, about 81% fewer review targets.
- Baltimore: first B-roll seed **8–10s → 8–12s** candidate; child events are layout change at 8.0s, cuts at 8.166s and 9.366s. This is a 4s hypothesis with sampled boundary uncertainty, not human ground truth. A later seed 18–21s also reaches its observed full-visual boundary at 22s.
- Bobby Green/Arman: **64 layout observations → 24 regions**. Matching seam support joins **6.363–11.817s** into one inferred split region across internal detector gaps. Other unsupported gaps remain UNKNOWN. This is not a claim that the entire 145s reference is split-screen.
- Caption grammar becomes one caption style track per reference where captions were observed, with remaining non-caption text grouped separately. Twelve cached OCR crops supplied font shortlists; exact fonts remain UNKNOWN.
- Motion results include cached-transform punch-in and reframe candidates; cuts remain transitions. No new optical-flow/VLM stack runs.
- Source-origin support is deliberately sparse: Anton has 5 sampled SOURCE_VISUAL, 3 INSERTED_VISUAL candidates; Lacy has 9 SOURCE_VISUAL and 6 MIXED_LAYOUT samples. Baltimore has one locally corroborated inserted candidate; most Double Coverage samples remain UNKNOWN. Counts are sampled intervals, not human-labeled whole-video truth. Boxer remains UNKNOWN under this cheap copy baseline.

First-build measurements (`fingerprint_benchmark.cold.json`) were **0.77–13.38s/reference**, median **3.75s**, including decoding; source-window sampling is separate. Final warm fingerprint lookup was approximately **27ms**, fusion median approximately **8ms**. Known-asset lookup over **959** entries took **42ms** in one measured query. These are CPU timings on this VM, not a promise for another machine. No GPU/model use was requested. Intermediate implementation experiments are retained, not deleted.

Measured fingerprint payloads total **566,268 bytes / 677.22s** of references: approximately **50KB/minute**, **3.0MB/hour**. Linear projection for the collection's 94,225.499 media seconds is approximately **78.8MB**; this is an estimate, not a full-catalog run. It includes reused reference spectral vectors where available, and excludes extra CAS history, known-asset snapshots and sparse source-window payloads. Measured extras are 788,819 bytes for the 959-entry known-asset index, 63,949 bytes for six sparse source payloads, and 7,175,714 bytes of retained knowledge descriptor history. These extra/history figures are not projected as a full-catalog measurement. No frame images are stored by the index.

## Validation

Focused Python tests cover fingerprint/crop/scale stability, unrelated visuals, silent/local audio safeguards, origin gating, fusion negative cases, layout continuity, cut taxonomy, affine motion, caption/headline/dynamic-style preservation, music/speech overlap, immutable raw predictions, append-only aggregate review, source-operation preservation, portable knowledge, asset candidate dedupe and cache reuse. Existing calibration/review tests remain included.

The browser check uses the real 12-reference queue without submitting any real review, checks region seeking, category changes, lazy raw evidence and 1920/1440/1024/390 layouts. Its request interceptor also blocks the preexisting app-level Instagram sync POST. It does not start discovery/download jobs. Screenshots are in the task artifact directory. The frontend production build passes with the existing bundle-size advisory.

Run the bounded cached benchmark with:

```bash
PYTHONPATH=pipeline:. .venv/bin/python pipeline/benchmark_media_fingerprint_temporal_fusion_v1.py
```

It only uses the frozen review set; it never enqueues the full collection. Fingerprint stages reuse content/version cache entries. This task did not enable automatic deep work for 179 references.

## Limitations / next validation

Perceptual hashes are weak under arbitrary crops, overlays, heavy reframing and natural lookalike shots. Local spectral comparison may abstain under added music, retiming or imperfect source alignment. Existing ORB evidence is reused where available, not regenerated. Candidate visual reuse is not asset identity or semantic description. Missing source-copy evidence does not establish B-roll absence. Music bridges and layout hysteresis require human review. Font similarity and dynamic caption animation remain uncalibrated. SSCD/PDQ comparative accuracy, full-collection throughput, independently labeled B-roll boundaries and detector precision have not been measured.

Next: review Baltimore's fused B-roll boundary and Bobby's inferred split region once each, then evaluate precision on confirmed regions before changing any production learning policy. No CREATE behavior or source-match threshold changed.
