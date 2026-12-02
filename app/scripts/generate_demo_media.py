"""Create small, illustrative motion previews from bundled artwork; never analyzes media."""
from pathlib import Path
import shutil
import subprocess

root = Path(__file__).resolve().parents[1]
output = root / 'public' / 'demo-media'
output.mkdir(exist_ok=True)
ffmpeg = shutil.which('ffmpeg')
if not ffmpeg:
    raise SystemExit('FFmpeg is required to regenerate the bundled demo previews.')
artwork = {
    'conversation': ('interview-source.webp', 'interview-vertical.webp'),
    'gaming': ('gaming-source.webp', 'gaming-split.webp'),
    'football': ('football-source.webp', 'football-edit.webp'),
    'story': ('story.webp', 'story.webp'),
    'creative': ('kinetic.webp', 'kinetic.webp'),
    'interview': ('interview-hook.webp', 'interview-payoff.webp'),
}
for key, images in artwork.items():
    for index, (kind, seconds, size) in enumerate([('source', 120, (960, 540)), ('clip', 30, (360, 640))]):
        target = output / f'{key}-{kind}.mp4'
        if target.exists():
            continue
        source = root / 'public' / 'showcase-media' / 'frames' / images[index]
        if not source.is_file():
            raise FileNotFoundError(source)
        width, height = size
        effect = (f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},'
                  f"zoompan=z='min(zoom+0.0003,1.06)':d=1:s={width}x{height}:fps=6,setsar=1")
        subprocess.run([ffmpeg, '-nostdin', '-hide_banner', '-loglevel', 'error', '-n', '-loop', '1',
                        '-framerate', '6', '-i', str(source), '-t', str(seconds), '-vf', effect,
                        '-an', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '30', '-pix_fmt', 'yuv420p',
                        '-movflags', '+faststart', str(target)], check=True)
        print(f'Created illustrative preview: {target.name}', flush=True)
