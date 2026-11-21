# Clipping correctness patch and thesis experiment

Prepared against the current dirty working tree on 2026-11-09. This changes selection and retention planning, not the analyzer's learned style profiles.

## Production behavior

- Selection endpoints and teaser metadata use existing semantic roles instead of reference-specific quote matches. Teaser metadata does not reorder speech or boost the source opening score.
- Source selection cannot inject internal removals, including unsolicited model removal fields. Internal edits remain the retention planner's responsibility.
- `detect_smart_pruning` remains a compatibility function returning no removals. The reference-derived regex pruner is retired, not replaced with an unvalidated semantic classifier.
- Accepted clip plans preserve their headline and model provenance. Fallback headlines copy a source sentence rather than synthesizing claims about wealth, secrets or outcomes. Fallback titles can be longer than ideal; rendering review is still needed.
- Merged ranges retain all IDs and original components. Positive gaps are never merged without evidence. Historical consumers expand components and verify ID/time agreement; ambiguous old ranges cannot authorize deletions.

## Optional thesis guidance

Set `IDEOGEN_THESIS_EDITING=1` on the pipeline worker process. Default is off. Restart the worker after changing its environment.

Selection uses its existing single model call to request a thesis excerpt of at most 18 words, its source basis ID, spine IDs and digression hints. The validator checks excerpt grounding and ID membership/disjointness. This establishes provenance, not semantic correctness. The full basis text travels with the excerpt so retention can judge qualifiers and attribution.

Retention maps durable IDs to temporary sentence IDs by complete time coverage, never by matching ID strings. Missing/partial mappings abstain from thesis guidance. Its existing single model call receives the thesis, full basis and mapping. Mapped spine decisions are protected. Digression hints do not authorize cuts; existing dependencies, source support, continuity and audio guards still apply. Because those guards can reject distinct off-thesis facts, this experiment is deliberately conservative.

Candidate-stage policy and retention evidence signatures include the toggle so old stage artifacts do not silently serve the other mode. The prompt is part of the model request cache identity. There are no additional model calls per selected clip.

No narrow clause-cut stage, reviewed style-profile learning, recall-model pass, or teaser replay is included in this patch. Those need separate evaluation on rendered clips and additional sources.

## Offline evaluation

`ideogen_pipeline.evaluation.pruner_replay` accepts the supplied v4 schema. It clips truth, preserves internal KEEP/REMOVE boundary bands, validates predicted intervals, reports KEEP-only false removals, excludes unknown time, and checks time accounting. Invalid supplied production inputs fail before calling the pruner. Exposure is inherited across edits from the same original source.

Example, from the repository root with its Python environment:

```bash
PYTHONPATH=pipeline .venv/bin/python -m ideogen_pipeline.evaluation.pruner_replay \
  --fixtures /path/to/gold_fixtures_v4.json --units /path/to/production_replays.json \
  --component pruner --json /tmp/pruner-replay.json
```

The bundled `pipeline/tests/fixtures/teofimo_pruner_smoke_v4.json` is a named subset transcribed from the supplied chat data. It retains approximate ASR errors. It is exposed, unreviewed and unsuitable for accuracy or generalization claims. Source hashes supplied in chat have not been independently checked against the media. The other three edits remain in the user's supplied full v4 fixture, not this smoke subset.

Replay provenance should describe the evaluated code, not simply the code that originally produced the transcript. Keep original generation provenance alongside it when they differ. Approval flags are attestations: a reviewer must verify the exact edited media, mapping, inferred removals and truth version before approving. No media alignment has been rerun or approved here.

## Validation and remaining work

Focused selection, retention, semantic compression, candidate and evaluation tests were run with stub model responses; no Ollama jobs or video rendering ran. Original failures and the final test log are packaged outside the repository. Existing reaction and opening-boundary failures remain unchanged and should be handled before broad rollout. Graphify was unavailable in this session and no graph existed to refresh.

Next validation: replay saved production payloads, review source-to-edit alignment, then compare default and thesis modes on previously unseen sources with blind rendered-clip review. Learn style preferences only from reviewed evidence with provenance.
