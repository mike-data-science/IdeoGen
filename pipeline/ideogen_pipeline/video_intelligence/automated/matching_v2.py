"""ASR windows → existing word/audio evidence → unchanged conservative pair gates."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from time import perf_counter
from ...reverse_edit import analyze
from ...reverse_edit.alignment import _audio_matches,_visual_matches,_compatible
from ...reverse_edit.transcript_alignment import transcript_matches
from ...reverse_edit.signatures import GRID_MS
from ...reverse_edit.reference_video import union_duration
from .asr_retrieval import TranscriptIndex,VERSION
from .matching import alignment_evidence


def window_evidence(short,source,windows,*,vocal=False,visual=False):
    candidates=[]
    for window in windows:
        first=max(0,int(window['start_ms'])//GRID_MS);last=(int(window['end_ms'])+GRID_MS-1)//GRID_MS
        bounded=replace(source,audio_frames=source.audio_frames[first:last],vocal_frames=source.vocal_frames[first:last],
                        visual_hashes=source.visual_hashes[first:last])
        rows=_visual_matches(short,bounded) if visual else _audio_matches(short,bounded,vocal=vocal)
        for row in rows:
            row['source_start_ms']+=first*GRID_MS;row['source_end_ms']+=first*GRID_MS
            # Bounds live in verification_scope; adding an evidence kind breaks vocal-only safety checks.
            candidates.append(row)
    # Keep cross-window repeats ambiguous; a cropped search must not pick a convenient duplicate.
    unique={(r['final_start_ms'],r['final_end_ms'],r['source_start_ms'],r['source_end_ms']):r for r in candidates}
    candidates=list(unique.values());selected=[]
    for row in sorted(candidates,key=lambda r:(-(r['final_end_ms']-r['final_start_ms']),-r['confidence'],r['source_start_ms'])):
        if any(other is not row and other['final_start_ms']==row['final_start_ms'] and other['final_end_ms']>=row['final_end_ms'] and abs(other['source_start_ms']-row['source_start_ms'])>1500 for other in candidates):continue
        if any(min(row['final_end_ms'],r['final_end_ms'])>max(row['final_start_ms'],r['final_start_ms']) for r in selected):continue
        selected.append(row)
    return sorted(selected,key=lambda r:r['final_start_ms'])


def verify_candidate(*,short,source,search_windows,short_analysis=None,transcript_segments=None):
    timing={};started=perf_counter()
    keep=[i for i,w in enumerate(source.transcript_words) if any(w['start_ms']<r['end_ms'] and w['end_ms']>r['start_ms'] for r in search_windows)]
    bounded=replace(source,transcript_words=[source.transcript_words[i] for i in keep])
    transcript,details=transcript_matches(short,bounded)
    for row in transcript:
        for evidence in row.get('evidence',[]):
            if evidence.get('source_word_range'):evidence['source_word_range']=[keep[i] for i in evidence['source_word_range']]
    timing['fine_alignment_ms']=(perf_counter()-started)*1000
    text_coverage=union_duration([(r['final_start_ms'],r['final_end_ms']) for r in transcript])/max(1,short.duration_ms)
    details['bounded_windows']=search_windows;details['full_source_word_count']=len(source.transcript_words)
    audio=vocal=visual=[];timing.update(audio_verification_ms=0.,visual_verification_ms=0.,vocal_verification_ms=0.)
    word_support=details.get('matched_word_count',0)/max(1,len(short.transcript_words))
    text_supported=text_coverage>=.35 or word_support>=.5 and details.get('strong_anchor_count',0)>=3
    conflicts=[]
    if text_supported:
        t=perf_counter();vocal=window_evidence(short,source,search_windows,vocal=True);timing['vocal_verification_ms']=(perf_counter()-t)*1000
        t=perf_counter();audio=window_evidence(short,source,search_windows);timing['audio_verification_ms']=(perf_counter()-t)*1000
        strong=[r for r in transcript if not r.get('ambiguous') and any(e.get('matched_words',0)>=6 and e.get('strong_anchors',0)>=2 for e in r['evidence'])]
        def corroborated(rows):
            accepted=[]
            for row in rows:
                overlapping=[r for r in strong if min(r['final_end_ms'],row['final_end_ms'])>max(r['final_start_ms'],row['final_start_ms'])]
                if overlapping and not any(_compatible(row,r) for r in overlapping):
                    conflicts.append({**row,'reason':'audio_asr_offset_disagreement'})
                else:accepted.append(row)
            return accepted
        audio=corroborated(audio);vocal=corroborated(vocal)
        if not audio and not vocal:
            t=perf_counter();visual=window_evidence(short,source,search_windows,visual=True);timing['visual_verification_ms']=(perf_counter()-t)*1000
    else:details['cascade_stop']='Insufficient ordered ASR support; audio/visual work skipped'
    doc=analyze(short=short,source=source,mode='exact_source',short_analysis=short_analysis,
        short_transcript_segments=transcript_segments,precomputed_evidence=(audio,vocal,visual,transcript,details))
    doc['short_duration_ms']=short.duration_ms;doc['source_duration_ms']=source.duration_ms
    doc['independent_audio_coverage_v2']=union_duration([(r['final_start_ms'],r['final_end_ms']) for r in audio+vocal])/max(1,short.duration_ms)
    doc['verification_timing_v2']={k:round(v,3) for k,v in timing.items()};doc['verification_timing_v2']['cascade_stopped']=not text_supported
    doc['source_resolution']['source']='derived';doc['verification_scope']={'matcher_version':VERSION,'windows':search_windows,'conflicted_audio_spans':conflicts,
        'audio_method':'unfused cached raw/vocal spectral duration; contradictory offsets cannot corroborate ASR; no separation/model rerun'}
    return doc


def source_match_v2(short,sources,*,short_analysis=None,transcript_segments=None,top_k=3,alignment_cache=None,
                    transcript_index=None,retrieval_cache=None,catalog_complete=False,existing_result=None,existing_document=None):
    if isinstance(top_k,bool) or not isinstance(top_k,int) or not 1<=top_k<=3:raise ValueError('v2 verification is bounded to at most three sources')
    if existing_result and existing_result.get('verdict')=='EXACT_SOURCE':
        return deepcopy(existing_result),deepcopy(existing_document)
    started=perf_counter();index=transcript_index or TranscriptIndex(sources)
    ranked,timing=index.retrieve(short,cache=Path(retrieval_cache) if retrieval_cache else None,top_k=top_k)
    comparisons=[];timing.update(alignment_count=0,fine_alignment_ms=0.,audio_verification_ms=0.,visual_verification_ms=0.,vocal_verification_ms=0.)
    compute_ms={k:0. for k in ('fine_alignment_ms','audio_verification_ms','visual_verification_ms','vocal_verification_ms')}
    for candidate in ranked:
        bounds=[{'start_ms':r['start_ms'],'end_ms':r['end_ms']} for r in candidate['windows']]
        kwargs=dict(short=short,source=index.sources[candidate['source_id']],search_windows=bounds,short_analysis=short_analysis,transcript_segments=transcript_segments)
        before_hits=alignment_cache.hits if alignment_cache else 0
        doc=alignment_cache(verify_candidate,**kwargs) if alignment_cache is not None else verify_candidate(**kwargs)
        timing['alignment_count']+=1
        for key in compute_ms:
            previous=doc['verification_timing_v2'][key];timing[key]+=previous
            if not alignment_cache or alignment_cache.hits==before_hits:compute_ms[key]+=previous
        evidence=alignment_evidence(doc)
        # A brief audio anchor cannot grant independent audio support to a whole fused ASR span.
        evidence['audio_coverage']=min(evidence['audio_coverage'],doc['independent_audio_coverage_v2'])
        if evidence['alignment_coverage']>=.5:comparisons.append((evidence['alignment_coverage'],candidate,doc,evidence))
    comparisons.sort(key=lambda r:(-r[0],-r[1]['score'],r[1]['source_id']))
    verdict='NO_MATCH' if catalog_complete else 'WAITING_FOR_SOURCE';selected=doc=None;evidence={}
    if comparisons:
        _,selected,doc,evidence=comparisons[0];ambiguous=len(comparisons)>1 and comparisons[0][0]-comparisons[1][0]<.1
        exact=evidence['alignment_coverage']>=.9 and evidence['transcript_coverage']>=.85 and evidence['audio_coverage']>=.85
        verdict='AMBIGUOUS' if ambiguous else 'EXACT_SOURCE' if exact else 'PROBABLE_SOURCE'
    if verdict=='PROBABLE_SOURCE':doc['mode']='probable_source';doc['source_resolution'].update(status='probable_source',confidence=min(.99,evidence['alignment_coverage']),source='derived')
    elif verdict!='EXACT_SOURCE':
        doc=analyze(short=short,mode='source_unavailable',short_analysis=short_analysis,short_transcript_segments=transcript_segments)
        doc['short_duration_ms']=short.duration_ms
    elapsed=(perf_counter()-started)*1000
    result={'schema_version':'source_match_v2','verdict':verdict,'source_id':selected['source_id'] if selected and verdict!='AMBIGUOUS' else None,
        'confidence':min(.99,evidence.get('alignment_coverage',0)),'confidence_basis':'alignment_coverage_not_calibrated_probability',
        'alignment_coverage':evidence.get('alignment_coverage'),'similarity_evidence':evidence,'candidates':ranked,
        'timing':{**timing,'retrieval_ms':timing['asr_retrieval_ms'],'alignment_ms':round(elapsed-timing['asr_retrieval_ms'],3),
            'compute_ms':compute_ms,'total_ms':round(elapsed,3),'candidate_count':len(ranked),'top_k':top_k},
        'retrieval':{'method':'ASR_FIRST','top_source_id':ranked[0]['source_id'] if ranked else None,'top_windows':ranked[0]['windows'] if ranked else [],
            'catalog_complete':catalog_complete,'retrieval_version':VERSION},'method':'asr_first_windowed_cascade_v2',
        'identity_state':'verified' if verdict=='EXACT_SOURCE' else 'probable' if verdict=='PROBABLE_SOURCE' else 'unresolved',
        'limitations':['Window-bounded localization is not proof that omitted source gaps were removed.','No new vocal separation or visual inference; cached evidence only.']}
    return result,doc
