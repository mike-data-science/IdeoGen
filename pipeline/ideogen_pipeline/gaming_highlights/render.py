"""Render selected moments through IDEOGEN's timeline, caption and audio tools."""
import json
import hashlib
import subprocess
from pathlib import Path
from .. import edit_timeline, gaming_split
from ..captions import ass
from ..candidates.clip_plan import synthesize_hook_headline
from ..generation_config import system_default_config
from ..ingest.normalize import probe
from ..render import renderer
from ..render.loudness import normalize_final_mix
from ..render.ffmpeg_bin import ffmpeg
from .media import save_json
from .signals import speech_units


def render_short(media, folder, moment, segments, *, source_start=0., facecam=None):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    out = folder / (moment["id"] + ".mp4")
    receipt = out.with_suffix(".json")
    stat = Path(media).stat()
    signature = hashlib.sha256(json.dumps({'media': str(Path(media).resolve()), 'size': stat.st_size,
        'mtime_ns': stat.st_mtime_ns, 'moment': moment, 'facecam': facecam,
        'source_start': source_start, 'segments': segments}, sort_keys=True).encode()).hexdigest()
    if out.exists() and receipt.exists():
        cached = json.loads(receipt.read_text())
        if cached.get('request_hash') == signature:
            return cached
    info = probe(Path(media))
    start, end = moment["start"] - source_start, moment["end"] - source_start
    if start < -0.1 or end > info.duration_sec + .3:
        raise ValueError("Moment does not fit the acquired source section")
    start = max(0., start)
    words = [ass.Word(text=w["word"], start=w["start"] - moment["start"], end=w["end"] - moment["start"])
             for s in speech_units(segments) for w in s.get("words", [])
             if moment["start"] <= w["start"] < moment["end"]]
    text = " ".join(w.text for w in words)
    hook = synthesize_hook_headline(text or moment.get("transcript", ""))
    configuration = system_default_config()
    configuration["title_hook"].update(enabled=False)
    configuration["captions"].update(enabled=bool(words), preset_id="dylan_base")
    configuration["broll"]["mode"] = "off"
    trajectory = {"fps": 30, "frames": [[0, 0, info.width, info.height]], "cuts": []}
    timeline = edit_timeline.resolve_timeline(
        config=configuration, media_path=str(Path(media).resolve()), clip_start=start, clip_end=end,
        retained_ranges=[(start, end)], words=words, events=[], trajectory=trajectory,
        source_job_id=moment.get("source_id", "gaming-highlights"), generation_run_id=None,
        candidate_id=moment["id"], source_width=info.width, source_height=info.height)
    if facecam:
        gaming_split.attach(timeline, {"mode": "facecam_game", "facecam": facecam,
                                      "top_share": .4, "gameplay_view": "center", "adaptive_fit": False})
    else:
        timeline["render_profile"] = {"id": "gaming_fit_1080", "width": 1080, "height": 1920}
        timeline["tracks"]["video"][0]["viewport"].update(fit_mode="fit")
    caption = timeline["tracks"].get("captions", [])
    ass_path = out.with_suffix(".ass")
    if caption:
        ass_path.write_text(ass.build_ass(words, [], preset_name="dylan_base", style=caption[0]["style"]), encoding="utf-8")
    pending = out.with_name("pending-" + out.name)
    renderer.render_timeline(timeline, pending, ass_path if caption else None, ass.FONTS_DIR)
    loudness = normalize_final_mix(pending)
    quality = renderer.verify_output(pending, end - start)
    if not quality["ok"]:
        raise RuntimeError(f"Rendered clip failed verification: {quality}")
    pending.replace(out)
    timeline["final_audio_loudness"] = loudness
    edit_timeline.save_timeline(timeline, out.with_suffix(".edit_timeline.json"))
    result = {"file": str(out), 'request_hash': signature, "source_start": moment["start"], "source_end": moment["end"],
              'source_url': moment.get('source_url'), 'creator': moment.get('creator'),
              "title": hook, "signals": moment.get("signals", {}), "quality": quality,
              "loudness": loudness, "review_status": "needs_listening_review", "rights": "internal_only"}
    save_json(receipt, result)
    out.with_suffix(".txt").write_text(f"{hook}\nSource: {moment.get('source_url', '')}\nCreator: {moment.get('creator', '')}\n", encoding="utf-8")
    return result


def compile_landscape(pieces, target):
    """Join homogeneous rendered landscape excerpts in a recorded editorial order."""
    if len(pieces) < 2:
        raise ValueError("A compilation needs at least two excerpts")
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    information = [probe(Path(path)) for path in pieces]
    if len({(p.width, p.height, round(p.fps, 2), p.video_codec) for p in information}) != 1:
        raise ValueError('Compilation excerpts must have matching video formats')
    expected_duration = sum(p.duration_sec for p in information)
    playlist = target.with_suffix(".concat.txt")
    for path in pieces:
        if "\n" in str(path) or "'" in str(path):
            raise ValueError("Unsupported compilation path")
    playlist.write_text("".join(f"file '{Path(path).resolve()}'\n" for path in pieces))
    pending = target.with_name("pending-" + target.name)
    subprocess.run([ffmpeg(), "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(playlist), '-c:v', 'copy', '-af', 'aresample=async=1:first_pts=0',
                    '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-t', str(expected_duration),
                    "-movflags", "+faststart", str(pending)],
                   check=True, capture_output=True, timeout=180)
    result = normalize_final_mix(pending, peak=-1.2)
    quality = renderer.verify_output(pending, expected_duration)
    if not quality['ok']:
        raise RuntimeError(f'Compilation failed verification: {quality}')
    pending.replace(target)
    save_json(target.with_suffix(".json"), {"file": str(target), "pieces": [str(p) for p in pieces],
                                         "loudness": result, 'quality': quality, "rights": "internal_only",
                                         "review_status": "needs_listening_review"})
    return target


def render_landscape(media, target, moment, *, source_start=0.):
    """Keep the whole gameplay frame for long-form compilations; preserve source audio."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    start, duration = moment['start'] - source_start, moment['end'] - moment['start']
    if start < -.1 or duration <= 0:
        raise ValueError('Invalid landscape source bounds')
    pending = target.with_name('pending-' + target.name)
    subprocess.run([ffmpeg(), '-nostdin', '-y', '-v', 'error', '-ss', str(max(0., start)),
        '-i', str(media), '-t', str(duration), '-map', '0:v:0', '-map', '0:a:0',
        '-vf', 'scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30',
        '-c:v', 'libx264', '-preset', 'fast', '-crf', '20', '-c:a', 'aac', '-ar', '48000', '-ac', '2',
        '-movflags', '+faststart', str(pending)], check=True, capture_output=True, timeout=600)
    quality = renderer.verify_output(pending, duration)
    if not quality['ok']:
        raise RuntimeError(f'Landscape excerpt failed verification: {quality}')
    pending.replace(target)
    save_json(target.with_suffix('.json'), {'source_start': moment['start'], 'source_end': moment['end'],
              'source_url': moment.get('source_url'), 'editorial_reason': moment.get('editorial_reason'),
              'quality': quality, 'rights': 'internal_only'})
    return target
