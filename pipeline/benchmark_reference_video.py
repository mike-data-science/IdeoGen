"""Project cached manual/provider evidence, with no model, analysis or media execution."""
import copy
import json
from pathlib import Path

from ideogen_pipeline.dataset_factory.reference_dna import build_reference_dna
from ideogen_pipeline.edit_receipt import sha256
from ideogen_pipeline.reverse_edit.preparation import file_fingerprint

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'artifacts/reference_reverse_engineering_v1'
CASES = [('anton', 'Antonv1', 'manual', 'manual_short_02'),
         ('boxer', 'Boxerv1', 'manual', 'manual_short_01'),
         ('lacy', 'Lacyv1', 'manual', 'manual_short_03'),
         ('final_only', 'Antonv1', 'submagic', '7')]


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def unchanged_media(envelope):
    fingerprint = envelope.get('media_fingerprint') or envelope['input_fingerprint']['media']
    actual = file_fingerprint(fingerprint['path'])
    assert actual['sample_sha256'] == fingerprint['sample_sha256'] and actual['size_bytes'] == fingerprint['size_bytes'], 'Cached evidence/media mismatch'
    return Path(fingerprint['path'])


def load_case(case):
    name, directory, origin, short_id = case
    results = ROOT / 'gold' / directory / 'results'
    reverse_path = results / origin / (short_id + '.reverse_edit_v1.json')
    reverse = read(reverse_path)
    prep = reverse['preparation']
    signature_path = Path(prep['short_signature_artifact'])
    media = unchanged_media(read(signature_path))
    observations_path = Path(prep['short_observations_artifact'])
    observations = read(observations_path)
    assert unchanged_media(observations) == media
    paths = [reverse_path, signature_path, media, observations_path]
    binding, source, validated = None, None, None
    if name != 'final_only':
        source_signature_path = Path(prep['source_signature_artifact'])
        source_signature = read(source_signature_path)
        source_media = unchanged_media(source_signature)
        source_id = reverse['identities']['source_asset_id']
        source = {'source_id': source_id, 'duration_s': source_signature['signature']['duration_ms'] / 1000,
                  'media': {'sha256': sha256(source_media)}}
        paths += [source_signature_path, source_media]
        for kind in ('source', 'short'):
            path = Path(prep[kind + '_asr_artifact'])
            assert unchanged_media(read(path)) == (source_media if kind == 'source' else media)
            paths.append(path)
        validation_path = results / 'validated_gaps' / (short_id + '.reverse_edit_validated_v1.json')
        validated = read(validation_path)
        assert validated['analysis_id'] == reverse['analysis_id'] and validated['short_id'] == short_id
        for key, expected in [('reverse_edit', reverse_path), ('source_asr', Path(prep['source_asr_artifact'])), ('short_asr', Path(prep['short_asr_artifact']))]:
            assert Path(validated['input_artifacts'][key]).resolve() == expected.resolve(), 'Gap evidence refers to different input'
            fingerprint = (validated.get('input_fingerprints') or {}).get(key)
            if fingerprint:
                assert file_fingerprint(expected)['sample_sha256'] == fingerprint['sample_sha256'], 'Stale gap validation'
        paths.append(validation_path)
        binding = {'schema_version': 'reference_media_binding_v1', 'state': 'verified',
            'source_id': source_id, 'short_id': short_id, 'source_sha256': sha256(source_media),
            'final_sha256': sha256(media), 'reference_scope': str(results.relative_to(ROOT)),
            'method': 'existing_explicit_exact_source_and_matching_cached_media_fingerprints',
            'evidence_refs': [str(reverse_path.relative_to(ROOT)), str(source_signature_path.relative_to(ROOT)), str(validation_path.relative_to(ROOT))],
            'warning': 'Verified media pair does not assert professional provenance, human approval or perfect temporal alignment'}
    else:
        reverse = copy.deepcopy(reverse)
        reverse['mode'] = 'source_unavailable'
        reverse['alignment'] = reverse['removed_ranges'] = []
        reverse['source_resolution'] = {'status': 'unavailable'}
        reverse['identities']['source_asset_id'] = None
        for values in reverse['story'].values():
            for row in values:
                row['source_refs'] = []
        for row in reverse['visual_edits']:
            row['source_vs_inserted'] = 'unknown'
            for evidence in row.get('evidence') or []:
                if isinstance(evidence, dict):
                    for key in ('alignment_ref', 'matching_source_frames', 'comparable_source_frames'):
                        evidence.pop(key, None)
    short = {'short_id': short_id, 'source_id': source['source_id'] if source else None,
        'duration_s': reverse['short_duration_ms'] / 1000, 'origin': 'human' if origin == 'manual' else origin,
        'media': {'sha256': sha256(media), 'uri': str(media)},
        'provenance': {'display_title': directory + ' / ' + short_id, 'reference_scope': str(results.relative_to(ROOT))}}
    return name, short, reverse, observations['analysis'], binding, source, validated, paths


