"""Prepare once, then run the isolated SSCD representation comparison."""
import argparse
from ideogen_pipeline.visual_provenance.sscd_source_retrieval_v1 import prepare, run

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare',action='store_true')
    args=parser.parse_args()
    print(prepare() if args.prepare else run())
