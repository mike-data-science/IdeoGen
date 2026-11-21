import subprocess
from types import SimpleNamespace

import pytest

from ideogen_pipeline.render import ffmpeg_bin, loudness
from ideogen_pipeline.render.loudness import normalize_final_mix


@pytest.mark.parametrize('volume', [.015, .8])
def test_final_mix_hits_target_and_preserves_encoded_video(tmp_path, volume):
    output = tmp_path / 'clip.mp4'
    subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-f', 'lavfi', '-i',
                    'color=c=blue:s=160x90:r=25:d=6', '-f', 'lavfi', '-i',
                    f'sine=frequency=440:sample_rate=48000:duration=6,volume={volume}',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', str(output)],
                   check=True, capture_output=True, timeout=20)
    def video_hash():
        return subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-i', str(output),
                               '-map', '0:v:0', '-c:v', 'copy', '-f', 'hash', '-hash', 'sha256', '-'],
                              capture_output=True, text=True, check=True, timeout=10).stdout
    before = video_hash()
    measured = normalize_final_mix(output)
    assert abs(measured['after']['input_i'] + 14) <= .5
    assert measured['after']['input_tp'] <= -.8
    assert video_hash() == before


def test_final_mix_limits_transients_when_gain_alone_misses_target(tmp_path, monkeypatch):
    output = tmp_path / 'clip.mp4'
    output.write_bytes(b'original')
    readings = iter([
        {'input_i': -14.73, 'input_tp': -.83, 'input_lra': 2.6,
         'input_thresh': -24.98, 'target_offset': .52},
        {'input_i': -14.91, 'input_tp': -.57},
        {'input_i': -15.45, 'input_tp': -2.32},
        {'input_i': -14.22, 'input_tp': -1.35},
    ])
    monkeypatch.setattr(loudness, 'measure', lambda *_: next(readings))
    commands = []

    def run(command, **kwargs):
        commands.append(command)
        assert output.read_bytes() == b'original'
        (output.parent / command[-1]).write_bytes(b'processed')
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(loudness.subprocess, 'run', run)
    result = normalize_final_mix(output)

    assert result['encoding_attempts'] == 3
    assert result['after'] == {'input_i': -14.22, 'input_tp': -1.35}
    first, second, fallback = [cmd[cmd.index('-af') + 1] for cmd in commands[1:]]
    assert first == 'volume=0.0000dB'
    assert second == 'volume=-0.5300dB'
    assert fallback.startswith('volume=0.9200dB,aresample=192000,alimiter=')
    assert all(cmd[cmd.index('-c:v') + 1] == 'copy' for cmd in commands[1:])
    assert output.read_bytes() == b'processed'
