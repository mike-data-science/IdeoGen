"""Explicit cached-media import; no approval, provenance or gap verification is invented."""
from __future__ import annotations
import copy
import json
from pathlib import Path
from ...dataset_factory.registry import sha256_file
from ...reverse_edit.alignment import stable_id
from ...reverse_edit.preparation import file_fingerprint
from .contracts import coverage
from .store import now


def import_cached_pair(engine,cid,manifest):
    """Import hash/fingerprint-bound evidence into native Dataset records and collection artifacts.

    Manifest is an operator-only filesystem input. HTTP collection creation accepts URLs only.
    """
    data=copy.deepcopy(manifest)
    final_path=Path(data['reference_media']).resolve(strict=True)
    if sha256_file(final_path)!=data['reference_sha256']:raise ValueError('Reference hash mismatch')
    reverse=json.loads(Path(data['reverse_alignment']).read_text())
    media_path=Path(data['source_media']).resolve(strict=True) if data.get('source_media') else None
    source_item=None
    for role,path in [('source',media_path),('reference',final_path)]:
        if path is None:continue
        digest=sha256_file(path)
        if role=='source' and digest!=data['source_sha256']:raise ValueError('Source hash mismatch')
        signature_envelope=json.loads(Path(data[role+'_signature']).read_text())
        signature=copy.deepcopy(signature_envelope['signature'])
        fingerprint=signature_envelope['input_fingerprint']['media']
        actual=file_fingerprint(path)
        if actual['size_bytes']!=fingerprint['size_bytes'] or actual['sample_sha256']!=fingerprint['sample_sha256']:
            raise ValueError('Signature is not bound to imported media')
        rid=stable_id('source' if role=='source' else 'reference',digest)
        row={'item_id':stable_id('collection_item',role,digest),'role':role,'state':'DISCOVERED',
             'title':data['name']+(' / source' if role=='source' else ' / reference'),
             'creator':data.get('creator'),'creator_id':data.get('creator_id'),'origin':data.get('origin','unknown'),
             'platform':data.get('platform'),'canonical_url':data.get(role+'_url'),'platform_item_id':None,
             'publish_time':None,'artifact_refs':{},'collection_id':cid,'identity_state':'unresolved',
             'discovery_provenance':[{'method':'explicit_cached_import','original_media_sha256':digest,'original_id':signature['asset_id']}],
             'media_import':{'original_path':str(path),'sha256':digest},'error':None}
        signature['asset_id']=rid
        row['artifact_refs']['signature']=engine.assets.json(signature,'source_signature_v1')
        if data.get(role+'_asr'):
            envelope=json.loads(Path(data[role+'_asr']).read_text())
            af=envelope.get('media_fingerprint')
            if af and (af['sample_sha256']!=actual['sample_sha256'] or af['size_bytes']!=actual['size_bytes']):
                raise ValueError('ASR is not bound to imported media')
            transcript=envelope.get('data',envelope)
        else:transcript={'segments':[]}
        row['artifact_refs']['transcript']=engine.assets.json(transcript,'transcript_v1')
        final={}
        if role=='reference':
            observed=json.loads(Path(data['observations']).read_text())
            mf=observed.get('media_fingerprint')
            if not mf or mf['sample_sha256']!=actual['sample_sha256'] or mf['size_bytes']!=actual['size_bytes']:
                raise ValueError('Visual observations are not bound to reference media')
            final=observed.get('analysis',observed)
        row['artifact_refs']['observations']=engine.assets.json(final,'final_observations_v1')
        if role=='reference' and data.get('visual_grammar'):
            grammar=json.loads(Path(data['visual_grammar']).read_text())
            if grammar['provenance']['media_sha256']!=digest:raise ValueError('Visual grammar media hash mismatch')
            grammar['reference_id']=rid
            row['artifact_refs']['visual_grammar']=engine.assets.json(grammar,'reference_visual_grammar_v1')
        if role=='source':engine._register(row,path)
        else:engine._acquired(row,path)
        signature['asset_id']=row['record_id']
        row['artifact_refs']['signature']=engine.assets.json(signature,'source_signature_v1')
        grammar=engine.assets.read(row['artifact_refs']['visual_grammar']) if row['artifact_refs'].get('visual_grammar') else None
        cov=coverage(duration_s=row['duration_s'],transcript=transcript,audio=final.get('audio_intelligence'),grammar=grammar)
        engine._save(cid,row,'FAST_ANALYZED',analysis={'profile':'automated_analyzer_v1','effective_profile':'historical_cached_import','status':'partial','coverage':cov,
                         'quality_warning':'Historical byte-bound evidence; full current profile coverage is not asserted',
                         'cache_hits':{'asr':True,'signature':True}},coverage=cov,deep_analysis_status='cached_observations_only')
        if role=='source':source_item=row
        else:reference=row
    # Explicit cached exact-source pairing is observational evidence, not a professional attestation.
    original_ids=copy.deepcopy(reverse.get('identities',{}))
    if source_item:
        reverse['identities']['source_asset_id']=source_item['record_id']
        reverse['source_resolution']['source_id']=source_item['record_id']
        reverse['identities']['edited_short_id']=reference['record_id']
        if reverse['mode']!='exact_source' or reverse['source_resolution']['status']!='exact_source':
            raise ValueError('Import cannot promote an unverified pair')
        match={'schema_version':'source_match_v1','verdict':'EXACT_SOURCE','source_id':source_item['record_id'],
                'identity_state':'verified','confidence':None,
                'alignment_coverage':reverse.get('diagnostics',{}).get('aligned_coverage_percent',0)/100,
                'method':'existing_explicit_byte_bound_exact_source_pair','evidence_refs':[data['reverse_alignment']],
                'original_identities':original_ids}
        if data.get('validated_gaps'):
            validated=json.loads(Path(data['validated_gaps']).read_text())
            if validated['analysis_id']!=reverse['analysis_id'] or validated['short_id']!=original_ids['edited_short_id']:
                raise ValueError('Gap validation belongs to another reference')
            for key,fingerprint in validated.get('input_fingerprints',{}).items():
                original=Path(validated['input_artifacts'][key])
                if file_fingerprint(original)['sample_sha256']!=fingerprint['sample_sha256']:raise ValueError('Stale validated gaps')
            validated['short_id']=reference['record_id']
            validated['source_id']=source_item['record_id']
            reference['artifact_refs']['validated_gaps']=engine.assets.json(validated,'reverse_edit_validated_v1')
    else:
        from ...reverse_edit import analyze
        from ...reverse_edit.signatures import AssetSignature
        reverse=analyze(short=AssetSignature.from_dict(engine.assets.read(reference['artifact_refs']['signature'])),
                       mode='source_unavailable',short_analysis=final,short_transcript_segments=transcript.get('segments',[]))
        match={'schema_version':'source_match_v1','verdict':'NO_MATCH','source_id':None,'identity_state':'unresolved',
               'confidence':None,'alignment_coverage':None,'method':'final_only_import'}
    reference['artifact_refs']['reverse_alignment']=engine.assets.json(reverse,'reverse_edit_analysis_v1')
    reference['artifact_refs']['source_match']=engine.assets.json(match,'source_match_v1')
    engine._save(cid,reference,'MATCHED',match=match,matched_source_id=source_item['record_id'] if source_item else None)
    engine._reverse(cid,reference)
    return {'source_id':source_item['record_id'] if source_item else None,'short_id':reference['record_id'],
            'source_match':match['verdict'],'reference_dna':reference['reference_dna'],
            'human_approval_imported':False}
