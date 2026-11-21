"""Audio-first gaming CLI. Run python -m ideogen_pipeline.gaming_highlights --help."""
import argparse
import hashlib
import json
from pathlib import Path
from . import media, signals
from .render import render_short, render_landscape, compile_landscape


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", help="A finished VOD URL or a local saved job directory")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--chat", type=Path)
    parser.add_argument("--language", default=None)
    parser.add_argument("--direct", action="store_true", help="Use a direct connection instead of the configured proxy")
    parser.add_argument("--top", type=int, default=3)
    parser.add_argument("--facecam", help="Normalized x,y,width,height of the source camera panel")
    parser.add_argument("--render", action="store_true")
    parser.add_argument('--editorial', action='store_true', help='Review proposals with local Qwen before rendering')
    parser.add_argument('--compilation', action='store_true', help='Also render a landscape highlights compilation')
    args = parser.parse_args(argv)
    if not 1 <= args.top <= 12:
        parser.error('--top must be between 1 and 12')
    if args.compilation and not args.render:
        parser.error('--compilation requires --render')
    folder = args.output
    folder.mkdir(parents=True, exist_ok=True)
    identity = folder / 'request.json'
    if identity.exists() and json.loads(identity.read_text()).get('source') != args.source:
        raise ValueError('Output directory belongs to another source')
    media.save_json(identity, {'source': args.source, 'language': args.language, 'top': args.top,
                              'editorial': args.editorial, 'facecam': args.facecam})
    source = Path(args.source)
    if source.is_dir():
        ingest = json.loads((source / "ingest.json").read_text())["data"]
        local_media = Path(ingest["media_path"])
        if not local_media.is_absolute():
            local_media = source / local_media
        audio = source / ingest.get("audio_path", "audio16k.wav")
        if not audio.exists():
            audio = media.analysis_audio(local_media, folder)
    else:
        local_media = None
        from .batch import preflight
        status = preflight({'url': args.source}, direct=args.direct)
        media.save_json(folder / 'source-status.json', status)
        if status['status'] != 'ready':
            raise RuntimeError(status['reason'])
        downloaded = media.download(args.source, folder, audio_only=True, direct=args.direct)
        audio = media.analysis_audio(downloaded, folder)
    chat_path, chat_status = args.chat, {'status': 'provided' if args.chat else 'not_supplied_for_local_source'}
    if chat_path is None and local_media is None:
        chat_path, chat_status = media.download_chat(args.source, folder, direct=args.direct)
    media.save_json(folder / 'chat-status.json', chat_status)
    rms = media.levels(audio)
    chat = signals.chat_buckets(chat_path, len(rms))
    transcript_path = folder / "transcript.json"
    document = media.transcribe(audio, transcript_path, language=args.language)
    moments = signals.propose_moments(rms, document["segments"], chat, top=24 if args.editorial else args.top)
    signals.attach_chat_context(moments, chat_path)
    media.save_json(folder / 'proposals.json', moments)
    if args.editorial:
        from .editorial import select
        moments, evidence = select(moments, limit=args.top)
        media.save_json(folder / 'editorial.json', evidence)
    for item in moments:
        item.update(source_url=args.source, source_id=hashlib.sha256(args.source.encode()).hexdigest()[:16])
    media.save_json(folder / "moments.json", {"source": args.source, "language": document["language"],
        "signals": {"audio": True, "chat": chat["available"]}, "moments": moments,
        "selection_status": "signal_proposals_require_editorial_review"})
    if args.render:
        facecam = [float(n) for n in args.facecam.split(",")] if args.facecam else None
        results = []
        landscape = []
        for item in moments:
            acquired = local_media or media.download(args.source, folder, interval=(item["start"], item["end"]), direct=args.direct)
            results.append(render_short(acquired, folder / "clips", item, document["segments"],
                source_start=0. if local_media else item["start"], facecam=facecam))
            if args.compilation:
                landscape.append(render_landscape(acquired, folder / 'landscape' / (item['id'] + '.mp4'), item,
                    source_start=0. if local_media else item['start']))
        media.save_json(folder / "delivery.json", results)
        if len(landscape) >= 2:
            compile_landscape(landscape, folder / 'compilation.mp4')


if __name__ == "__main__":
    main()
