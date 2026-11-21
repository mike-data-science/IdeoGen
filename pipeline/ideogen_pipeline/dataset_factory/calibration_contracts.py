"""Append-only calibration records; predictions remain immutable CAS objects."""
from dataclasses import dataclass, asdict
from datetime import datetime
from .contracts import ArtifactRef, _id, _confidence

MODALITIES=('Motion','B-roll','Caption/Text','Music','SFX','Layout','Source/Edit operations','Editorial beats')
VERDICTS={'CORRECT','INCORRECT','PARTIAL','UNVERIFIABLE'}
CAUSES={'scene-boundary confusion','camera motion vs editorial motion','OCR duplication','caption/headline confusion',
        'visual mismatch mistaken for B-roll','audio transient misclassified','music/speech overlap',
        'layout false positive','source alignment uncertainty','other'}

class Record:
    def to_dict(self):return asdict(self)
    @classmethod
    def from_dict(cls,value):return cls(**value)

@dataclass
class CalibrationBaseline(Record):
    baseline_id:str
    reference_id:str
    population:str
    title:str
    duration_ms:int
    artifacts:dict
    media:dict
    collection_id:str|None=None
    item_id:str|None=None
    schema_version:str='multimodal_review_baseline_v1'
    def __post_init__(self):
        for key in ('baseline_id','reference_id','population'):_id(getattr(self,key),key)
        if self.duration_ms<=0:raise ValueError('Positive reference duration required')
        for ref in [*self.artifacts.values(),self.media]:ArtifactRef.from_dict(ref)
        if not {'dna','timeline','operations','result'}<=self.artifacts.keys():raise ValueError('Missing frozen prediction artifact')

@dataclass
class MultimodalObservationReviewV1(Record):
    review_id:str
    baseline_id:str
    observation_id:str
    reference_id:str
    modality:str
    prediction:dict
    prediction_sha256:str
    prediction_confidence:float|None
    human_verdict:str
    reviewer:str
    reviewed_at:str
    corrected_label:str|None=None
    corrected_start_ms:int|None=None
    corrected_end_ms:int|None=None
    notes:str=''
    false_positive_cause:str|None=None
    schema_version:str='multimodal_observation_review_v1'
    def __post_init__(self):
        for key in ('review_id','baseline_id','observation_id','reference_id','reviewer'):_id(getattr(self,key),key)
        if self.modality not in MODALITIES or self.human_verdict not in VERDICTS:raise ValueError('Unknown review classification')
        if self.false_positive_cause is not None and self.false_positive_cause not in CAUSES:raise ValueError('Unknown false-positive cause')
        if self.human_verdict in {'CORRECT','UNVERIFIABLE'} and any(v is not None for v in (self.corrected_label,self.corrected_start_ms,self.corrected_end_ms)):raise ValueError('Corrections require Wrong or Partial judgment')
        _confidence(self.prediction_confidence)
        if len(self.prediction_sha256)!=64:raise ValueError('Prediction hash required')
        if datetime.fromisoformat(self.reviewed_at).tzinfo is None:raise ValueError('Timezone required')

@dataclass
class EditingProfileRecord(Record):
    profile_id:str
    population:str
    artifact:dict
    review_ids:list[str]
    baseline_ids:list[str]
    schema_version:str='editing_profile_record_v1'
    def __post_init__(self):
        _id(self.profile_id,'profile_id');_id(self.population,'population');ArtifactRef.from_dict(self.artifact)


@dataclass
class LearnedStyleRecord(Record):
    template_id:str
    profile_id:str
    population:str
    cluster:str
    profile:dict
    template:dict
    baseline_ids:list[str]
    schema_version:str='learned_style_record_v1'
    def __post_init__(self):
        for key in ('template_id','profile_id','population'):_id(getattr(self,key),key)
        ArtifactRef.from_dict(self.profile);ArtifactRef.from_dict(self.template)


@dataclass
class LearnedStyleCatalogRecord(Record):
    catalog_id:str
    template_ids:list[str]
    schema_version:str='learned_style_catalog_v1'
    def __post_init__(self):
        _id(self.catalog_id,'catalog_id')
        for value in self.template_ids:_id(value,'template_id')
