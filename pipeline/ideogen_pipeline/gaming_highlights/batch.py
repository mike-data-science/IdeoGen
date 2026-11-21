"""Completed-stream batch runner with per-source failures and resumable outputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from ..ingest import ytdlp
from .media import save_json


def preflight(source, *, direct=False):
    args = [str(ytdlp.ensure_ytdlp(lambda *_: None)), '--dump-single-json', '--no-playlist',
            '--socket-timeout', '10', '--retries', '0', '--extractor-retries', '0',
            *ytdlp._js_runtime_args(), *ytdlp._cookie_args()]
    cookie = ytdlp._cookie_file()
    if cookie and not ytdlp._cookie_args():
        args += ['--cookies', str(cookie)]
    args += ['--proxy', ''] if direct else ytdlp._proxy_args()
    try:
        process = subprocess.run([*args, source['url']], capture_output=True, text=True, timeout=45)
        if process.returncode:
            return {**source, 'status': 'blocked', 'reason': ytdlp._clean_error(process.stderr) or 'Metadata unavailable'}
        meta = json.loads(process.stdout)
        if meta.get('live_status') != 'was_live':
            return {**source, 'status': 'excluded', 'reason': 'Full metadata does not confirm a finished livestream'}
        return {**source, 'status': 'ready', 'metadata': {k: meta.get(k) for k in
                ('id', 'title', 'channel', 'duration', 'live_status', 'webpage_url')}}
    except (subprocess.TimeoutExpired, ValueError, OSError) as error:
        return {**source, 'status': 'blocked', 'reason': type(error).__name__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--direct', action='store_true')
    parser.add_argument('--preflight-only', action='store_true')
    parser.add_argument('--top', type=int, default=3)
    args = parser.parse_args()
    sources = json.loads(args.manifest.read_text())['sources']
    if not 1 <= len(sources) <= 20:
        parser.error('Batch must contain 1–20 sources')
    args.output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda s: preflight(s, direct=args.direct), sources))
    save_json(args.output / 'batch.json', results)
    if not args.preflight_only:
        from .__main__ import main as run_source
        compilation_pieces, chapters, elapsed, creator_counts = [], [], 0., {}
        for source in results:
            if source['status'] != 'ready':
                continue
            parameters = [source['url'], '--output', str(args.output / source['id']),
                          '--top', str(args.top), '--editorial', '--render', '--compilation']
            if args.direct:
                parameters.append('--direct')
            if source.get('chat_path'):
                parameters += ['--chat', source['chat_path']]
            if source.get('facecam'):
                parameters += ['--facecam', ','.join(map(str, source['facecam']))]
            try:
                run_source(parameters)
                source['status'] = 'rendered_review_required'
                moments = json.loads((args.output / source['id'] / 'moments.json').read_text())['moments']
                eligible = [m for m in moments if m.get('kind') in ('funny', 'reaction')][:2]
                for moment in eligible:
                    creator = source.get('channel_id') or source.get('channel') or source['id']
                    if creator_counts.get(creator, 0) >= 2:
                        continue
                    piece = args.output / source['id'] / 'landscape' / (moment['id'] + '.mp4')
                    duration = moment['end'] - moment['start']
                    if piece.is_file() and elapsed + duration <= 600:
                        compilation_pieces.append(piece)
                        chapters.append({'output_start_s': elapsed, 'creator': source.get('channel'),
                                         'source_url': source['url'], 'moment': moment})
                        elapsed += duration
                        creator_counts[creator] = creator_counts.get(creator, 0) + 1
            except Exception as error:
                source.update(status='failed', reason=f'{type(error).__name__}: {error}')
            save_json(args.output / 'batch.json', results)
        if len(compilation_pieces) >= 2:
            from .render import compile_landscape
            compile_landscape(compilation_pieces, args.output / 'creator-reactions-compilation.mp4')
            save_json(args.output / 'compilation-chapters.json', chapters)
    print(json.dumps({status: sum(r['status'] == status for r in results)
                      for status in sorted({r['status'] for r in results})}))


if __name__ == '__main__':
    main()
