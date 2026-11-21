"""Read-only projection/retrieval; all writes are temporary fixtures."""
import copy
import hashlib
import json
from types import SimpleNamespace

import pytest

from ideogen_pipeline.dataset_factory.reference_dna import (
    build_reference_dna, project_reference_dna, retrieve_references, OPERATIONS,
)


def inputs():
    short = {'short_id': 'short', 'source_id': 'source', 'origin': 'human',
             'duration_s': 10, 'media': {'sha256': 'a'*64},
             'provenance': {'creator_id': 'creator', 'job_id': 'job', 'title': 'Product launch proof'}}
    source = {'source_id': 'source', 'duration_s': 600, 'media': {'sha256': 'b'*64}}
    example = {'story_dna': {'source_story_id': 'story', 'opening_type': 'claim',
                            'time_to_payoff_s': 8, 'evidence_refs': ['story-evidence']},
               'caption_dna': {'style': {'family': 'clean'}}}
    mapping = {'alignment_state': 'partial', 'method': 'reverse_edit',
               'retained_source_spans': [dict(source_start_s=20, source_end_s=25, short_start_s=0, short_end_s=5),
                                         dict(source_start_s=30, source_end_s=35, short_start_s=5, short_end_s=10)],
               'verified_removed_spans': [dict(source_start_s=25, source_end_s=30, classification='verified_removed_gap')],
               'candidate_gaps': [], 'reordered_spans': []}
    verification = {'schema_version': 'reference_verification_v1', 'short_id': 'short', 'source_id': 'source',
                    'final_sha256': 'a'*64, 'source_sha256': 'b'*64, 'source_identity_id': 'identity',
                    'identity_state': 'verified', 'reviewer': 'fixture', 'created_at': '2026-01-01',
                    'evidence_refs': ['verification-evidence'],
                    'professional_provenance': {'status': 'verified', 'evidence_refs': ['professional-evidence']},
                    'verified_retained_units': [dict(source_s=[20,25], output_s=[0,5], evidence_refs=['span-a']),
                                                dict(source_s=[30,35], output_s=[5,10], evidence_refs=['span-b'])]}
    return dict(short=short, source=source, example=example, mapping=mapping, verification=verification,
                identity={'identity_id':'identity','identity_state':'verified','dataset_source_ids':['source']},
                review={'label_id': 'label', 'label': {'status': 'approved'}})


def build(**changes):
    args=inputs();args.update(changes)
    return build_reference_dna(**args)


def test_final_only_cannot_teach_source_operations():
    args=inputs();args['short']['source_id']=None
    dna=build_reference_dna(**{**args,'source':None,'mapping':None,'verification':None})
    assert dna['reference_type']=='final_only'
    assert dna['eligibility']['presentation_reference']['eligible']
    assert not dna['eligibility']['retention_reference']['eligible']
    assert not dna['eligibility']['selection_reference']['eligible']
    assert dna['edit']['retained_units']==dna['edit']['verified_removed_units']==[]
    assert dna['edit']['compression_ratio'] is None


def test_verified_pair_exposes_only_verified_operations():
    dna=build()
    assert dna['trust']['tier']=='A'
    assert dna['eligibility']['selection_reference']['eligible']
    assert dna['eligibility']['retention_reference']['eligible']
    assert len(dna['edit']['retained_units'])==2
    assert dna['edit']['verified_removed_units'][0]['source_s']==[25,30]
    assert dna['edit']['compression_ratio']==pytest.approx(1/3)
    assert dna['edit']['compression_basis']=='verified_source_envelope'
    assert not dna['eligibility']['motion_reference']['eligible']
    assert not dna['eligibility']['broll_reference']['eligible']


@pytest.mark.parametrize('change',['origin','mapping','hash','identity','professional','scope'])
def test_untrusted_pair_is_not_tier_a(change):
    args=inputs()
    if change=='origin':args['short']['origin']='ideogen'
    if change=='mapping':args['mapping']['alignment_state']='known_generation'
    if change=='hash':args['verification']['final_sha256']='c'*64
    if change=='identity':args['verification']['identity_state']='probable'
    if change=='professional':args['verification']['professional_provenance']['status']='unknown'
    if change=='scope':args['verification']['verified_retained_units'][0]['source_s']=[1,6]
    dna=build_reference_dna(**args)
    assert dna['trust']['tier']!='A'
    assert not dna['eligibility']['retention_reference']['eligible']
    assert dna['edit']['retained_units']==[]


