"""Speech-protected sound design engine and deterministic 48kHz WAV synthesis."""

from __future__ import annotations

import hashlib
import math
import wave
from pathlib import Path
from typing import Any

import numpy as np

from . import config

VERSION = "sound-design-engine-v1"
SAMPLE_RATE = 48000
MIN_SFX_COOLDOWN_MS = 2500
SPEECH_PROTECT_PAD_MS = 120
VOCAL_REACTION_TYPES = {"laugh", "laughter", "applause", "gasp", "cheer", "scream"}

SFX_SPECS: dict[str, dict[str, Any]] = {
    "soft_impact": {"duration_s": 0.80, "gain_db": -15.0, "role": "hook_or_punch"},
    "clean_whoosh": {"duration_s": 0.46, "gain_db": -18.0, "role": "layout_transition"},
    "subtle_riser": {"duration_s": 0.65, "gain_db": -18.0, "role": "pre_payoff"},
    "callout_pop": {"duration_s": 0.22, "gain_db": -16.0, "role": "callout_entry"},
}

RETENTION_SFX_SPECS: dict[str, dict[str, Any]] = {
    "hook_tension_riser": {"duration_s": 1.80, "gain_db": -18.0, "role": "hook_retention_tension"},
}


def is_shocking_declaration(words: list[Any]) -> bool:
    """Determine if spoken opening is a bold assertion / shocking declaration deserving cinematic tension."""
    if not words:
        return False
    import re
    tokens = []
    has_question = False
    for w in words:
        w_end = float(w.get("end", w.get("end_ms", 0) / 1000) if isinstance(w, dict) else getattr(w, "end", getattr(w, "end_ms", 0) / 1000))
        w_text = str(w.get("text", w.get("word", "")) if isinstance(w, dict) else getattr(w, "text", getattr(w, "word", ""))).strip()
        if not w_text:
            continue
        tokens.append(w_text)
        if "?" in w_text:
            has_question = True
        if w_text.endswith((".", "!", "?")) and len(tokens) >= 3:
            break
        if w_end >= 4.0:
            break

    if has_question:
        return False

    opening_str = " ".join(tokens).strip()
    clean_str = re.sub(r"[^\w\s\$\%]", " ", opening_str).lower().strip()
    clean_str = re.sub(r"\s+", " ", clean_str)
    if not clean_str:
        return False

    non_declarative = (
        "talk to me", "talk to", "tell me", "what is", "what s", "what are",
        "why did", "why do", "why is", "how did", "how do", "how is",
        "do you", "did you", "can you", "could you", "would you", "is it", "are you",
        "you know", "i mean", "well", "so", "like", "yeah", "honestly", "obviously",
        "i guess", "to be honest", "i think", "i believe", "maybe",
        "when i", "when we", "back when", "one time", "every time", "after that",
    )
    for nd in non_declarative:
        if clean_str.startswith(nd + " ") or clean_str == nd:
            return False

    declarative_patterns = [
        # Bold claims of supremacy / identity: 'I might be the best', 'I am the greatest', 'He is a world champion'
        r"\b(?:i\s+am|i\s*m|i\s+might\s+be|he\s+is|he\s*s|she\s+is|she\s*s|they\s+are|they\s*re|we\s+are|we\s*re)\s+(?:the\s+best|the\s+greatest|the\s+worst|the\s+only|the\s+fastest|the\s+strongest|the\s+first|the\s+most|a\s+world\s+champion|world\s+champion|super\s+human|an\s+animal|unbeatable|untouchable)\b",
        # Shocking ultimatum / threat / conflict: 'you have to put me to sleep', 'i will kill', 'we will destroy'
        r"\b(?:you\s+have\s+to\s+put\s+me\s+to\s+sleep|put\s+me\s+to\s+sleep|never\s+back\s+down|you\s+messed\s+up)\b",
        # Shocking revelation:
        r"\b(?:the\s+truth\s+is|the\s+secret\s+is|nobody\s+knows|nobody\s+believes|this\s+is\s+illegal|this\s+is\s+insane)\b",
    ]
    for pat in declarative_patterns:
        if re.search(pat, clean_str):
            return True

    return False


