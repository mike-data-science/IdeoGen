"""Bounded media acquisition using the project's managed downloader."""
import json
import math
import subprocess
from pathlib import Path
import numpy as np
from ..ingest import ytdlp
from ..render.ffmpeg_bin import ffmpeg, ffprobe


def save_json(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def download(url, folder, *, audio_only=False, interval=None, direct=False):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    identity = folder / 'source.json'
    if identity.exists() and json.loads(identity.read_text()).get('url') != url:
        raise ValueError('Output directory belongs to a different source')
    save_json(identity, {'url': url})
    if audio_only == bool(interval):
        raise ValueError("Choose audio-only analysis or a bounded video interval")
    if interval and not (all(math.isfinite(t) for t in interval) and 0 <= interval[0] < interval[1]):
        raise ValueError("Invalid source interval")
    name = "analysis.mka" if audio_only else f"section-{round(interval[0] * 1000)}-{round(interval[1] * 1000)}.mkv"
    target = folder / name
    if target.is_file() and target.stat().st_size:
        return target
    temporary = folder / ("pending-" + name)
    args = ["--no-playlist", "--socket-timeout", "15", "--retries", "1", "--extractor-retries", "1",
            *ytdlp._js_runtime_args(), *ytdlp._cookie_args(), "--ffmpeg-location", ffmpeg()]
    args += ["--proxy", ""] if direct else ytdlp._proxy_args()
    cookies = ytdlp._cookie_file()
    if cookies and not ytdlp._cookie_args():
        args += ["--cookies", str(cookies)]
    if audio_only:
        args += ["-f", "bestaudio", "--remux-video", "mka"]
    else:
        a, b = interval
        args += ["-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                 "--download-sections", f"*{a:.3f}-{b:.3f}", "--force-keyframes-at-cuts",
                 "--merge-output-format", "mkv"]
    args += ["-o", str(temporary), url]
    ytdlp._run(ytdlp.ensure_ytdlp(lambda *_: None), args, inactivity_timeout=90)
    if not temporary.is_file() or not temporary.stat().st_size:
        raise RuntimeError("Download did not produce the expected media")
    result = subprocess.run([ffprobe(), '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(temporary)],
                            capture_output=True, text=True, check=True, timeout=60)
    info = json.loads(result.stdout)
    duration = float(info.get('format', {}).get('duration', 0))
    if not any(s.get('codec_type') == 'audio' for s in info.get('streams', [])) or duration <= 0:
        raise RuntimeError('Acquired section has no usable audio')
    if interval and abs(duration - (interval[1] - interval[0])) > 1.5:
        raise RuntimeError('Acquired video does not match the requested section duration')
    temporary.replace(target)
    return target


def analysis_audio(media, folder):
    target = Path(folder) / "analysis16k.wav"
    if not target.exists():
        temporary = target.with_name("pending-analysis16k.wav")
        subprocess.run([ffmpeg(), "-nostdin", "-y", "-v", "error", "-i", str(media), "-vn",
                        "-ac", "1", "-ar", "16000", str(temporary)], check=True, capture_output=True, timeout=1200)
        temporary.replace(target)
    return target


def download_chat(url, folder, *, direct=False):
    """An unavailable replay is explicit missing evidence, never a synthetic spike."""
    folder = Path(folder)
    existing = list(folder.glob('chat.live_chat.json'))
    if existing:
        return existing[0], {'status': 'cached_replay'}
    args = ['--no-playlist', '--skip-download', '--write-subs', '--sub-langs', 'live_chat',
            '--socket-timeout', '15', '--retries', '0', *ytdlp._js_runtime_args(), *ytdlp._cookie_args()]
    cookies = ytdlp._cookie_file()
    if cookies and not ytdlp._cookie_args():
        args += ['--cookies', str(cookies)]
    args += ['--proxy', ''] if direct else ytdlp._proxy_args()
    try:
        ytdlp._run(ytdlp.ensure_ytdlp(lambda *_: None),
                   [*args, '-o', str(folder / 'chat.%(ext)s'), url], inactivity_timeout=60)
    except ytdlp.YtDlpError as error:
        return None, {'status': 'unavailable', 'reason': str(error)}
    target = folder / 'chat.live_chat.json'
    return (target, {'status': 'downloaded_replay'}) if target.is_file() else (None, {'status': 'no_replay'})


def levels(path):
    import soundfile as sf
    values = []
    with sf.SoundFile(str(path)) as stream:
        if stream.samplerate != 16000 or stream.channels != 1:
            raise ValueError("Expected 16 kHz mono analysis audio")
        while True:
            samples = stream.read(16000, dtype="float32")
            if not len(samples):
                break
            values.append(20 * math.log10(max(1e-8, float(np.sqrt(np.mean(samples ** 2))))))
    return values


def transcribe(path, target, language=None, device="cuda"):
    if Path(target).is_file():
        cached = json.loads(Path(target).read_text())
        if cached.get('requested_language') == language:
            return cached
    import soundfile as sf
    from faster_whisper import WhisperModel, BatchedInferencePipeline
    from ..asr.stage import _point_caches_at_home
    _point_caches_at_home()
    audio, rate = sf.read(str(path), dtype="float32")
    if rate != 16000:
        raise ValueError("Transcription requires 16 kHz audio")
    from .. import config
    snapshots = config.models_dir() / 'hf/hub/models--mobiuslabsgmbh--faster-whisper-large-v3-turbo/snapshots'
    cached_models = sorted(p for p in snapshots.glob('*') if (p / 'model.bin').exists())
    model_name = str(cached_models[-1]) if cached_models else 'large-v3-turbo'
    model = BatchedInferencePipeline(WhisperModel(model_name, device=device,
        compute_type="float16" if device == "cuda" else "int8"))
    segments, info = model.transcribe(audio, language=language, word_timestamps=True, batch_size=8, beam_size=1)
    document = {"language": info.language, "requested_language": language, "timing_quality": "word_level_asr", "segments": [
        {"start": s.start, "end": s.end, "text": s.text, "words": [
            {"word": w.word.strip(), "start": w.start, "end": w.end} for w in s.words or []]}
        for s in segments]}
    save_json(target, document)
    return document
