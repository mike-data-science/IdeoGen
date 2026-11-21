"""Read existing evidence into dataset records without rerunning analysis."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from .contracts import (AlignedSpan, ArtifactRef, AudioDNA, CaptionDNA, EditOperation,
                        FramingSegment, GapEvidence, HumanLabel, HumanLabelRecord,
                        MultimodalEvent, ShortRecord, SourceAlignment, SourceRecord,
                        StoryDNA, TimedEvent, TrainingExample, VisualDNA, VERSION as EXAMPLE_VERSION)
from .registry import DatasetRegistry, artifact_ref

VERSION = "dataset_factory_importer_v1"


def _load(path: Path) -> dict:
    return json.loads(path.read_text())


def _ref(path: Path, kind: str) -> ArtifactRef:
    if not path.is_file(): raise FileNotFoundError(path)
    return artifact_ref(path, kind)


def _ms_range(item: dict, first: str, last: str) -> list[float]:
    return [round(item[first] / 1000, 6), round(item[last] / 1000, 6)]


def reverse_edit_to_alignment(document: dict, validated_gaps: dict | None = None,
                              *, source_duration_s: float | None = None) -> SourceAlignment:
    """Raw candidate removals stay candidates until a matching validation says otherwise."""
    if document.get("schema_version") != "reverse_edit_analysis_v1":
        raise ValueError("unsupported Reverse Edit artifact")
    if validated_gaps is not None and (validated_gaps.get("schema_version") != "reverse_edit_validated_gaps_v1"
                                       or validated_gaps.get("analysis_id") != document.get("analysis_id")):
        raise ValueError("gap validation does not match Reverse Edit analysis")
    rows = [AlignedSpan(_ms_range(x, "source_start_ms", "source_end_ms"),
                        _ms_range(x, "final_start_ms", "final_end_ms"), x["decision"],
                        x.get("confidence"), [x["id"]] if x.get("id") else [])
            for x in document.get("alignment", []) if x.get("source_start_ms") is not None
            and x.get("source_end_ms") is not None]
    validated = {x.get("candidate_gap_id"): x for x in (validated_gaps or {}).get("validated_gaps", [])}
    gaps = []
    for candidate in document.get("removed_ranges", []):
        item = validated.get(candidate.get("id"))
        classification = item.get("status", "candidate_gap") if item else "candidate_gap"
        gaps.append(GapEvidence(_ms_range(candidate, "source_start_ms", "source_end_ms"),
                                classification, (item or candidate).get("confidence"),
                                [candidate["id"]] if candidate.get("id") else []))
    trusted = [x for x in rows if x.decision != "UNKNOWN"]
    covered = sum(x.source_s[1] - x.source_s[0] for x in trusted) / source_duration_s if source_duration_s else None
    unknown_count = sum(x.get("decision") == "UNKNOWN" for x in document.get("alignment", []))
    return SourceAlignment(status="aligned" if trusted else "weak" if rows else "unavailable",
                           method="reverse_edit", aligned_spans=rows, gaps=gaps,
                           source_coverage=min(1.0, covered) if covered is not None else None,
                           speech_match_confidence=None, audio_match_confidence=None,
                           visual_match_confidence=None,
                           abstentions=(["unvalidated_candidate_gaps"] if validated_gaps is None and gaps else [])
                           + ([f"{unknown_count}_unresolved_final_spans"] if unknown_count else []))


def timeline_to_alignment(timeline: dict) -> SourceAlignment:
    """Generation provenance is an exact mapping, distinct from Reverse Edit inference."""
    if timeline.get("schema_version") != "1.0": raise ValueError("unsupported EditTimeline")
    spans = timeline["edit_decisions"]["retained_ranges_ms"]
    cursor = 0.0; mapped = []
    for start, end in spans:
        length = (end - start) / 1000
        mapped.append(AlignedSpan([start / 1000, end / 1000], [round(cursor, 6), round(cursor + length, 6)],
                                  "KEEP", 1.0, ["edit_timeline.retained_ranges_ms"]))
        cursor += length
    # Do not relabel executable cuts as transcript-verified Reverse Edit gaps.
    window = (spans[-1][1] - spans[0][0]) / 1000
    return SourceAlignment(status="known_generation", method="edit_timeline_source_mapping",
                           aligned_spans=mapped, source_coverage=min(1.0, cursor / window) if window else None,
                           abstentions=["independent_reverse_edit_not_run"])


def timeline_to_edit_dna(timeline: dict) -> list[EditOperation]:
    alignment = timeline_to_alignment(timeline)
    ops = [EditOperation("KEEP", x.source_s, x.output_s, 1.0,
                         ["edit_timeline.retained_ranges_ms"], reason="executed_source_mapping")
           for x in alignment.aligned_spans]
    for item in timeline["edit_decisions"].get("removed_ranges", []):
        ops.append(EditOperation("REMOVE", [float(item["start"]), float(item["end"])], None, 1.0,
                                 ["edit_timeline.removed_ranges"],
                                 reason="known_generated_cut; not a transcript-verified Reverse Edit removal"))
    return ops


def framing_plan_to_visual_dna(plan: dict | None, timeline: dict) -> VisualDNA:
    visual = VisualDNA(unknown=["graphic_classification_unavailable", "broll_classification_unavailable"])
    camera = timeline["tracks"]["video"][0]["camera"]
    for item in camera.get("mapped_segments", []):
        if item.get("crop_box") is None: continue
        visual.framing.append(FramingSegment([item["output_start_s"], item["output_end_s"]],
                                             [item["source_start_s"], item["source_end_s"]],
                                             item["crop_box"], item.get("speaker_id"), item.get("subject_id"),
                                             {"high": .9, "medium": .7, "low": .4}.get(item.get("confidence")),
                                             item.get("reason")))
    for span in timeline_to_alignment(timeline).aligned_spans[:-1]:
        visual.cuts.append(TimedEvent("jump_cut", [span.output_s[1], span.output_s[1] + .001], None,
                                      1.0, ["edit_timeline.retained_ranges_ms"]))
    if plan and plan.get("schema_version") != "framing_plan_v1":
        raise ValueError("unsupported framing plan")
    return visual


def _map_source_event(timeline: dict, start_s: float, end_s: float) -> list[tuple[list[float], list[float]]]:
    result = []
    for span in timeline_to_alignment(timeline).aligned_spans:
        a, b = max(start_s, span.source_s[0]), min(end_s, span.source_s[1])
        if b > a:
            output_start = span.output_s[0] + a - span.source_s[0]
            result.append(([round(a, 6), round(b, 6)], [round(output_start, 6), round(output_start + b - a, 6)]))
    return result


def timeline_to_audio_dna(timeline: dict, source_audio_analysis: dict | None = None,
                          diarization: dict | None = None) -> AudioDNA:
    dna = AudioDNA(unknown=["join_naturalness_requires_listening"])
    if not source_audio_analysis:
        dna.unknown.append("source_audio_analysis_unavailable")
        return dna
    for item in source_audio_analysis.get("audio_segments", []):
        kind = item.get("type")
        if kind not in {"speech", "silence"}: continue
        for source_s, output_s in _map_source_event(timeline, item["start_ms"] / 1000, item["end_ms"] / 1000):
            target = dna.speech if kind == "speech" else dna.pauses
            target.append(TimedEvent("source_" + kind, output_s, source_s, item.get("confidence"), [item.get("id", "")]))
    for key, target, prefix in (("music_segments", dna.music, "source_music"),
                                ("sfx_events", dna.sfx, "source_sfx")):
        for item in source_audio_analysis.get(key, []):
            for source_s, output_s in _map_source_event(timeline, item["start_ms"] / 1000, item["end_ms"] / 1000):
                target.append(TimedEvent(prefix, output_s, source_s, item.get("confidence"),
                                         [item.get("id", "")], {"subtype":item.get("subtype") or item.get("presence")}))
    if diarization:
        turns = diarization.get("turns") or []
        for before, after in zip(turns, turns[1:]):
            if before.get("speaker") == after.get("speaker"): continue
            at = float(after.get("start", 0))
            for source_s, output_s in _map_source_event(timeline, at, at + .001):
                dna.speaker_switches.append(TimedEvent("speaker_switch", output_s, source_s, .7,
                                                       ["diarize.turns"], {"speaker_id":str(after["speaker"])}))
    return dna


def timeline_to_caption_dna(timeline: dict, timeline_ref: ArtifactRef) -> CaptionDNA:
    tracks = timeline.get("tracks", {}).get("captions") or []
    if not tracks: return CaptionDNA()
    style = tracks[0].get("style") or {}
    font = style.get("font")
    font_class = "heavy_sans" if font and ("Black" in font or "Anton" in font) else "unknown"
    return CaptionDNA(timing_ref=timeline_ref, words_per_phrase=style.get("words_per_phrase"),
                      position=style.get("position"), alignment=style.get("alignment"),
                      active_word_emphasis=style.get("display_mode") in {"karaoke", "one-word"},
                      base_color=style.get("base_color"), active_color=style.get("active_color"),
                      background=style.get("background"), font_family=font, font_class=font_class,
                      font_weight_class="heavy" if font_class == "heavy_sans" else None,
                      size=style.get("size"), casing="upper" if style.get("uppercase") else "source",
                      stroke_width=style.get("stroke_width"), shadow=style.get("shadow"),
                      animation_mode=style.get("display_mode"), safe_face_overlap=None,
                      evidence_refs=[timeline_ref.uri])


def review_packet_to_labels(packet: dict, decision: dict | None, *, decision_ref: ArtifactRef | None = None) -> list[HumanLabel]:
    if packet.get("review_status") not in {"pending_review", "approved", "needs_fix", "rejected"}:
        raise ValueError("unknown review packet status")
    if decision is None: return []  # A packet or factual QA note is not a human verdict.
    return [HumanLabel(status=decision["status"], reason_tags=[], issues=decision.get("issues", []),
                       evidence_ref=decision_ref, created_at=decision["created_at"],
                       note=decision.get("reviewer_notes"))]


def render_validation_to_evidence(document: dict) -> dict:
    probe = document.get("renderer_output") or {}
    technical = document.get("technical_checks") or {}
    return {"render_valid": probe.get("ok"), "duration_s": probe.get("duration"),
            "av_delta_s": probe.get("av_sync_delta"), "captions_present": technical.get("captions_burned_visible"),
            "audio_non_silent": technical.get("audio_non_silent"),
            "renderer_fallback": document.get("renderer_fallback")}


def reverse_to_dna(document: dict) -> tuple[StoryDNA, VisualDNA, AudioDNA, CaptionDNA, list[MultimodalEvent]]:
    """Map detected Reverse Edit observations; absent detectors remain unknown."""
    story = document.get("story") or {}
    roles = {role: [beat["id"] for beat in beats if beat.get("id")]
             for role, beats in story.items() if isinstance(beats, list) and beats}
    beats = [beat for group in story.values() if isinstance(group, list) for beat in group]
    confidences = [float(beat["confidence"]) for beat in beats if beat.get("confidence") is not None]
    story_dna = StoryDNA(roles=roles, semantic_unit_ids=[beat["id"] for beat in beats if beat.get("id")],
                         opening_type=next((item.get("type") for item in document.get("headline") or []
                                            if item.get("type")), None),
                         confidence=round(sum(confidences) / len(confidences), 4) if confidences else None,
                         evidence_refs=[beat["id"] for beat in beats if beat.get("id")],
                         story_completeness="uncertain")
    visual = VisualDNA(unknown=["crop_trajectory_unavailable", "broll_origin_unverified"])
    for item in document.get("visual_edits") or []:
        start = item.get("final_start_ms")
        if start is None: continue
        end = max(float(start) + 1, float(item.get("final_end_ms") or start))
        event = TimedEvent(item.get("type") or "visual_event", [start / 1000, end / 1000], None,
                           item.get("confidence"), [item["id"]] if item.get("id") else [],
                           {"source_vs_inserted": item.get("source_vs_inserted"), **(item.get("details") or {})})
        kind = item.get("type") or ""
        target = visual.cuts if kind in {"scene_change", "jump_cut"} else (
            visual.broll if "b_roll" in kind else visual.graphics if kind in {"overlay", "inserted_image_candidate"}
            else visual.transitions if "transition" in kind else visual.motion)
        target.append(event)
    audio = AudioDNA(unknown=["sfx_subtype_unverified", "gain_curve_unavailable"])
    for item in document.get("audio_edits") or []:
        start = item.get("final_start_ms")
        if start is None: continue
        end = max(float(start) + 1, float(item.get("final_end_ms") or start))
        event = TimedEvent(item.get("type") or "audio_event", [start / 1000, end / 1000], None,
                           item.get("confidence"), [item["id"]] if item.get("id") else [],
                           {"subtype": item.get("subtype")})
        kind = item.get("type") or ""
        target = audio.music if "music" in kind else audio.pauses if "silence" in kind else audio.sfx
        target.append(event)
    caption = document.get("captions") or {}
    style = caption.get("approximate_style") or {}
    caption_dna = CaptionDNA(words_per_phrase=round(caption["words_per_caption"])
                             if caption.get("words_per_caption") else None,
                             base_color=style.get("dominant_text_color"), casing=style.get("case"),
                             font_class="unknown", evidence_refs=[caption["id"]] if caption.get("id") else [])
    if caption.get("presence") != "detected":
        caption_dna.evidence_refs.append("caption_detection_unavailable_or_not_detected")
    events = []
    visual_events = visual.motion + visual.cuts + visual.graphics + visual.broll + visual.transitions
    audio_events = audio.speech + audio.pauses + audio.music + audio.sfx
    for beat in beats:
        at = beat.get("final_start_ms")
        if at is None: continue
        time_s = at / 1000
        nearby_visual = [item.kind for item in visual_events if item.output_s and
                         item.output_s[0] - .5 <= time_s <= item.output_s[1] + .5]
        nearby_audio = [item.kind for item in audio_events if item.output_s and
                        item.output_s[0] - .5 <= time_s <= item.output_s[1] + .5]
        events.append(MultimodalEvent(time_s, next((role for role, group in story.items() if beat in group), None),
                                      nearby_visual, [], nearby_audio,
                                      {"semantic": beat.get("confidence")}, [beat["id"]] if beat.get("id") else []))
    return story_dna, visual, audio, caption_dna, events


def build_example_from_artifacts(*, registry: DatasetRegistry, source_id: str, short_id: str,
                                 story_id: str | None = None, timeline_path: str | Path | None = None,
                                 reverse_edit_path: str | Path | None = None,
                                 validated_gaps_path: str | Path | None = None,
                                 framing_plan_path: str | Path | None = None,
                                 review_packet_path: str | Path | None = None,
                                 review_decision_path: str | Path | None = None,
                                 render_validation_path: str | Path | None = None) -> TrainingExample:
    """Build one example from existing artifacts; external shorts may have no EditTimeline."""
    source_rows = [x for x in registry.read('sources') if x['source_id'] == source_id]
    short_rows = [x for x in registry.read('shorts') if x['short_id'] == short_id and x['source_id'] == source_id]
    if len(source_rows) != 1 or len(short_rows) != 1: raise ValueError('missing source/short pair')
    if timeline_path is None and reverse_edit_path is None: raise ValueError('timeline or Reverse Edit artifact required')
    now=datetime.now(timezone.utc).isoformat();refs={}
    def read_optional(path: str | Path | None, kind: str):
        if path is None: return None
        p=Path(path);ref=_ref(p,kind);refs[kind]=ref.uri
        return _load(p)
    timeline=read_optional(timeline_path,'edit_timeline')
    reverse=read_optional(reverse_edit_path,'reverse_edit')
    validated=read_optional(validated_gaps_path,'validated_gaps')
    framing=read_optional(framing_plan_path,'framing_plan')
    packet=read_optional(review_packet_path,'review_packet')
    decision=read_optional(review_decision_path,'review_decision')
    validation=read_optional(render_validation_path,'render_validation')
    if validated and not reverse: raise ValueError('validated gaps require Reverse Edit artifact')
    if decision and not packet: raise ValueError('review decision requires review packet')
    if reverse:
        alignment=reverse_edit_to_alignment(reverse,validated,source_duration_s=source_rows[0]['duration_s'])
        ops=[EditOperation(x.decision,x.source_s,x.output_s,x.confidence,x.evidence_refs)
             for x in alignment.aligned_spans if x.decision!='UNKNOWN']
        for item in reverse.get('alignment', []):
            if item.get('decision') == 'UNKNOWN':
                ops.append(EditOperation('UNKNOWN',
                                         _ms_range(item,'source_start_ms','source_end_ms')
                                         if item.get('source_start_ms') is not None and item.get('source_end_ms') is not None else None,
                                         _ms_range(item,'final_start_ms','final_end_ms'),
                                         item.get('confidence'),[item['id']] if item.get('id') else [],
                                         reason='unresolved_final_span'))
        for gap in alignment.gaps:
            ops.append(EditOperation('REMOVE' if gap.classification=='verified_removed_gap' else 'UNKNOWN',
                                     gap.source_s,None,gap.confidence,gap.evidence_refs,
                                     reason=gap.classification))
        story,visual,audio,captions,multimodal = reverse_to_dna(reverse)
    else:
        alignment=timeline_to_alignment(timeline)
        ops=timeline_to_edit_dna(timeline)
        story=StoryDNA(source_story_id=story_id)
        visual=framing_plan_to_visual_dna(framing,timeline) if timeline else VisualDNA(unknown=['visual_extraction_unavailable'])
        audio=timeline_to_audio_dna(timeline) if timeline else AudioDNA(unknown=['audio_extraction_unavailable'])
        captions=timeline_to_caption_dna(timeline,_ref(Path(timeline_path),'edit_timeline')) if timeline else CaptionDNA()
        multimodal=[]
    labels=review_packet_to_labels(packet,decision,
                                   decision_ref=_ref(Path(review_decision_path),'review_decision') if decision else None) if packet else []
    example=TrainingExample(EXAMPLE_VERSION,f'example_{short_id}',source_id,short_id,story_id,alignment,
                            story,ops,visual,audio,captions,multimodal,[],labels,
                            {'importer_version':VERSION,'artifact_refs':refs,
                             'render_facts':render_validation_to_evidence(validation) if validation else None},
                            {'source_mapping':1.0 if alignment.status=='known_generation' else None},now)
    registry.append('examples',example)
    for path,kind in ((timeline_path,'edit_timeline'),(reverse_edit_path,'reverse_edit'),
                      (validated_gaps_path,'validated_gaps'),(framing_plan_path,'framing_plan'),
                      (review_packet_path,'review_packet'),(review_decision_path,'review_decision'),
                      (render_validation_path,'render_validation')):
        if path is not None:
            p=Path(path);registry.register_local_asset(_ref(p,kind),p)
    return example


def _story_dna(source_analysis: dict, candidate: dict, timeline: dict, recut: dict | None) -> StoryDNA:
    ranges = [[a / 1000, b / 1000] for a, b in timeline["edit_decisions"]["retained_ranges_ms"]]
    units = source_analysis.get("story_semantics", {}).get("semantic_units", [])
    selected = [unit for unit in units if any(unit["start_ms"] < b * 1000 and unit["end_ms"] > a * 1000
                                              for a, b in ranges)]
    roles: dict[str, list[str]] = {}
    for unit in selected:
        role = unit.get("primary_story_role")
        if role: roles.setdefault(role, []).append(unit["semantic_unit_id"])
    if recut:
        for unit in recut.get("speech_units", []):
            if any(unit["source_s"][0] < b and unit["source_s"][1] > a for a, b in ranges):
                roles.setdefault(unit["classification"], []).append(f"source:{unit['source_s'][0]:.3f}-{unit['source_s'][1]:.3f}")
    return StoryDNA(source_story_id=candidate.get("story_id"),
                    semantic_unit_ids=[unit["semantic_unit_id"] for unit in selected], roles=roles,
                    opening_type="paired_question" if recut and any(v.get("variant_id") == "question_recut"
                         and v.get("opening_text", "").count("?") >= 2 for v in recut.get("variants", [])) else None,
                    story_completeness="uncertain", ending_complete=None, hook_reordered=False,
                    confidence=None, evidence_refs=["source_analysis.story_semantics", "score.selected_candidate"])


def import_generated_job(*, registry: DatasetRegistry, job_dir: str | Path, candidate_id: str,
                         timeline_path: str | Path, render_path: str | Path,
                         render_validation_path: str | Path, review_packet_path: str | Path,
                         framing_plan_path: str | Path | None = None,
                         recut_analysis_path: str | Path | None = None,
                         related_renders: list[tuple[str, str | Path]] = (),
                         related_review_decisions: list[tuple[str, str | Path]] = ()) -> TrainingExample:
    """Import one generated example; extra renders become short records, not extra examples."""
    job = Path(job_dir);timeline_path=Path(timeline_path);render_path=Path(render_path)
    validation_path=Path(render_validation_path);packet_path=Path(review_packet_path)
    for p in (job/'ingest.json', job/'score.json', job/'source_analysis.json', job/'asr.json',
              job/'diarize.json', timeline_path, render_path, validation_path, packet_path):
        if not p.is_file(): raise FileNotFoundError(p)
    ingest=_load(job/'ingest.json')['data'];score=_load(job/'score.json')['data']
    candidates=[c for c in score['clips'] if c['candidate_id']==candidate_id]
    if len(candidates)!=1: raise ValueError("candidate must match exactly one selected score clip")
    candidate=candidates[0]; timeline=_load(timeline_path); validation=_load(validation_path);packet=_load(packet_path)
    media=Path(ingest['media_path']);source_ref=_ref(media,'source_video')
    if timeline['candidate_id']!=candidate_id or Path(timeline['tracks']['video'][0]['source']['asset']).resolve()!=media.resolve():
        raise ValueError("timeline and selected candidate/source differ")
    if validation.get('render_sha256') and validation['render_sha256']!=_ref(render_path,'rendered_short').sha256:
        raise ValueError("render validation hash mismatch")
    now=datetime.now(timezone.utc).isoformat()
    source_id=f"source_{ingest['source_hash']}"
    refs={name:_ref(job/file_name,kind) for name,file_name,kind in [
        ('asr','asr.json','source_asr'),('diarization','diarize.json','source_diarization'),
        ('semantic_timeline','source_analysis.json','source_semantic_analysis'),
        ('scenes','scenes.json','source_scenes'),('camera','camera.json','source_camera')]
          if (job/file_name).is_file()}
    source_url=_load(job/'source_provenance.json').get('canonical_url') if (job/'source_provenance.json').is_file() else None
    source=SourceRecord('source_record_v1',source_id,source_ref,ingest['probe']['duration_sec'],
                        ingest['probe'].get('fps'),[ingest['probe']['width'],ingest['probe']['height']],
                        _load(job/'asr.json')['data'].get('language'),source_url,refs,now,
                        {'importer_version':VERSION,'job_id':job.name,'media_hash_method':'full_sha256'})
    variant_id=(timeline.get('story_recut') or {}).get('variant_id') or 'generated'
    if not isinstance(variant_id,str) or not variant_id.replace('_','').replace('-','').isalnum():
        raise ValueError('invalid timeline variant id')
    current_id=f"{candidate_id}_{variant_id}_{_ref(render_path,'rendered_short').sha256[:12]}"
    short=ShortRecord('short_record_v1',current_id,source_id,_ref(render_path,'rendered_short'),
                      validation['renderer_output']['duration'],'ideogen',None,None,None,1.0,
                      'rendered_pending_human_review',now,{'job_id':job.name,'candidate_id':candidate_id})
    related_shorts=[]
    for suffix,path in related_renders:
        p=Path(path)
        from subprocess import run
        probe=json.loads(run(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(p)],
                             check=True,capture_output=True,text=True).stdout)
        related=ShortRecord('short_record_v1',f'{candidate_id}_{suffix}',source_id,_ref(p,'rendered_short'),
                            float(probe['format']['duration']),'ideogen',None,None,None,1.0,
                            'rendered_for_comparison',now,{'job_id':job.name,'candidate_id':candidate_id})
        related_shorts.append(related)
    timeline_ref=_ref(timeline_path,'edit_timeline');plan=_load(Path(framing_plan_path)) if framing_plan_path else None
    recut=_load(Path(recut_analysis_path)) if recut_analysis_path else None
    source_analysis=_load(job/'source_analysis.json')['data']
    visual=framing_plan_to_visual_dna(plan,timeline)
    events=[MultimodalEvent(item.output_s[0],None,['jump_cut'],[],['speech_join'],
                            {'visual':1.0,'audio':1.0},['edit_timeline.retained_ranges_ms']) for item in visual.cuts]
    for segment in visual.framing[1:]:
        events.append(MultimodalEvent(segment.output_s[0],None,['reframe'],[],[],
                                      {'visual':segment.confidence},['edit_timeline.video.camera']))
    audio_dna=timeline_to_audio_dna(timeline,source_analysis.get('audio_intelligence'),
                                    _load(job/'diarize.json')['data'])
    example=TrainingExample(EXAMPLE_VERSION,f'example_{current_id}',source_id,current_id,candidate.get('story_id'),
                            timeline_to_alignment(timeline),_story_dna(source_analysis,candidate,timeline,recut),
                            timeline_to_edit_dna(timeline),visual,audio_dna,
                            timeline_to_caption_dna(timeline,timeline_ref),sorted(events,key=lambda x:x.time_s),
                            [],review_packet_to_labels(packet,None),
                            {'importer_version':VERSION,'job_id':job.name,'candidate_id':candidate_id,
                             'artifact_refs':{'timeline':timeline_ref.uri,'render_validation':_ref(validation_path,'render_validation').uri,
                                              'review_packet':_ref(packet_path,'human_review_packet').uri,
                                              **({'framing_plan':_ref(Path(framing_plan_path),'framing_plan').uri} if framing_plan_path else {}),
                                              **({'source_only_recut_analysis':_ref(Path(recut_analysis_path),'source_only_recut_analysis').uri} if recut_analysis_path else {})},
                             'review_status':packet['review_status'],
                             'render_facts':render_validation_to_evidence(validation)},
                            {'source_mapping':1.0,'visual_framing':.7,'story_roles':None,'audio_events':None},now)
    labels=[]
    for suffix,decision_path in related_review_decisions:
        decision_path=Path(decision_path);decision=_load(decision_path)
        short_id=f'{candidate_id}_{suffix}'
        if short_id not in {s.short_id for s in related_shorts}:
            raise ValueError('review decision references missing comparison short')
        label=HumanLabel(decision['status'],[],decision.get('issues',[]),_ref(decision_path,'human_review_decision'),
                         decision['created_at'],decision.get('reviewer_notes'))
        labels.append(HumanLabelRecord('human_label_record_v1',f'label_{short_id}',short_id,label))
    # Construct and validate every row before the first append. The registry is
    # append-only; preflight prevents a bad artifact from leaving partial rows.
    existing_sources=registry.read('sources');existing_shorts=registry.read('shorts')
    if any(x['source_id']==source_id or x['media']['sha256']==source.media.sha256 for x in existing_sources):
        raise ValueError('source already exists in registry')
    new_shorts=[short,*related_shorts]
    existing_short_ids={x['short_id'] for x in existing_shorts}
    if (len({x.short_id for x in new_shorts})!=len(new_shorts) or
            len({x.media.sha256 for x in new_shorts})!=len(new_shorts) or
            any(x.short_id in existing_short_ids for x in new_shorts) or
            example.example_id in {x['example_id'] for x in registry.read('examples')}):
        raise ValueError('generated example or short already exists in registry')
    registry.append('sources',source)
    for item in new_shorts: registry.append('shorts',item)
    registry.append('examples',example)
    for item in labels: registry.append('human_labels',item)
    local_paths=[(media,'source_video'),(render_path,'rendered_short'),
                 (timeline_path,'edit_timeline'),(validation_path,'render_validation'),
                 (packet_path,'human_review_packet'),
                 *[(job/name,kind) for name,kind in [('asr.json','source_asr'),('diarize.json','source_diarization'),
                                                    ('source_analysis.json','source_semantic_analysis'),
                                                    ('scenes.json','source_scenes'),('camera.json','source_camera')]
                   if (job/name).is_file()],
                 *[(Path(path),'rendered_short') for _,path in related_renders],
                 *[(Path(path),'human_review_decision') for _,path in related_review_decisions]]
    if framing_plan_path: local_paths.append((Path(framing_plan_path),'framing_plan'))
    if recut_analysis_path: local_paths.append((Path(recut_analysis_path),'source_only_recut_analysis'))
    for path,kind in local_paths: registry.register_local_asset(_ref(path,kind),path)
    return example