def db_to_linear(db: float) -> float:
    return float(10.0 ** (float(db) / 20.0))


def _synthesize_samples(kind: str, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Load studio asset or deterministic pure-NumPy synthesis of broadcast-grade SFX."""
    asset_file = Path(__file__).parent / "sound_assets" / f"{kind}.wav"
    if asset_file.exists():
        from scipy.io import wavfile
        file_sr, data = wavfile.read(str(asset_file))
        if data.ndim == 1:
            data = np.column_stack([data, data])
        return data.astype(np.int16)

    spec = SFX_SPECS.get(kind) or RETENTION_SFX_SPECS[kind]
    n = int(round(spec["duration_s"] * sr))
    t = np.linspace(0.0, spec["duration_s"], n, endpoint=False, dtype=np.float64)
    rng = np.random.default_rng(abs( int(hashlib.sha256(kind.encode()).hexdigest()[:8], 16) ))

    if kind == "soft_impact":
        # Pitch-dropping sub thump (115Hz -> 42Hz) + soft transient click
        freq = 42.0 + 73.0 * np.exp(-t * 18.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        body = np.sin(phase) * np.exp(-t * 9.5)
        click = np.sin(2.0 * np.pi * 280.0 * t) * np.exp(-t * 55.0) * 0.25
        sig = body + click
    elif kind == "clean_whoosh":
        # Band-swept filtered noise with smooth bell envelope
        noise = rng.standard_normal(n)
        window = np.sin(np.pi * t / spec["duration_s"]) ** 1.8
        mod = np.sin(2.0 * np.pi * (180.0 + 420.0 * (t / spec["duration_s"])) * t)
        kernel = np.hanning(31)
        kernel /= kernel.sum()
        filtered = np.convolve(noise * (0.65 + 0.35 * mod), kernel, mode="same")
        sig = filtered * window
    elif kind == "subtle_riser":
        # Gentle upward harmonic sweep (140Hz -> 520Hz) with soft air
        freq = 140.0 + 380.0 * ((t / spec["duration_s"]) ** 2.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        env = (t / spec["duration_s"]) ** 1.6 * np.exp(-np.maximum(0.0, t - (spec["duration_s"] - 0.06)) * 45.0)
        sig = (0.75 * np.sin(phase) + 0.25 * np.sin(2.0 * phase)) * env
    elif kind == "callout_pop":
        # Crisp UI bubble pop (320Hz -> 680Hz short sine envelope)
        freq = 320.0 + 360.0 * np.exp(-t * 28.0)
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        env = np.exp(-t * 20.0) * (1.0 - np.exp(-t * 220.0))
        sig = np.sin(phase) * env
    elif kind == "hook_tension_riser":
        # Dynamic upward frequency sweep (220Hz -> 3200Hz) with subtle harmonic saturation
        # and smooth rise envelope calibrated for high-retention 0.0s - 3.0s hook
        freq = 220.0 * np.exp(np.log(3200.0 / 220.0) * (t / spec["duration_s"]))
        phase = 2.0 * np.pi * np.cumsum(freq) / sr
        env = (t / spec["duration_s"]) ** 1.8 * np.exp(-np.maximum(0.0, t - (spec["duration_s"] - 0.15)) * 30.0)
        noise = rng.standard_normal(n) * 0.12 * (t / spec["duration_s"]) ** 2.0
        sig = (0.60 * np.sin(phase) + 0.25 * np.sin(2.0 * phase) + 0.15 * np.sin(3.0 * phase) + noise) * env
    else:
        raise ValueError(f"Unsupported SFX kind: {kind}")

    peak = float(np.max(np.abs(sig))) or 1.0
    sig = (sig / peak) * 0.85  # headroom inside asset file; track gain_db controls mix level
    stereo = np.column_stack([sig, sig])
    return np.clip(np.round(stereo * 32767.0), -32767, 32767).astype(np.int16)


def ensure_sfx_assets(cache_dir: Path | None = None, include_retention: bool = False) -> dict[str, dict[str, Any]]:
    """Ensure deterministic 48kHz 16-bit stereo WAV assets exist and return path + sha256 metadata."""
    base_dir = cache_dir or (config.home_dir() / "cache" / "sfx_v1")
    base_dir.mkdir(parents=True, exist_ok=True)
    pack_dir = Path("/data/.ideogen/cache/sfx_pack_v1")
    catalog: dict[str, dict[str, Any]] = {}
    specs = {**SFX_SPECS, **(RETENTION_SFX_SPECS if include_retention else {})}
    for kind, spec in specs.items():
        wav_path = base_dir / f"{kind}.wav"
        pack_wav = pack_dir / f"{kind}.wav"
        if pack_wav.is_file() and pack_wav.stat().st_size >= 256:
            import shutil
            shutil.copyfile(pack_wav, wav_path)
        elif not wav_path.is_file() or wav_path.stat().st_size < 256:
            pcm = _synthesize_samples(kind, SAMPLE_RATE)
            with wave.open(str(wav_path), "wb") as wf:
                wf.setnchannels(2)
                wf.setsampwidth(2)
                wf.setframerate(SAMPLE_RATE)
                wf.writeframes(pcm.tobytes())
        sha = hashlib.sha256(wav_path.read_bytes()).hexdigest()
        catalog[kind] = {
            "kind": kind,
            "asset": str(wav_path),
            "sha256": sha,
            "duration_ms": round(spec["duration_s"] * 1000),
            "default_gain_db": spec["gain_db"],
            "role": spec["role"],
        }
    return catalog


def _overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return min(a_end, b_end) > max(a_start, b_start)


def apply_timeline_sound_design(timeline, words, events, *, project_dir, beats_output_s=()):
    """Apply the same configured soundtrack policy to generation and re-export."""
    from .artifact_paths import require_creative_asset

    overrides = (timeline.get("generation_config_snapshot") or {}).get("user_overrides") or {}
    enabled = overrides.get("enable_sound_design", True) is not False
    music = overrides.get("music_asset") if enabled else None
    if music:
        music = str(require_creative_asset(project_dir, music, "Music file"))
    preferences = ((timeline.get("learned_style_plan") or {}).get("preferences") or {}).get("audio_preferences") or {}
    rate = preferences.get("sfx_events_per_10s") or {}
    value = rate.get("value") if rate.get("state") in {"CONFIRMED", "SUPPORTED"} else None
    return build_sound_design_plan(
        timeline=timeline, words=words, events=events, beats_output_s=beats_output_s,
        enabled=enabled, max_sfx_per_10s=float(value) if isinstance(value, (int, float)) else 1.5,
        music_asset=music, retention_riser=overrides.get("enable_retention_riser", "auto"),
    )


def build_sound_design_plan(
    *,
    timeline: dict[str, Any],
    words: list[Any],
    events: list[dict[str, Any]],
    beats_output_s: list[float] | tuple[float, ...] = (),
    cache_dir: Path | None = None,
    enabled: bool = True,
    max_sfx_per_10s: float = 1.5,
    music_asset: str | None = None,
    music_gain_db: float = -20.0,
    retention_riser: bool | str = False,
) -> dict[str, Any]:
    """Populate `timeline['tracks']['sfx']` and `timeline['tracks']['music']` under strict speech protection."""
    decisions = timeline.setdefault("editorial_decisions", {})
    suppressed: list[dict[str, Any]] = decisions.setdefault("sfx_suppressed", [])
    scheduled: list[dict[str, Any]] = decisions.setdefault("sfx_scheduled", [])

    if not enabled:
        return {"scheduled": [], "suppressed": suppressed, "music": []}

    duration_ms = int(timeline.get("duration_ms") or 0)
    if duration_ms <= 0:
        return {"scheduled": [], "suppressed": suppressed, "music": []}

    if retention_riser == "auto" or retention_riser is None:
        use_riser = is_shocking_declaration(words)
    else:
        use_riser = bool(retention_riser)
    catalog = ensure_sfx_assets(cache_dir=cache_dir, include_retention=use_riser)

    layout_trans_count = sum(
        1 for ev in ((timeline.get("layout_plan") or {}).get("events") or [])
        if float(ev.get("start_s", 0)) >= 0.5 and ev.get("layout_id") in {"split_top_broll", "split_bottom_broll", "full_broll", "tight_subject"}
    )
    max_count = max(1 + layout_trans_count, min(6, int(math.ceil((duration_ms / 10000.0) * float(max_sfx_per_10s)))))

    # Protected intervals:
    # 1. Vocal reactions (laugh, applause, gasp, cheer) + 250ms pad
    reaction_spans = [
        (max(0, round(float(e.get("start", 0)) * 1000) - 250), round(float(e.get("end", 0)) * 1000) + 250)
        for e in (events or [])
        if str(e.get("type") or "").lower() in VOCAL_REACTION_TYPES
    ]
    # 2. Emphasized spoken words ±120ms safety margin
    emphasized_word_spans = [
        (
            max(0, round(float(getattr(w, "start", w.get("start_ms", 0) / 1000 if isinstance(w, dict) else 0)) * 1000) - SPEECH_PROTECT_PAD_MS),
            round(float(getattr(w, "end", w.get("end_ms", 0) / 1000 if isinstance(w, dict) else 0)) * 1000) + SPEECH_PROTECT_PAD_MS,
            str(getattr(w, "text", w.get("text", "") if isinstance(w, dict) else "")),
        )
        for w in (words or [])
        if getattr(w, "emphasized", w.get("emphasized", False) if isinstance(w, dict) else False)
    ]

    # Candidate editorial moments in output-time ms
    candidates: list[dict[str, Any]] = []

    # (a0) Hook tension riser for high-retention opening (declarations only; no hit)
    if use_riser and duration_ms >= 2000:
        candidates.append({"start_ms": 0, "kind": "hook_tension_riser", "trigger": "retention_hook_riser", "priority": 1})

    # (a) Hook entry (if headline exists and not using riser, subtle impact near clip start if requested or declarative)
    if timeline.get("tracks", {}).get("headline") and not use_riser and (retention_riser is False or is_shocking_declaration(words)):
        candidates.append({"start_ms": 80, "kind": "soft_impact", "trigger": "hook_headline_entry", "priority": 1})

    # (b) Visual callout card pop entries
    for ov in timeline.get("tracks", {}).get("overlay") or []:
        if (ov.get("provenance") or {}).get("source") == "verified_transcript_callout_v1":
            candidates.append({
                "start_ms": max(0, int(ov["start_ms"]) - 40),
                "kind": "callout_pop",
                "trigger": f"callout:{ov['id']}",
                "priority": 1,
            })

    # (c) Dynamic layout transitions (split_top_broll / full_broll / tight_subject entries)
    for ev in (timeline.get("layout_plan") or {}).get("events") or []:
        start_ms = round(float(ev.get("start_s", 0)) * 1000)
        if start_ms >= 500 and ev.get("layout_id") in {"split_top_broll", "split_bottom_broll", "full_broll", "tight_subject"}:
            candidates.append({
                "start_ms": max(0, start_ms - 60),
                "kind": "clean_whoosh",
                "trigger": f"layout_transition:{ev.get('layout_id')}",
                "priority": 2,
            })

    # (d) Meaningful beat punches
    for beat_s in beats_output_s or ():
        beat_ms = round(float(beat_s) * 1000)
        if 800 <= beat_ms <= duration_ms - 500:
            candidates.append({
                "start_ms": beat_ms,
                "kind": "soft_impact",
                "trigger": f"beat_punch:{beat_ms}ms",
                "priority": 3,
            })

    candidates.sort(key=lambda c: (c["start_ms"], c["priority"]))
    last_start_ms = -MIN_SFX_COOLDOWN_MS

    for cand in candidates:
        if len(scheduled) >= max_count:
            suppressed.append({**cand, "reason": "max_sfx_density_cap_reached"})
            continue
        spec = catalog[cand["kind"]]
        start_ms = int(cand["start_ms"])
        end_ms = min(duration_ms, start_ms + int(spec["duration_ms"]))
        if end_ms - start_ms < 120:
            continue
        is_hook_hit = str(cand.get("trigger") or "") == "retention_hook_hit"
        eff_cooldown = 0 if is_hook_hit else (1200 if str(cand.get("trigger") or "").startswith("layout_transition:") else MIN_SFX_COOLDOWN_MS)
        if not is_hook_hit and start_ms - last_start_ms < eff_cooldown:
            suppressed.append({**cand, "reason": "cooldown_active"})
            continue
        if any(_overlaps(start_ms, end_ms, r_a, r_b) for r_a, r_b in reaction_spans):
            suppressed.append({**cand, "reason": "protected_vocal_reaction"})
            continue

        # Check overlap with emphasized words (±120ms); allow shifting up to 160ms earlier if that clears the word
        overlapping_word = next(
            (w_text for w_a, w_b, w_text in emphasized_word_spans if _overlaps(start_ms, end_ms, w_a, w_b)),
            None,
        )
        attenuated_for_speech = False
        if overlapping_word is not None:
            shifted_start = max(0, start_ms - 160)
            shifted_end = shifted_start + int(spec["duration_ms"])
            still_overlaps = any(_overlaps(shifted_start, shifted_end, w_a, w_b) for w_a, w_b, _ in emphasized_word_spans)
            if not still_overlaps and shifted_start - last_start_ms >= eff_cooldown:
                start_ms, end_ms = shifted_start, shifted_end
            elif int(cand.get("priority", 3)) <= 2 and start_ms - last_start_ms >= eff_cooldown:
                # High-priority hook/transition cues are ducked (-5 dB) under speech rather than dropped
                attenuated_for_speech = True
            else:
                suppressed.append({
                    **cand,
                    "reason": "speech_protection_emphasized_word",
                    "protected_word": overlapping_word,
                })
                continue

        # Retention hook riser & impact hit are intentional cinematic focal points - do not duck them
        is_retention_hook = str(cand.get("trigger") or "") in {"retention_hook_riser", "retention_hook_hit"}
        if is_retention_hook:
            attenuated_for_speech = False

        gain_db = float(spec["default_gain_db"]) - (5.0 if attenuated_for_speech else 0.0)
        item = {
            "id": f"sfx-{len(scheduled) + 1:02d}-{cand['kind']}",
            "kind": cand["kind"],
            "asset": spec["asset"],
            "sha256": spec["sha256"],
            "start_ms": start_ms,
            "end_ms": end_ms,
            "gain_db": gain_db,
            "gain": round(db_to_linear(gain_db), 5),
            "trigger": cand["trigger"],
            "provenance": {
                "source": "procedural_sound_design_v1",
                "version": VERSION,
                "sha256": spec["sha256"],
            },
        }
        timeline["tracks"].setdefault("sfx", []).append(item)
        scheduled.append(item)
        last_start_ms = start_ms

    # Optional music bed with sidechain ducking metadata
    music_items: list[dict[str, Any]] = []
    if music_asset and Path(music_asset).is_file():
        music_item = {
            "id": "music-bed-01",
            "asset": str(music_asset),
            "start_ms": 0,
            "end_ms": duration_ms,
            "gain_db": float(music_gain_db),
            "gain": round(db_to_linear(music_gain_db), 5),
            "ducking_db": -10.0,
            "fade_in_ms": 350,
            "fade_out_ms": min(800, max(200, duration_ms // 5)),
            "provenance": {"source": "user_or_style_music_bed", "version": VERSION},
        }
        timeline["tracks"].setdefault("music", []).append(music_item)
        music_items.append(music_item)

    return {"scheduled": scheduled, "suppressed": suppressed, "music": music_items}
