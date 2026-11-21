"""Freeze bounded human-review candidates; no model or classifier execution."""
import hashlib
import json
from pathlib import Path
import cv2
from ..run_evidence_manifest import SavedArtifacts, digest, canonical_bytes, read_json, read_rows, export_reference, write_manifest
from ..visual_provenance.benchmark import decode, duration
from ..visual_provenance.fingerprint import crop
from ..visual_provenance.retrieval import source_time_prior
from .schema import validate_region

ROOT = Path(__file__).resolve().parents[3]
DEFAULT = ROOT/'data/experiments/regional_visual_ground_truth_v1'
E2 = ROOT/'artifacts/regional_visual_provenance_v1'


def frozen(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw=canonical_bytes(value)
    if path.exists():
        if path.read_bytes()!=raw:raise ValueError('Frozen benchmark cannot be overwritten: '+str(path))
    else:
        with path.open('xb') as stream:stream.write(raw)


def grouped_split(items, holdout_media_ids=()):
    parent={}
    def find(a):
        parent.setdefault(a,a)
        if parent[a]!=a:parent[a]=find(parent[a])
        return parent[a]
    def join(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    for item in items:
        keys=[v for v in [item.get('edited_media_hash'),item.get('source_media_hash'),item.get('family_media_hash')] if v]
        for key in keys[1:]:join(keys[0],key)
        find(keys[0])
    families={item['item_id']:find(item['edited_media_hash']) for item in items}
    groups=sorted(set(families.values()))
    holdout={families[i['item_id']] for i in items if i.get('edited_media_id') in holdout_media_ids}
    if not holdout:holdout=set(groups[-max(1,round(len(groups)*.3)):]) if len(groups)>1 else set()
    return {'schema_version':'source_group_holdout_v1','assignment':'Deterministic source-family split frozen before any E3 labels; prior E2 exposure remains disclosed.',
            'items':{key:{'source_group':'family_'+value[:16],'subset':'holdout' if value in holdout else 'calibration'} for key,value in families.items()},'source_group_count':len(groups)}


def prepare(root=DEFAULT):
    root=Path(root)
    if (root/'ground_truth_manifest.json').exists():
        return read_json(root/'ground_truth_manifest.json')
    root.mkdir(parents=True,exist_ok=True)
    e2=read_json(E2/'benchmark_manifest.json');results=read_json(E2/'results.json')
    contexts=e2['references'].copy();registry=ROOT/'data/dataset_registry/ideogen_dataset'
    old={r['baseline']['reference_id']:r for r in read_json(ROOT/'artifacts/regional_source_provenance_v1/benchmark_split.json')['entries']}
    baselines={b['reference_id']:b for b in read_rows(registry/'calibration_baselines_v1.jsonl')}
    store=SavedArtifacts(registry)
    for rid in ['manual_short_01','manual_short_02']:
        b=baselines[rid];manifest=export_reference(b,registry,canonical_path=ROOT/f'artifacts/human_validation_calibration_v1/{rid}.timeline_v1_1.json');path=write_manifest(manifest,root/'input_manifests')
        def media(ref):
            aid=store.add(ref,kind='media');record=store.records[aid]
            return {'path':record['path'],'sha256':record['sha256']} if record['availability']=='AVAILABLE' else None
        match=next((a for a in manifest['artifact_records'] if a['artifact_type']=='frozen_source_match'),None)
        source_id=(read_json(Path(match['path'])).get('source_id') if match and match['path'] else None) or manifest['run_identity'].get('source_identity')
        reverse=next((a for a in manifest['artifact_records'] if a['artifact_type']=='frozen_reverse_alignment'),None)
        contexts[rid]={'title':b['title'],'media':media(b['media']),'source':media(old[rid]['source_media']) if source_id==old[rid].get('source_id') else None,'alignment':read_json(Path(reverse['path'])).get('alignment',[]) if reverse and reverse['path'] else [],'input_manifest':{'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}}
    queries=[{k:v for k,v in q.items() if k not in ['ground_truth','subset']} for q in e2['queries']]
    for rid in ['manual_short_01','manual_short_02','manual_short_03']:
        for t in [3000,9000,15000,21000]:
            for name,box in [('canvas',[0,0,1,1]),('top',[0,0,1,.5]),('bottom',[0,.5,1,.5])]:
                queries.append({'reference_id':rid,'timestamp_ms':t,'region':{'name':name,'bbox':box},'query_id':None,'stratum':'source_native_layout_or_transformed_candidate'})
    cris=contexts['reference_3eceb9db08d504'];mark=contexts['reference_d1c88b57ac372d']
    contexts['long_source_control']={'title':'Long source comparison · relationship not established','media':cris['source'],'source':mark['source'],'alignment':[],'input_manifest':cris['input_manifest']}
    for t in [5000,5500,6000,6500]:
        queries.append({'reference_id':'long_source_control','timestamp_ms':t,'region':{'name':'canvas','bbox':[0,0,1,1]},'query_id':None,'stratum':'unrelated_long_source_control'})
    assert len(queries)==80
    frames={};durations={};items=[]
    def frame(path,t):
        key=(path,t)
        if key not in frames:frames[key]=decode(path,t)
        return frames[key]
    def save(image):
        ok,encoded=cv2.imencode('.jpg',image,[cv2.IMWRITE_JPEG_QUALITY,88])
        if not ok:raise ValueError('Failed to freeze review image')
        data=encoded.tobytes();h=hashlib.sha256(data).hexdigest();path=root/'images'/(h+'.jpg');path.parent.mkdir(exist_ok=True)
        if not path.exists():
            with path.open('xb') as stream:stream.write(data)
        return h
    for n,q in enumerate(queries):
        c=contexts[q['reference_id']];media=c['media'];source=c.get('source')
        if not media:raise ValueError('Missing cached edited media: '+q['reference_id'])
        for v in [media,source]:
            if v and v['path'] not in durations:durations[v['path']]=duration(v['path'])
        t=q['timestamp_ms'];length=durations[media['path']]
        if t>=length:raise ValueError('Frozen review moment exceeds duration')
        preview=[{'timestamp_ms':at,'image_hash':save(frame(media['path'],at))} for at in sorted({max(0,t-750),t,min(length-1,t+750)})]
        h=save(crop(frame(media['path'],t),q['region']['bbox']));validate_region(q['region'])
        machine={method:next((e for e in values if e['query_id']==q['query_id']),None) if q.get('query_id') else None for method,values in results['events'].items()}
        primary=machine['C_prior_orb_ransac'];prior=source_time_prior(t,c.get('alignment',[]));candidate=primary['candidate_source']['source_timestamp_ms'] if primary else prior
        centers=list(dict.fromkeys([v for v in [candidate,prior,*[machine[k]['candidate_source']['source_timestamp_ms'] if machine[k] else None for k in ['B_no_prior_orb','C_no_prior_orb_ransac']]] if v is not None]))[:4]
        if source and not centers:centers=[0]
        windows=[[max(0,at-5000),min(durations[source['path']]-1,at+5000)] for at in centers] if source else []
        if not source:candidate=None
        stratum=q.get('stratum') or ('likely_split_or_mixed' if q['region']['name']!='canvas' else 'likely_full_insert' if q['reference_id']=='reference_5a7d81c5d64174' else 'hard_ambiguous' if not source else 'full_or_transformed_source_candidate')
        b=machine['B_prior_orb'];bn=machine['B_no_prior_orb'];cp=machine['C_prior_orb_ransac'];disagreements=[]
        if b and cp and b['provenance']['classification']!='UNKNOWN' and cp['provenance']['classification']=='UNKNOWN':disagreements.append('ORB_positive_RANSAC_negative')
        if b and bn and b['provenance']['classification']=='UNKNOWN' and bn['provenance']['classification']!='UNKNOWN':disagreements.append('no_prior_positive_prior_negative')
        if cp and (cp['verification'].get('inliers') or 0)>=30 and cp['provenance']['classification']=='UNKNOWN':disagreements.append('strong_inliers_below_gate')
        item={'item_id':'item_'+digest({'media':media['sha256'],'timestamp_ms':t,'region':q['region'],'source':source['sha256'] if source else None})[:24],
          'title':c['title'],'edited_media_id':q['reference_id'],'edited_timestamp_ms':t,'edited_duration_ms':length,'region':q['region'],'edited_media_hash':media['sha256'],'source_media_hash':source['sha256'] if source else None,
          'family_media_hash':source['sha256'] if source else None,'query_image_hash':h,'preview_frames':preview,'edited_path':media['path'],'source_path':source['path'] if source else None,
          'e2_query_id':q.get('query_id'),'sampling_stratum':stratum,'disagreement_strata':disagreements,'input_manifest':c['input_manifest'],
          'machine':{'candidate_ms':candidate,'prior_ms':prior,'windows':windows,'methods':{k:{'classification':e['provenance']['classification'],'score':e['candidate_source']['retrieval_score'],'source_ms':e['candidate_source']['source_timestamp_ms'],'verification':e['verification']} if e else None for k,e in machine.items()},'e2_results_sha256':hashlib.sha256((E2/'results.json').read_bytes()).hexdigest(),'new_matching_executed':False}}
        if q['reference_id']=='long_source_control':item['family_media_hash']=media['sha256']
        items.append(item)
        print('Frozen item',n+1,'/ 80',flush=True) if (n+1)%10==0 else None
    assert len({i['item_id'] for i in items})==80
    split=grouped_split(items, ('reference_534fd99cbeda52','manual_short_01'))
    manifest={'schema_version':'regional_visual_ground_truth_benchmark_v1','state':'CANDIDATES_FROZEN_REVIEWS_PENDING','items':items,'e2_manifest_sha256':hashlib.sha256((E2/'benchmark_manifest.json').read_bytes()).hexdigest(),
      'label_policy':'No machine predictions or old broad reviews become new ground truth. Blind labels and post-reveal labels scored separately; reviewer disagreements await adjudication.',
      'historical_exposure':'E2 references and candidate evidence are historically exposed; no fresh independent accuracy claim.',
      'sampling':'40 E2 regions + 12 Anton + 12 Boxer + 12 Lacy + 4 long-source no-declared-relation controls. Strata are selection hypotheses, not labels.',
      'timestamp_semantics':'Frozen images at requested seek times; exact decoded frame PTS unavailable. Human boundaries target 250–500 ms.'}
    manifest['benchmark_version']='e3_candidates_'+digest({'items':items,'split':split})[:24]
    frozen(root/'source_groups.json',{'groups':{g:sorted(k for k,v in split['items'].items() if v['source_group']==g) for g in sorted({v['source_group'] for v in split['items'].values()})}})
    frozen(root/'holdout_split.json',split);frozen(root/'ground_truth_manifest.json',manifest)
    (root/'reviews.jsonl').touch(exist_ok=True)
    return manifest
