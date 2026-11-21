from copy import deepcopy
import pytest
from ideogen_pipeline.video_intelligence.reference_style import reference_style_blueprint,box
from ideogen_pipeline.video_intelligence.calibration import predictions,validated_view


def inputs():
    def event(id,**kwargs):return {'event_id':id,'start_ms':0,'end_ms':4000,'confidence':.7,**kwargs}
    layout=event('layout',layout='speaker_framed',content_bbox={'x':.1,'y':.2,'width':.8,'height':.6})
    caption=event('caption',role='CAPTION',zone='near_end',line_count=2,bbox={'x':.2,'y':.7,'width':.6,'height':.1})
    result={'reference_id':'r','duration_ms':10000,'timeline':{'tracks':{'layout':[layout]}},'motion':{'observations':[event('motion',type='PUNCH_IN')]},
            'text':{'observations':[caption]},'graphics':{'observations':[]},'broll':{'observations':[]},
            'audio':{'music_regions':[],'sfx_events':[]},'operations':{'operations':[]},'dna':{}}
    baseline={'reference_id':'r','baseline_id':'baseline','title':'Reference','population':'DoubleCoverage','duration_ms':10000,'artifacts':{'result':{'sha256':'a'*64}},'media':{'sha256':'b'*64}}
    return baseline,result


def make(reviews=()):
    b,r=inputs();return b,r,validated_view(b,r,list(reviews))


def test_preview_is_deterministic_immutable_and_not_execution():
    b,r,v=make();original=deepcopy((b,r,v));a=reference_style_blueprint(b,r,v)
    assert a==reference_style_blueprint(b,r,v) and (b,r,v)==original
    assert a['framing']['state']=='UNREVIEWED' and a['framing']['bbox']['y']==.2
    assert a['caption']['zone']=='near_end' and a['headline']['state']=='UNKNOWN'
    assert a['execution_enabled'] is False and a['provenance']['model_calls']==0


def test_wrong_partial_and_unverifiable_do_not_become_style_preferences():
    b,r=inputs();all_predictions=predictions(r)
    for verdict in ('INCORRECT','PARTIAL','UNVERIFIABLE'):
        obs=next(o for o in all_predictions if o['modality']=='Layout')
        review={'review_id':'review','reviewed_at':'2026-10-16T12:00:00+00:00','baseline_id':'baseline','observation_id':obs['observation_id'],
                'prediction_sha256':obs['prediction_sha256'],'human_verdict':verdict}
        view=validated_view(b,r,[review]);out=reference_style_blueprint(b,r,view)
        assert out['framing']['state']=='UNKNOWN' and out['framing']['bbox'] is None
        assert out['review']['held']==1


def test_confirmed_layout_is_shown_with_evidence_but_not_universal():
    b,r,v=make();o=next(o for o in predictions(r) if o['modality']=='Layout');v['confirmed_observations']=[o]
    out=reference_style_blueprint(b,r,v)
    assert out['framing']['state']=='HUMAN_CONFIRMED' and out['review']['confirmed']==1
    assert out['scope'].startswith('SINGLE_REFERENCE') and out['execution_enabled'] is False


def test_unknown_is_not_missing_event_count_zero_and_invalid_boxes_not_clamped():
    assert box({'x':-.1,'y':0,'width':1,'height':1}) is None
    assert box({'x':0,'y':0,'width':float('nan'),'height':1}) is None
    b,r,v=make();r['text']['observations']=[];v=validated_view(b,r,[])
    assert reference_style_blueprint(b,r,v)['caption']['state']=='UNKNOWN'


def test_foreign_reference_rejected_and_timeline_bounded():
    b,r,v=make();v['reference_id']='other'
    with pytest.raises(ValueError):reference_style_blueprint(b,r,v)
    b,r=inputs();r['motion']['observations'][0]['end_ms']=20000;v=validated_view(b,r,[])
    assert all(e['end_ms']<=10000 for e in reference_style_blueprint(b,r,v)['events'])
