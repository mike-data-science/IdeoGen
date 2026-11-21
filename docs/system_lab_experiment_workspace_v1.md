# System Lab Experiment Workspace v1

## Scope

The existing dark shell, graph, shared cursor, saved-run loading and timeline stay in place. The Experiments body becomes a compact baseline/candidate comparison; Models & tools gains a five-step learning sequence. No model execution, downloads, workers, sandbox execution or production analyzer changes are added.

## Recorded versus untested

`docs/system_lab_experiment_workspace_v1.json` registers supported metadata and a future **SSCD Retrieval Candidate v1**. The registry builder loads pinned E2 metrics/runtime/model audit and never recomputes them. Comparison fields include dataset, truth version, coverage, precision, recall, abstention, runtime, VRAM, decision and artifact identities. Unavailable values display UNKNOWN, never zero. Old experiments keep their recorded decision labels and evidence; a FAILED experiment remains visible.

The E2 historical prior+ORB+RANSAC baseline records 37/40 abstentions and mean 26.964743ms/query. Those values describe that saved experimental method, not current production latency or verified accuracy. Its source precision/recall remain UNKNOWN because labeled negatives/complete truth were absent. Five source controls are not a representative regional ground-truth set. Live review coverage comes from a GET to the isolated queue; the UI does not submit reviews from the experiment browser.

SSCD and FAISS are research only:

```text
edited region → SSCD embedding → FAISS retrieval → top-K source windows
             → existing ORB / RANSAC → verified source correspondence
```

Retrieval proposes candidates. Local/geometric verification proves correspondence **only within its observed support**. This does not prove the origin of unexplained pixels or turn a retrieval miss into an insert. Future top-1/top-5 recall, downstream verified precision/recall, abstention, runtime and VRAM are all UNKNOWN. No weights are downloaded and no performance improvement is claimed.

## Learning detail

Important tools use INPUT → WHAT THIS STAGE MEASURES → REAL RECORDED OUTPUT → WHAT IT FEEDS → WHAT IT CANNOT PROVE. Existing saved frames/OCR/audio/motion previews are reused where appropriate. No ORB point pairs or RANSAC rejected-point coordinates are synthesized when they are absent from the run projection. Affine vector illustrations retain their ILLUSTRATIVE label. Source alignment is distinct from visual origin, which can remain UNKNOWN.

## Registry root cause and correction

The old deterministic test compared a current build against a stale generated JSON snapshot with Git head `9c8266a…`; the repository is now based on `ae29c3b…`. Repeated builds on unchanged inputs agree, so this was not random generator output. Two structural problems also caused avoidable churn: current HEAD was included even for unrelated commits, and any artifact folder containing validation logs could enter the architecture registry. Those logs can even refer back to a generated snapshot.

The builder now uses an explicit list of registered historical experiments, excludes transient validation logs, includes the reviewed workspace metadata, and identifies the result by a SHA-256 of its actual deterministic content. `source_git_head=null` honestly avoids claiming that a dirty working tree is reproduced by one commit. Implementation/artifact file hashes remain pinned. The exact generated-snapshot equality assertion is retained; focused tests also check that directory enumeration and Git HEAD are not hidden inputs. After those fixes, the small UI registry is deliberately refreshed. Analyzer snapshots and review datasets are not regenerated.

## Research crosswalk

The metadata distinguishes experimental ORB/RANSAC/pHash, partial temporal coherence and optional semantic CLIP code, failed older regional provenance, and research-only SSCD/FAISS/DINO. Saved `claudev2.md` and later `perplexity2.md` support evaluating copy retrieval before adopting a new stack. Their performance/threshold claims are not local evidence. `claude.txt`, `gemini.txt`, `gemini_deep.txt`, `geminiv2.md` and `perplexity.md` contain useful adjacent motion/audio/editing proposals, not proof of an installed production system. The recent audit's crosswalk is retained as evidence.

Long-form, sports, HyperFrames, Remotion and OpenTimelineIO stay research directions in this scope. They do not replace current EditTimeline or renderer contracts. The saved `system lab check` is a historical Git diff, not current runtime telemetry. No VLM, extra ASR, training or unrelated rendering work is introduced.

## Checkpoint and future sandbox

The UI can compare descriptions and immutable metrics but cannot clone/execute/swap a model. Future runs must bind model/config/data/truth identities and record execution/cache states through E1. This task's source patch is relative to the pre-task working tree; pre-existing untracked E2/E3/System Lab prerequisites are not automatically owned by this task. Isolated validation must disclose those prerequisites rather than stage unrelated work.
