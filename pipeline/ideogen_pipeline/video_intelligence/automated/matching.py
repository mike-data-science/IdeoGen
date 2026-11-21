"""Cheap shortlist → existing multi-span alignment → conservative source verdict."""
from __future__ import annotations
from time import perf_counter
from ...reverse_edit import analyze
from ...reverse_edit.discovery import rank_candidates
from ...reverse_edit.reference_video import union_duration


def alignment_evidence(document):
    rows=[r for r in document.get('alignment',[]) if r.get('decision') in {'KEEP','MOVE'}]
    duration=max(1,document['short_duration_ms'])
    def ratio(kinds):
        return min(1,union_duration([(r['final_start_ms'],r['final_end_ms']) for r in rows if
                         {e.get('kind') for e in r.get('evidence',[])} & kinds])/duration)
    return {'alignment_coverage':ratio({e.get('kind') for r in rows for e in r.get('evidence',[])}),
            'transcript_coverage':ratio({'asr_local_alignment'}),
            'audio_coverage':ratio({'audio_spectral_match','raw_audio_match','vocal_audio_match'}),
            'visual_coverage':ratio({'frame_dhash_match','frame_dhash_correspondence','visual_local_feature_match'}),
            'retained_spans':rows}


def source_match(short, sources, *, short_analysis=None, transcript_segments=None, top_k=3, alignment_cache=None):
    if isinstance(top_k,bool) or not isinstance(top_k,int) or not 1<=top_k<=20:raise ValueError('top_k must be 1–20')
    started=perf_counter()
    ranked=rank_candidates(short,sources,limit=top_k)[:top_k]
    retrieval_ms=(perf_counter()-started)*1000
    alignment_started=perf_counter(); alignment_count=0
    by_id={s.asset_id:s for s in sources}
    comparisons=[]
    for candidate in ranked:
        if candidate['score']<.28: continue
        alignment_count+=1
        kwargs=dict(short=short,source=by_id[candidate['source_id']],mode='exact_source',
                    short_analysis=short_analysis,short_transcript_segments=transcript_segments)
        doc=alignment_cache(analyze,**kwargs) if alignment_cache is not None else analyze(**kwargs)
        doc['short_duration_ms']=short.duration_ms
        doc['source_duration_ms']=by_id[candidate['source_id']].duration_ms
        doc['source_resolution']['source']='derived'
        evidence=alignment_evidence(doc)
        if evidence['alignment_coverage']>=.5:
            comparisons.append((evidence['alignment_coverage'],candidate,doc,evidence))
    alignment_ms=(perf_counter()-alignment_started)*1000
    comparisons.sort(key=lambda r:(-r[0],-r[1]['score'],r[1]['source_id']))
    verdict='NO_MATCH'; selected=None; doc=None; evidence={}
    if comparisons:
        _,selected,doc,evidence=comparisons[0]
        ambiguous=len(comparisons)>1 and comparisons[0][0]-comparisons[1][0]<.1
        # Identity promotion requires sustained independent speech/audio agreement, not title/visual similarity.
        exact=evidence['alignment_coverage']>=.9 and evidence['transcript_coverage']>=.85 and evidence['audio_coverage']>=.85
        verdict='AMBIGUOUS' if ambiguous else 'EXACT_SOURCE' if exact else 'PROBABLE_SOURCE'
    result={'schema_version':'source_match_v1','verdict':verdict,
            'timing':{'retrieval_ms':round(retrieval_ms,3),'alignment_ms':round(alignment_ms,3),
                      'candidate_count':len(ranked),'alignment_count':alignment_count,'top_k':top_k},
            'source_id':selected['source_id'] if selected and verdict!='AMBIGUOUS' else None,
            'confidence':min(.99,evidence.get('alignment_coverage',0)) if selected else 0,
            'alignment_coverage':evidence.get('alignment_coverage'),
            'confidence_basis':'alignment_coverage_not_calibrated_probability',
            'similarity_evidence':evidence, 'candidates':ranked,
            'method':'existing_signature_retrieval_and_reverse_edit_multi_span_alignment',
            'identity_state':'verified' if verdict=='EXACT_SOURCE' else 'probable' if verdict=='PROBABLE_SOURCE' else 'unresolved'}
    if verdict=='PROBABLE_SOURCE':
        doc['mode']='probable_source';doc['source_resolution'].update(status='probable_source',confidence=result['confidence'],source='derived')
    elif verdict in {'AMBIGUOUS','NO_MATCH'}:
        doc=analyze(short=short,mode='source_unavailable',short_analysis=short_analysis,short_transcript_segments=transcript_segments)
        doc['short_duration_ms']=short.duration_ms
    return result,doc
