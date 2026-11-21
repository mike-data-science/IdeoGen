import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from ideogen_pipeline.gaming_highlights import media, signals, editorial


def test_chat_replay_offsets_and_no_commenter_identity(tmp_path):
    path = tmp_path / 'chat.jsonl'
    renderer = {'authorName': {'simpleText': 'private-user'}, 'message': {'runs': [{'text': 'KEKW'}]}}
    action = {'addChatItemAction': {'item': {'liveChatTextMessageRenderer': renderer}}}
    rows = [{'replayChatItemAction': {'videoOffsetTimeMsec': '42000', 'actions': [action]}},
        {'content_offset_seconds': 44, 'message': {'body': '😂'}},
        {'content_offset_seconds': -1, 'message': {'body': 'ignore'}}]
    path.write_text('\n'.join(json.dumps(row) for row in rows))
    assert list(signals.chat_events(path)) == [(42., 'KEKW'), (44., '😂')]
    bucket = signals.chat_buckets(path, 100)
    assert bucket['available'] and bucket['counts'][4] == 2
    assert bucket['reaction_counts'][4] == 2


def test_chat_spike_has_explicit_preroll_and_missing_chat_is_not_evidence(tmp_path):
    path = tmp_path / 'chat.json'
    path.write_text(json.dumps([{'content_offset_seconds': 90, 'message': 'lol'} for _ in range(30)]))
    words = [{'word': 'Complete.', 'start': i, 'end': i + 1} for i in range(120)]
    segments = [{'words': words}]
    missing = signals.chat_buckets(None, 120)
    assert not missing['available']
    assert signals.propose_moments([-25.] * 120, segments, missing) == []
    result = signals.propose_moments([-25.] * 120, segments, signals.chat_buckets(path, 120), top=1)
    assert result[0]['peak_s'] == 70
    assert result[0]['signals']['chat_spike']
    assert result[0]['signals']['chat_pre_roll_s'] == 20
    signals.attach_chat_context(result, path)
    assert result[0]['chat_context'] == [{'source_time_s': 90., 'text': 'lol'}]


def test_repeated_asr_loop_does_not_become_caption_evidence():
    loops = [{'word': 'îmi', 'start': i, 'end': i + .1} for i in range(30)]
    assert signals.speech_units([{'words': loops}]) == []
    with pytest.raises(ValueError):
        signals.propose_moments([float('nan')] * 30, [], signals.chat_buckets(None, 30))


def test_audio_first_and_video_acquisition_never_fall_back_to_full_video(tmp_path, monkeypatch):
    commands = []
    monkeypatch.setattr(media.ytdlp, 'ensure_ytdlp', lambda *_: Path('/fake/yt-dlp'))
    monkeypatch.setattr(media.ytdlp, '_cookie_args', lambda: [])
    monkeypatch.setattr(media.ytdlp, '_cookie_file', lambda: None)
    monkeypatch.setattr(media.ytdlp, '_js_runtime_args', lambda: [])
    def acquire(binary, args, **kwargs):
        commands.append(args)
        Path(args[args.index('-o') + 1]).write_bytes(b'fake media')
    monkeypatch.setattr(media.ytdlp, '_run', acquire)
    monkeypatch.setattr(media.subprocess, 'run', lambda *a, **kw: SimpleNamespace(stdout=json.dumps(
        {'format': {'duration': 10}, 'streams': [{'codec_type': 'audio'}]})))
    media.download('https://example.com/vod', tmp_path, audio_only=True, direct=True)
    assert commands[-1][commands[-1].index('-f') + 1] == 'bestaudio'
    assert '--download-sections' not in commands[-1]
    media.download('https://example.com/vod', tmp_path, interval=(50, 60), direct=True)
    assert commands[-1][commands[-1].index('--download-sections') + 1] == '*50.000-60.000'
    with pytest.raises(ValueError, match='different source'):
        media.download('https://example.com/other', tmp_path, audio_only=True)
    assert len(commands) == 2


def test_bad_editorial_id_fails_closed(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass
        def json(self):
            return {'message': {'content': json.dumps({'selected': [
                {'id': 'invented', 'reason': 'invented event', 'kind': 'funny'}]})}}
    monkeypatch.setattr(editorial.httpx, 'post', lambda *a, **kw: Response())
    with pytest.raises(ValueError, match='Invalid or duplicate'):
        editorial.select([{'id': 'real', 'transcript': 'Supplied speech.', 'signals': {}}])
