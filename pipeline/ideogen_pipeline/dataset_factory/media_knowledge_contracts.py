"""Portable pointers to versioned fingerprint/fusion knowledge, not source identities."""
from dataclasses import dataclass,asdict
from .contracts import ArtifactRef,_id

@dataclass
class MediaKnowledgeRecord:
    record_id:str
    media_hash:str
    kind:str
    version:str
    artifact:dict
    input_sha256:str
    schema_version:str='media_knowledge_record_v1'
    def __post_init__(self):
        _id(self.record_id,'record_id')
        if len(self.media_hash)!=64 or any(c not in '0123456789abcdef' for c in self.media_hash):raise ValueError('Media SHA-256 required')
        if self.kind not in {'fingerprint','temporal_fusion','known_visual_asset'}:raise ValueError('Unknown knowledge type')
        ArtifactRef.from_dict(self.artifact)
    def to_dict(self):return asdict(self)
    @classmethod
    def from_dict(cls,value):return cls(**value)
