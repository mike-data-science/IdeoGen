# Manual render and editorial integrity handoff

## Manual render admission

The backend admits one manual clip render per process by default. `IDEOGEN_MAX_CONCURRENT_CLIP_RENDERS` can select 1–4; invalid values fall back to one. A second render in the same project receives HTTP 409; a different project exceeding capacity receives HTTP 429 with `Retry-After: 3`. Rejected requests are not silently queued. Each accepted worker owns a token so stale cleanup cannot release a newer worker's slot.

This is process-local admission for the manual clip endpoint, not a global GPU scheduler. Use one backend worker on the initial VM. Full source-pipeline jobs and independent CLI processes need separate operational coordination.

## Preserving the previous render

Manual renders now write unique versioned MP4, ASS, timeline and thumbnail paths. After render verification and sidecar creation, publication updates one entry in the existing render manifest under the project lock using an fsynced temporary file and atomic replace. Other clips and manifest metadata are preserved. Failed rendering or publication does not overwrite the previous generation's files. Corrupt manifests, duplicate clip identities, empty artifacts and paths outside the project's clip directory are rejected.

The manual route expects an existing render manifest. Old/unpublished versioned files are retained for recovery and diagnosis; no automatic deletion or disk-retention policy is introduced. Plan storage cleanup after checking the VM pilot. Atomic metadata publication does not certify visual quality.

## Verification boundaries

Local tests exercise real locking/concurrent admission and publication using metadata plus non-media sentinel files. They never call FFmpeg, ASR, model inference or video decode. The Linux-only backend integration tests additionally cover HTTP capacity refusal and cleanup if a thread cannot start; run those on the VM because the full backend registry cannot currently import on Windows.

Editorial correction/teaser and preflight changes are delegated to Claude Opus 4.6 Thinking through Antigravity after the Gemini sessions failed. Their final validation is recorded after integration; launching a model is not evidence that its patch was delivered.

## Delivered editorial fixes

Opus delivered the correction/teaser/preflight patches and tests. Independent acceptance checks then exposed remaining contract gaps, which Codex corrected: strict source-word types, Unicode linebreak/surrogate rejection, exact source quotes, invalid parent bounds, giant-integer handling and the producer's actual chapter-map schema. Timestamp bounds now agree with the 366-day source contract instead of introducing unrelated one-day/week limits.

Preflight reads `clipping_evidence.json`, validates its millisecond chapters/events/controls, rejects nonfinite JSON even in unused fields, and bounds actual JSON reads. Missing legacy maps remain warnings. Timeline JSON must be project-local; source path relocation does not probe UNC paths. Source seconds and retained-range milliseconds are checked in their proper units.

Final targeted local suite: **224 passed, 1 skipped**. The skip is the Linux-only full backend integration noted above. Separate verification also exercises the real manual edit orchestration with every media operation replaced by sentinel writers, including failed verification before publication. No actual media decode, inference or rendering was started.

Antigravity stopped Opus with `Third-party quota reached`, reporting a reset in approximately 86 hours at that point. No substitute external model was started after that limit; Codex completed integration and validation. Graphify refresh was attempted but is unavailable on the laptop.

## Edit persistence follow-up — 30 November

The editor queue now acknowledges only the latest pending draft: an earlier request finishing while a newer save is pending cannot announce that the draft is saved. A superseded request's failure is cleared only by a successful later save; even a promise rejected without an error value causes `flush()` to reject, preventing render-after-failed-save.

Edit parsing now requires actual booleans for pause removal, numeric finite source bounds, integer cut indices, valid overlay geometry/timing and unique overlay identities. A string such as `"false"` is rejected instead of silently enabling pause removal. Huge integers become validation errors rather than overflowing during float conversion. Source bounds follow the existing 366-day contract. Overlay times remain allowed beyond a shortened clip so existing edits can be trimmed downstream.

Saved edit metadata has an 8 MiB read/write limit and at most 1,000 clip entries (indices 0–100,000). Duplicate JSON fields, nonfinite values and ambiguous clip keys are rejected. Invalid files are preserved for repair, not replaced with defaults. Valid unknown fields remain intact across partial updates. A failed batch, serialization or atomic replacement leaves the previous file unchanged. Strict parsing can expose invalid legacy settings that older code silently coerced; those require explicit repair.

Targeted metadata verification: **78 Python tests and 6 Node tests passed**, covering invalid payloads, unchanged prior snapshots, bounded reads/writes, concurrent writers, caption/cut preservation, render publication and save ordering. TypeScript (`tsc --noEmit`) and `git diff --check` passed. Graphify refresh was attempted but the command is unavailable. The render orchestration tests substitute sentinel writers for all media operations. No media decoding, model inference or rendering was run.

## Transcript exports and restored projects

Both review layouts share the transcript panel. It uses source words for the published clip and the caption corrections recorded by that render. Search, seek, TXT and SRT use the saved cut mapping. Exports omit removed speech and follow playback order. SRT cues group transcript words, so their line breaks and styling can differ from captions burned into the MP4. Older clips without saved mapping display the continuous timing assumption.

Preview, MP4 download and edit-data download resolve old artifact references within the restored job. An inherited edit with a declared missing timeline stops before starting a render unless the edit already carries retained ranges. New timeline JSON is written as UTF-8.

Local checks passed for 90 Python tests, 16 Node tests, and the browser workflow in both compiled review layouts. The browser test blocks video requests. Two full backend suites require Linux and the symlink test requires permission to create a symlink. Run those on the VM alongside a playback check of one restored clip and its exported SRT.

The results and editor APIs now return browser URLs relative to the configured storage root. The review, editor, setup and preview cards use those URLs for files such as `media.mkv` and names containing spaces or diacritics. Cache reuse and manual edits resolve saved ingest paths from the project directory, with an existing absolute import still taking precedence. Cache reuse verifies checkpoint hashes before resolving restored paths in memory.

The follow-up passed 26 tests on paths, cache metadata and edit publication. TypeScript and the whitespace check passed. On the VM, open a restored project with a custom `IDEOGEN_HOME` and verify source playback, the original clip and its poster. If a derivative job refers to shared media elsewhere, restore those files as well.
