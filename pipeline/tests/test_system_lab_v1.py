"""System Lab reads repository summaries without importing or executing pipeline stages."""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('system_lab_builder',ROOT/'scripts/build_system_lab_v1.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_stage_registration_extracted_without_experiment_archives():
    from ideogen_pipeline.stages import build_clipping_stages, build_research_stages

    assert module.stages(ROOT, '_stages') == [type(stage).__name__ for stage in build_clipping_stages()]
    assert module.stages(ROOT, '_research_stages') == [type(stage).__name__ for stage in build_research_stages()]


class SystemLabTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry=module.build()

    def test_deterministic_generated_snapshot(self):
        self.assertEqual(self.registry,module.build())
        self.assertFalse(any(e['id'].startswith('system_lab') for e in self.registry['experiments']))
        self.assertEqual(self.registry,json.loads((ROOT/'app/src/generated/systemLabRegistry.json').read_text()))

    def test_pinned_implementations_and_contracts(self):
        for node in self.registry['nodes']:
            self.assertTrue(node['compatible_input_contract'])
            self.assertTrue(node['compatible_output_contract'])
            for proof in node['implementation_files']:
                self.assertEqual(proof['sha256'],hashlib.sha256((ROOT/proof['path']).read_bytes()).hexdigest())

    def test_graph_pipeline_and_feature_links(self):
        ids={n['id'] for n in self.registry['nodes']}
        for edge in self.registry['edges']:
            self.assertIn(edge['source'],ids)
            self.assertIn(edge['target'],ids)
        for pipeline in self.registry['pipelines']:
            self.assertEqual(len(pipeline['nodes']),len(pipeline['steps']))
            self.assertTrue(set(pipeline['nodes'])<=ids)
        for feature in self.registry['features']:
            self.assertIn(feature['produced_by'],ids)
            self.assertTrue(set(feature['used_by'])<=ids)

    def test_failed_provenance_not_production(self):
        node=next(n for n in self.registry['nodes'] if n['id']=='identity')
        self.assertFalse(node['production'])
        self.assertEqual(node['status'],'FAILED')
        experiment=next(e for e in self.registry['experiments'] if e['id']=='regional_source_provenance_v1')
        self.assertEqual(experiment['status'],'FAILED')
        self.assertIn({'label':'Held-out agreement','value':'0/19'},experiment['metrics'])
        self.assertNotIn('editing-dna',{n['id'] for n in self.registry['nodes']})
        self.assertEqual(self.registry['evolution'][0]['status'],'PLANNED')

    def test_research_not_misrepresented_as_production(self):
        for tech in self.registry['technologies']:
            if 'recommendation' in tech:self.assertIn(tech['status'],['RESEARCH','REJECTED'])
        self.assertEqual(next(t for t in self.registry['technologies'] if t['id']=='remotion')['status'],'RESEARCH')

    def test_glossary_and_illustration_labels(self):
        self.assertTrue({'provenance','canonical','embedding','orb','ransac','holdout','precision','recall','source-native','inserted-visual','editing-dna','faiss'}<={g['id'] for g in self.registry['glossary']})
        for feature in self.registry['features']:self.assertIn('not live telemetry',feature['example_kind'])

    def test_build_does_not_write_dataset_or_analysis(self):
        paths=list((ROOT/'data/dataset_registry').rglob('*reviews*.jsonl'))+list((ROOT/'data/dataset_registry').rglob('*collections*.jsonl'))
        self.assertTrue(paths, 'Canonical review canaries must exist')
        before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
        module.build()
        self.assertEqual(before,{p:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
        self.assertNotIn('ideogen_pipeline.',(ROOT/'scripts/build_system_lab_v1.py').read_text().split('ROOT =')[0])

    def test_invalid_evidence_rejected(self):
        for path in ['not-a-real-file.json','../outside-source.py']:
            with self.assertRaises(ValueError):module.evidence(ROOT,path)

    def test_registry_does_not_depend_on_git_head_or_incidental_artifact_folders(self):
        with patch('subprocess.check_output', side_effect=AssertionError('HEAD must not be an input')), patch.object(Path,'iterdir',side_effect=AssertionError('No unregistered artifact discovery')):
            self.assertEqual(module.build(), self.registry)
        self.assertIsNone(self.registry['source_git_head'])
        content={k:v for k,v in self.registry.items() if k!='source_content_sha256'}
        self.assertEqual(self.registry['source_content_sha256'],hashlib.sha256(json.dumps(content,sort_keys=True,ensure_ascii=False).encode()).hexdigest())

    def test_sscd_candidate_is_not_tested_and_has_no_fabricated_metrics(self):
        candidate=next(e for e in self.registry['experiments'] if e['id']=='sscd_retrieval_candidate_v1')
        self.assertEqual(candidate['status'],'NOT_TESTED')
        self.assertTrue(all(v is None for v in candidate['measurements'].values()))
        baseline=next(e for e in self.registry['experiments'] if e['id']=='regional_visual_provenance_v1')
        saved=json.loads((ROOT/'artifacts/regional_visual_provenance_v1/runtime.json').read_text())
        self.assertEqual(baseline['measurements']['Runtime ms/query'],saved['methods']['C_prior_orb_ransac']['mean_query_ms'])
        self.assertIsNone(baseline['measurements']['Verified precision'])


if __name__=='__main__':unittest.main()
