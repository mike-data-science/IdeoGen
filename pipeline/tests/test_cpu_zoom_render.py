"""Real FFmpeg regression for software crop-size changes with an image overlay."""
import json
import subprocess

from PIL import Image

from ideogen_pipeline import edit_timeline, generation_config
from ideogen_pipeline.render import ffmpeg_bin, renderer


def test_cpu_zoom_and_overlay_finish_with_original_duration(tmp_path, monkeypatch):
    source = tmp_path / 'source.mp4'
    subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-y',
                    '-f', 'lavfi', '-i', 'testsrc2=size=320x240:rate=25:duration=4',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:duration=4',
                    '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', str(source)],
                   check=True, capture_output=True, timeout=20)
    logo = tmp_path / 'logo.png'
    Image.new('RGB', (24, 24), 'red').save(logo)
    config = generation_config.system_default_config()
    config['captions']['enabled'] = False
    config['user_overrides'] = {'logo': {'enabled': True, 'asset': str(logo)}}
    trajectory = {'fps': 25, 'frames': [[20, 0, 134, 240]] * 25
                  + [[40, 24, 108, 192]] * 25 + [[60, 48, 80, 144]] * 25
                  + [[80, 0, 134, 240]] * 25}
    timeline = edit_timeline.resolve_timeline(config=config, media_path=str(source),
                 clip_start=0, clip_end=4, retained_ranges=[(0, 4)], words=[], events=[],
                 trajectory=trajectory, source_job_id='fixture', generation_run_id=None,
                 source_width=320, source_height=240)
    timeline['render_profile'] = {'id': 'test_preview', 'width': 180, 'height': 320}
    monkeypatch.setattr(renderer, 'OUT_W', 180)
    monkeypatch.setattr(renderer, 'OUT_H', 320)
    monkeypatch.setattr(renderer, 'cuda_scale_available', lambda: False)
    monkeypatch.setattr(renderer, 'nvenc_available', lambda: False)
    monkeypatch.setattr(renderer, 'videotoolbox_available', lambda: False)
    output = tmp_path / 'output.mp4'
    renderer.render_timeline(timeline, output, None, None, timeout=10)
    check = renderer.verify_output(output, 4)
    assert check['ok'], check
    assert (check['width'], check['height']) == (180, 320)
    probe = subprocess.run([ffmpeg_bin.ffprobe(), '-v', 'error', '-select_streams', 'v:0',
                            '-count_frames', '-show_entries', 'stream=nb_read_frames',
                            '-of', 'json', str(output)],
                           capture_output=True, text=True, check=True, timeout=10)
    assert int(json.loads(probe.stdout)['streams'][0]['nb_read_frames']) == 100
    assert abs(check['duration'] - 4) < .08 and check['av_sync_delta'] < .08
    # The fix must retain actual zoom geometry rather than flattening every crop.
    assert timeline['tracks']['video'][0]['camera']['frames'] == trajectory['frames']
