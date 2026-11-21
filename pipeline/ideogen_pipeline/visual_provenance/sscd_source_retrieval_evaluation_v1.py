"""Post-seal SSCD evaluation. Frozen truth flows here, never back to the worker."""
from collections import Counter
from pathlib import Path
import gzip
import json
import numpy as np

from .sscd_source_retrieval_v1 import OUT, ORB, ROOT, MODES, check, read, now, write_new, verify_seal, seal_value, crop
from .retrieval_benchmark_v1 import sha
from .orb_source_retrieval_evaluation_v1 import score_rows, rate
from .retrieval_truth_bridge_v1 import load as load_truth


def paired_outcome(orb_rank, sscd_rank):
    if orb_rank == 1 and sscd_rank == 1: return 'TIE'
    if sscd_rank == 1: return 'SSCD_WINS'
    if orb_rank == 1: return 'ORB_WINS'
    return 'BOTH_FAIL'


def distribution(values):
    return {'count':len(values), 'min':min(values) if values else None, 'max':max(values) if values else None,
            'median':float(np.median(values)) if values else None,
            'p10':float(np.percentile(values,10)) if values else None, 'p90':float(np.percentile(values,90)) if values else None,
            'values':values}


def ransac_summary(rows, tm):
    correct=wrong=survived_correct=survived_wrong=total=survived=0
    recovered=[]
    for r in rows:
        t=tm[r['query_id']]
        for v in r['verification']:
            total+=1;survived+=v['accepted']
            if t['eligible_metrics']['source_video_recall']:
                same=v['candidate_source_id']==t['source_video_id']
                correct+=same;wrong+=not same
                survived_correct+=same and v['accepted'];survived_wrong+=(not same) and v['accepted']
        recovered.append((t,any(v['accepted'] and v['candidate_source_id']==t['source_video_id'] for v in r['verification'])))
    return {'frame_candidates_verified':total,'accepted':survived,'candidate_survival_rate':rate(survived,total),
        'correct_video_candidates':correct,'correct_video_candidates_survived':survived_correct,'correct_video_survival_rate':rate(survived_correct,correct),
        'incorrect_video_candidates':wrong,'incorrect_video_candidates_rejected':wrong-survived_wrong,'incorrect_video_candidates_survived':survived_wrong,
        'incorrect_video_rejection_rate':rate(wrong-survived_wrong,wrong),
        'post_verifier_video_recovery':{split:{'recovered':sum(ok for t,ok in recovered if t['eligible_metrics']['source_video_recall'] and (split=='ALL' or t['split']==split)),
            'denominator':sum(t['eligible_metrics']['source_video_recall'] for t,_ in recovered if split=='ALL' or t['split']==split)} for split in ['ALL','DEVELOPMENT','HOLDOUT']},
        'limit':'Top 10 frame hits only. Correct video does not prove correct moment or whole-region correspondence. Unchanged verifier.'}


def rank_of(row, source):
    ids=[r['candidate_source_id'] for r in row['ranked_sources']]
    return ids.index(source)+1 if source in ids else None


def panel(query, orb, sscd, orb_previews, sscd_previews, path):
    from PIL import Image, ImageDraw, ImageOps
    import cv2
    canvas=Image.new('RGB',(960,680),'#101622');draw=ImageDraw.Draw(canvas)
    draw.text((14,10),query['query_id']+' | '+query['query_region']['type'],fill='white')
    image=cv2.imread(str(ROOT/query['image_path']))
    target=Image.fromarray(cv2.cvtColor(crop(image,query['query_region']['bbox']),cv2.COLOR_BGR2RGB))
    canvas.paste(ImageOps.contain(target,(300,170)),(330,36));draw.text((12,55),'REAL QUERY CROP',fill='#c5b7ff')
    for label,row,previews,y in [('ORB',orb,orb_previews,225),('SSCD',sscd,sscd_previews,450)]:
        draw.text((12,y-20),label+' top-3 VIDEO candidates; score scales differ',fill='#c5b7ff')
        for i,r in enumerate(row['ranked_sources'][:3]):
            ref=previews.get(r['candidate_source_id']+'@'+str(r['candidate_timestamp_ms']))
            x=12+i*316
            if ref:
                img=Image.open(ROOT/ref['path']).convert('RGB');canvas.paste(ImageOps.contain(img,(304,170)),(x,y))
            draw.text((x,y+172),f"#{i+1} {r['candidate_timestamp_ms']/1000:.3f}s score={r['score']:.4f}",fill='white')
            draw.text((x,y+189),r['candidate_source_id'][13:37],fill='#aeb7cc')
    path.parent.mkdir(exist_ok=True);canvas.save(path)
    return {'path':str(path.relative_to(ROOT)),'sha256':sha(path)}