@pytest.mark.parametrize('classification',['candidate_gap','unresolved_gap','transcript_conflicted_gap'])
def test_unresolved_or_conflicted_gaps_never_teach_retention(classification):
    args=inputs();args['mapping']['candidate_gaps']=[{'source_start_s':25,'source_end_s':30,'classification':classification}]
    dna=build_reference_dna(**args)
    assert not dna['eligibility']['retention_reference']['eligible']
    assert dna['edit']['compression_ratio'] is None
    assert all(r['classification']=='verified_removed_gap' for r in dna['edit']['verified_removed_units'])


def test_motion_and_broll_need_observations_not_template_intent():
    args=inputs();args['analysis']={'visual_edits':[
        {'type':'zoom_punch_in','source':'human','evidence':['frame-review'],'final_start_ms':1000,'final_end_ms':2000},
        {'type':'b_roll_candidate','status':'verified','evidence':['insert-review'],'final_start_ms':3000,'final_end_ms':5000,
         'details':{'placement':'split','semantic_purpose':'illustration'}}]}
    dna=build_reference_dna(**args)
    assert all(dna['eligibility'][op]['eligible'] for op in OPERATIONS)
    assert dna['broll']['observed_insert_count']==1
    assert dna['motion']['cadence_summary']['event_count']==1
    args['analysis']['visual_edits'][0]['source']='derived'
    args['analysis']['visual_edits'][1].pop('status')
    dna=build_reference_dna(**args)
    assert not dna['eligibility']['motion_reference']['eligible']
    assert dna['broll']['observed_insert_count'] is None


def test_retrieval_relevance_operation_and_stable_order():
    relevant=build();other=copy.deepcopy(relevant);other['reference_id']='other';other['story']['topic']='unrelated gardening'
    candidate={'topic_summary':'Product launch proof','duration_s':10}
    result=retrieve_references([other,relevant],candidate,'retention_reference')
    assert result[0]['reference_id']=='short'
    assert result[0]['similarity_evidence']['topic_jaccard']==1
    assert 'trust' in result[0] and 'relevance_reason' in result[0]
    assert retrieve_references([relevant,other],candidate,'retention_reference')==result
    assert retrieve_references([relevant],candidate,'motion_reference')==[]


@pytest.mark.parametrize('field,value',[('source_ids','source'),('source_identity_ids','identity'),('job_ids','job'),('short_ids','short'),('creator_ids','creator')])
def test_holdout_exclusions(field,value):
    assert retrieve_references([build()],{'topic_summary':'Product launch'},'retention_reference',exclusions={field:[value]})==[]


def test_no_evidence_of_relevance_is_not_first_three():
    assert retrieve_references([build()],{},'presentation_reference')==[]
    with pytest.raises(ValueError):retrieve_references([build()],{},'REMOVE')
    with pytest.raises(ValueError):retrieve_references([build()],{},'presentation_reference',exclusions={'sources':['source']})


def test_probable_identities_stay_distinct():
    args=inputs();args['identity']={'identity_id':'probable','identity_state':'probable','dataset_source_ids':['source']}
    dna=build_reference_dna(**args)
    assert dna['identity']['source_identity_id']=='probable'
    assert not dna['eligibility']['retention_reference']['eligible']
    sibling=copy.deepcopy(dna);sibling['reference_id']='sibling';sibling['identity']['source_identity_id']='other'
    found=retrieve_references([dna,sibling],{'topic_summary':'Product launch'},'presentation_reference',exclusions={'source_identity_ids':['probable']})
    assert [r['reference_id'] for r in found]==['sibling']


def test_projection_does_not_mutate_registry_and_latest_review_wins(tmp_path):
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry
    root=tmp_path/'registry';root.mkdir()
    args=inputs()
    for key in ['source','short']:
        args[key]['media'].update(uri='artifact:sha256:'+args[key]['media']['sha256'],kind=key+'_video')
    args['source'].update(schema_version='source_record_v1',fps=None,dimensions=None,language=None,
                          source_url=None,artifact_refs={},created_at='2026-01-01',provenance={})
    args['short'].update(schema_version='short_record_v1',platform=None,short_url=None,uploaded_at=None,
                        source_match_confidence=None,analysis_status='ingested_unanalyzed',created_at='2026-01-01')
    for name,rows in [('sources_v1',[args['source']]),('shorts_v1',[args['short']]),
                      ('human_labels_v1',[{'schema_version':'human_label_record_v1','short_id':'short','label_id':label_id,
                                          'label':{'status':status,'issues':[],'reason_tags':[],'note':None,'created_at':'2026-01-01','evidence_ref':None}}
                                         for label_id,status in [('a','approved'),('b','rejected')]])]:
        (root/(name+'.jsonl')).write_text(''.join(json.dumps(r)+'\n' for r in rows))
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}
    dna=project_reference_dna(DatasetRegistry(root))[0]
    assert all(not x['eligible'] for x in dna['eligibility'].values())
    assert dna['trust']['latest_review_id']=='b'
    assert {p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in root.iterdir()}==before


