"""Prepare once, then execute the isolated bounded temporal localization experiment."""
import argparse
from pathlib import Path
import sys
import os


def install_candidate_read_guard():
    root=Path(__file__).resolve().parents[1]
    private=root/'data/experiments/visual_retrieval_truth_v1'
    human=root/'artifacts/regional_visual_provenance_v2'
    ledgers=[root/'data/experiments/regional_visual_ground_truth_v1/reviews.jsonl',root/'data/human_reviews/graphic_boundary_truth_v1']
    sscd=root/'artifacts/sscd_source_retrieval_baseline_v1'
    def guard(event,args):
        if event!='open' or not isinstance(args[0],(str,bytes,Path)):return
        p=Path(os.fsdecode(args[0])).resolve()
        if p.is_relative_to(private) or p.is_relative_to(human) or any(p==l or p.is_relative_to(l) for l in ledgers):
            raise PermissionError('Candidate worker cannot open human truth: '+str(p))
        if p.parent==sscd and (p.name.startswith(('metrics_','negative_','failure_','point_','orb_vs_','disagreement_','per_query_','case_inspection','sealed_evaluation'))):
            raise PermissionError('Candidate worker cannot open evaluated answers: '+str(p))
    sys.addaudithook(guard)

if __name__=='__main__':
    install_candidate_read_guard()
    from ideogen_pipeline.visual_provenance.bounded_temporal_localization_v1 import prepare,run
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args();print(prepare() if args.prepare else run())
