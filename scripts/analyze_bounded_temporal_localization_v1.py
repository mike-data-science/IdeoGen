"""Evaluate only after every bounded-localization variant has been sealed."""
import json
from ideogen_pipeline.visual_provenance.bounded_temporal_evaluation_v1 import evaluate

if __name__=='__main__':print(json.dumps(evaluate(),indent=2))