def test_unknown_holdout_metadata_is_excluded():
    dna=build();dna['identity']['creator_id']=None
    assert retrieve_references([dna],{'duration_s':10},'presentation_reference',exclusions={'creator_ids':['held-out']})==[]


def test_pure_builder_does_not_mutate_inputs():
    args=inputs();snapshot=copy.deepcopy(args)
    build_reference_dna(**args)
    assert args==snapshot


@pytest.fixture
def paired_registry(tmp_path):
    from ideogen_pipeline.dataset_factory.contracts import (
        ArtifactRef, SourceRecord, ShortRecord, SourceAlignment, AlignedSpan, GapEvidence,
        StoryDNA, VisualDNA, AudioDNA, CaptionDNA, TrainingExample, HumanLabel, HumanLabelRecord,
    )
    from ideogen_pipeline.dataset_factory.registry import DatasetRegistry, artifact_ref
    reg=DatasetRegistry(tmp_path/'registry');args=inputs()
    source_ref=ArtifactRef('artifact:sha256:'+'b'*64,'b'*64,'source_video')
    final_ref=ArtifactRef('artifact:sha256:'+'a'*64,'a'*64,'short_video')
    reg.append('sources',SourceRecord('source_record_v1','source',source_ref,600,None,None,None,None,{},'2026-01-01'))
    path=tmp_path/'verification.json';path.write_text(json.dumps(args['verification']))
    verification_ref=artifact_ref(path,'reference_verification');reg.register_local_asset(verification_ref,path)
    reg.append('shorts',ShortRecord('short_record_v1','short','source',final_ref,10,'human',None,None,None,None,
                                  'analyzed','2026-01-01',{**args['short']['provenance'],'artifact_refs':{'reference_verification':verification_ref.to_dict()}}))
    alignment=SourceAlignment('aligned','reverse_edit',[
        AlignedSpan([20,25],[0,5],'KEEP',.9,['span-a']),AlignedSpan([30,35],[5,10],'KEEP',.9,['span-b'])],
        [GapEvidence([25,30],'verified_removed_gap',.9,['gap-validation'])],None,None,None,None)
    example=TrainingExample('training_example_v1','example','source','short','story',alignment,
                            StoryDNA(source_story_id='story',opening_type='claim',evidence_refs=['story-evidence']),
                            [],VisualDNA(),AudioDNA(),CaptionDNA(font_class='clean_sans'),[],[],[],{}, {},'2026-01-01')
    reg.append('examples',example)
    reg.append('human_labels',HumanLabelRecord('human_label_record_v1','approved','short',HumanLabel('approved',[],[],None,'2026-01-01',None)))
    return reg,path


def test_hash_verified_overlay_projection_and_revocation(paired_registry):
    from ideogen_pipeline.video_intelligence.identity import SourceIdentity
    from ideogen_pipeline.dataset_factory.contracts import HumanLabel, HumanLabelRecord
    reg,path=paired_registry
    identity=SourceIdentity('identity',dataset_source_ids=['source'],match_status='verified')
    dna=project_reference_dna(reg,[identity])[0]
    assert dna['reference_type']=='paired_verified' and dna['edit']['compression_ratio']==pytest.approx(1/3)
    assert dna['presentation']['caption_family']=='clean_sans'
    reg.append('human_labels',HumanLabelRecord('human_label_record_v1','revoked','short',HumanLabel('needs_fix',[],[],None,'2026-01-02',None)))
    assert not any(e['eligible'] for e in project_reference_dna(reg,[identity])[0]['eligibility'].values())
    path.write_text('{}')
    dna=project_reference_dna(reg,[identity])[0]
    assert dna['trust']['tier']!='A' and dna['edit']['retained_units']==[]


