# Graphic boundary human ground truth v1

## Open the review

**System Lab → Experiments → Graphic boundary ground truth**

Direct route:
`http://<VM_IP>:5173/#/system-lab/experiments?review=graphic-boundary`

This is a human-labeling surface, not a detector or production write path. It starts
at **0/49 reviewed** for Mike. This task collected no real human decisions.

## What you are reviewing

- **36 holdout windows:** exact IDs, frames and normalized boxes from the frozen
  `graphic_mask_holdout_truth_v1/review_items.json`. No examples were rediscovered.
- **13 development controls:** seven prior recurrence proposals (including known
  badge candidates and the plant) and six proposed physical-object windows
  (face,microphone,garment,chair,background,Anton face/microphone).
- Development controls stay outside holdout metrics. A proposed positive/negative
  control is **not a prefilled human label**. Unknown recurrence semantics remain unknown.
- Holdout source groups: Brett Malinowski,scout2015,Teofimo Lopez,Justin Gaethje.
  The last two are same-show Double Coverage tests; Brett shares a speaker with
  development. Do not report these as four entirely independent shows.

The yellow outline is the **frozen target window**, not a mask recommendation. Some
grid windows contain background or several kinds of object. Choose Background,Mixed
or Cannot tell when appropriate. Do not label the entire video from this window.

## Fast labeling protocol

1. **What is this object?** Look at the frame and its five temporal neighbors. Choose
   screen-added graphic,physical object,scene text,person/body/clothing,background,
   mixed or Cannot tell. Save the blind answer. It cannot be overwritten.
2. **Should matching ignore these pixels?** Choose Yes,No,Partially or Unknown.
   This is independent of object type. A shirt word need not be ignored; a graphic
   label does not automatically select Yes. Masking means ignoring pixels during
   source matching; it does not edit the video.
3. **If Yes/Partially, annotate conservatively.** Accept the coarse box,shrink/expand
   it,or redraw a polygon by clicking points and selecting Finish polygon. Drag
   handles or use arrow keys to nudge. Unknown boundary is valid.
4. Judge temporal identity and screen-space attachment separately. Optional flags
   record disappearance,scene motion,screen-fixed behavior,shape/content changes,
   occlusion or uncertainty. These flags never auto-classify the object.
5. Choose confidence in the **mask decision**, add optional notes,then Save & next
   or Save and inspect. **Unknown + High is valid**: you may be certain evidence is
   insufficient. Skip creates no completed truth and remains available for later review.

**When uncertain, keep real scene pixels OUT of the mask.** To support pixel metrics,
draw an approximate/exact polygon rather than accepting only a coarse box. Confirm
the outside-outline scene checkbox only when you have actually checked those pixels
inside the yellow target. Otherwise they stay UNKNOWN.

## Boundary quality is explicit

| Quality | Meaning | Pixel precision/recall/IoU |
|---|---|---|
| `exact_polygon` | Carefully traced object boundary | Eligible if outside-outline scene was explicitly checked |
| `approximate_polygon` | Conservative human approximation | Eligible under the same check; reported separately as approximate |
| `box_only` | Coarse region,not segmentation | UNKNOWN |
| `semantic_only` | Object/masking judgment without pixels | UNKNOWN |
| `unknown` | Boundary cannot be established | UNKNOWN |

The extra `outside_polygon` field prevents a conservative under-mask from silently
declaring every omitted pixel to be physical scene. `SCENE_CHECKED` is a human
attestation,not an inference. Pixel metrics are clipped to the original frozen target
window even if an outline extends beyond it. Contradictory semantic and masking
decisions are preserved; physical-object polygons are not recast as graphic truth.
Pixel annotations apply to the pinned preview's pixel grid (typically a512-pixel
maximum edge),not original4K pixels or unrecorded alpha. “Exact” means carefully
traced on that recorded preview; it is not a claim about native-resolution compositing.

## Temporal context and recorded evidence

Five views: −500ms,−250ms,target,+250ms,+500ms. Existing pinned frames are reused;
36 missing context frames were decoded once with the existing bounded local decoder.
These are context additions,not new benchmark targets or retrieval candidates.
Exact decoded PTS is UNKNOWN; requested timestamps and frame hashes are recorded.

Clicking a neighbor inspects it without moving the label target. Boundary editing
requires returning to target. Neighbor outlines are **screen-coordinate guides**,not
recorded tracked geometry. Machine masks and ORB overlays appear on the target only.

After final save,read-only toggles show human truth,current/eroded/expanded masks,
recorded ORB points and nominal descriptor support. Box/semantic labels do not yield
fake pixel IoU. Actual cached size metadata drives nominal patch footprints; older
template-only controls have no recorded size,so their footprint remains UNKNOWN.
The on-demand illustration is explicitly illustrative.

Nominal footprints may overlap a graphic even when their keypoint centers are
outside it. UI counts use continuous polygon/disk geometry; offline evaluation uses
pixel raster/distance transforms. Small rounding differences are possible. Neither
is the exact BRIEF sample pattern or full pyramid/filter dependency footprint.
No ORB extraction,model or geometric fitting runs when a review is saved.

