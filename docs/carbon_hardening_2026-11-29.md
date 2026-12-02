# Carbon High correctness pass — 2026-11-29

Gemini Carbon High was used through the MCP CLI bridge to audit creator context and source-map metadata. CLI turns repeatedly reached their five-minute limit. Carbon saved the creator-memory hardening; Codex reviewed and integrated it, completed the source-map fixes, and added independent acceptance checks. No media processing, external scraping or inference was run on the laptop.

## Fixed

- Audience assessment now requires explicit `creator_id` and `as_of` to use supplied notes. It independently rejects creator mismatches, future/expired notes, missing approval and invalid evidence, even if the caller bypasses retrieval. Without scope, fan relevance remains unknown. The API supplies both scope parameters.
- Transcript and assessment-note input work are bounded. Stored row types are checked before retrieval. Scan truncation is reported accurately; original supporting notes remain stored.
- SQLite first-use/write lock handling retries transient contention. Each SQLite busy timeout is two seconds with bounded retries. Failed approval revocation retains errors rather than treating the note as safely revoked.
- Timestamps outside the supported UTC calendar range are rejected before SQLite integer conversion. Approval input must be a JSON boolean, not an ambiguous string.
- Source-map inputs no longer swap reversed timestamps into plausible evidence. Invalid/huge timestamps are excluded before integer multiplication. A supplied invalid duration returns an empty `invalid_duration` map instead of fabricating coverage from other rows. Supported duration is at most 366 days; duration zero retains the existing explicit metadata-inference behavior.
- Chapter/window limits are parsed defensively; malformed limits cannot produce unbounded allocations. Missing/invalid intervals do not remove valid-source fallback coverage. Source-stage duration validation fails clearly before semantic processing for invalid source duration.
- Candidate cache identity covers actual transcript/story/event metadata, curves JSON content, provider settings, and selection duration/count. Caption styling alone does not repeat selection. Legacy scoring checks actual candidate windows too. Evidence cache identity tracks source/provider and map schema, and does not treat failed enrichment as a successful cache hit.

## Compatibility and VM follow-up

Historical results stay readable; explicitly resumed jobs may recompute evidence, candidates and scores when identities are missing or differ. Experimental switches remain off by default. No automatic retries or renders are scheduled by these changes.

Metadata/SQLite tests verify correctness, not editorial quality. Real-source moment recovery, full-VOD semantic coverage, render correctness, cost and end-to-end VM restore still need the planned pilot in `editorial_context_vm_handoff.md`.

Final local verification: 98 Python tests passed across context/API/storage integrity, metadata boundaries, chapter mapping, enrichment budgets, cache identities, selection, Reddit-workflow regressions, teaser guards and pilot evaluation. `git diff --check` passed. Graphify refresh was attempted; the executable remains unavailable on the laptop. No frontend code was changed in this pass.
