"""E2 contracts and controlled transforms; synthetic checks are not real holdout labels."""
from pathlib import Path
import tempfile
import unittest
import numpy as np
import cv2
from ideogen_pipeline.visual_provenance.fingerprint import signature
from ideogen_pipeline.visual_provenance.retrieval import build_index, load_index, source_time_prior
from ideogen_pipeline.visual_provenance.regional import classify, summarize_frame
from ideogen_pipeline.visual_provenance.temporal import fuse_intervals
from ideogen_pipeline.visual_provenance.schema import validate_event


def image(seed=7):
    rng=np.random.default_rng(seed)
    value=rng.integers(0,256,(288,512,3),dtype=np.uint8)
    value=cv2.GaussianBlur(value,(3,3),0)
    for i in range(24):
        p=tuple(map(int,rng.integers([5,5],[470,250])));cv2.putText(value,str(i),p,cv2.FONT_HERSHEY_SIMPLEX,.6,(255,255,255),2)
    return value


class RegionalVisualProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.frame=image();self.index=build_index('source','a'*64,{1000:self.frame,1500:image(8)},Path(self.temp.name),source_version={'test':1})

    def query(self,frame,**kwargs):
        return classify(frame,self.index,edited_media_id='edit',timestamp_ms=1000,region_name='canvas',bbox=[0,0,1,1],expected_source_ms=1000,method='C_prior_orb_ransac',**kwargs)

    def test_exact_source(self):
        event=self.query(self.frame);self.assertEqual(event['provenance']['classification'],'EXACT_SOURCE');validate_event(event)

    def test_scaled_cropped_source(self):
        crop=cv2.resize(self.frame[25:265,35:470],(512,288))
        self.assertIn(self.query(crop)['provenance']['classification'],{'TRANSFORMED_SOURCE','PROBABLE_SOURCE'})

    def test_overlay_does_not_automatically_break_source(self):
        overlay=self.frame.copy();cv2.rectangle(overlay,(100,225),(380,280),(0,0,0),-1);cv2.putText(overlay,'CAPTION',(115,260),0,1,(255,255,255),2)
        self.assertIn(self.query(overlay)['provenance']['classification'],{'TRANSFORMED_SOURCE','PROBABLE_SOURCE'})

    def test_unrelated_stays_unknown(self):
        self.assertEqual(self.query(image(55))['provenance']['classification'],'UNKNOWN')

    def test_failed_retrieval_is_not_inserted(self):
        event=classify(self.frame,None,edited_media_id='edit',timestamp_ms=1000,region_name='canvas',bbox=[0,0,1,1],expected_source_ms=None,method='C_prior_orb_ransac')
        self.assertEqual(event['provenance']['classification'],'UNKNOWN')

    def test_source_native_split_is_not_broll(self):
        rows=[{'region':{'name':n},'provenance':{'classification':'TRANSFORMED_SOURCE'}} for n in ['top','bottom']]
        self.assertEqual(summarize_frame(rows,split_orientation='TOP_BOTTOM_SPLIT')['classification'],'SOURCE_NATIVE_LAYOUT')
        self.assertEqual(summarize_frame(rows,split_orientation=None)['classification'],'UNKNOWN')

    def test_mixed_preserves_unknown_not_forced_insert(self):
        rows=[{'region':{'name':'top'},'provenance':{'classification':'EXACT_SOURCE'}},{'region':{'name':'bottom'},'provenance':{'classification':'UNKNOWN'}}]
        result=summarize_frame(rows,split_orientation='TOP_BOTTOM_SPLIT')
        self.assertEqual(result['classification'],'MIXED_SOURCE_AND_INSERT');self.assertFalse(result['insertion_verified'])

    def test_canvas_match_does_not_override_unverified_panels(self):
        rows=[{'region':{'name':name},'provenance':{'classification':state}} for name,state in [('canvas','TRANSFORMED_SOURCE'),('top','UNKNOWN'),('bottom','UNKNOWN')]]
        self.assertEqual(summarize_frame(rows,split_orientation='TOP_BOTTOM_SPLIT')['classification'],'UNKNOWN')

    def test_cut_stays_inside_parent_interval(self):
        rows=[{'event_id':str(t),'edited_media_id':'edit','edited_timestamp_ms':t,'region':{'name':'bottom','bbox':[0,.5,1,.5]},'candidate_source':{'source_id':None,'source_timestamp_ms':None},'provenance':{'classification':'INSERTED_VISUAL'}} for t in [1000,1250,1500]]
        result=fuse_intervals(rows,cuts=[1250]);self.assertEqual(len(result),1);self.assertEqual(result[0]['internal_events'][0]['timestamp_ms'],1250)
        rows.append({**rows[-1],'event_id':'return','edited_timestamp_ms':1750,'provenance':{'classification':'TRANSFORMED_SOURCE'},'candidate_source':{'source_id':'source','source_timestamp_ms':3000}})
        self.assertEqual(len(fuse_intervals(rows,cuts=[1250])),2)

    def test_unknown_is_not_bridged_into_positive(self):
        rows=[{'event_id':str(t),'edited_media_id':'edit','edited_timestamp_ms':t,'region':{'name':'canvas','bbox':[0,0,1,1]},'candidate_source':{'source_id':'source','source_timestamp_ms':t},'provenance':{'classification':state}} for t,state in [(1000,'TRANSFORMED_SOURCE'),(1250,'UNKNOWN'),(1500,'TRANSFORMED_SOURCE')]]
        self.assertEqual(len(fuse_intervals(rows)),3)

    def test_index_reuse_and_invalidation(self):
        self.assertIsNotNone(load_index(self.index.identity,Path(self.temp.name)))
        self.assertIsNone(load_index({**self.index.identity,'source_sha256':'b'*64},Path(self.temp.name)))
        self.assertEqual(signature(self.frame),signature(self.frame))
        self.assertEqual(self.query(self.frame)['provenance'],self.query(self.frame)['provenance'])
        self.assertEqual(self.query(self.frame)['event_id'],self.query(self.frame)['event_id'])

    def test_labels_are_excluded_from_query_classifier(self):
        import inspect
        from ideogen_pipeline.visual_provenance import regional
        self.assertNotIn('ground_truth',inspect.getsource(regional))

    def test_matched_source_camera_change_remains_source(self):
        result=self.query(image(8))
        self.assertEqual(result['provenance']['classification'],'EXACT_SOURCE')
        self.assertEqual(result['candidate_source']['source_timestamp_ms'],1500)

    def test_temporal_prior_is_not_visual_proof(self):
        anchors=[{'decision':'KEEP','final_start_ms':100,'final_end_ms':1100,'source_start_ms':5000,'source_end_ms':6000}]
        self.assertEqual(source_time_prior(600,anchors),5500);self.assertIsNone(source_time_prior(2000,anchors))
        event=classify(self.frame,self.index,edited_media_id='edit',timestamp_ms=1000,region_name='canvas',bbox=[0,0,1,1],expected_source_ms=1000,method='prior_only')
        self.assertEqual(event['provenance']['classification'],'UNKNOWN')

    def test_shared_low_information_visual_rejected(self):
        self.assertEqual(self.query(np.zeros_like(self.frame))['provenance']['classification'],'UNKNOWN')

    def test_schema_rejects_confident_insertion_without_evidence(self):
        event=self.query(self.frame);event['provenance']['classification']='INSERTED_VISUAL'
        with self.assertRaises(ValueError):validate_event(event)


