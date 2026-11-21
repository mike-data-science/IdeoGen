"""E3 HTTP contract tests write only a temporary experiment ledger."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.regional_ground_truth_api import app


class ReviewApiTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);p=Path(self.temp.name)
        item={'item_id':'one','title':'Frozen fixture','edited_media_id':'fixture','edited_timestamp_ms':1000,'edited_duration_ms':5000,'region':{'name':'canvas','bbox':[0,0,1,1]},'query_image_hash':'a'*64,'edited_media_hash':'b'*64,'source_media_hash':'c'*64,'preview_frames':[], 'edited_path':'/fixture/edited.mp4','source_path':'/fixture/source.mp4','machine':{'candidate_ms':4000,'prior_ms':4000,'windows':[[0,9000]],'methods':{'C':{'inliers':42}}}}
        (p/'ground_truth_manifest.json').write_text(json.dumps({'benchmark_version':'fixture','items':[item]}));(p/'reviews.jsonl').touch()
        self.patch=patch.dict('os.environ',{'IDEOGEN_E3_REVIEW_ROOT':str(p)});self.patch.start();self.addCleanup(self.patch.stop);self.client=TestClient(app);self.path='/api/system-lab/ground-truth-v1'
    def post(self,action,rev,payload=None,headers=None):return self.client.post(self.path+'/items/one/reviews',json={'action':action,'reviewer':'Fixture reviewer','expected_revision':rev,'payload':payload or {}},headers=headers or {})
    def test_no_machine_data_before_commit_and_reveal(self):
        before=self.client.get(self.path+'/items/one?reviewer=Fixture%20reviewer').json();self.assertNotIn('machine',before)
        self.assertEqual(self.post('REVEAL',0).status_code,422)
        d={'classification':'UNKNOWN','regional_provenance':'UNKNOWN','confidence':'LOW'}
        self.assertEqual(self.post('BLIND',0,{'blind_review':d}).status_code,201)
        self.assertNotIn('machine',self.client.get(self.path+'/items/one?reviewer=Fixture%20reviewer').json())
        self.assertEqual(self.post('REVEAL',1).status_code,201)
        self.assertEqual(self.client.get(self.path+'/items/one?reviewer=Fixture%20reviewer').json()['machine']['candidate_ms'],4000)
    def test_preview_and_write_guards(self):
        self.assertEqual(self.client.get(self.path+'/items/one/preview?reviewer=Fixture&kind=source&at_ms=4000').status_code,403)
        self.assertEqual(self.post('BLIND',0,headers={'Origin':'https://unrelated.example','Sec-Fetch-Site':'cross-site'}).status_code,403)
        self.assertEqual(self.client.get(self.path+'/images/unknown').status_code,404)
    def test_queue_no_predictions_or_sampling_strata(self):
        response=self.client.get(self.path+'/queue').json();self.assertEqual(response['completed'],0)
        self.assertNotIn('machine',response['items'][0]);self.assertNotIn('sampling_stratum',response['items'][0])
        self.assertTrue(all(v['state']=='NOT_READY' for v in response['coverage']['metrics'].values()))

    def test_v2_target_and_independent_final_fields(self):
        from ideogen_pipeline.regional_ground_truth.schema_v2 import VERSION
        d={'schema_version':VERSION,'target':{'scope':'FULL_FRAME','bbox':[0,0,1,1]},'pixel_provenance':'UNKNOWN','provenance_confidence':'HIGH',
           'composition':{'scope':'FULL_FRAME','value':'SPLIT_SCREEN','source_native':'UNKNOWN'},'candidate_source_identity':None,'candidate_source_time_result':'UNKNOWN','legacy_semantics':False}
        self.assertEqual(self.post('BLIND',0,{'contract_version':VERSION,'blind_review':d}).status_code,201)
        blind=self.client.get(self.path+'/items/one?reviewer=Fixture%20reviewer').json()
        self.assertNotIn('source_media_hash',blind);self.assertEqual(blind['target'],d['target'])
        self.assertEqual(self.post('REVEAL',1).status_code,201)
        final={**d,'pixel_provenance':'INSERTED','candidate_source_identity':'c'*64,'candidate_source_time_result':'CORRECT'}
        response=self.post('COMPLETE',2,{'assisted_review':final});self.assertEqual(response.status_code,201)
        r=response.json();self.assertEqual(r['assisted_review']['pixel_provenance'],'INSERTED');self.assertEqual(r['source_timestamp']['correct'],'YES')
        self.assertEqual(r['blind_review']['pixel_provenance'],'UNKNOWN');self.assertEqual(r['assisted_review']['composition']['source_native'],'UNKNOWN')

    def test_v2_invalid_nested_values_are_rejected_without_a_write(self):
        from ideogen_pipeline.regional_ground_truth.schema_v2 import VERSION
        response=self.post('BLIND',0,{'contract_version':VERSION,'blind_review':{'schema_version':VERSION,'target':{'scope':'FULL_FRAME','bbox':[0,0,1,1]},'pixel_provenance':[], 'legacy_semantics':False}})
        self.assertEqual(response.status_code,422);self.assertEqual(self.client.get(self.path+'/queue').json()['completed'],0)
