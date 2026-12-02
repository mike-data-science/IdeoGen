# Caption corrections and reliable clip editing — 28 November 2026

## Delivered behavior

Open a clip editor, choose **Captions → Edit caption text**, search for a source word, and replace its spelling. The correction identifies the exact original word, start time and end time, so editing one occurrence of a name does not replace every occurrence. Restore original word removes that correction.

The normal editor saves asynchronously in order, with a visible saved/error state and a Retry save action. An in-flight save finishes before the next request; intermediate pending states are coalesced to the latest edit. Rendering and visual suggestions wait for saving to finish. Unsaved changes trigger a native warning when leaving the tab; Back to clip also checks for unsaved changes. This is not a replacement for a disk backup.

Corrections remain separate from the source ASR transcript, audio and timing. The source word timestamps are reused. Stale or ambiguous anchors do not modify another word: they are recorded as unapplied in the caption audit. Replacement text is limited to 80 characters on one line; this is spelling/text correction, not sentence re-alignment or translation. Very long replacements can still need visual review because they share the original word's display time.

The renderer applies valid corrections before remapping caption words to the edited timeline. The saved EditTimeline includes `caption_corrections` with applied/unapplied entries and `original_asr_modified: false`. The existing ASS escaping still handles subtitle formatting characters. No inference or retranscription is required for a spelling correction.

## Protecting existing edits

`clip_edits.json` updates now merge under a thread/process file lock and replace the JSON atomically using a unique temporary file in the same directory. Concurrent updates to different clips preserve both records. Unknown fields inside a clip remain intact. A corrupt existing file causes a visible failure instead of silently replacing it with empty state. Suggested overlays merge with the latest saved edit rather than an old snapshot.

The active web backend, alternate pipeline API and CLI overlay path use the shared storage helper. The operating-system lock uses the standard Windows/Linux primitives; no `fcntl` shim or third-party lock package was installed.

New clip edits inherit the last rendered source ranges, so a caption/style correction preserves generated multi-span cuts. Changing the source bounds or pause trimming explicitly switches to manual cut ownership. Invalid inherited ranges block the edit rather than silently rebuilding it. Existing edit files without a cut-policy field retain their legacy manual behavior. This compatibility rule means old manually saved edits are not reinterpreted as generated cuts.

The source preview skips inherited gaps, and the Framing inspector says when saved cuts are being preserved. The timeline shows inherited gaps as read-only; changing pause trimming or source bounds explicitly enters manual cutting. Caption corrections remain attached to their original source times across these changes.

Manual pause removal keeps short surviving spans, including brief replies. Proposed cuts are checked against all recorded word timings, including overlapping speakers and words that extend into the selected range. If the metadata is out of order, this guard may leave some pauses in place. Existing cut toggle indices keep their order.

Published removal metadata now follows the actual retained ranges. A pause preserved by the editor is absent from the removal list. Inherited audio crossfades are matched to their source intervals and applied to the corresponding joins. The 41 focused metadata checks covered short replies, overlapping speech, disabled cuts and crossfade routing. The VM playback check still covers the sound of real joins.

## Local validation

- **43 focused Python tests passed**, covering exact text anchors, stale/ambiguous corrections, save/reload, time remapping, ASS text generation, concurrent storage writes, failed atomic replacement, corrupt-file preservation, overlays, inherited cuts, legacy manual edits, context projection and VM preflight metadata.
- **3 frontend unit tests passed** for save ordering/coalescing, failed-save retry and exact-word restoration.
- **1 browser workflow passed**: simulated storage failure, visible retry, saved correction after editor reopen, unchanged source transcript, inherited cuts preserved through text editing, explicit switch to manual cuts, and layouts at 390px/768px. Demo requests stayed in memory; no backend/video-processing request was sent.
- Python compilation, patch whitespace and `npx tsc --noEmit` checks passed, without a production build.

The ASS test generates subtitle text only. No media analysis, downloads, ASR, camera inference or FFmpeg/video render was run on the laptop. Graphify update was attempted but Graphify is unavailable locally.

## First VM check

Transfer the new source files along with the modified files; do not rely on a clone of the old commit. Open the real workspace using `?demo=0`.

```bash
PYTHONPATH=.:pipeline python -m pytest \
  pipeline/tests/test_caption_correction_workflow.py \
  pipeline/tests/test_timeline_edits.py \
  pipeline/tests/test_review_context_mapping.py \
  pipeline/tests/test_clipping_readiness.py -q
node --test app/tests/editorSaveQueue.test.mjs
```

On one cached clip with multiple generated source spans, record the existing retained ranges, correct a name, rerender once, and compare the saved retained ranges and spoken context. Confirm the spelling, word highlighting, subtitle placement and audio/word synchronization visually. Then try an explicit source-range change and verify it is labeled manual. The video-quality outcome remains unverified until this VM review.

If the caption audit contains unapplied corrections, inspect whether the clip range or source ASR changed. The read-only `scripts/check_clipping_readiness.py --job-dir ...` now reports this as a warning. Do not rerun ASR or render repeatedly to hide a stale anchor.