def evaluate():
    protocol=check()
    manifest=verify_seal(read(OUT/'prediction_manifest.json'))
    for name,h in manifest['files'].items():
        if sha(OUT/name)!=h:raise ValueError('Sealed predictions changed: '+name)
    predictions={m:verify_seal(read(OUT/('predictions_'+m.lower()+'.json'))) for m in MODES}
    if any(p['protocol_sha256']!=protocol['seal_sha256'] for p in predictions.values()):raise ValueError('Prediction protocol mismatch')
    if sha(ROOT/'artifacts/visual_retrieval_truth_v1/truth_manifest.json')!=protocol['truth_manifest_sha256']:raise ValueError('Truth manifest changed')
    accessed=now()
    if manifest['sealed_at']>=accessed:raise ValueError('Truth access must follow prediction seal')
    evaluation_protocol=verify_seal(read(OUT/'evaluation_protocol.json'))
    if evaluation_protocol['evaluator_sha256']!=sha(Path(__file__)):raise ValueError('Preregistered evaluator changed')
    truth=load_truth()['records'];tm={r['query_id']:r for r in truth}
    queries=read(OUT/'query_manifest.json')['queries'];qm={q['query_id']:q for q in queries}
    reports={};paired={};ablation={};points={};negative={};failures=[];panels=[]
    for mode,pred in predictions.items():
        rows=pred['rows'];orb=verify_seal(read(ORB/('predictions_'+mode.lower()+'.json')))
        om={r['query_id']:r for r in orb['rows']}
        if len(rows)!=80 or {r['query_id'] for r in rows}!=set(tm):raise ValueError('Frozen query set changed')
        subsets={'ALL':rows,**{s:[r for r in rows if tm[r['query_id']]['split']==s] for s in ['DEVELOPMENT','HOLDOUT']}}
        metrics={s:score_rows(rs,truth) for s,rs in subsets.items()}
        for s,v in metrics.items():
            expected=read(ORB/('metrics_'+mode.lower()+'.json'))[s]
            if v['video_recall']['denominator']!=expected['video_recall']['denominator'] or v['point_diagnostic']['eligible']!=expected['point_diagnostic']['eligible']:
                raise ValueError('Metric denominators differ from ORB')
        points[mode]={s:v.pop('point_rows') for s,v in metrics.items()}
        reports[mode]=metrics
        write_new(OUT/('metrics_'+mode.lower()+'.json'),{**metrics,'evaluated_at':accessed,'truth_manifest_sha256':protocol['truth_manifest_sha256'],
            'no_threshold':'Raw rankings, not calibrated or provenance claims. No similarity-based abstention gate.'})
        pairs=[]
        for row in rows:
            t=tm[row['query_id']];o=om[row['query_id']];flags=[]
            if t['eligible_metrics']['source_video_recall']:
                a,b=rank_of(o,t['source_video_id']),rank_of(row,t['source_video_id'])
                pairs.append({'query_id':row['query_id'],'split':t['split'],'orb_rank':a,'sscd_rank':b,
                    'outcome':paired_outcome(a,b),'rank_improvement':(a-b) if a is not None and b is not None else None})
                if b!=1:flags.append('WRONG_SOURCE')
            if t['region_relation']=='inserted':flags.append('INSERTED_REGION')
            if t['region_relation']=='unknown':flags.append('UNKNOWN_REGION')
            if t['eligible_metrics']['timestamp_error']:
                hit=next((c for c in row['ranked_sources'] if c['candidate_source_id']==t['source_video_id']),None)
                if hit and abs(hit['candidate_timestamp_ms']-t['exact_source_timestamp_ms'])>15000:flags.append('CORRECT_SOURCE_WRONG_TIME')
            if flags:failures.append({'query_id':row['query_id'],'mode':mode,'split':t['split'],'flags':flags,'root_cause':'UNKNOWN unless independently inspected'})
        paired[mode]={}
        for split in subsets:
            ps=[p for p in pairs if split=='ALL' or p['split']==split];n=len(ps)
            a=[p['orb_rank'] for p in ps];b=[p['sscd_rank'] for p in ps]
            # Rank values across the same finite pool; Pearson is explicitly not Spearman.
            corr=float(np.corrcoef(a,b)[0,1]) if n>1 and np.std(a)>0 and np.std(b)>0 else None
            paired[mode][split]={'denominator':n,'outcomes':dict(Counter(p['outcome'] for p in ps)),
                'rank_improved':sum(p['rank_improvement']>0 for p in ps),'rank_worsened':sum(p['rank_improvement']<0 for p in ps),
                'rank_correlation_pearson':corr,
                'oracle_union':{'label':'ORACLE / NOT IMPLEMENTABLE RESULT','recall_at_1':rate(sum(min(p['orb_rank'],p['sscd_rank'])<=1 for p in ps),n),
                    'recall_at_3':rate(sum(min(p['orb_rank'],p['sscd_rank'])<=3 for p in ps),n)}}
        paired[mode]['rows']=pairs
        ablation[mode]={'SSCD':ransac_summary(rows,tm),'ORB':read(ORB/'ransac_ablation.json')[mode]}
        negative[mode]={rel:distribution([r['top_score'] for r in rows if tm[r['query_id']]['region_relation']==rel]) for rel in ['exact','transformed','mixed','inserted','unknown']}
        negative[mode]['note']='Distributions only. Inserted negates original source, not every distractor. No threshold chosen.'
        selected=[]
        for category in ['SSCD_WINS','ORB_WINS','BOTH_FAIL']:
            selected.extend(p['query_id'] for p in pairs if p['outcome']==category and tm[p['query_id']]['split']=='DEVELOPMENT')
            selected=selected[:9]
        selected=list(dict.fromkeys(selected))
        for category in ['SSCD_WINS','ORB_WINS','BOTH_FAIL']:
            match=next((p for p in pairs if p['outcome']==category),None)
            if match and match['query_id'] not in selected:selected.append(match['query_id'])
        mark='item_daae936108145d7d744825a1'
        if mark not in selected:selected.append(mark)
        rm={r['query_id']:r for r in rows}
        for qid in selected:
            path=OUT/'cases'/(qid+'_'+mode.lower()+'.jpg')
            ref=panel(qm[qid],om[qid],rm[qid],orb['previews'],pred['previews'],path)
            panels.append({'query_id':qid,'mode':mode,**ref})
    # Known artwork control: inspect the exact old wrong-video frames, not only the new winner.
    qid='item_daae936108145d7d744825a1';wrong='media:sha256:59cee76b7a32602351e6b50b55a15be5dd6cc62e4f6df6d89c61512992181734'
    emb=verify_seal(read(OUT/'embedding_manifest.json'))
    qindex=next(i for i,q in enumerate(queries) if q['query_id']==qid)
    qvector=np.load(ROOT/emb['query_npz']['path'],allow_pickle=False)['embeddings'][qindex]
    meta=next(s for s in emb['sources'] if s['source_id']==wrong)
    matrix=np.load(ROOT/meta['npz_path'],allow_pickle=False)['embeddings']
    diagnostic={'query_id':qid,'known_mechanism':'Previously inspected ORB match supports reused show artwork across different episodes, not underlying footage. No new semantic human truth.',
        'same_wrong_video':wrong,'old_frames':[], 'modes':{}}
    for ms in [370000,379000]:
        idx=meta['times'].index(ms);scores={}
        for mode in MODES:
            with gzip.open(ORB/('scores_'+mode.lower()+'.jsonl.gz'),'rt') as f:
                hit=next(json.loads(line) for line in f if (lambda r:r['query_id']==qid and r['candidate_source_id']==wrong and r['candidate_timestamp_ms']==ms)(json.loads(line)))
            scores[mode]={'orb_score':hit['score'],'orb_good_matches':hit['good_match_count']}
        diagnostic['old_frames'].append({'source_id':wrong,'timestamp_ms':ms,'sscd_cosine':float(matrix[idx]@qvector),'orb':scores})
    for mode,p in predictions.items():
        r=next(r for r in p['rows'] if r['query_id']==qid)
        diagnostic['modes'][mode]={'top_candidate':r['ranked_sources'][0], 'wrong_video_rank':rank_of(r,wrong),
            'accepted_wrong_video':[v for v in r['verification'] if v['candidate_source_id']==wrong and v['accepted']]}
    write_new(OUT/'cases/mark_wrong_video_sscd_diagnostic.json',diagnostic)
    write_new(OUT/'orb_vs_sscd.json',{'modes':paired,'categories':'SSCD_WINS/ORB_WINS: unique top-1 success; TIE: both top-1 correct; BOTH_FAIL: both top-1 wrong. Rank changes separately reported.',
        'limit':'Oracle union is not an implemented or deployable hybrid; selecting the correct model needs an independent rule.'})
    write_new(OUT/'disagreement_matrix.json',{'modes':{m:{s:paired[m][s]['outcomes'] for s in ['ALL','DEVELOPMENT','HOLDOUT']} for m in MODES},'case_panels':panels})
    write_new(OUT/'negative_similarity_analysis.json',negative)
    write_new(OUT/'ransac_ablation.json',ablation)
    write_new(OUT/'point_diagnostics.json',{'name':'POINT LOCALIZATION DIAGNOSTIC','modes':points,'T2_excluded':True,'source_window_recall':None,
        'limit':'Requested nominal timestamps, not decoded PTS or verified source windows; same ORB evaluator chooses highest-score correct-video frame.'})
    write_new(OUT/'failure_analysis.json',{'cases':failures,'counts':dict(Counter(f for r in failures for f in r['flags'])),
        'wrong_time_diagnostic_ms':15000,'semantic_causes':'UNKNOWN absent independently inspected evidence; no automatic logo/texture diagnosis.'})
    files=['metrics_no_prior.json','metrics_recorded_prior.json','orb_vs_sscd.json','disagreement_matrix.json','negative_similarity_analysis.json','ransac_ablation.json','point_diagnostics.json','failure_analysis.json','cases/mark_wrong_video_sscd_diagnostic.json']
    write_new(OUT/'sealed_evaluation.json',seal_value({'schema_version':'sscd_retrieval_evaluation_v1','prediction_manifest_sha256':sha(OUT/'prediction_manifest.json'),
        'prediction_sealed_at':manifest['sealed_at'],'truth_accessed_at':accessed,'truth_manifest_sha256':protocol['truth_manifest_sha256'],
        'evaluator_sha256':sha(Path(__file__)),'files':{n:sha(OUT/n) for n in files},'promotion':False}))
    return reports