def report(name, dna):
    alignment = dna['source_alignment']
    attention = dna['attention']
    hook = [b for b in dna['story']['observations'] if b['role'] == 'hook']
    lines = [f'# {name}: Reference video reconstruction', '',
        f"Evidence mode: **{dna['provenance']['evidence_mode']}**. Final duration: {dna['edit']['final_duration_s']}s.",
        'Manual/provider provenance is recorded; professional status and latest approval are not inferred.', '',
        '## Story / Edit', '',
        'Opening evidence: ' + (' / '.join(str(b['text']) for b in hook[:2]) if hook else 'unknown'),
        f"Source match observations: {len(alignment['retained_source_spans'])}; independently verified internal gaps: {len(alignment['verified_removed_spans'])}; unresolved/conflicted gaps: {len(alignment['unresolved_gaps'])}.",
        f"Compression ratio: {alignment['compression_ratio']} (unknown unless verified complete scope). Payoff preservation: {alignment['payoff_preservation']}.", '',
        '## Motion', '', ', '.join(f"{r['type']} at {r['start_ms']/1000:g}s" for r in dna['motion']['observations']) or 'Unknown: no reliable timed motion observations.', '',
        '## B-roll', '',
        f"{len(dna['broll']['observations'])} recorded candidates. Audio-match/visual-mismatch is supporting evidence only; no insert or semantic purpose is fabricated.", '',
        '## Captions / Headline / Layout', '',
        f"Captions: {dna['presentation']['captions']['presence']}; words/group: {dna['presentation']['captions']['approximate_words_per_caption']}; line distribution: {dna['presentation']['captions']['line_count_distribution']}.",
        f"Headline presence: {dna['presentation']['headline']['presence']}; layout: {dna['presentation']['layout']['family']}. Missing OCR means unknown, not absent.", '',
        '## Audio', '',
        f"Music: {dna['audio']['music_presence']}; SFX: {dna['audio']['sfx_presence']}; detector coverage: {dna['audio']['coverage']}.", '',
        '## Attention cadence', '', '| Measurement | Value |', '| --- | --- |']
    lines += [f'| {k} | {v if v is not None else "unknown"} |' for k, v in attention.items() if k not in {'measurement_basis', 'coverage'}]
    lines += ['', attention['measurement_basis'], '', '## Source alignment', '',
        f"Pair: {alignment['status']}. Positive retention eligibility: {alignment['learning_eligible']}. Exact source identity is separate from temporal alignment quality.",
        'Verified gaps: ' + json.dumps(alignment['verified_removed_spans']),
        'Unresolved/conflicted gaps: ' + json.dumps(alignment['unresolved_gaps']), '',
        '## Unknown / uncertain', '',
        'No OCR caption/box/active-word evidence, reliable zoom/pan trajectory, dense layout classification, SFX/music inference, or editor intent is invented. Sparse observed edits do not measure audience retention.',
        'Source matching and verified transcript gaps do not establish Tier A professional references. Existing operation-specific review/verification gates remain authoritative.', '']
    (OUTPUT / (name + '.md')).write_text('\n'.join(lines))


def main():
    loaded = [load_case(c) for c in CASES]
    protected = {p: sha256(p) for *_, paths in loaded for p in paths}
    protected.update({p: sha256(p) for p in (ROOT / 'data/dataset_registry/ideogen_dataset').glob('*') if p.is_file()})
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summary = []
    for name, short, analysis, final, binding, source, validated, paths in loaded:
        dna = build_reference_dna(short, source=source, analysis=analysis, final_analysis=final,
            source_binding=binding, validated_gaps=validated)
        dna['provenance']['input_artifact_sha256'] = {str(p): protected[p] for p in paths}
        write(OUTPUT / (name + '.reference_dna_v1.json'), dna)
        write(OUTPUT / (name + '.reference_timeline_v1.json'), dna['reference_timeline'])
        report(name, dna)
        summary.append({'case': name, 'short_id': short['short_id'], 'duration_s': short['duration_s'],
            'evidence_mode': dna['provenance']['evidence_mode'], 'motion_count': len(dna['motion']['observations']),
            'verified_gaps': len(dna['source_alignment']['verified_removed_spans']),
            'unresolved_gaps': len(dna['source_alignment']['unresolved_gaps']), 'attention': dna['attention'],
            'eligibility': dna['eligibility']})
    assert all(sha256(p) == digest for p, digest in protected.items()), 'Read-only input changed'
    write(OUTPUT / 'validation.json', {'cases': summary, 'protected_files_unchanged': len(protected),
        'protected_sha256': {str(p): digest for p, digest in protected.items()},
        'new_model_calls': 0, 'new_source_analysis_calls': 0, 'new_media_processing': 0})
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
