# Landscape style preview and multi-clip output fix

## Preview root cause and correction

Creative Setup imported `creator-frame.jpg`, a 2160×3840 already-cropped portrait.
Style cards also used independent cover/scale CSS and inline height approximations.
They did not share the Live Preview's source-crop geometry.

The built-in fallback is now one 1920×1080 original interview frame,
`app/src/assets/demo/podcast-landscape.jpg`. Available selected 16:9 video contributes
one captured frame at 0.5s. All six cards and Live Preview share that same image.
There are no separate prepared style screenshots and no six-player decode loop.
When a selected source cannot supply a 16:9 frame, the layout comparison explicitly
uses the landscape sample; Adjust crop still uses the original available media.

`previewGeometry` in `app/src/clipStyles.ts` resolves the shared preset, normalized
source rectangle and media region. It matches existing renderer geometry:

| Style | Crop from 1920×1080 | Region in 1080×1920 |
| --- | --- | --- |
| Clean | 607.5×1080, centered | 1080×1920, full bleed |
| Square | 1080×1080 at x=420 | 1080×1080, centered |
| Portrait | 810×1080 at x=555 | 1080×1440, centered |

Codec even-pixel rounding remains unchanged. No additional cover crop is applied.
Without a usable local secondary asset, Split B-roll/Educational show their safe
base composition, matching the existing renderer fallback. Speaker positioning
can move a crop at the actual selected moment using cached evidence; geometry
still retains the maximal source height. Sample comparisons do not pretend to
know that future moment or its speaker position.

Screenshot: `artifacts/landscape_multiclip_v1/creative_setup_landscape.png`.

## Exact one-clip failure

Read-only inspection of job `20261012-154336-d523d8` (681.381 seconds):

63 discovered → 55 deduped → 12 prequalified rule moments → 1 accepted model edit
→ 1 scored clip → 1 render.

The cached model batch contained four candidates and returned three proposals.
Two failed existing guards: unsupported headline number and required context/payoff
trimmed. `apply_plans` then replaced the entire portfolio with its one surviving
proposal. There was no accidental top_k=1, style-dependent count or first-only
render loop. Normal backend stages do not use Retention Planner to replace the
portfolio. Render iterates every scored clip and Camera produces each trajectory.

The fix retains validated model edits and recovers distinct prequalified source
moments from the original portfolio. Existing semantic/temporal duplicate rules,
quality buckets and editor duration guards remain active. Rejected edit proposals
never authorize unsafe cuts; fallback keeps the original source moment and uses
an honestly labeled source-excerpt headline. Weak/too-short moments are not used
to fill the target.

Final cached validation: 63 → 55 → **3 valid selected clips**, target 5.
Intervals: 90.192–128.007s, 609.021–635.728s, 635.748–649.594s.
The remaining seeds could not fill five under the existing editing guards.
Synthetic 10-minute fixture with five distinct strong 30-second stories retains
five, including when the model returns only one valid proposal. Scoring preserves
all five. No real video was rerendered for this task.

## Count contract and caches

No requested count existed; both discovery/scoring only had a cap of 12. New
optional `GenerationConfig.target_clip_count` is an integer 1–12, or null/absent
for Auto. Auto targets up to 3 below 5 minutes, 5 for 5–15 minutes, 8 above that;
unknown duration keeps the old cap of 12. These are upper targets, not guarantees.
The prequalified discovery pool stays bounded at 12; final assembly applies the
requested target after validation. Legacy scoring also honors the same target.

Creative Setup → Options → Target clips exposes this small contract. Every visual
style preserves the value. Existing saved configs without it remain readable.

Candidate checkpoint version advances to 5. Derived compression, safe execution,
score, camera and render caches verify upstream candidate signatures, preventing
an old one-clip result from surviving a changed portfolio. The runner passes the
resolved upstream context to cache validators. Source-stage versions are unchanged;
cached ranking responses remain usable because the prompt/model/options are unchanged.

## Narrow latency trace

| Existing run | Candidates before ranking | Candidates in one batch | Prompt characters | Schema characters | Original ranking |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11:21 source | 55 | 4 | 9514 | 2148 | 33052.111 ms |
| Earlier guided 49:39 source | 232 | 8 | 18265 | 3836 | 136871.913 ms |

Both use one Qwen3:8b call, thinking disabled, temperature 0.1, context 16384,
generation cap 4096. Approximate text prompt sizes: 2378 and 4566 tokens, excluding
schema. Exact tokenizer counts/prefill/decode timings were not recorded by the
existing cache. The source candidate budget bounds the batch; it does not evaluate
all discovered moments. Large expanded story contexts reach the payload budget.

No repeated per-candidate calls were found in this path. The 137-second delay is
inside the single local-model request; available telemetry cannot separate model
loading, prefill and decoding. No model downgrade or ranking redesign was made.
Replaying the unchanged 11:21 response took 31.686 ms including safe assembly and
headline fallback, with zero new inference calls. Reports are under
`artifacts/landscape_multiclip_v1/`; source artifact hashes remained unchanged.

Approved-reference eligibility/hint logic is untouched. Focused checks retain
the Approved-only positive rule and reject Rejected/Needs Fix/Unreviewed examples.

## Exact files changed

Frontend:
- `app/src/components/CreativeSetupV2.tsx`
- `app/src/components/CreativeSetupV2.css`
- `app/src/clipStyles.ts`
- `app/src/types.ts`
- `app/src/assets/demo/podcast-landscape.jpg` (new original-frame fallback)

Pipeline:
- `pipeline/ideogen_pipeline/candidates/clip_plan.py`
- `pipeline/ideogen_pipeline/candidates/selection.py`
- `pipeline/ideogen_pipeline/candidates/stage.py`
- `pipeline/ideogen_pipeline/generation_config.py`
- `pipeline/ideogen_pipeline/scoring/stage.py`
- `pipeline/ideogen_pipeline/semantic_compression_stage.py`
- `pipeline/ideogen_pipeline/safe_edit_execution_stage.py`
- `pipeline/ideogen_pipeline/camera/stage.py`
- `pipeline/ideogen_pipeline/render/stage.py`
- `pipeline/ideogen_pipeline/jobs/queue.py`

Focused tests:
- `pipeline/tests/test_multiclip_portfolio_v1.py`
- `app/tests/landscapeStylePreviewV1.test.mjs`
- `app/tests/landscapeStylePreviewV1.browser.mjs`
- `app/tests/clippingStylesV1.browser.mjs`
- `app/tests/sourceCropV1.browser.mjs`

This document, new validation artifacts and required Graphify AST update.
No Dataset/Video Intelligence implementation, renderer geometry algorithm,
source analysis, model configuration or historical data was modified. No staging
or commit. Full suite and real multi-clip rendering were intentionally omitted.
