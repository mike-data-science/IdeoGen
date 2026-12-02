# Editorial context and source mapping — 2026-11-29

This change prepares a bounded pilot; it does not certify clip quality, audience response, profitability or a competitive advantage.

## Implemented

- Soft source chapters, separate local event windows, and control windows outside detected events. Existing transcript/story/audio artifacts are reused. The map never acts as a hard source filter. Missing chapters in historical results do not trigger processing from the UI.
- Optional event/control candidate seeds go through existing source context, duration, completeness, deduplication and ranking checks. Discovery origins survive deduplication.
- Creator-scoped SQLite notes: evidence extract, source, editor approval, observation time and optional expiry. Retrieval excludes future, expired, unapproved and unverified notes. Source URLs are stored, not fetched or independently verified. Lexical relevance does not certify a fact.
- Review UI for explicit creator context notes and excerpt-based audience diagnostics. No numeric stranger/fan predictions; unknown remains unknown. Demo mode disables these API operations. Subtitle corrections never automatically become shared creator knowledge.
- Platform recommendations and the numeric top-level review score are removed from review. Historical score/platform data contracts remain readable; internal ranking is retained.
- Numeric ranking badges are also removed from project clip cards. Retrieval searches the latest 2,000 eligible notes per creator, with at most five matches; the returned excerpt budget is 600 characters. Full supporting notes remain stored separately; these limits are not a token-cost guarantee.
- Source map in project details when a new clipping-evidence artifact exists.
- Offline equal-budget pilot evaluation and source-linked teaser proposal checks. Teasers remain proposals requiring editor review; there is no automatic montage or factual banner generation.

## VM switches (off by default)

`IDEOGEN_CHAPTER_LLM=1` enables story enrichment through the existing configured provider. It caps actual provider calls at six and prompt size at 32,000 characters. Remaining windows retain rules; this may produce partial, uneven semantic coverage. Provenance records actual calls and skipped windows. Provider initialization failure retains the transcript fallback. Do not interpret this switch as full-VOD semantic validation.

`IDEOGEN_DISCOVERY_WINDOWS=1` supplements candidate seeds with bounded local events and controls. Baseline has this off. It does not restrict candidates to top-ranked chapters. Checkpoint versions change so explicitly resumed VM jobs can recompute affected stages. Keep backups of baseline results before recomputation.

No ASR, media decode, inference, FFmpeg, video rendering or scraping was started on the laptop for this work.

## Storage and API

Notes live at `$IDEOGEN_HOME/editorial_context.sqlite3` (default `~/.ideogen`). Transfer this file together with the existing job data during VM migration. No credentials are stored here.

- `GET/POST /api/editorial-context/creators/{creator_id}/notes`
- `POST /api/editorial-context/assess`: explicit creator, supplied transcript excerpt, `as_of` UTC Unix seconds.
- `POST /api/editorial-context/creators/{creator_id}/notes/{note_id}/revoke`: withdraw approval while retaining evidence, also available in the review panel.
- Job results include optional `clipping_evidence.chapter_map`. Old artifacts remain supported.

Notes are a local workspace feature, not a multi-tenant authorization system. Date-only UI values are UTC midnight: observations later on that date require a later as-of value through the API. Assessment concerns are heuristics on an excerpt, not validation of the full clip.

## Pilot procedure

1. Choose one creator and three VODs as a pilot. Mark relevant source moments before viewing system proposals; retain a separate held-out source for final evaluation.
2. Save baseline proposals, chapters-only navigation-assisted choices, and optional chapter/event/control proposals at the same budget. Never overwrite baseline artifacts with the experimental run.
3. Supply `scripts/evaluate_editorial_pilot.py` a JSON object with `reference_moments` and `variants`. Each interval has `start_ms/end_ms`; variants are ordered candidate lists. Run `python scripts/evaluate_editorial_pilot.py pilot.json --budget 3`. Temporal recovery is a localization measure only.
4. Measure manual edit minutes, context omissions and factual errors separately. Ask viewers explicitly whether they know the creator. Test comprehension with factual questions and interest separately. Counterbalance variants so earlier exposure does not explain the other condition.
5. Compare memory/no-memory independently from candidate discovery. Only use notes available at the source date. Five to ten viewers are exploratory evidence, not a validated market study.

## Explicitly remaining for VM/product validation

Real-source baseline comparisons; provider latency and cost; semantic boundary quality across languages; auditory event usefulness; grounded context quality; user acceptance and editing time; media rendering and end-to-end restore checks. Fully automatic lore collection, automatic montage insertion, outcome-based learning and guaranteed campaign access are not implemented or implied by this pilot. Campaign private rules still require actual authorized membership/session access.

Purely visual or nonverbal moments still need VM evaluation; a transcript-based candidate path cannot guarantee recovery of those moments.

## Local verification

Focused Python checks cover chapter coverage/bounds, actual provider-call budgets and fallback, creator/time/approval isolation, API round trips and revocation, candidate deduplication provenance, teaser guards and equal-budget evaluation. Existing selection and Reddit-workflow regression checks were also run. Browser checks cover old result compatibility, source-map-to-review navigation, note save/revoke, creator/date invalidation, mobile width and unchanged transcript seeking/export. Browser API mutations use fixtures, not the live database. TypeScript checking and whitespace validation are included.

Graphify update was attempted; the executable is not installed on this laptop. No graph was present to query.

## Resume/cache corrections

Candidate checkpoints now identify the actual transcript, selected source-story evidence, event metadata, curves JSON content, provider settings and selection duration/count configuration. Rewriting the same curves JSON path invalidates candidates. Caption style changes alone do not repeat candidate selection. Legacy scoring also checks its actual candidate windows and evidence identity, rather than only the target clip count.

Clipping evidence includes its own source/provider identity. A provider initialization failure or an entirely failed enrichment run remains usable as fallback during that execution, but is not accepted as a successful enrichment cache hit on a later explicit resume. No automatic retry loop or video processing is started by this policy. Historical artifacts remain readable; stages may recompute on explicit VM resume when identities are absent or changed.
