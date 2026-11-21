"""Small typed Dataset Factory v1 contracts; unknown evidence stays None/empty."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
import re
from typing import Any

HASH = re.compile(r"^[0-9a-f]{64}$")
VERSION = "training_example_v1"
ORIGINS = {"human", "opus", "vizard", "submagic", "ideogen", "unknown"}
OPERATIONS = {"KEEP", "REMOVE", "COMPRESS", "MOVE_TO_HOOK", "TRIM_START", "TRIM_END", "REORDER", "UNKNOWN"}
GAPS = {"candidate_gap", "transcript_conflicted_gap", "verified_removed_gap", "unresolved_gap"}
PREFERENCES = {"A>B", "B>A", "tie", "reject_both"}
HUMAN_STATUSES = {"approved", "needs_fix", "rejected"}
HUMAN_OPERATIONS = {"delete_segment", "restore_segment", "trim_start", "trim_end", "move_to_hook",
                    "reorder", "change_caption_style", "move_caption", "add_broll", "remove_broll",
                    "change_crop", "add_zoom", "remove_zoom", "add_sfx", "remove_sfx", "change_ending"}
REASON_TAGS = {"stronger_hook", "weaker_hook", "clearer_opening", "misleading_hook", "less_setup",
               "too_much_setup", "missing_context", "better_context", "better_payoff", "weak_payoff",
               "better_ending", "abrupt_ending", "semantic_jump", "better_pacing", "too_slow",
               "over_cut", "under_cut", "natural_join", "bad_join", "better_framing",
               "subject_out_of_frame", "better_visual_rhythm", "unnecessary_zoom", "bad_visual_join",
               "accurate_captions", "caption_error", "better_caption_style", "distracting_captions",
               "natural_audio", "bad_audio_join"}
REVIEW_ISSUES = {"story", "opening", "semantic_join", "audio_join", "captions", "framing",
                 "visual_join", "ending", "other"}


def _id(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} is required")


def _range(value: list[float] | None, field_name: str) -> None:
    if value is None:
        return
    if (not isinstance(value, list) or len(value) != 2 or
            any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in value) or
            not 0 <= value[0] < value[1]):
        raise ValueError(f"invalid {field_name}")


def _confidence(value: float | None) -> None:
    if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or
                              not math.isfinite(value) or not 0 <= value <= 1):
        raise ValueError("confidence must be in [0,1] or null")


def _tags(values: list[str]) -> None:
    if any(value not in REASON_TAGS for value in values):
        raise ValueError("unknown human reason tag")


@dataclass
class ArtifactRef:
    uri: str
    sha256: str
    kind: str
    object_uri: str | None = None

    def __post_init__(self) -> None:
        _id(self.uri, "artifact uri")
        if not HASH.fullmatch(self.sha256):
            raise ValueError("artifact requires full sha256")
        if not self.uri.startswith("artifact:sha256:") or self.uri.rsplit(":", 1)[-1] != self.sha256:
            raise ValueError("artifact uri must identify sha256, independently of VM path")
        _id(self.kind, "artifact kind")

    @classmethod
    def from_dict(cls, value: dict) -> ArtifactRef:
        return cls(**value)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class SourceRecord:
    schema_version: str
    source_id: str
    media: ArtifactRef
    duration_s: float
    fps: float | None
    dimensions: list[int] | None
    language: str | None
    source_url: str | None
    artifact_refs: dict[str, ArtifactRef]
    created_at: str
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != "source_record_v1": raise ValueError("unknown source schema")
        _id(self.source_id, "source_id")
        if not isinstance(self.duration_s, (int, float)) or self.duration_s <= 0: raise ValueError("invalid source duration")
        if self.fps is not None and self.fps <= 0: raise ValueError("invalid fps")
        if self.dimensions is not None and (len(self.dimensions) != 2 or min(self.dimensions) <= 0):
            raise ValueError("invalid dimensions")

    @classmethod
    def from_dict(cls, value: dict) -> SourceRecord:
        data = dict(value); data["media"] = ArtifactRef.from_dict(data["media"])
        data["artifact_refs"] = {k: ArtifactRef.from_dict(v) for k, v in data["artifact_refs"].items()}
        return cls(**data)

    def to_dict(self) -> dict: return asdict(self)


@dataclass
class ShortRecord:
    schema_version: str
    short_id: str
    source_id: str | None
    media: ArtifactRef
    duration_s: float
    origin: str
    platform: str | None
    short_url: str | None
    uploaded_at: str | None
    source_match_confidence: float | None
    analysis_status: str
    created_at: str
    provenance: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != "short_record_v1": raise ValueError("unknown short schema")
        _id(self.short_id, "short_id")
        if self.source_id is not None: _id(self.source_id, "source_id")
        if self.origin not in ORIGINS: raise ValueError("unknown origin")
        if not isinstance(self.duration_s, (int, float)) or self.duration_s <= 0: raise ValueError("invalid short duration")
        _confidence(self.source_match_confidence)
        _id(self.analysis_status, "analysis status")

    @classmethod
    def from_dict(cls, value: dict) -> ShortRecord:
        data = dict(value); data["media"] = ArtifactRef.from_dict(data["media"])
        return cls(**data)

    def to_dict(self) -> dict: return asdict(self)


@dataclass
class AlignedSpan:
    source_s: list[float]
    output_s: list[float]
    decision: str
    confidence: float | None
    evidence_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        _range(self.source_s, "aligned source range"); _range(self.output_s, "aligned output range")
        if self.decision not in {"KEEP", "MOVE", "UNKNOWN"}: raise ValueError("invalid alignment decision")
        _confidence(self.confidence)


@dataclass
class GapEvidence:
    source_s: list[float]
    classification: str
    confidence: float | None
    evidence_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        _range(self.source_s, "gap source range")
        if self.classification not in GAPS: raise ValueError("invalid gap classification")
        _confidence(self.confidence)


@dataclass
class SourceAlignment:
    status: str = "unavailable"
    method: str | None = None
    aligned_spans: list[AlignedSpan] = field(default_factory=list)
    gaps: list[GapEvidence] = field(default_factory=list)
    source_coverage: float | None = None
    speech_match_confidence: float | None = None
    audio_match_confidence: float | None = None
    visual_match_confidence: float | None = None
    abstentions: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        for value in (self.source_coverage, self.speech_match_confidence, self.audio_match_confidence,
                      self.visual_match_confidence): _confidence(value)
        if self.status not in {"unavailable", "weak", "aligned", "known_generation"}:
            raise ValueError("invalid alignment status")


@dataclass
class EditOperation:
    operation: str
    source_s: list[float] | None
    output_s: list[float] | None
    confidence: float | None
    evidence_refs: list[str] = field(default_factory=list)
    semantic_role: str | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.operation not in OPERATIONS: raise ValueError("invalid edit operation")
        _range(self.source_s, "operation source range"); _range(self.output_s, "operation output range")
        _confidence(self.confidence)


@dataclass
class StoryDNA:
    source_story_id: str | None = None
    semantic_unit_ids: list[str] = field(default_factory=list)
    roles: dict[str, list[str]] = field(default_factory=dict)
    opening_type: str | None = None
    time_to_core_s: float | None = None
    time_to_payoff_s: float | None = None
    story_completeness: str = "unknown"
    context_compression: float | None = None
    ending_complete: bool | None = None
    hook_reordered: bool | None = None
    confidence: float | None = None
    evidence_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        for value in (self.time_to_core_s, self.time_to_payoff_s):
            if value is not None and value < 0: raise ValueError("negative story time")
        _confidence(self.context_compression); _confidence(self.confidence)


@dataclass
class TimedEvent:
    kind: str
    output_s: list[float] | None
    source_s: list[float] | None
    confidence: float | None
    evidence_refs: list[str] = field(default_factory=list)
    detail: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _id(self.kind, "event kind"); _range(self.output_s, "event output range")
        _range(self.source_s, "event source range"); _confidence(self.confidence)


@dataclass
class FramingSegment:
    output_s: list[float]
    source_s: list[float] | None
    crop_box: list[float]
    speaker_id: str | None
    subject_id: str | None
    confidence: float | None
    reason: str | None

    def __post_init__(self) -> None:
        _range(self.output_s, "framing output range"); _range(self.source_s, "framing source range")
        if (len(self.crop_box) != 4 or any(not isinstance(x, (int, float)) or not math.isfinite(x) for x in self.crop_box)
                or min(self.crop_box) < 0 or self.crop_box[2] <= 0 or self.crop_box[3] <= 0
                or self.crop_box[0] + self.crop_box[2] > 1.000001 or self.crop_box[1] + self.crop_box[3] > 1.000001):
            raise ValueError("invalid crop box")
        _confidence(self.confidence)


@dataclass
class VisualDNA:
    framing: list[FramingSegment] = field(default_factory=list)
    motion: list[TimedEvent] = field(default_factory=list)
    cuts: list[TimedEvent] = field(default_factory=list)
    graphics: list[TimedEvent] = field(default_factory=list)
    broll: list[TimedEvent] = field(default_factory=list)
    transitions: list[TimedEvent] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


@dataclass
class AudioDNA:
    speech: list[TimedEvent] = field(default_factory=list)
    pauses: list[TimedEvent] = field(default_factory=list)
    speaker_switches: list[TimedEvent] = field(default_factory=list)
    music: list[TimedEvent] = field(default_factory=list)
    sfx: list[TimedEvent] = field(default_factory=list)
    unknown: list[str] = field(default_factory=list)


@dataclass
class CaptionDNA:
    timing_ref: ArtifactRef | None = None
    words_per_phrase: int | None = None
    position: dict[str, float] | None = None
    alignment: str | None = None
    active_word_emphasis: bool | None = None
    base_color: str | None = None
    active_color: str | None = None
    background: str | None = None
    font_family: str | None = None
    font_class: str = "unknown"
    font_weight_class: str | None = None
    size: float | None = None
    casing: str | None = None
    stroke_width: float | None = None
    shadow: float | None = None
    animation_mode: str | None = None
    safe_face_overlap: bool | None = None
    evidence_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.words_per_phrase is not None and self.words_per_phrase <= 0: raise ValueError("invalid caption grouping")
        if self.font_class not in {"heavy_sans", "clean_sans", "serif", "display", "unknown"}:
            raise ValueError("invalid font class")
        if self.position is not None and any(not 0 <= v <= 1 for v in self.position.values()):
            raise ValueError("invalid caption position")


@dataclass
class MultimodalEvent:
    time_s: float
    semantic_role: str | None
    visual: list[str]
    caption: list[str]
    audio: list[str]
    confidence: dict[str, float | None]
    evidence_refs: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.time_s < 0 or not math.isfinite(self.time_s): raise ValueError("invalid event time")
        for value in self.confidence.values(): _confidence(value)


@dataclass
class HumanLabel:
    status: str
    reason_tags: list[str]
    issues: list[dict[str, Any]]
    evidence_ref: ArtifactRef | None
    created_at: str
    note: str | None = None

    def __post_init__(self) -> None:
        if self.status not in HUMAN_STATUSES: raise ValueError("invalid human status")
        _tags(self.reason_tags)
        if any(x.get("category") not in REVIEW_ISSUES for x in self.issues):
            raise ValueError("invalid review issue")
        for issue in self.issues:
            if issue.get("severity") not in {None, "minor", "major", "blocking"}:
                raise ValueError("invalid review severity")
            at = issue.get("timestamp_s")
            if at is not None and (not isinstance(at, (int, float)) or not math.isfinite(at) or at < 0):
                raise ValueError("invalid review timestamp")


@dataclass
class HumanLabelRecord:
    schema_version: str
    label_id: str
    short_id: str
    label: HumanLabel

    def __post_init__(self) -> None:
        if self.schema_version != "human_label_record_v1": raise ValueError("invalid label schema")
        _id(self.label_id, "label_id"); _id(self.short_id, "short_id")

    def to_dict(self) -> dict: return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> HumanLabelRecord:
        d = dict(value);label = dict(d["label"])
        if label.get("evidence_ref"): label["evidence_ref"] = ArtifactRef.from_dict(label["evidence_ref"])
        d["label"] = HumanLabel(**label)
        return cls(**d)


@dataclass
class TrainingExample:
    schema_version: str
    example_id: str
    source_id: str
    short_id: str
    story_id: str | None
    source_alignment: SourceAlignment
    story_dna: StoryDNA
    edit_dna: list[EditOperation]
    visual_dna: VisualDNA
    audio_dna: AudioDNA
    caption_dna: CaptionDNA
    multimodal_events: list[MultimodalEvent]
    performance_refs: list[str]
    human_labels: list[HumanLabel]
    provenance: dict[str, Any]
    confidence: dict[str, float | None]
    created_at: str

    def __post_init__(self) -> None:
        if self.schema_version != VERSION: raise ValueError("unknown example schema")
        for key in ("example_id", "source_id", "short_id"): _id(getattr(self, key), key)
        for value in self.confidence.values(): _confidence(value)

    def to_dict(self) -> dict: return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> TrainingExample:
        d = dict(value)
        a = dict(d["source_alignment"])
        a["aligned_spans"] = [AlignedSpan(**x) for x in a.get("aligned_spans", [])]
        a["gaps"] = [GapEvidence(**x) for x in a.get("gaps", [])]
        d["source_alignment"] = SourceAlignment(**a)
        d["story_dna"] = StoryDNA(**d["story_dna"])
        d["edit_dna"] = [EditOperation(**x) for x in d["edit_dna"]]
        v = dict(d["visual_dna"])
        v["framing"] = [FramingSegment(**x) for x in v.get("framing", [])]
        for key in ("motion", "cuts", "graphics", "broll", "transitions"):
            v[key] = [TimedEvent(**x) for x in v.get(key, [])]
        d["visual_dna"] = VisualDNA(**v)
        au = dict(d["audio_dna"])
        for key in ("speech", "pauses", "speaker_switches", "music", "sfx"):
            au[key] = [TimedEvent(**x) for x in au.get(key, [])]
        d["audio_dna"] = AudioDNA(**au)
        c = dict(d["caption_dna"])
        if c.get("timing_ref"): c["timing_ref"] = ArtifactRef.from_dict(c["timing_ref"])
        d["caption_dna"] = CaptionDNA(**c)
        d["multimodal_events"] = [MultimodalEvent(**x) for x in d["multimodal_events"]]
        labels = []
        for raw in d["human_labels"]:
            item = dict(raw)
            if item.get("evidence_ref"): item["evidence_ref"] = ArtifactRef.from_dict(item["evidence_ref"])
            labels.append(HumanLabel(**item))
        d["human_labels"] = labels
        return cls(**d)


@dataclass
class Preference:
    schema_version: str
    preference_id: str
    short_a_id: str
    short_b_id: str
    outcome: str
    reason_tags: list[str]
    evidence_refs: list[str]
    created_at: str
    provenance: dict[str, Any]

    def __post_init__(self) -> None:
        if self.schema_version != "preference_v1" or self.outcome not in PREFERENCES:
            raise ValueError("invalid preference")
        if self.short_a_id == self.short_b_id: raise ValueError("preference requires different shorts")
        for key in ("preference_id", "short_a_id", "short_b_id"): _id(getattr(self, key), key)
        _tags(self.reason_tags)

    def to_dict(self) -> dict: return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> Preference: return cls(**value)


@dataclass
class HumanOperation:
    operation: str
    source_s: list[float] | None
    output_s: list[float] | None
    before: dict[str, Any]
    after: dict[str, Any]
    reason_tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.operation not in HUMAN_OPERATIONS: raise ValueError("invalid human operation")
        _range(self.source_s, "human operation source range")
        _range(self.output_s, "human operation output range")
        _tags(self.reason_tags)


@dataclass
class HumanEditLog:
    schema_version: str
    edit_log_id: str
    short_id: str
    ai_plan: ArtifactRef
    operations: list[HumanOperation]
    final_plan: ArtifactRef
    created_at: str
    provenance: dict[str, Any]

    def __post_init__(self) -> None:
        if self.schema_version != "human_edit_log_v1": raise ValueError("invalid human edit schema")
        _id(self.edit_log_id, "edit_log_id"); _id(self.short_id, "short_id")

    def to_dict(self) -> dict: return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> HumanEditLog:
        d = dict(value);d["ai_plan"] = ArtifactRef.from_dict(d["ai_plan"])
        d["final_plan"] = ArtifactRef.from_dict(d["final_plan"])
        d["operations"] = [HumanOperation(**x) for x in d["operations"]]
        return cls(**d)


@dataclass
class PerformanceRecord:
    schema_version: str
    performance_id: str
    short_id: str
    platform: str
    collected_at: str
    uploaded_at: str | None
    upload_age_s: float | None
    views: int | None
    likes: int | None
    comments: int | None
    shares: int | None
    saves: int | None
    followers_at_post: int | None
    avg_watch_time_s: float | None
    completion_rate: float | None
    retention_ref: ArtifactRef | None
    provenance: dict[str, Any]

    def __post_init__(self) -> None:
        if self.schema_version != "performance_record_v1": raise ValueError("invalid performance schema")
        _id(self.performance_id, "performance_id"); _id(self.short_id, "short_id")
        for key in ("views", "likes", "comments", "shares", "saves", "followers_at_post"):
            value = getattr(self, key)
            if value is not None and (type(value) is not int or value < 0): raise ValueError(f"invalid {key}")
        if self.upload_age_s is not None and self.upload_age_s < 0: raise ValueError("negative upload age")
        if self.avg_watch_time_s is not None and self.avg_watch_time_s < 0: raise ValueError("negative watch time")
        _confidence(self.completion_rate)

    def to_dict(self) -> dict: return asdict(self)

    @classmethod
    def from_dict(cls, value: dict) -> PerformanceRecord:
        d = dict(value)
        if d.get("retention_ref"): d["retention_ref"] = ArtifactRef.from_dict(d["retention_ref"])
        return cls(**d)


REPAIR_DIMENSIONS = {'story', 'hook', 'setup', 'ending', 'pacing', 'cut', 'join', 'framing',
                     'caption_text', 'caption_style', 'audio', 'visual', 'other'}
REPAIR_STATUSES = {'requested', 'fulfilled', 'cancelled'}


@dataclass
class RepairChange:
    dimension: str
    note: str | None = None

    def __post_init__(self):
        if self.dimension not in REPAIR_DIMENSIONS:
            raise ValueError('unsupported repair dimension')
        if self.note is not None and not isinstance(self.note, str):
            raise ValueError('repair change note must be text')


@dataclass
class RepairRequest:
    schema_version: str
    repair_record_id: str
    repair_request_id: str
    revision: int
    previous_record_id: str | None
    source_identity: str
    source_id: str
    parent_short_id: str
    triggering_review_id: str
    created_at: str
    status: str
    requested_changes: list[RepairChange]
    reason_tags: list[str]
    note: str | None
    evidence_refs: list[ArtifactRef]
    provenance: dict[str, Any]
    successor_short_id: str | None = None
    lineage_root_short_id: str | None = None
    lineage_depth: int | None = None
    edit_log_id: str | None = None

    def __post_init__(self):
        if self.schema_version != 'repair_request_v1' or self.status not in REPAIR_STATUSES:
            raise ValueError('invalid repair schema or status')
        for name in ('repair_record_id', 'repair_request_id', 'source_identity', 'source_id',
                     'parent_short_id', 'triggering_review_id', 'created_at'):
            _id(getattr(self, name), name)
        if type(self.revision) is not int or self.revision < 0:
            raise ValueError('invalid repair revision')
        if self.revision == 0:
            if self.previous_record_id is not None or self.status != 'requested':
                raise ValueError('initial repair revision must be requested')
        else:
            _id(self.previous_record_id, 'previous_record_id')
        if not isinstance(self.requested_changes, list) or not self.requested_changes or any(not isinstance(change, RepairChange) for change in self.requested_changes):
            raise ValueError('structured requested changes are required')
        if len({change.dimension for change in self.requested_changes}) != len(self.requested_changes):
            raise ValueError('duplicate repair dimension')
        if self.note is not None and not isinstance(self.note, str):
            raise ValueError('repair note must be text')
        if any(change.dimension == 'other' and not (change.note or self.note or '').strip() for change in self.requested_changes):
            raise ValueError('other repair dimension requires a note')
        if not isinstance(self.provenance, dict) or not isinstance(self.reason_tags, list) or any(not isinstance(tag, str) for tag in self.reason_tags):
            raise ValueError('repair provenance and reason tags must be structured')
        _tags(self.reason_tags)
        if self.status == 'fulfilled':
            _id(self.successor_short_id, 'successor_short_id')
            _id(self.lineage_root_short_id, 'lineage_root_short_id')
            if self.successor_short_id == self.parent_short_id:
                raise ValueError('self-successor is not permitted')
            if type(self.lineage_depth) is not int or self.lineage_depth < 1:
                raise ValueError('invalid lineage depth')
        elif any(value is not None for value in (self.successor_short_id, self.lineage_root_short_id, self.lineage_depth, self.edit_log_id)):
            raise ValueError('unfulfilled requests cannot claim a successor')
        if self.edit_log_id is not None:
            _id(self.edit_log_id, 'edit_log_id')
        if not isinstance(self.evidence_refs, list) or any(not isinstance(ref, ArtifactRef) for ref in self.evidence_refs):
            raise ValueError('repair evidence must use ArtifactRef')

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, value):
        data = dict(value)
        data['requested_changes'] = [RepairChange(**change) for change in data['requested_changes']]
        data['evidence_refs'] = [ArtifactRef.from_dict(ref) for ref in data['evidence_refs']]
        return cls(**data)
