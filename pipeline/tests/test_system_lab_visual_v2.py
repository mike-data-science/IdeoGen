import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('lab_visual_builder',ROOT/'scripts/build_system_lab_visual_v2.py')
builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)


class SystemLabVisualTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.catalog,cls.runs=builder.build()

    def test_real_reference_source_and_create_selection(self):
        self.assertTrue(self.catalog['read_only'])
        self.assertEqual({r['kind'] for r in self.runs},{'REFERENCE','SOURCE','CREATE'})
        self.assertTrue({'DoubleCoverage','Anton','Boxer','Lacy','CREATE'}<={p['id'] for p in self.catalog['projects']})
        self.assertEqual(len({r['id'] for r in self.runs}),len(self.runs))
        self.assertTrue(any('Bobby Green' in r['title'] for r in self.runs))

    def test_real_motion_ocr_rms_and_source_alignment(self):
        r=next(r for r in self.runs if 'Bobby Green' in r['title'])
        self.assertTrue(r['transforms']);self.assertTrue(r['ocr']);self.assertTrue(r['waveform'])
        self.assertTrue(r['source']['media_hash']);self.assertTrue(r['tracks']['source'])
        self.assertIn(r['match']['verdict'],['EXACT_SOURCE','PROBABLE_SOURCE'])
        self.assertTrue(any('scale' in t['metrics'] for t in r['transforms']))
        for t in r['transforms']:
            if not t['metrics']:self.assertIsNone(t['metrics'].get('scale'))
        for t in r['ocr']:self.assertIn('bbox',t)

    def test_frozen_prediction_lineage_is_preserved(self):
        baseline={r['reference_id']:r for r in builder.rows(builder.REG/'calibration_baselines_v1.jsonl')}
        for r in self.runs:
            if r['kind']!='REFERENCE':continue
            self.assertEqual(r['artifact_refs']['result'],baseline[r['id']]['artifacts']['result']['sha256'])
            self.assertIn('Frozen',r['run_label']);self.assertIn('canonical_v1_1',r['artifact_refs'])

    def test_caption_bridges_are_not_duplicated_as_unknown_gaps(self):
        for run in self.runs:
            if run['kind']!='REFERENCE':continue
            timeline=builder.read(ROOT/f"artifacts/human_validation_calibration_v1/{run['id']}.timeline_v1_1.json")
            bridges={(s['start_ms'],s['end_ms']) for t in timeline.get('caption_tracks',[]) for s in t.get('supported_intervals',[])}
            for row in run['tracks']['text']:
                if (row['start_ms'],row['end_ms']) in bridges:self.assertNotEqual(row.get('coverage_state'),'UNKNOWN')

    def test_catalog_is_light_and_detail_is_separate(self):
        self.assertLess(len(json.dumps(self.catalog)),40000)
        for r in self.catalog['runs']:
            self.assertNotIn('speech',r);self.assertNotIn('transforms',r)
        self.assertTrue(all(len(r['waveform'])<=900 for r in self.runs))

    def test_read_only_database_and_no_review_writes(self):
        canary=builder.REG/'multimodal_observation_reviews_v1.jsonl'
        before=hashlib.sha256(canary.read_bytes()).hexdigest()
        original=builder.sqlite3.connect
        calls=[]
        def checked(path,**kwargs):
            calls.append(path);self.assertIn('?mode=ro',path);self.assertTrue(kwargs['uri']);return original(path,**kwargs)
        with patch.object(builder.sqlite3,'connect',side_effect=checked):builder.build()
        self.assertTrue(calls)
        self.assertEqual(before,hashlib.sha256(canary.read_bytes()).hexdigest())

    def test_hash_mismatch_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            reg=Path(directory);sha='a'*64;p=reg/'objects'/sha[:2]/sha;p.parent.mkdir(parents=True);p.write_text('{"fake":"artifact"}')
            self.assertEqual(builder.cas(sha,reg),{})
        self.assertEqual(builder.cas('../../etc/passwd'),{})

    def test_no_models_or_pipeline_execution_imports(self):
        tree=ast.parse((ROOT/'scripts/build_system_lab_visual_v2.py').read_text())
        imports=[n.module or '' for n in ast.walk(tree) if isinstance(n,ast.ImportFrom)]+[a.name for n in ast.walk(tree) if isinstance(n,ast.Import) for a in n.names]
        self.assertFalse(any(n.startswith(('ideogen_pipeline','torch','cv2','whisper','transformers')) for n in imports))

    def test_unknown_data_is_not_invented(self):
        self.assertIsNone(builder.normalize_source({'source_id':'missing','artifact_refs':{}},[]))
        for r in self.runs:
            self.assertNotIn('visual_similarity',r['match'])
            self.assertIn(r['runtime_ms'] is None or r['runtime_ms']>=0,[True])


if __name__=='__main__':unittest.main()
