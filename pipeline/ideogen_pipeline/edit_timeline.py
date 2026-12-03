"""Resolved, versioned edit state. Coordinates are fractions of the output canvas.

The old edits.timeline module contains time-remap arithmetic and legacy clip
overrides; this document is the renderable state for a generated clip.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .captions.ass import PRESETS
from .captions.styles import DEFAULT_CAPTION_PRESET, STYLE_PRESETS, preset_style, caption_placement, STYLES

SCHEMA_VERSION = "1.0"
RENDERER_VERSION = "timeline-renderer-v1"
DEFAULT_POSITIONS = {"caption": (0.5, 0.75), "headline": (0.5, 0.12), "logo": (0.87, 0.08)}
RATIOS = {"9:16": 9 / 16, "1:1": 1, "3:4": 3 / 4, "4:3": 4 / 3, "16:9": 16 / 9}
LEGACY_COLORS = {"white": "#ffffff", "yellow": "#ffe500", "cyan": "#00e5ff"}
RETIRED_CAPTION_COLORS = {"cyan", "#00e5ff", "#63e7ff", "#57d7ff", "#4585ff"}


def _color(value: Any, default: str) -> str:
    if isinstance(value, str):
        value = LEGACY_COLORS.get(value, value)
        if len(value) == 7 and value[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in value[1:]):
            return value.lower()
    return default


def _position(overrides: dict, kind: str) -> dict[str, float]:
    value = (overrides.get("positions") or {}).get(kind) or {}
    x, y = DEFAULT_POSITIONS[kind]
    return {"x": max(0, min(1, float(value.get("x", x * 100)) / 100)),
            "y": max(0, min(1, float(value.get("y", y * 100)) / 100))}


def caption_color(value: Any, default: str) -> str:
    if isinstance(value, str) and value.strip().lower() in RETIRED_CAPTION_COLORS:
        return "#ffffff"
    return _color(value, default)


def _scale(overrides: dict, kind: str) -> float:
    return max(0.05, min(10, float((overrides.get("scales") or {}).get(kind, 1))))


def resolve_caption_style(config: dict[str, Any]) -> dict[str, Any]:
    """The only mapping from Creative Setup caption values to ASS semantics."""
    captions = config.get("captions") or {}
    overrides = config.get("user_overrides") or {}
    explicit = overrides.get("caption_settings") or {}
    name = str(captions.get("preset_id") or DEFAULT_CAPTION_PRESET)
    if name in STYLE_PRESETS:
        chosen = preset_style(name)
        scale = _scale(overrides, "caption")
        size = round(float(explicit.get("size", chosen["font_size"] / 5.625)) * 5.625 * scale)
        background_style = explicit.get("backgroundStyle", chosen["background_style"])
        mode = explicit.get("mode") or chosen.get("display_mode") or ("karaoke" if chosen["active_word_style"] == "color" else "single-line")
        base_color = caption_color(explicit.get("text") or captions.get("fill"), chosen["base_color"])
        accent = base_color if chosen["active_word_style"] == "none" else chosen["emphasis_color"]
        return {
            **chosen, "style_schema_version": 2, "preset_id": name,
            "font": explicit.get("font") or chosen["font_family"], "size": max(32,min(160,size)),
            "alignment": explicit.get("align") or "center", "position": _position(overrides,"caption") if "caption" in (overrides.get("positions") or {}) else chosen["position"],
            "position_explicit": True, "scale": scale, "auto_position": explicit.get("autoPosition",True),
            "base_color": base_color,
            "active_color": caption_color(explicit.get("active") or captions.get("highlight_color"),accent),
            "emphasis_color": caption_color(explicit.get("active"),accent),
            "stroke_color": _color(explicit.get("stroke"),chosen["outline"]["color"]),
            "stroke_width": chosen["outline"]["width"], "shadow": chosen["shadow"]["depth"],
            "shadow_color": _color(explicit.get("shadow"),chosen["shadow"]["color"]),
            "background_style": background_style,
            "background": _color(explicit.get("background"),chosen["background_color"]) if background_style != "none" else None,
            "display_mode": mode, "words_per_phrase": captions.get("words_per_phrase") or chosen["words_per_group"],
            "max_lines": max(1,min(2,int(captions.get("max_lines") or chosen["max_lines"]))),
            "provenance": {"source":"user" if explicit else "preset", "style_schema_version":2},
        }
    preset = PRESETS.get(name, PRESETS["hormozi"])
    mode = explicit.get("mode") or ("one-word" if not explicit else "karaoke")
    if mode not in {"one-word", "single-line", "multi-line", "karaoke"}:
        mode = "one-word"
    # Browser size is 10–32px on a ~300px preview; ASS uses 1080 PlayRes.
    size = round(float(explicit.get("size", preset.size / 5.625)) * 5.625 * _scale(overrides, "caption"))
    base_color = caption_color(explicit.get("text") or captions.get("fill"), "#ffffff")
    return {
        "preset_id": name, "style_id": overrides.get("caption_style"),
        "font": explicit.get("font") or preset.font,
        "size": max(24, min(300, size)), "alignment": explicit.get("align") or "center",
        "position": _position(overrides, "caption"), "scale": _scale(overrides, "caption"),
        "position_explicit": "caption" in (overrides.get("positions") or {}),
        "base_color": base_color,
        "active_color": caption_color(explicit.get("active") or captions.get("highlight_color"), base_color),
        "background": _color(explicit.get("background"), "#000000") if explicit else None,
        "stroke_color": _color(explicit.get("stroke"), "#000000"),
        "stroke_width": preset.outline,
        "shadow_color": _color(explicit.get("shadow"), "#000000"),
        "shadow": preset.shadow if not explicit else max(1, preset.shadow),
        "display_mode": mode, "max_lines": captions.get("max_lines") or 2,
        "words_per_phrase": captions.get("words_per_phrase") or (1 if mode == "one-word" else 5),
        "uppercase": preset.uppercase,
        "auto_position": bool(explicit.get("autoPosition", False)) if explicit else False,
        "provenance": {"source": "user" if explicit else "default"},
    }


def apply_caption_preset_override(timeline: dict, preset_id: str) -> None:
    """Apply editor typography while retaining resolved caption placement."""
    timeline["caption_preset_override"] = preset_id
    layout = timeline.get("layout_plan")
    if layout is not None:
        layout["caption_preset_id"] = preset_id
    for item in timeline["tracks"]["captions"]:
        previous = item["style"]
        style = resolve_caption_style({"captions": {"preset_id": preset_id}})
        for field in ("position", "position_explicit", "alignment", "auto_position",
                      "layout_positions", "placement_provenance"):
            if field in previous:
                style[field] = previous[field]
        style["duration_s"] = timeline["duration_ms"] / 1000
        item["style"] = style
        item["provenance"] = {"source": "user"}


def viewport_geometry(config: dict[str, Any]) -> dict[str, Any]:
    layout = config.get("layout") or {}
    overrides = config.get("user_overrides") or {}
    ratio = layout.get("frame_aspect_ratio") or layout.get("content_aspect_ratio") or layout.get("target_aspect_ratio") or "9:16"
    if ratio not in RATIOS:
        ratio = "9:16"
    inset = max(0, min(0.18, float(overrides.get("side_inset") or 0) / 100))
    width = 1 - 2 * inset
    height = min(1, width * (9 / 16) / RATIOS[ratio])
    width = min(width, height * RATIOS[ratio] / (9 / 16))
    position = {"x": 0.5, "y": 0.5}
    fit = {"contain":"fit","cover":"fill"}.get(layout.get("fit_mode")) or overrides.get("media_fit") or ("fit" if config.get("source_crop") else "auto")
    if fit not in {"fit", "fill", "auto"}:
        fit = "auto"
    corner = overrides.get("corner_radius", "square")
    radius = {"square": 0, "soft": .012, "round": .03}.get(corner, 0)
    return {"aspect_ratio": ratio, "position": position, "width": round(width, 6),
            "height": round(height, 6), "fit_mode": fit, "side_inset": inset,
            "crop": overrides.get("crop") or {"left": 0, "right": 0, "top": 0, "bottom": 0},
            "corner_radius": radius,
            "background": _color(overrides.get("background"), "#171717")}


def resolve_timeline(*, config: dict[str, Any], media_path: str, clip_start: float,
                     clip_end: float, retained_ranges: list[tuple[float, float]],
                     words: list[Any], events: list[dict], trajectory: dict,
                     source_job_id: str, generation_run_id: str | None,
                     created_at: float | None = None, candidate_id: str | None = None,
                     executed_removals: list[dict] | None = None,
                     clip_plan: dict | None = None,
                     face_observations: list[dict] | None = None,
                     source_width: int | None = None, source_height: int | None = None,
                     lufs_target: float = -14.0, true_peak_db: float = -1.0,
                     project_dir: Path | None = None) -> dict[str, Any]:
    from .clip_styles import apply_clip_style
    config = apply_clip_style(config, source_width, source_height, faces=face_observations or (), source_start=clip_start)
    duration_ms = round(sum(b - a for a, b in retained_ranges) * 1000)
    source_crop = config.get("source_crop")
    if source_crop and (config.get("user_overrides") or {}).get("source_crop_pending"):
        from .source_crop import centered_crop
        if not source_width or not source_height:
            raise ValueError("Source dimensions required to resolve the selected Format")
        source_crop = centered_crop(source_width, source_height, source_crop["preset"])
        config = {**config, "source_crop": source_crop, "user_overrides": {**config["user_overrides"], "source_crop_pending": False}}
    if source_crop:
        from .source_crop import validate_crop, crop_pixels
        source_crop = validate_crop(source_crop)
        overrides_cfg = config.get("user_overrides") or {}
        manual_cfg = overrides_cfg.get("manual_choices") or {}
        is_manual_crop = bool(manual_cfg.get("crop") or not overrides_cfg.get("style_owned_crop"))
        if source_width and source_height:
            has_dynamic_traj = bool(trajectory and len(trajectory.get("frames") or []) > 1)
            if is_manual_crop or not has_dynamic_traj:
                # Manual crop preserves its geometry; tracking never introduces another zoom.
                box = crop_pixels(source_crop, source_width, source_height, even=True)
                trajectory = {"fps": 25, "frames": [box], "meta": {"method": "explicit_source_crop", "no_second_crop": True}}
            else:
                from .clipping_styles import reaspect_trajectory
                box = crop_pixels(source_crop, source_width, source_height, even=True)
                target_ratio = box[2] / max(2, box[3])
                trajectory = reaspect_trajectory(trajectory, source_width, source_height, target_ratio)

    overrides = config.get("user_overrides") or {}
    headline = config.get("title_hook") or {}
    logo = overrides.get("logo") or {}
    if project_dir is not None and logo.get("enabled") and logo.get("asset"):
        from .artifact_paths import require_creative_asset
        logo = {**logo, "asset": str(require_creative_asset(project_dir, logo["asset"], "Logo image"))}
    tracks: dict[str, list[dict]] = {kind: [] for kind in ("video", "captions", "headline", "logo", "overlay", "audio", "broll", "music", "sfx")}
    tracks["video"].append({"id": "source-video", "start_ms": 0, "end_ms": duration_ms,
                            "source": {"asset": media_path, "in_ms": round(clip_start * 1000), "out_ms": round(clip_end * 1000),
                                       "width": source_width, "height": source_height},
                            "viewport": viewport_geometry(config),
                            "transform": {"position": {"x": .5, "y": .5}, "anchor": {"x": .5, "y": .5},
                                          "scale": {"x": 1, "y": 1}, "rotation": 0, "opacity": 1},
                            "camera": trajectory, "provenance": {"source": "analyzer"}})
    if source_crop:
        tracks["video"][0]["source_crop"] = source_crop
        tracks["video"][0]["viewport"].pop("crop", None)
    tracks["audio"].append({"id": "source-audio", "start_ms": 0, "end_ms": duration_ms,
                            "asset": media_path, "gain": 1, "fade_in_ms": 0, "fade_out_ms": 0,
                            "normalization": {"lufs_target": lufs_target, "true_peak_db": true_peak_db},
                            "provenance": {"source": "default"}})
    if (config.get("captions") or {}).get("enabled", True):
        tracks["captions"].append({"id": "captions", "start_ms": 0, "end_ms": duration_ms,
                                   "words": [{"text": w.text, "start_ms": round(w.start * 1000),
                                              "end_ms": round(w.end * 1000), "emphasized": w.emphasized, "speaker": getattr(w,"speaker",None)} for w in words],
                                   "events": events, "style": resolve_caption_style(config),
                                   "provenance": {"source": "user" if overrides.get("caption_settings") else "default"}})
    text = str(headline.get("manual_text") or "").strip()
    generated = not text and headline.get("mode", "generated") != "none"
    if generated:
        text = str((clip_plan or {}).get("hook_text") or "").strip()
    if headline.get("enabled", True) and headline.get("mode", "generated") != "none" and text:
        head_preset = headline.get("preset_id") or "boxed"
        head_defaults = {
            "clean": {"fill": "#ffffff", "background": "#000000", "stroke": "#000000"},
            "boxed": {"fill": "#111111", "background": "#ffffff", "stroke": "#ffffff"},
            "impact": {"fill": "#ffffff", "background": "#000000", "stroke": "#ee4450"},
            "marker": {"fill": "#ffffff", "background": "#171717", "stroke": "#171717"},
        }.get(head_preset, {"fill": "#ffffff", "background": "#171717", "stroke": "#000000"})
        tracks["headline"].append({"id": "headline", "start_ms": 0, "end_ms": duration_ms,
                                    "text": text, "position": _position(overrides, "headline"),
                                    "scale": _scale(overrides, "headline"),
                                    "style": {"preset_id": head_preset,
                                              "font": headline.get("font") or "Archivo Black",
                                              "size": headline.get("size") or 90,
                                              "fill": _color(headline.get("fill"), head_defaults["fill"]),
                                              "background": _color(headline.get("background"), head_defaults["background"]),
                                              "stroke": _color(headline.get("stroke"), head_defaults["stroke"]),
                                              "shadow": _color(headline.get("shadow"), "#000000"), "opacity": 1},
                                    "provenance": {**(clip_plan or {}).get("provenance", {}), "source": "generated_from_clip_plan", "source_candidate_id": (clip_plan or {}).get("source_candidate_id") or candidate_id, "hook_source_basis": (clip_plan or {}).get("hook_source_basis")} if generated else {"source": "user"}})
    if logo.get('enabled') and overrides.get('logo_alignment'):
        from .layout_placement import logo_position
        aspect=1
        try:
            from PIL import Image
            with Image.open(logo['asset']) as image:aspect=image.width/image.height
        except (OSError,KeyError):pass
        overrides={**overrides,'scales':{**(overrides.get('scales') or {}),'logo':min(2,_scale(overrides,'logo'),.3*aspect*16/9/.16)},'positions':{**(overrides.get('positions') or {}),'logo':{k:v*100 for k,v in logo_position(overrides['logo_alignment'],_scale(overrides,'logo'),aspect).items()}}}
    if logo.get("enabled") and logo.get("asset"):
        tracks["logo"].append({"id": "logo", "start_ms": 0, "end_ms": duration_ms,
                                "asset": logo["asset"], "position": _position(overrides, "logo"),
                                "anchor": {"x": .5, "y": .5}, "scale": _scale(overrides, "logo"),
                                "opacity": max(0, min(1, float(logo.get("opacity", 1)))),
                                "provenance": {"source": "user"}})
    if tracks["captions"] and tracks["captions"][0]["style"].get("style_schema_version") == 2:
        caption_style = tracks["captions"][0]["style"]
        caption_style["duration_s"] = duration_ms / 1000
        viewport = tracks["video"][0]["viewport"]
        if tracks["headline"]:
            head = tracks["headline"][0]
            if generated and "headline" not in (overrides.get("positions") or {}):
                head["position"]["y"] = .16
            if (config.get('layout') or {}).get('title_space') != 'overlay' and viewport["position"]["y"]-viewport["height"]/2 < STYLES["composition"]["title_band"]:
                factor = STYLES["composition"]["content_scale"]
                viewport.update(width=viewport["width"]*factor,height=viewport["height"]*factor)
                viewport["position"] = {"x":.5,"y":STYLES["composition"]["title_band"]+viewport["height"]/2}
                viewport["title_space_reserved"] = True
        caption_placement(caption_style, (tracks["headline"] or [None])[0], face_observations,
                          trajectory, source_width, source_height, clip_start, retained_ranges, viewport)
    if tracks['captions'] and overrides.get('caption_placement'):
        from .layout_placement import caption_position
        cap=tracks['captions'][0]['style']
        cap['position']=caption_position(overrides['caption_placement'],tracks['video'][0]['viewport'],height=cap['size']*1.15*cap['max_lines']/1920)
        cap['position_explicit']=True
    cuts = executed_removals or []
    resolved = {**({"creative_variant_plan": overrides["creative_variant_plan"]} if overrides.get("creative_variant_plan") else {}),
            "schema_version": SCHEMA_VERSION, "renderer_version": RENDERER_VERSION,
            "created_at": datetime.fromtimestamp(created_at, timezone.utc).isoformat() if created_at else None,
            "generation_run_id": generation_run_id, "generation_config_id": source_job_id,
            "generation_config_snapshot": config, "source_job_id": source_job_id,
            "candidate_id": candidate_id, "canvas": {"width": 2160, "height": 3840,
                "background": viewport_geometry(config)["background"]},
            "duration_ms": duration_ms,
            "edit_decisions": {"retained_ranges_ms": [[round(a * 1000), round(b * 1000)] for a, b in retained_ranges],
                               "removed_ranges": cuts, "provenance": {"source": "ai_edit" if cuts else "default"}},
            "tracks": tracks}
    from .creative_templates import resolve_template
    from .video_intelligence.style_learning import resolve_learned
    face_rows = [f['bbox'] for o in face_observations or [] if abs(o.get('timestamp', -100)-clip_start) <= 2
                 for f in o.get('faces') or [] if f.get('confidence', 0) >= .8 and f.get('bbox')]
    return resolve_learned(resolve_template(resolved), faces=face_rows, observations=face_observations or ())


def save_timeline(timeline: dict[str, Any], path: Path) -> None:
    path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding='utf-8')
