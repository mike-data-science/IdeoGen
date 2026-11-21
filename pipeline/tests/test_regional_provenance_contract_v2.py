"""Scoped human truth tests; no media, models or real review writes."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from ideogen_pipeline.regional_ground_truth.schema_v2 import VERSION, target_for, decision_v2, adapt_v1
from ideogen_pipeline.regional_ground_truth.store import ReviewStore
from ideogen_pipeline.regional_ground_truth.evaluation import evaluate, consensus


def item(name='top'):
    boxes={'canvas':[0,0,1,1],'top':[0,0,1,.5],'bottom':[0,.5,1,.5]}
    return {'item_id':name,'edited_media_id':'fixture','edited_timestamp_ms':1000,'edited_duration_ms':5000,
            'region':{'name':name,'bbox':boxes[name]},'source_media_hash':'b'*64,'edited_media_hash':'a'*64,'query_image_hash':'c'*64,
            'machine':{'candidate_ms':4000,'windows':[[0,9000]],'methods':{}}}


def answer(i, provenance='UNKNOWN', *, revealed=True, composition='UNKNOWN', native='UNKNOWN', time='UNKNOWN'):
    return {'schema_version':VERSION,'target':target_for(i['region']),'pixel_provenance':provenance,'provenance_confidence':'HIGH',
            'composition':{'scope':'FULL_FRAME','value':composition,'source_native':native},
            'candidate_source_identity':i['source_media_hash'] if revealed else None,'candidate_source_time_result':time,'legacy_semantics':False,'notes':''}


def review(i, d):
    return {'schema_version':VERSION,'item_id':i['item_id'],'region':i['region'],'completed':True,'reviewer':{'id':'fixture'},
            'machine_evidence_revealed':True,'blind_review':answer(i,revealed=False),'assisted_review':d,
            'source_timestamp':{'candidate_ms':4000,'correct':'CANT_TELL','corrected_ms':None},
            'interval':{'start_ms':None,'end_ms':None},'provenance':{'source_media_hash':i['source_media_hash']}}


class ContractV2Tests(unittest.TestCase):
    def test_top_source_bottom_insert_canvas_mixed_are_distinct_targets(self):
        for name,label in [('top','EXACT_SOURCE'),('bottom','INSERTED'),('canvas','MIXED_SOURCE_AND_INSERT')]:
            i=item(name);d=decision_v2(answer(i,label),i,revealed=True)
            self.assertEqual(d['target'],target_for(i['region']));self.assertEqual(d['pixel_provenance'],label)

    def test_mixed_frame_does_not_change_exact_selected_region(self):
        i=item();d=decision_v2(answer(i,'EXACT_SOURCE',composition='SPLIT_SCREEN'),i,revealed=True)
        self.assertEqual(d['pixel_provenance'],'EXACT_SOURCE');self.assertEqual(d['composition']['value'],'SPLIT_SCREEN')

    def test_two_source_panels_do_not_infer_native_composition(self):
        for name in ['top','bottom']:
            i=item(name);d=decision_v2(answer(i,'EXACT_SOURCE',composition='SPLIT_SCREEN'),i,revealed=True)
            self.assertEqual(d['composition']['source_native'],'UNKNOWN')

    def test_native_split_is_explicit_independent_human_fact(self):
        i=item();d=decision_v2(answer(i,'EXACT_SOURCE',composition='SPLIT_SCREEN',native='YES'),i,revealed=True)
        self.assertEqual(d['composition']['source_native'],'YES')

    def test_unverified_similarity_and_unknown_source_time_do_not_set_provenance(self):
        i=item();d=decision_v2(answer(i,composition='SPLIT_SCREEN'),i,revealed=True)
        self.assertEqual(d['pixel_provenance'],'UNKNOWN');self.assertEqual(d['candidate_source_time_result'],'UNKNOWN')

    def test_correct_timestamp_does_not_imply_source_pixels(self):
        i=item();d=decision_v2(answer(i,'INSERTED',time='CORRECT'),i,revealed=True)
        self.assertEqual(d['pixel_provenance'],'INSERTED')

    def test_exact_source_does_not_imply_correct_time(self):
        i=item();d=decision_v2(answer(i,'EXACT_SOURCE'),i,revealed=True)
        self.assertEqual(d['candidate_source_time_result'],'UNKNOWN')

    def test_missing_candidate_time_or_source_cannot_be_confirmed(self):
        i=item();i['machine']['candidate_ms']=None
        decision_v2(answer(i),i,revealed=True)
        with self.assertRaises(ValueError):decision_v2(answer(i,time='INCORRECT'),i,revealed=True)
        i['source_media_hash']=None
        with self.assertRaises(ValueError):decision_v2(answer(i,native='YES'),i,revealed=True)
        with self.assertRaises(ValueError):decision_v2(answer(i,'EXACT_SOURCE'),i,revealed=True)

    def test_unknown_high_and_split_composition_are_valid(self):
        i=item();d=decision_v2(answer(i,composition='SPLIT_SCREEN'),i,revealed=True)
        self.assertEqual(d['provenance_confidence'],'HIGH');self.assertEqual(d['pixel_provenance'],'UNKNOWN')

    def test_target_cannot_be_changed_by_client(self):
        i=item();d=answer(i);d['target']=target_for(item('bottom')['region'])
        with self.assertRaises(ValueError):decision_v2(d,i,revealed=True)
        i=item('canvas');d=answer(i);d['target']['bbox']=[0,0,True,1]
        with self.assertRaises(ValueError):decision_v2(d,i,revealed=True)

    def test_custom_target_and_scope_validation(self):
        i=item();i['region']={'name':'panel','bbox':[.1,.2,.4,.6]}
        self.assertEqual(target_for(i['region'])['scope'],'CUSTOM_REGION')
        i['region']['bbox']=[0,0,2,1]
        with self.assertRaises(ValueError):target_for(i['region'])

    def test_blind_source_fields_cannot_leak(self):
        i=item()
        with self.assertRaises(ValueError):decision_v2(answer(i),i)
        with self.assertRaises(ValueError):decision_v2(answer(i,revealed=False,native='YES'),i)

    def test_legacy_adapter_preserves_raw_and_abstains_on_ambiguous_meanings(self):
        for cls,region in [('UNKNOWN','SOURCE'),('SOURCE_NATIVE_LAYOUT','SOURCE'),('MIXED_SOURCE_AND_INSERT','SOURCE'),('TRANSFORMED_SOURCE','SOURCE')]:
            r={'region':item()['region'],'blind_review':{'classification':cls,'regional_provenance':region,'confidence':'HIGH'},'assisted_review':{'classification':cls,'regional_provenance':region,'confidence':'HIGH'}}
            before=copy.deepcopy(r);d=adapt_v1(r)
            self.assertEqual(d['pixel_provenance'],'UNKNOWN');self.assertTrue(d['legacy_semantics']);self.assertEqual(r,before)
            self.assertEqual(d['composition']['source_native'],'UNKNOWN')

    def test_safe_legacy_final_maps_but_blind_never_becomes_truth(self):
        r={'region':item()['region'],'machine_evidence_revealed':True,'provenance':{'source_media_hash':'a'*64},'blind_review':{'classification':'EXACT_SOURCE','regional_provenance':'SOURCE','confidence':'HIGH'},'assisted_review':{'classification':'INSERTED_VISUAL','regional_provenance':'INSERTED','confidence':'HIGH'}}
        self.assertEqual(adapt_v1(r)['pixel_provenance'],'INSERTED')
        self.assertEqual(adapt_v1(r,'blind_review')['pixel_provenance'],'UNKNOWN')
        r.update(machine_evidence_revealed=True,provenance={'source_media_hash':'a'*64},source_timestamp={'correct':'YES','candidate_ms':4000})
        blind=adapt_v1(r,'blind_review');self.assertIsNone(blind['candidate_source_identity']);self.assertEqual(blind['candidate_source_time_result'],'UNKNOWN')
        r['provenance']['source_media_hash']=None
        self.assertEqual(adapt_v1(r)['pixel_provenance'],'UNKNOWN');self.assertEqual(adapt_v1(r)['candidate_source_time_result'],'UNKNOWN')

    def test_metrics_use_final_provenance_and_exclude_unknown_binary_denominators(self):
        items=[item(n) for n in ['top','bottom','canvas']]
        rows=[review(i,answer(i,p)) for i,p in zip(items,['EXACT_SOURCE','INSERTED','UNKNOWN'])]
        predictions={'C':[{'item_id':i['item_id'],'classification':'TRANSFORMED_SOURCE'} for i in items]}
        r=evaluate({'items':items},rows,predictions)['methods']['C']
        self.assertEqual(r['precision']['value'],.5);self.assertEqual(r['recall']['denominator'],1)
        self.assertEqual(r['false_source_attribution']['denominator'],1);self.assertEqual(r['region_accuracy']['denominator'],2)

    def test_blind_source_like_not_ground_truth(self):
        i=item();r=review(i,answer(i));r.update(schema_version='regional_visual_ground_truth_v1',assisted_review=None,machine_evidence_revealed=False,
            blind_review={'classification':'UNKNOWN','regional_provenance':'SOURCE','confidence':'HIGH'})
        metric=evaluate({'items':[i]},[r],{'B':[{'item_id':'top','classification':'PROBABLE_SOURCE'}]})['methods']['B']
        self.assertEqual(metric['recall']['denominator'],0);self.assertIsNone(metric['precision']['value'])

    def test_composition_not_compared_to_a_region_prediction(self):
        i=item();r=review(i,answer(i,'EXACT_SOURCE',composition='SPLIT_SCREEN',native='YES'))
        metric=evaluate({'items':[i]},[r],{'C':[{'item_id':'top','classification':'TRANSFORMED_SOURCE','frame_classification':'SOURCE_NATIVE_LAYOUT'}]})['methods']['C']
        self.assertIsNone(metric['composition_accuracy']['value'])

    def test_provenance_confidence_does_not_filter_composition(self):
        i=item('canvas');d=answer(i,composition='SPLIT_SCREEN',native='YES');d['provenance_confidence']='LOW'
        metric=evaluate({'items':[i]},[review(i,d)],{'C':[{'item_id':'canvas','classification':'UNKNOWN','composition':d['composition']}]})['methods']['C']
        self.assertEqual(metric['composition_accuracy']['value'],1);self.assertEqual(metric['scored_items'],0)

    def test_source_claim_on_mixed_target_is_reported_as_overclaim(self):
        i=item('canvas');r=review(i,answer(i,'MIXED_SOURCE_AND_INSERT'))
        metric=evaluate({'items':[i]},[r],{'C':[{'item_id':'canvas','classification':'TRANSFORMED_SOURCE'}]})['methods']['C']
        self.assertEqual(metric['mixed_source_overclaim_rate']['value'],1);self.assertIsNone(metric['precision']['value'])

    def test_v2_store_roundtrip_keeps_blind_and_final_separate(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);i=item();(root/'ground_truth_manifest.json').write_text(json.dumps({'benchmark_version':'fixture','items':[i]}))
            s=ReviewStore(root);b=s.submit('top','fixture','BLIND',0,{'contract_version':VERSION,'blind_review':answer(i,revealed=False)})
            before=(root/'reviews.jsonl').read_bytes();self.assertNotIn('machine',s.public_item('top','fixture'))
            s.submit('top','fixture','REVEAL',1,{})
            final=s.submit('top','fixture','COMPLETE',2,{'assisted_review':answer(i,'EXACT_SOURCE',time='CORRECT')})
            self.assertEqual(final['schema_version'],VERSION);self.assertEqual(final['blind_review'],b['blind_review'])
            self.assertEqual(final['source_timestamp']['correct'],'YES');self.assertTrue((root/'reviews.jsonl').read_bytes().startswith(before))
            self.assertEqual(len(s.rows()),3)