## Contract and storage

Source contract:
`pipeline/ideogen_pipeline/visual_provenance/graphic_boundary_truth_v1.schema.json`

Fields include review ID,reviewer,candidate ID,source family,frame,timestamp,target
box,semantic class,mask decision,boundary quality/polygon/box,temporal identity,
screen lock,flags,confidence,optional notes,blind-phase timestamp,revision and hashes.

Actual answers live only in:
`data/human_reviews/graphic_boundary_truth_v1/reviews.jsonl`

This directory and private freezes are narrowly ignored by Git. Preserve them in
the private Data Pack before VM shutdown. Preserve the frozen review manifest and
all pinned frame/mask/descriptor dependencies too; `backup_dependencies.json` lists
them. Original videos are not needed for this cached review flow. Frozen references
currently expect `/data/IDEOGEN` on restore; do not hand-edit labels or hashes to
change paths. The machine benchmark worker's input
allowlist excludes this path. The guard is Python I/O isolation,not an OS sandbox.
Review identity is a reviewer-entered name,not an authentication system.

Writes append hash-chained revisions under a file lock,with fsync and optimistic
revision checks. Blind semantics and final answers are sealed. Post-reveal edits
cannot silently contaminate blind human truth; corrections would need a separate
explicit adjudication flow. Append-only revisions preserve phase/skip history.
Other provenance/Video Intelligence ledgers are untouched. Queue resume
uses server state and a separate local UI-state key. Failed saves leave the item
visible with an error; they never advance the queue.

Machine semantic states,scores,masks and ORB metadata are absent from blind and
Step2 responses. Mask image endpoints enforce completion for that reviewer; merely
saving the first step does not unlock them. No human answer is copied into Git
artifacts by default. Browser validation writes only to a temporary fixture ledger.

## Explicit freeze,then explicit evaluation

After49 completed reviews:

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline .venv/bin/python scripts/freeze_graphic_boundary_truth_v1.py \
  --reviewer Mike \
  --output data/human_reviews/graphic_boundary_truth_v1/freezes/review-v1

PYTHONPATH=pipeline .venv/bin/python scripts/evaluate_graphic_boundary_truth_v1.py \
  --snapshot data/human_reviews/graphic_boundary_truth_v1/freezes/review-v1/truth.json \
  --output data/human_reviews/graphic_boundary_truth_v1/freezes/review-v1/evaluation.json
```

Freeze is immutable and normally requires all items complete. A nonempty partial
freeze requires explicit `--allow-partial`; skipped/unreviewed items never enter
metric denominators. Prediction seals must precede blind decisions. Evaluation
verifies truth,manifest,policy,frame and prediction hashes before scoring.

Evaluation supports:

- Semantic precision/recall with machine abstention and human mixed/unknown separate.
- Target-scoped mask precision/recall/IoU,overreach/underreach and graphic/scene pixels
  only on compatible polygon truth. Exact and approximate groups stay separate.
- Region-level false-mask contact on human Do-not-mask controls,by proposed object
  role. Region contact is not fabricated physical pixel precision.
- Frozen current/eroded/expanded comparison and recorded descriptor support counts,
  suppression and loss where compatible metadata and checked physical pixels exist.
- UNKNOWN rates and coverage. Development controls and holdout never pool together.

Temporal identity correctness stays UNKNOWN where no explicit frozen identity
prediction exists; stationary-mask IoU is not converted into a same-object prediction.
Likewise,these49 annotation targets lack pair-aligned frozen ORB/RANSAC decisions.
The original75-target geometry report is referenced without rerunning or pretending
it measures the new human masks. No model/policy promotion occurs automatically.

## Start the isolated review service

Main backend integration is registered in `backend/server.py`. A separate review-only
service avoids production startup hooks and workers:

```bash
cd /data/IDEOGEN
PYTHONPATH=pipeline .venv/bin/python -m uvicorn backend.graphic_boundary_truth_api:app \
  --host 127.0.0.1 --port 8039
# Separate terminal; use a free port if5173 already belongs to the normal app.
cd /data/IDEOGEN/app
VITE_API_URL=http://127.0.0.1:8039 npm run dev -- --host 0.0.0.0 --port 5173 --strictPort
```

The standalone API serves this review workflow only. It does not start normal
production APIs,analyzers or workers. Use the main backend when other product pages
are needed. Private ledger overrides are only for temporary tests via
`IDEOGEN_GRAPHIC_TRUTH_ROOT`; do not point that variable at an existing review ledger.

## Validation

Focused Python schema/storage/API/evaluation tests,frontend flow tests,real-browser
checks at1440×900 and1024×768,and the production frontend build are recorded in
`artifacts/graphic_boundary_truth_v1/validation.json`. Real review count stays0.
Existing labels,holdout inputs,prior policies and production inference hashes are
checked for preservation. Graphify is refreshed with AST extraction only.