def test_read_only_api_paging_and_retrieval(paired_registry,monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend import video_intelligence_learning_api as api
    reg,_=paired_registry
    monkeypatch.setattr(api,'source_api',lambda:SimpleNamespace(
        _paths=lambda:(None,reg.root,None),
        _project_index=lambda:{'source_identities':[{'source_id':'identity','match_status':'verified','dataset_source_ids':['source']}]}))
    app=FastAPI();app.include_router(api.router,prefix='/api/video-intelligence')
    client=TestClient(app)
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in reg.root.rglob('*') if p.is_file()}
    response=client.get('/api/video-intelligence/learning/reference-dna')
    assert response.status_code==200 and response.json()['eligibility_counts']['retention_reference']==1
    query={'operation':'retention_reference','topic':'Product launch proof','exclude_job_ids':'job'}
    assert client.get('/api/video-intelligence/learning/reference-dna',params=query).json()['items']==[]
    query.pop('exclude_job_ids')
    assert client.get('/api/video-intelligence/learning/reference-dna',params=query).json()['items'][0]['reference_id']=='short'
    assert client.get('/api/video-intelligence/learning/reference-dna',params={'operation':'REMOVE'}).status_code==422
    assert client.get('/api/video-intelligence/learning/reference-dna',params={'offset':100}).json()['items']==[]
    assert {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in reg.root.rglob('*') if p.is_file()}==before


@pytest.mark.parametrize('value',[True,'verified',[],{'status':True}])
def test_malformed_professional_provenance_does_not_admit(value):
    args=inputs();args['verification']['professional_provenance']=value
    dna=build_reference_dna(**args)
    assert not dna['eligibility']['retention_reference']['eligible']


def test_conflicting_source_identity_ownership_blocks_pair(paired_registry):
    reg,_=paired_registry
    refs=project_reference_dna(reg,[{'identity_id':'a','identity_state':'verified','dataset_source_ids':['source']},
                                    {'identity_id':'b','identity_state':'verified','dataset_source_ids':['source']}])
    assert refs[0]['identity']['identity_state']=='conflict'
    assert not refs[0]['eligibility']['selection_reference']['eligible']


def test_projection_reuses_hash_checked_cache_once(paired_registry,monkeypatch):
    from ideogen_pipeline.dataset_factory import reference_dna as module
    from ideogen_pipeline.video_intelligence import reference_shorts
    reg,_=paired_registry;calls=[];load=module._cached_documents
    monkeypatch.setattr(module,'_cached_documents',lambda root:(calls.append(root) or load(root)))
    monkeypatch.setattr(reference_shorts,'_cached_documents',lambda root:pytest.fail('Repeated artifact scan'))
    project_reference_dna(reg)
    assert len(calls)==1


def test_final_only_professional_provenance_is_independent_of_pair_trust():
    args=inputs();args['short']['source_id']=None;args['source']=None;args['mapping']=None
    dna=build_reference_dna(**args)
    assert dna['trust']['professional_provenance']=='verified'
    assert dna['trust']['tier']=='C'
    assert dna['eligibility']['presentation_reference']['eligible']
    assert not dna['eligibility']['retention_reference']['eligible']
    assert dna['edit']['retained_units']==[]


def test_new_verification_can_attach_through_append_only_review(paired_registry,tmp_path):
    from ideogen_pipeline.dataset_factory.registry import artifact_ref
    from ideogen_pipeline.dataset_factory.contracts import HumanLabel, HumanLabelRecord
    reg,_=paired_registry
    sources_before=reg.path('sources').read_bytes();shorts_before=reg.path('shorts').read_bytes()
    overlay=inputs()['verification'];overlay['reviewer']='later-reviewer'
    path=tmp_path/'later-verification.json';path.write_text(json.dumps(overlay))
    ref=artifact_ref(path,'reference_verification');reg.register_local_asset(ref,path)
    reg.append('human_labels',HumanLabelRecord('human_label_record_v1','new-approval','short',HumanLabel('approved',[],[],ref,'2026-01-03')))
    dna=project_reference_dna(reg,[inputs()['identity']])[0]
    assert dna['provenance']['verification_ref']['uri']==ref.uri
    assert dna['trust']['latest_review_id']=='new-approval'
    assert dna['eligibility']['retention_reference']['eligible']
    assert reg.path('sources').read_bytes()==sources_before and reg.path('shorts').read_bytes()==shorts_before
    assert len(reg.read('human_labels'))==2


@pytest.mark.parametrize('identity',[None,{'identity_id':'identity','identity_state':'verified','dataset_source_ids':['another-source']}])
def test_missing_or_unrelated_canonical_identity_cannot_be_attested(identity):
    dna=build(identity=identity)
    assert not dna['eligibility']['retention_reference']['eligible']
    assert dna['edit']['retained_units']==[]
