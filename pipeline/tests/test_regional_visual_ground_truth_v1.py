import copy
import json
from pathlib import Path
import tempfile
import unittest
from ideogen_pipeline.regional_ground_truth.store import ReviewStore
from ideogen_pipeline.regional_ground_truth.evaluation import evaluate, coverage
from ideogen_pipeline.regional_ground_truth.dataset import grouped_split


class GroundTruthTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.item={'item_id':'item_1','edited_media_id':'edit','edited_timestamp_ms':1000,'edited_duration_ms':3000,'region':{'name':'top','bbox':[0,0,1,.5]},'edited_media_hash':'a'*64,'source_media_hash':'b'*64,'query_image_hash':'c'*64,'machine':{'candidate_ms':12000,'windows':[[7000,17000]],'methods':{'C':{'inliers':42}}}}
        self.manifest={'schema_version':'regional_visual_ground_truth_benchmark_v1','benchmark_version':'test','items':[self.item]}
        (self.root/'ground_truth_manifest.json').write_text(json.dumps(self.manifest));(self.root/'reviews.jsonl').touch()
        self.store=ReviewStore(self.root)
        self.decision={'classification':'UNKNOWN','regional_provenance':'UNKNOWN','confidence':'LOW','notes':''}
    def submit(self,action,rev=0,**kwargs):
        return self.store.submit('item_1','Mike',action,rev,kwargs)
    def blind(self):return self.submit('BLIND',blind_review=self.decision)
    def test_optional_visible_content_is_preserved_without_provenance_inference(self):
        d={**self.decision,'confidence':'HIGH','visual_content':'TALKING_HEAD'}
        row=self.submit('BLIND',blind_review=d)
        self.assertEqual(row['blind_review'],d)
        self.assertEqual(row['blind_review']['regional_provenance'],'UNKNOWN')
        self.assertEqual(self.store.latest('item_1','Mike')['blind_review'],d)
    def test_invalid_visible_content_rejected(self):
        for invalid in ['SOURCE', [], None, 123]:
            with self.assertRaises(ValueError):self.submit('BLIND',blind_review={**self.decision,'visual_content':invalid})
    def test_legacy_decision_without_visible_content_is_not_rewritten(self):
        row=self.blind();before=(self.root/'reviews.jsonl').read_bytes()
        self.assertNotIn('visual_content',row['blind_review'])
        self.assertEqual(self.store.latest('item_1','Mike')['blind_review'],self.decision)
        self.assertEqual((self.root/'reviews.jsonl').read_bytes(),before)
    def test_blind_and_assisted_separate_and_immutable(self):
        b=self.blind();before=(self.root/'reviews.jsonl').read_bytes();self.submit('REVEAL',1)
        a={**self.decision,'classification':'TRANSFORMED_SOURCE','regional_provenance':'SOURCE','confidence':'HIGH'}
        final=self.submit('COMPLETE',2,assisted_review=a,source_timestamp={'correct':'NO','corrected_ms':12250},interval={'start_ms':500,'end_ms':1500})
        self.assertEqual(final['blind_review'],b['blind_review']);self.assertEqual(final['assisted_review'],a)
        self.assertEqual(final['source_timestamp']['corrected_ms'],12250);self.assertTrue((self.root/'reviews.jsonl').read_bytes().startswith(before))
        self.assertTrue(final['decision_changed']);self.assertEqual(len(self.store.rows()),3)
    def test_unknown_can_complete_without_reveal(self):
        self.blind();r=self.submit('COMPLETE',1,interval={'start_ms':None,'end_ms':None});self.assertTrue(r['completed']);self.assertIsNone(r['assisted_review']);self.assertFalse(r['machine_evidence_revealed'])
    def test_machine_hidden_until_blind_committed(self):
        self.assertNotIn('machine',self.store.public_item('item_1','Mike'))
        with self.assertRaises(ValueError):self.submit('REVEAL')
        self.blind();self.assertNotIn('machine',self.store.public_item('item_1','Mike'))
        self.submit('REVEAL',1);self.assertEqual(self.store.public_item('item_1','Mike')['machine']['candidate_ms'],12000)
    def test_stale_revision_and_blind_rewrite_rejected(self):
        self.blind()
        with self.assertRaises(ValueError):self.submit('BLIND',1,blind_review=self.decision)
        with self.assertRaises(ValueError):self.submit('COMPLETE',0)
        self.assertEqual(len(self.store.rows()),1)
    def test_invalid_boundaries_and_region(self):
        self.blind()
        for interval in [{'start_ms':2000,'end_ms':1000},{'start_ms':-1,'end_ms':1000},{'start_ms':0,'end_ms':5000}]:
            with self.assertRaises(ValueError):self.submit('COMPLETE',1,interval=interval)
        from ideogen_pipeline.regional_ground_truth.schema import validate_region
        with self.assertRaises(ValueError):validate_region({'name':'top','bbox':[0,0,2,1]})
    def test_incompatible_region_label_rejected(self):
        with self.assertRaises(ValueError):self.submit('BLIND',blind_review={**self.decision,'classification':'INSERTED_VISUAL','regional_provenance':'SOURCE'})
        self.assertEqual(self.store.rows(),[])
    def test_timestamp_outside_bounded_window_rejected(self):
        self.blind();self.submit('REVEAL',1)
        with self.assertRaises(ValueError):self.submit('COMPLETE',2,assisted_review={**self.decision,'classification':'TRANSFORMED_SOURCE','regional_provenance':'SOURCE'},source_timestamp={'correct':'NO','corrected_ms':500000})
    def test_changed_manifest_cannot_silently_reinterpret_reviews(self):
        self.blind();self.store.manifest['benchmark_version']='another'
        with self.assertRaises(ValueError):self.store.rows()
    def test_no_timestamp_correction_cannot_equal_rejected_candidate(self):
        self.blind();self.submit('REVEAL',1)
        with self.assertRaises(ValueError):self.submit('COMPLETE',2,assisted_review=self.decision,source_timestamp={'correct':'NO','corrected_ms':12000})
    def test_multiple_reviewers_kept_distinct(self):
        self.blind();self.store.submit('item_1','Jane','BLIND',0,{'blind_review':self.decision});self.assertEqual(len(self.store.rows()),2)
    def test_unreviewed_and_machine_predictions_not_scored(self):
        result=evaluate(self.manifest,[],{'C':[{'item_id':'item_1','classification':'TRANSFORMED_SOURCE'}]})
        self.assertEqual(result['reviewed_items'],0);self.assertIsNone(result['methods']['C']['precision']['value'])
        self.assertEqual(coverage(self.manifest,[])['metrics']['false_source_attribution']['state'],'NOT_READY')
    def test_rejected_source_time_can_remain_uncorrected(self):
        self.blind();self.submit('REVEAL',1)
        r=self.submit('COMPLETE',2,assisted_review=self.decision,source_timestamp={'correct':'NO','corrected_ms':None})
        self.assertEqual(r['source_timestamp']['correct'],'NO');self.assertIsNone(r['source_timestamp']['corrected_ms'])
    def test_reviewers_disagreement_is_excluded_not_majority_invented(self):
        from ideogen_pipeline.regional_ground_truth.evaluation import consensus
        d={**self.decision,'confidence':'HIGH'}
        self.submit('BLIND',blind_review=d);self.submit('REVEAL',1);self.submit('COMPLETE',2,assisted_review=d,source_timestamp={'correct':'CANT_TELL'})
        self.store.submit('item_1','Jane','BLIND',0,{'blind_review':{**d,'classification':'INSERTED_VISUAL','regional_provenance':'INSERTED'}})
        self.store.submit('item_1','Jane','REVEAL',1,{})
        self.store.submit('item_1','Jane','COMPLETE',2,{'assisted_review':{**d,'classification':'INSERTED_VISUAL','regional_provenance':'INSERTED'},'source_timestamp':{'correct':'CANT_TELL'}})
        truth,conflicts=consensus(self.store.rows());self.assertEqual(truth,{});self.assertEqual(conflicts,['item_1'])
    def test_evaluation_counts_real_negatives_and_timestamp_errors(self):
        items=[{**self.item,'item_id':'src'},{**self.item,'item_id':'insert'}]
        records=[]
        for key,label in [('src','SOURCE'),('insert','INSERTED')]:
            records.append({'item_id':key,'region':self.item['region'],'reviewer':{'id':'fixture'},'completed':True,'machine_evidence_revealed':True,'provenance':{'source_media_hash':self.item['source_media_hash']},'blind_review':self.decision,'assisted_review':{'classification':'EXACT_SOURCE' if label=='SOURCE' else 'INSERTED_VISUAL','regional_provenance':label,'confidence':'HIGH'},'source_timestamp':{'correct':'YES' if label=='SOURCE' else 'CANT_TELL','candidate_ms':12000,'corrected_ms':None},'interval':{'start_ms':500,'end_ms':1500}})
        predictions={'C':[{'item_id':key,'classification':'TRANSFORMED_SOURCE','source_timestamp_ms':12250,'start_ms':750,'end_ms':1750} for key in ['src','insert']]}
        result=evaluate({'items':items},records,predictions)['methods']['C']
        self.assertEqual(result['precision']['value'],.5);self.assertEqual(result['false_source_attribution']['value'],1)
        self.assertEqual(result['recall']['value'],1);self.assertEqual(result['source_timestamp_mae_ms'],250);self.assertEqual(result['start_boundary_mae_ms'],250)
    def test_holdout_source_family_isolation(self):
        items=[{'item_id':'a','edited_media_hash':'e1','source_media_hash':'s1'},{'item_id':'b','edited_media_hash':'e2','source_media_hash':'s1'},{'item_id':'c','edited_media_hash':'e3','source_media_hash':'s2'}]
        split=grouped_split(items)
        self.assertEqual(split['items']['a']['source_group'],split['items']['b']['source_group'])
        self.assertEqual(split['items']['a']['subset'],split['items']['b']['subset'])
        self.assertEqual(split,grouped_split(items))