class SavedE2BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import json
        cls.root=Path(__file__).resolve().parents[2]/'artifacts/regional_visual_provenance_v1'
        if not (cls.root/'results.json').exists():raise unittest.SkipTest('Saved E2 benchmark is not available')
        cls.manifest=json.loads((cls.root/'benchmark_manifest.json').read_text());cls.results=json.loads((cls.root/'results.json').read_text())

    def test_all_frozen_queries_present_and_events_valid(self):
        ids={q['query_id'] for q in self.manifest['queries']};self.assertEqual(len(ids),40)
        for rows in self.results['events'].values():
            self.assertEqual({r['query_id'] for r in rows},ids)
            for row in rows:validate_event(row)

    def test_source_groups_are_not_split_across_e2_subsets(self):
        groups={}
        for r in self.manifest['references'].values():
            if r['source']:
                h=r['source']['sha256'];self.assertEqual(groups.setdefault(h,r['subset']),r['subset'])

    def test_unlabeled_examples_excluded_and_recall_not_fabricated(self):
        from ideogen_pipeline.visual_provenance.benchmark import evaluate
        metrics=evaluate(self.results['events']['C_prior_orb_ransac'],self.manifest['queries'])
        self.assertEqual(metrics['labeled_count'],5);self.assertEqual(metrics['unlabeled_count'],35)
        self.assertIsNone(metrics['source_attribution_recall']);self.assertIsNone(metrics['false_source_attribution_rate']['value'])
        self.assertIsNone(metrics['timestamp_error_ms']);self.assertIsNone(metrics['independently_labeled_panel_accuracy'])

    def test_e1_manifest_records_actual_benchmark_and_explicit_skips(self):
        import json
        from ideogen_pipeline.run_evidence_manifest import validate_manifest
        ref=json.loads((self.root/'run_manifest_ref.json').read_text());m=json.loads(Path(ref['path']).read_text());validate_manifest(m)
        stages={s['stage_id']:s for s in m['stage_records']}
        self.assertEqual(stages['D_sscd']['status'],'NOT_RUN')
        self.assertEqual(stages['query_frame_sampling']['status'],'EXECUTED')
        self.assertTrue(any(e['relation_type']=='PRODUCED' for e in m['lineage_edges']))
        self.assertTrue(all(s['runtime_ms'] is None for s in stages.values() if s['status']=='NOT_RUN'))


if __name__=='__main__':unittest.main()
