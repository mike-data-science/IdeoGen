"""Join frozen truth only after both SSCD prediction modes are sealed."""
from pathlib import Path
from ideogen_pipeline.visual_provenance.sscd_source_retrieval_evaluation_v1 import evaluate
from ideogen_pipeline.visual_provenance.sscd_source_retrieval_v1 import OUT, ROOT, read, now, write_new, verify_seal, seal_value
from ideogen_pipeline.visual_provenance.retrieval_benchmark_v1 import sha

if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare',action='store_true',help='Pin evaluator before truth access; no evaluation')
    args=parser.parse_args()
    if args.prepare:
        code=ROOT/'pipeline/ideogen_pipeline/visual_provenance/sscd_source_retrieval_evaluation_v1.py'
        path=OUT/'evaluation_protocol.json'
        if path.exists():
            value=verify_seal(read(path))
            if value['evaluator_sha256']!=sha(code):raise ValueError('Preregistered evaluator changed')
        else:
            value=seal_value({'evaluator_sha256':sha(code),'created_at':now(),
                'score_rows_reused_unchanged':sha(ROOT/'pipeline/ideogen_pipeline/visual_provenance/orb_source_retrieval_evaluation_v1.py'),
                'paired_outcomes':'Top1 success categories, lower-rank improvements separate. ORACLE union not deployable.',
                'truth_join':'Only after both prediction seals verify','no_threshold_tuning':True,'wrong_time_diagnostic_ms':15000})
            write_new(path,value)
        print(json.dumps(value,indent=2))
    else:
        results=evaluate()
        # The 18 non-positive targets stay visible without inventing a correct source rank.
        from ideogen_pipeline.visual_provenance.retrieval_truth_bridge_v1 import load
        from ideogen_pipeline.visual_provenance.sscd_source_retrieval_v1 import MODES, ORB
        truth={t['query_id']:t for t in load()['records']}
        queries={q['query_id']:q for q in read(OUT/'query_manifest.json')['queries']}
        comparison=read(OUT/'orb_vs_sscd.json')['modes'];rows=[]
        for mode in MODES:
            sscd={r['query_id']:r for r in read(OUT/('predictions_'+mode.lower()+'.json'))['rows']}
            orb={r['query_id']:r for r in read(ORB/('predictions_'+mode.lower()+'.json'))['rows']}
            pairs={r['query_id']:r for r in comparison[mode]['rows']}
            for qid,t in truth.items():
                pair=pairs.get(qid)
                rows.append({'query_id':qid,'mode':mode,'split':t['split'],'region_relation':t['region_relation'],
                    'query_region':queries[qid]['query_region'],'title':queries[qid]['title'],'query_timestamp_ms':queries[qid]['query_timestamp_ms'],
                    'video_metric_eligible':t['eligible_metrics']['source_video_recall'],
                    'orb_correct_source_rank':pair['orb_rank'] if pair else None,
                    'sscd_correct_source_rank':pair['sscd_rank'] if pair else None,
                    'outcome':pair['outcome'] if pair else 'NO_POSITIVE_SOURCE_TRUTH',
                    'orb_top_candidate':orb[qid]['ranked_sources'][0] if orb[qid]['ranked_sources'] else None,
                    'sscd_top_candidate':sscd[qid]['ranked_sources'][0] if sscd[qid]['ranked_sources'] else None})
        write_new(OUT/'per_query_results.json',{'query_count':80,'rows':rows,'truth_joined_after_seal':True,
            'negative_rule':'Inserted/unknown queries have no invented correct source rank. Other-source insertion origin remains UNKNOWN.'})
        print(json.dumps(results,indent=2))
