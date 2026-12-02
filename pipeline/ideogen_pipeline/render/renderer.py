"""Clip renderer: one ffmpeg filter_complex per clip.

The sendcmd architecture (vendored from mutonby/openshorts punch_in.py +
reframe_v2.py, MIT): the director's per-frame trajectory array becomes a
deduped sendcmd command file driving a labeled crop filter — hard cuts are
just discontinuities in the same array, pans are smooth regions, punch-ins
already live in the w/h values. One decode, one encode:

    sendcmd → crop@c → scale 1080x1920 → subtitles burn → loudnorm

Deduping to change-points matters: a 45 s clip at 25 fps is 1125 frames and
writing every parameter every frame slows the filter measurably (openshorts'
own comment). Even dimensions everywhere — x264/NVENC reject odd ones.

Encoder tiers follow openshorts ffmpeg_utils.py: try hardware
(h264_videotoolbox on macOS), fall back to libx264, mapping quality between
CRF and the hardware encoder's bitrate model.
"""

from __future__ import annotations

import os
import logging
import math
import struct
import subprocess
import threading
import tempfile
import time
import zlib
from collections import deque
from collections.abc import Callable
from pathlib import Path

from ..edits.timeline import cut_metadata_by_gap
from . import ffmpeg_bin

OUT_W = 2160
OUT_H = 3840
X264_CRF = 19
VT_BITRATE = "10M"

_vt_checked: bool | None = None


def videotoolbox_available() -> bool:
    """Probe once: encode 0.2 s of black through h264_videotoolbox."""
    global _vt_checked
    if _vt_checked is None:
        proc = subprocess.run(
            [
                ffmpeg_bin.ffmpeg(), "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x240:d=0.2",
                "-c:v", "h264_videotoolbox", "-f", "null", "-",
            ],
            capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
        )
        _vt_checked = proc.returncode == 0
    return _vt_checked


_nvenc_checked: bool | None = None

def nvenc_available() -> bool:
    """Probe once: encode 0.2 s of black through h264_nvenc."""
    global _nvenc_checked
    if _nvenc_checked is None:
        proc = subprocess.run(
            [
                ffmpeg_bin.ffmpeg(), "-nostdin", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x240:d=0.2",
                "-c:v", "h264_nvenc", "-f", "null", "-",
            ],
            capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
        )
        _nvenc_checked = proc.returncode == 0
    return _nvenc_checked


_cuda_checked: bool | None = None

def _cuda_decode_available() -> bool:
    """Compatibility alias for callers of the old, ineffective decode probe."""
    return cuda_scale_available()


def cuda_scale_available() -> bool:
    """Exercise the upload/scale/download path, not a lavfi 'decode'."""
    global _cuda_checked
    if _cuda_checked is None:
        proc = subprocess.run(
            [
                ffmpeg_bin.ffmpeg(), "-nostdin", "-v", "error",
                "-f", "lavfi", "-i", "color=black:s=320x240:d=0.2",
                "-vf", "format=yuv420p,hwupload_cuda,scale_cuda=160:120,hwdownload,format=yuv420p",
                "-f", "null", "-",
            ],
            capture_output=True, timeout=60, stdin=subprocess.DEVNULL,
        )
        _cuda_checked = proc.returncode == 0
    return _cuda_checked


def scale_filter(width: int | None = None, height: int | None = None) -> str:
    width, height = width or OUT_W, height or OUT_H
    # CUDA also avoids the FFmpeg 6.1 software scaler stall when crop@c
    # changes dimensions during a punch-in. Captions still require CPU frames.
    if cuda_scale_available():
        return f"format=yuv420p,hwupload_cuda,scale_cuda={width}:{height},hwdownload,format=yuv420p"
    return f"scale={width}:{height},format=yuv420p"


def _run_ffmpeg(
    args: list[str], duration: float, timeout: float,
    progress: Callable[[float], None] | None,
    stall_timeout: float = 120.0,
) -> None:
    proc = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        stdin=subprocess.DEVNULL,
    )
    stderr_lines: deque[str] = deque(maxlen=200)
    last_advance = time.monotonic()
    last_values = {"frame": -1.0, "out_time_ms": -1.0}

    def read_stdout() -> None:
        nonlocal last_advance
        if proc.stdout is None:
            return
        for line in proc.stdout:
            key, _, value = line.partition("=")
            if key in last_values:
                try:
                    number = float(value)
                    if number > last_values[key]:
                        last_values[key] = number
                        last_advance = time.monotonic()
                except ValueError:
                    pass
            if key == "out_time_ms" and progress:
                try:
                    progress(min(1.0, max(0.0, float(value) / 1_000_000 / duration)))
                except ValueError:
                    pass

    def read_stderr() -> None:
        if proc.stderr is not None:
            stderr_lines.extend(proc.stderr)

    stdout_thread = threading.Thread(target=read_stdout, daemon=True)
    stderr_thread = threading.Thread(target=read_stderr, daemon=True)
    stdout_thread.start()
    stderr_thread.start()
    started = time.monotonic()
    try:
        while proc.poll() is None:
            now = time.monotonic()
            if now - started > timeout:
                raise RuntimeError(f"Render timed out after {timeout:.0f}s.")
            if now - last_advance > stall_timeout:
                raise RuntimeError(
                    f"Render stalled: FFmpeg made no frame/time progress for {stall_timeout:.0f}s. "
                    f"Last output time: {max(0, last_values['out_time_ms']) / 1_000_000:.1f}s."
                )
            try:
                proc.wait(timeout=min(0.5, stall_timeout, timeout))
            except subprocess.TimeoutExpired:
                pass
        returncode = proc.returncode
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    finally:
        stdout_thread.join(timeout=5)
        stderr_thread.join(timeout=5)
    if returncode != 0:
        raise RuntimeError(f"Render failed: {''.join(stderr_lines)[-800:]}")


def crop_boxes(frames: list[list[float]], src_w: int, src_h: int) -> list[tuple[int, int, int, int]]:
    """Director frames [x, y, w, h] → even-int (w, h, x, y) crop boxes,
    clamped in-bounds (openshorts crop_boxes rounding rules)."""
    boxes: list[tuple[int, int, int, int]] = []
    for x, y, w, h in frames:
        wi = max(2, min(int(w) - int(w) % 2, src_w))
        hi = max(2, min(int(h) - int(h) % 2, src_h))
        xi = max(0, min(int(round(x)), src_w - wi))
        yi = max(0, min(int(round(y)), src_h - hi))
        boxes.append((wi, hi, xi - xi % 2, yi - yi % 2))
    return boxes


def sendcmd_lines(boxes: list[tuple[int, int, int, int]], fps: float, target: str = "crop@c",
                  *, scale_size: tuple[int, int] | None = None) -> list[str]:
    """Per-frame w/h/x/y commands, deduped to change-points (openshorts)."""
    lines: list[str] = []
    prev: tuple[int, int, int, int] | None = None
    for i, box in enumerate(boxes):
        if box == prev:
            continue
        t = i / fps
        w, h, x, y = box
        pw, ph, px, py = prev if prev else (None, None, None, None)
        if w != pw:
            lines.append(f"{t:.4f} {target} w {w};")
        if h != ph:
            lines.append(f"{t:.4f} {target} h {h};")
        if x != px:
            lines.append(f"{t:.4f} {target} x {x};")
        if y != py:
            lines.append(f"{t:.4f} {target} y {y};")
        if scale_size and (w != pw or h != ph):
            # Reconfigure after ALL crop changes at this timestamp. FFmpeg 6.1's
            # software scaler can otherwise stall after a variable-size crop.
            lines.append(f"{t:.4f} scale@output w {scale_size[0]};")
            lines.append(f"{t:.4f} scale@output h {scale_size[1]};")
        prev = box
    return lines


def _q(path: str) -> str:
    """ffmpeg filter-option quoting: single quotes make the value literal;
    an embedded quote closes, escapes, reopens ('\\'').

    Windows adds two wrinkles the mac path never sees: backslash is
    ffmpeg's escape character even inside quotes (av_get_token), and the
    drive-letter colon reads as an option separator on some parse levels.
    Forward slashes (fine for libass and every filter) plus an escaped
    colon is the canonical portable form: 'C\\:/Users/…/clip.ass'."""
    text = str(path)
    if os.name == "nt":
        text = text.replace("\\", "/").replace(":", "\\:")
    return "'" + text.replace("'", "'\\''") + "'"


def write_headline_thumbnail(video: Path, headline: dict, *, emoji_ok: bool) -> Path | None:
    """Render the hook onto a separate still from the finished clip."""
    from ..captions import ass

    target = video.with_suffix('.thumbnail.jpg')
    with tempfile.TemporaryDirectory(prefix='clip-thumb-', dir=video.parent) as directory:
        subtitle = Path(directory) / 'headline.ass'
        frame = Path(directory) / 'thumbnail.jpg'
        subtitle.write_text(ass.build_ass([], [], emoji_ok=emoji_ok, headline={
            **headline, 'start_ms': 0, 'end_ms': 1000,
        }), encoding='utf-8')
        filters = f"scale=540:-2,setpts=PTS-STARTPTS,subtitles=filename={_q(subtitle)}:fontsdir={_q(ass.FONTS_DIR)}"
        try:
            subprocess.run([
                ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'error', '-ss', '0.2', '-i', str(video),
                '-vf', filters, '-frames:v', '1', '-q:v', '3', str(frame),
            ], capture_output=True, check=True, timeout=30)
            frame.replace(target)
        except (OSError, subprocess.SubprocessError) as err:
            logging.getLogger(__name__).warning("Could not make cover image for %s: %s", video, err)
            return None
    return target


def _write_corner_mask(path: Path, width: int, height: int, radius: int) -> None:
    """One grayscale PNG mask per render, reused by FFmpeg for every frame."""
    rows = bytearray()
    for y in range(height):
        dy = max(radius - min(y, height - 1 - y), 0)
        edge = round(radius - math.sqrt(max(0, radius * radius - dy * dy))) if dy else 0
        rows.extend(b"\0" + bytes([0]) * edge + bytes([255]) * (width - 2 * edge) + bytes([0]) * edge)

    def chunk(kind: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b""))


def _timeline_video_graph(timeline: dict, *, base_label: str = "camera", mask_input: int | None = None, output_size: tuple[int, int] | None = None, include_images: bool = True) -> tuple[list[str], str, list[str]]:
    """Camera output → source fit/fill in viewport → canvas → image overlays."""
    out_w, out_h = output_size or (OUT_W, OUT_H)
    video = timeline["tracks"]["video"][0]
    viewport = video["viewport"]
    vw = max(2, int(out_w * float(viewport["width"])) // 2 * 2)
    vh = max(2, int(out_h * float(viewport["height"])) // 2 * 2)
    color = timeline["canvas"]["background"]
    crop = viewport.get("crop") or {}
    cl, cr, ct, cb = (max(0, min(.45, float(crop.get(k, 0)))) for k in ("left", "right", "top", "bottom"))
    if cl + cr >= .9 or ct + cb >= .9:
        raise ValueError("media crop removes too much source")
    filters = []
    current = base_label
    if any((cl, cr, ct, cb)):
        filters.append(f"[{current}]crop=iw*{1-cl-cr:.6f}:ih*{1-ct-cb:.6f}:iw*{cl:.6f}:ih*{ct:.6f}[media-crop]")
        current = "media-crop"
    fit = viewport.get("fit_mode")
    if fit == "auto":
        fit = "fit" if video.get("source_crop") else "fill"
    radius = round(min(vw, vh) * float(viewport.get("corner_radius") or 0))
    if video.get("source_crop") or vw != out_w or vh != out_h or fit == "fit" or radius or current != base_label:
        method = "decrease" if fit == "fit" else "increase"
        source_crop = video.get('source_crop') or {}
        source = video.get('source') or {}
        matching = (source_crop and source.get('width') and source.get('height') and not any((cl,cr,ct,cb))
                    and abs(source_crop['width']*source['width']/(source_crop['height']*source['height'])-vw/vh)<.005)
        # Matching geometry needs only resampling; even-pixel rounding must not add 1–2px padding.
        filters.append((f"[{current}]scale={vw}:{vh}" if matching else f"[{current}]scale={vw}:{vh}:force_original_aspect_ratio={method}"
                       + (f",pad={vw}:{vh}:(ow-iw)/2:(oh-ih)/2:color={color}" if fit == "fit" else f",crop={vw}:{vh}" )
                       )
                       + ",setsar=1[viewport]")
        current = "viewport"
        if radius:
            if mask_input is None:
                raise ValueError("rounded viewport needs a corner mask")
            filters.append(f"[{current}]format=rgba[rgba-viewport]")
            filters.append(f"[{mask_input}:v]format=gray[corner-mask]")
            filters.append("[rgba-viewport][corner-mask]alphamerge=shortest=1[rounded]")
            current = "rounded"
        dur_s = float(timeline.get("duration_ms") or 0) / 1000.0
        dur_arg = f":d={dur_s:.3f}" if dur_s > 0 else ""
        filters.append(f"color=c={color}:s={out_w}x{out_h}:r=25{dur_arg}[canvas]")
        x = round(out_w * float(viewport["position"]["x"]) - vw / 2)
        y = round(out_h * float(viewport["position"]["y"]) - vh / 2)
        filters.append(f"[canvas][{current}]overlay=x={x}:y={y}:shortest=1[composed]")
        current = "composed"
    if not include_images:return filters,current,[]
    image_filters,current,assets=_timeline_image_graph(timeline,current,out_w,out_h)
    return filters+image_filters,current,assets


def _timeline_image_graph(timeline,current,out_w,out_h):
    filters=[]
    assets = []
    items = [("logo", item) for item in timeline["tracks"].get("logo") or []]
    items += [("overlay", item) for item in timeline["tracks"].get("overlay") or []]
    for kind, item in items:
        asset = item["asset"]
        if not Path(asset).is_file():
            raise FileNotFoundError(f"overlay asset missing: {asset}")
        input_idx = 1 + len(assets)
        assets.append(asset)
        fraction = .16 * float(item["scale"]) if kind == "logo" else float(item["width_fraction"])
        width = max(2, round(out_w * fraction) // 2 * 2)
        opacity = max(0, min(1, float(item.get("opacity", 1))))
        label = f"image-{input_idx}"
        chain = f"[{input_idx}:v]scale={width}:-2"
        if kind == "overlay" and not item.get("pre_framed"):
            chain += ",pad=iw+16:ih+16:8:8:white@0.95"
        chain += f",format=rgba,colorchannelmixer=aa={opacity:.4f}"
        animation = item.get("animation")
        start = item["start_ms"] / 1000
        end = item["end_ms"] / 1000
        if animation in {"pop", "ping"}:
            chain += f",fade=in:st={start:.3f}:d={.1 if animation == 'pop' else .18}:alpha=1"
        if animation in {"ping", "fade"}:
            chain += f",fade=out:st={max(start, end-.18):.3f}:d=.18:alpha=1"
        filters.append(chain + f"[{label}]")
        if item.get("placement_mode") == "leftover":
            x = f"(W-w)*{float(item['position']['x']):.5f}"
            y = f"(H-h)*{float(item['position']['y']):.5f}"
        else:
            x = f"{round(out_w * float(item['position']['x']))}-overlay_w/2"
            y = f"{round(out_h * float(item['position']['y']))}-overlay_h/2"
        next_label = f"image-composed-{input_idx}"
        filters.append(f"[{current}][{label}]overlay=x={x}:y={y}:"
                       f"enable='between(t,{start:.3f},{end:.3f})':shortest=1[{next_label}]")
        current = next_label
    return filters, current, assets


CURTAIN_TRANSITIONS = {'curtain', 'curtain_shrink', 'curtain_expand', 'push_down', 'push_up', 'pull_up', 'pull_down'}


def _layout_video_graph(timeline, events, primary_labels, base, input_start, out_w, out_h, src_w, src_h, portrait_primary=None):
    """Execute the fixed layout vocabulary; no renderer code is accepted in plans.

    Every source/B-roll region is cover-filled (never letterboxed). When a
    primary label is the speaker-tracked full 9:16 camera frame
    (``portrait_primary``), split layouts use a curtain transition: the full
    source frame slides/shrinks away from the B-roll edge, revealing B-roll
    that is already playing underneath (Dylan Page DNA). ``cut`` transitions
    switch instantly on the beat.
    """
    from ..layout_placement import PLACEMENTS
    portrait_primary = set(portrait_primary or ())
    background = str(timeline['canvas'].get('background', '#171717')).replace('#', '0x')
    graph=[];assets=[];current=base
    for i,(event,primary) in enumerate(zip(events,primary_labels)):
        layout=event['layout_id'];a,b=event['start_s'],event['end_s']
        enable=f"gte(t,{a:.3f})*lt(t,{b:.3f})"
        sec_meta=event.get('secondary_media') if isinstance(event.get('secondary_media'),dict) else {}
        split_ratio=event.get('split_ratio') or sec_meta.get('split_ratio')
        trans_in=event.get('transition_in') or sec_meta.get('transition_in')
        trans_out=event.get('transition_out') or sec_meta.get('transition_out')
        trans_dur=float(event.get('transition_duration_s') or sec_meta.get('transition_duration_s') or 0.22)
        is_split=layout in {'split_top_broll','split_bottom_broll'}
        if is_split and not split_ratio:
            split_ratio=0.40
        split_ratio=max(0.30,min(0.55,float(split_ratio))) if is_split else None
        d=min(max(0.05,trans_dur),max(0.06,(b-a)*0.35))
        anim_in=trans_in in CURTAIN_TRANSITIONS
        anim_out=trans_out in CURTAIN_TRANSITIONS
        p_in=f"if(lt(t,{a+d:.3f}),1-pow(1-(t-{a:.3f})/{d:.3f},3),1)" if anim_in else "1"
        p_out=f"if(gt(t,{b-d:.3f}),1-pow((t-{b-d:.3f})/{d:.3f},2),1)" if anim_out else "1"
        prog=f"min({p_in},{p_out})"
        portrait=i in portrait_primary

        if layout=='full_broll':
            # Full B-roll always fills the whole 9:16 display.
            graph.append(f"[{primary}]nullsink")
            asset=event['secondary_media'];idx=input_start+len(assets);assets.append((asset,event))
            pts=f"PTS-STARTPTS+{a:.3f}/TB" if asset.get('kind')=='video' else 'PTS-STARTPTS'
            label=f"layout-secondary-{i}"
            full_bleed=bool(event.get('full_bleed') or sec_meta.get('full_bleed'))
            loop_v="loop=-1:size=32767," if asset.get('kind')=='video' else ""
            if full_bleed:
                graph.append(f"[{idx}:v]{loop_v}setpts={pts},scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},setsar=1[{label}]")
            else:
                back=f"layout-blur-{i}";blurred=f"layout-blurred-{i}";front=f"layout-front-{i}"
                graph.append(f"[{idx}:v]{loop_v}setpts={pts},split=2[{back}][{front}]")
                graph.append(f"[{back}]scale=240:426:force_original_aspect_ratio=increase,crop=240:426,boxblur=6:1,scale={out_w}:{out_h},setsar=1[{blurred}]")
                graph.append(f"[{front}]scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},setsar=1[layout-sharp-{i}]")
                graph.append(f"[{blurred}][layout-sharp-{i}]overlay=x=(W-w)/2:y=(H-h)/2[{label}]")
            next_label=f"layout-output-{i}"
            graph.append(f"[{current}][{label}]overlay=x=0:y=0:enable='{enable}':eof_action=pass[{next_label}]")
            current=next_label
            continue

        if layout=='wide_source':
            cleared=f'layout-cleared-{i}'
            graph.append(f"[{current}]drawbox=x=0:y=0:w=iw:h=ih:color={background}:t=fill:enable='{enable}'[{cleared}]")
            current=cleared
            x,y,w,h=PLACEMENTS['regions'][layout]['primary'];pw,ph=int(out_w*w)//2*2,int(out_h*h)//2*2
            label=f"layout-primary-{i}"
            graph.append(f"[{primary}]scale={pw}:{ph}:force_original_aspect_ratio=decrease,pad={pw}:{ph}:(ow-iw)/2:(oh-ih)/2:color=0x171717,setsar=1[{label}]")
            next_label=f"layout-base-{i}"
            graph.append(f"[{current}][{label}]overlay=x={round(out_w*x)}:y={round(out_h*y)}:enable='{enable}':shortest=1[{next_label}]")
            current=next_label
            continue

        if is_split:
            sh=max(2,int(round(out_h*split_ratio))//2*2);ph=max(2,(out_h-sh)//2*2)
            top=layout=='split_top_broll'
        else:
            x,y,w,h=PLACEMENTS['regions'][layout]['primary'];pw,ph=int(out_w*w)//2*2,int(out_h*h)//2*2

        asset=event['secondary_media'];idx=input_start+len(assets);assets.append((asset,event))
        pts=f"PTS-STARTPTS+{a:.3f}/TB" if asset.get('kind')=='video' else 'PTS-STARTPTS'
        sec=f"layout-secondary-{i}"
        loop_v="loop=-1:size=32767," if asset.get('kind')=='video' else ""
        if is_split:
            graph.append(f"[{idx}:v]{loop_v}setpts={pts},scale={out_w}:{sh}:force_original_aspect_ratio=increase,crop={out_w}:{sh},setsar=1[{sec}]")
        else:
            sx,sy,sw,shh=PLACEMENTS['regions'][layout]['secondary'];spw,sph=int(out_w*sw)//2*2,int(out_h*shh)//2*2
            graph.append(f"[{idx}:v]{loop_v}setpts={pts},scale={spw}:{sph}:force_original_aspect_ratio=increase,crop={spw}:{sph},setsar=1[{sec}]")

        if is_split and portrait:
            off=int(min(out_h-ph,out_h*0.06))//2*2
            zoom_out=trans_out in {'zoom_out','zoom','punch_zoom'}
            if zoom_out:
                pri_split=f"layout-pri-split-{i}"
                pri_zoom=f"layout-pri-zoom-{i}"
                graph.append(f"[{primary}]split=2[{pri_split}][{pri_zoom}]")
                pri_source=pri_split
            else:
                pri_source=primary

            pri=f"layout-primary-{i}"
            graph.append(f"[{pri_source}]scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},crop={out_w}:{out_h-off}:0:{off},setsar=1[{pri}]")
            comp=f"layout-split-comp-{i}"
            if top:
                # B-roll padded to full display; speaker curtains over it
                sec_pad=f"layout-sec-pad-{i}"
                graph.append(f"[{sec}]pad={out_w}:{out_h}:0:0:color={background}[{sec_pad}]")
                y_expr=f"'round({sh}*({prog}))'"
                graph.append(f"[{sec_pad}][{pri}]overlay=x=0:y={y_expr}:shortest=1[{comp}]")
            else:
                pri_pad=f"layout-pri-pad-{i}"
                graph.append(f"[{pri}]pad={out_w}:{out_h}:0:0:color={background}[{pri_pad}]")
                y_expr=f"'round({out_h}-{sh}*({prog}))'"
                graph.append(f"[{pri_pad}][{sec}]overlay=x=0:y={y_expr}:shortest=1[{comp}]")

            # Single unified overlay onto base video prevents any B-roll flash/leak
            next_label=f"layout-output-{i}"
            graph.append(f"[{current}][{comp}]overlay=x=0:y=0:enable='{enable}':eof_action=pass[{next_label}]")
            current=next_label

            if zoom_out:
                z_dur=min(0.26,max(0.16,d))
                z_start=b
                z_end=min(timeline.get('duration_ms',0)/1000.0 if timeline.get('duration_ms') else b+z_dur,b+z_dur)
                if z_end>z_start:
                    z_enable=f"gte(t,{z_start:.3f})*lt(t,{z_end:.3f})"
                    z_prog=f"min(1,(t-{z_start:.3f})/{z_dur:.3f})"
                    z_scale=f"(1.10-0.10*pow({z_prog},2))"
                    zoom_label=f"layout-zoom-stream-{i}"
                    graph.append(f"[{pri_zoom}]scale=eval=frame:w='round({out_w}*{z_scale})/2*2':h='round({out_h}*{z_scale})/2*2',crop={out_w}:{out_h}:(iw-{out_w})/2:(ih-{out_h})/2,setsar=1[{zoom_label}]")
                    next_zoom=f"layout-zoom-out-{i}"
                    graph.append(f"[{current}][{zoom_label}]overlay=x=0:y=0:enable='{z_enable}':eof_action=pass[{next_zoom}]")
                    current=next_zoom
            continue

        # Raw-source path (templates with a non-full viewport): clear the canvas,
        # cover-crop the source around the tracked speaker, then slide B-roll in.
        cleared=f'layout-cleared-{i}'
        graph.append(f"[{current}]drawbox=x=0:y=0:w=iw:h=ih:color={background}:t=fill:enable='{enable}'[{cleared}]")
        current=cleared
        if is_split:
            pw,ph_r=out_w,ph;px,py=0,(sh if top else 0)
        else:
            ph_r=ph;px,py=round(out_w*x),round(out_h*y)
        cw=min(src_w,src_h*pw/ph_r);ch=min(src_h,src_w*ph_r/pw)
        frames=timeline['tracks']['video'][0]['camera']['frames']
        fps=float(timeline['tracks']['video'][0]['camera'].get('fps',25))
        mid=[frames[min(len(frames)-1,int(t*fps))] for t in (a,(a+b)/2,max(a,b-0.04))]
        fx=sum(f[0]+f[2]/2 for f in mid)/len(mid);fy=sum(f[1]+f[3]/2 for f in mid)/len(mid)
        cx=max(0,min(src_w-cw,fx-cw/2));cy=max(0,min(src_h-ch,fy-ch/2))
        crop=timeline['tracks']['video'][0].get('source_crop')
        overrides=(timeline.get('generation_config_snapshot') or {}).get('user_overrides') or {}
        manual=overrides.get('manual_choices') or {}
        if crop and (not overrides.get('style_owned_crop') or manual.get('crop') or manual.get('layout')):
            from ..source_crop import crop_pixels
            mx,my,mw,mh=crop_pixels(crop,src_w,src_h,even=True)
            chain=f"crop={mw}:{mh}:{mx}:{my},scale={pw}:{ph_r}:force_original_aspect_ratio=increase,crop={pw}:{ph_r}"
        else:
            chain=f"crop={int(cw)//2*2}:{int(ch)//2*2}:{int(cx)//2*2}:{int(cy)//2*2},scale={pw}:{ph_r}"
        pri=f"layout-primary-{i}"
        graph.append(f"[{primary}]{chain},setsar=1[{pri}]")
        base_label=f"layout-base-{i}"
        graph.append(f"[{current}][{pri}]overlay=x={px}:y={py}:enable='{enable}':shortest=1[{base_label}]")
        next_label=f"layout-output-{i}"
        if is_split and (anim_in or anim_out):
            y_expr=f"'round(-{sh}*(1-({prog})))'" if top else f"'round({out_h}-{sh}*({prog}))'"
            graph.append(f"[{base_label}][{sec}]overlay=x=0:y={y_expr}:enable='{enable}':eof_action=pass[{next_label}]")
        elif is_split:
            graph.append(f"[{base_label}][{sec}]overlay=x=0:y={0 if top else ph}:enable='{enable}':eof_action=pass[{next_label}]")
        else:
            graph.append(f"[{base_label}][{sec}]overlay=x={round(out_w*sx)}:y={round(out_h*sy)}:enable='{enable}':eof_action=pass[{next_label}]")
        current=next_label
    return graph,current,assets


def render_timeline(timeline: dict, out_path: Path, ass_path: Path | None,
                    fonts_dir: Path | None, *, progress: Callable[[float], None] | None = None,
                    timeout: float = 1800.0) -> None:
    """Production entry point: every edit decision comes from the saved document."""
    if timeline.get("schema_version") != "1.0":
        raise ValueError("unsupported edit timeline schema")
    video = timeline["tracks"]["video"][0]
    source = video["source"]
    audio = timeline["tracks"]["audio"][0]
    normalization = audio.get("normalization") or {}
    decisions = timeline["edit_decisions"]
    ranges_ms = decisions["retained_ranges_ms"]
    ranges = [(a / 1000, b / 1000) for a, b in ranges_ms]
    cuts = cut_metadata_by_gap(decisions.get("removed_ranges"))
    crossfades_ms = [
        cuts.get((left[1], right[0]), {}).get("audio_crossfade_ms", 0)
        for left, right in zip(ranges_ms, ranges_ms[1:])
    ]
    try:
        render_clip(
            source["asset"], out_path, source["in_ms"] / 1000, source["out_ms"] / 1000,
            video["camera"], ass_path, fonts_dir,
            lufs=float(normalization.get("lufs_target", -14.0)),
            true_peak=float(normalization.get("true_peak_db", -1.0)),
            src_w=int(source.get("width") or 1920), src_h=int(source.get("height") or 1080),
            timeout=timeout, progress=progress, retained_ranges=ranges,
            crossfades_ms=crossfades_ms,
            edit_timeline=timeline,
        )
        if timeline.get('render_profile',{}).get('id')=='clipping_fast_1080':
            timeline['render_quality'] = verify_clipping_output(out_path,timeline['duration_ms']/1000)
            if not timeline['render_quality']['ok']:
                raise RuntimeError('Clipping quality gate failed: A/V duration or sustained black source frames')
    except (RuntimeError, ValueError, OSError) as err:
        plan = timeline.get("layout_plan") or timeline.get("dynamic_layout_plan") or {}
        if not any(e['layout_id'] not in {'full_subject','tight_subject'} for e in plan.get('events', [])):
            raise
        from ..clipping_styles import conservative_fallback
        conservative_fallback(timeline, err)
        if ass_path and timeline['tracks']['captions']:
            from ..captions import ass
            cap=timeline['tracks']['captions'][0]
            words=[ass.Word(w['text'],w['start_ms']/1000,w['end_ms']/1000,w.get('emphasized',False),w.get('speaker')) for w in cap['words']]
            ass_path.write_text(ass.build_ass(words,cap['events'],style=cap['style'],preset_name=cap['style']['preset_id'],headline=next(iter(timeline['tracks']['headline']),None)))
        render_timeline(timeline, out_path, ass_path, fonts_dir, progress=progress, timeout=timeout)


def render_clip(
    media_path: str,
    out_path: Path,
    clip_start: float,
    clip_end: float,
    trajectory: dict,
    ass_path: Path | None,
    fonts_dir: Path | None,
    lufs: float = -14.0,
    true_peak: float = -1.0,
    src_w: int = 1920,
    src_h: int = 1080,
    timeout: float = 1800.0,
    progress: Callable[[float], None] | None = None,
    retained_ranges: list[tuple[float, float]] | None = None,
    crossfades_ms: list[int] | None = None,
    edit_timeline: dict | None = None,
) -> None:
    profile = (edit_timeline or {}).get("render_profile") or {}
    out_w, out_h = int(profile.get("width", OUT_W)), int(profile.get("height", OUT_H))
    if (out_w, out_h) not in {(OUT_W, OUT_H), (720,1280), (1080,1920), (2160,3840)}:
        raise ValueError("Unsupported portrait render size")
    layout_plan = (edit_timeline or {}).get("layout_plan") or (edit_timeline or {}).get("dynamic_layout_plan")
    dynamic = []
    if layout_plan:
        from ..clipping_styles import validate_layout_plan
        validate_layout_plan(layout_plan, edit_timeline["duration_ms"]/1000)
        dynamic = [e for e in layout_plan["events"] if e["layout_id"] not in {"full_subject","tight_subject"}]
    ranges = retained_ranges or [(clip_start, clip_end)]
    if not ranges or any(b <= a for a, b in ranges) or any(a2 < b1 for (_, b1), (a2, _) in zip(ranges, ranges[1:])):
        raise ValueError("retained ranges must be ordered, non-overlapping, and positive")
    if ranges[0][0] < clip_start or ranges[-1][1] > clip_end:
        raise ValueError("retained ranges must stay inside the clip")
    duration = sum(b - a for a, b in ranges)
    boxes = crop_boxes(trajectory["frames"], src_w, src_h)
    if not boxes:
        boxes = [(src_h * 9 // 16 // 2 * 2, src_h - src_h % 2, 0, 0)]
    fps = float(trajectory.get("fps", 25))

    use_cuda = cuda_scale_available() and nvenc_available() and not (edit_timeline or {}).get('gaming_split')
    scale_size = (out_w, out_h) if not use_cuda and len({(w, h) for w, h, _, _ in boxes}) > 1 else None
    cmd_path = out_path.with_suffix(".cmd")
    cmd_path.write_text("\n".join(sendcmd_lines(boxes, fps)) + "\n")

    w0, h0, x0, y0 = boxes[0]

    if use_cuda:
        # Dynamic crop on CPU, scale on CUDA, CPU subtitle burn, NVENC encode.
        vf_parts = [
            f"sendcmd=f={_q(cmd_path)}",
            f"crop@c=w={w0}:h={h0}:x={x0}:y={y0}",
            scale_filter(out_w,out_h),
            "setsar=1",
        ]
        if ass_path is not None and edit_timeline is None:
            sub = f"subtitles=filename={_q(ass_path)}"
            if fonts_dir is not None:
                sub += f":fontsdir={_q(fonts_dir)}"
            vf_parts.append(sub)
        vcodec = ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(X264_CRF)]
        hwaccel_args = []
    else:
        vf_parts = [
            f"sendcmd=f={_q(cmd_path)}",
            f"crop@c=w={w0}:h={h0}:x={x0}:y={y0}",
            f"scale@output={out_w}:{out_h},format=yuv420p",
            "setsar=1",
        ]
        if ass_path is not None and edit_timeline is None:
            sub = f"subtitles=filename={_q(ass_path)}"
            if fonts_dir is not None:
                sub += f":fontsdir={_q(fonts_dir)}"
            vf_parts.append(sub)
        hwaccel_args = []

        if nvenc_available():
            vcodec = ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", str(X264_CRF)]
        elif videotoolbox_available():
            vcodec = ["-c:v", "h264_videotoolbox", "-b:v", VT_BITRATE, "-allow_sw", "1"]
        else:
            vcodec = ["-c:v", "libx264", "-preset", "medium", "-crf", str(X264_CRF)]

    if edit_timeline is not None and edit_timeline['tracks']['video'][0].get('source_crop'):
        from ..source_crop import crop_pixels
        learned_video = edit_timeline['tracks']['video'][0]
        x,y,w,h = crop_pixels(learned_video['source_crop'],src_w,src_h,even=True)
        cfg_snap = edit_timeline.get('generation_config_snapshot') or {}
        overrides_snap = cfg_snap.get('user_overrides') or {}
        manual_snap = overrides_snap.get('manual_choices') or {}
        is_manual_crop = bool(manual_snap.get('crop') or not overrides_snap.get('style_owned_crop'))
        is_dynamic_camera = (
            len(set(boxes)) > 1
            and (
                trajectory.get('meta',{}).get('method') == 'learned_face_geometry'
                or (
                    trajectory.get('meta',{}).get('method') != 'explicit_source_crop'
                    and not is_manual_crop
                )
            )
        )
        if is_dynamic_camera:
            # Style-owned or learned reframing has a viewport crop, not a manual locked crop.
            viewport = learned_video['viewport']
            vw,vh = int(out_w*viewport['width'])//2*2,int(out_h*viewport['height'])//2*2
            if not cuda_scale_available() and len({(w,h) for w,h,_,_ in boxes}) > 1:
                # FFmpeg's software scaler can stall on sendcmd dimension changes.
                boxes = [(w0,h0,min(src_w-w0,x),min(src_h-h0,y)) for _,_,x,y in boxes]
                cmd_path.write_text('\n'.join(sendcmd_lines(boxes,fps))+'\n')
                edit_timeline.setdefault('render_warnings',[]).append('CPU zoom fallback: fixed crop size; face reframing retained')
            vf_parts = [f"sendcmd=f={_q(cmd_path)}", f"crop@c=w={w0}:h={h0}:x={x0}:y={y0}", scale_filter(vw,vh), "setsar=1"]
        else:
            vf_parts = [f"crop={w}:{h}:{x}:{y}", "setsar=1"]
    if scale_size and any(part.startswith('scale@output=') for part in vf_parts):
        cmd_path.write_text('\n'.join(sendcmd_lines(boxes, fps, scale_size=scale_size)) + '\n')
    if edit_timeline is not None:
        video_item = edit_timeline["tracks"]["video"][0]
        viewport = video_item["viewport"]
        rounded = float(viewport.get("corner_radius") or 0)
        mask_path = None
        if rounded:
            vw = max(2, int(out_w * float(viewport["width"])) // 2 * 2)
            vh = max(2, int(out_h * float(viewport["height"])) // 2 * 2)
            mask_path = out_path.with_suffix(".corner-mask.png")
            _write_corner_mask(mask_path, vw, vh, round(min(vw, vh) * rounded))
        span_a, span_b = ranges[0][0], ranges[-1][1]
        graph = []
        if ranges == [(clip_start, clip_end)]:
            graph += ["[0:v]setpts=PTS-STARTPTS[vc]", "[0:a]asetpts=PTS-STARTPTS[ac]"]
        else:
            for i, (a, b) in enumerate(ranges):
                graph.append(f"[0:v]trim=start={a-span_a:.3f}:end={b-span_a:.3f},setpts=PTS-STARTPTS[v{i}]")
                graph.append(f"[0:a]atrim=start={a-span_a:.3f}:end={b-span_a:.3f},asetpts=PTS-STARTPTS[a{i}]")
            graph.append("".join(f"[v{i}]" for i in range(len(ranges))) + f"concat=n={len(ranges)}:v=1:a=0[vc]")
            audio_label = "a0"
            for i in range(1, len(ranges)):
                next_label = f"aj{i}"
                fade_ms = max(0, min(80, int((crossfades_ms or [])[i - 1] if i - 1 < len(crossfades_ms or []) else 0)))
                join = f"acrossfade=d={fade_ms/1000:.3f}:o=0:c1=tri:c2=tri" if fade_ms else "concat=n=2:v=0:a=1"
                graph.append(f"[{audio_label}][a{i}]{join}[{next_label}]")
                audio_label = next_label
            graph.append(f"[{audio_label}]anull[ac]")
        primary_labels = []
        portrait_primary = set()
        if dynamic:
            # Split layouts reuse the speaker-tracked camera frame when the
            # viewport is the full 9:16 canvas (curtain transitions, live
            # tracking); other layouts read the raw source.
            vp = edit_timeline["tracks"]["video"][0]["viewport"]
            full_viewport = float(vp.get("width", 1)) >= .999 and float(vp.get("height", 1)) >= .999 and not float(vp.get("corner_radius") or 0)
            portrait_primary = {i for i, e in enumerate(dynamic) if full_viewport and e["layout_id"] in {"split_top_broll", "split_bottom_broll"}}
            raw_idx = [i for i in range(len(dynamic)) if i not in portrait_primary]
            primary_labels = [f"layout-cam-{i}" if i in portrait_primary else f"layout-source-{i}" for i in range(len(dynamic))]
            if raw_idx:
                graph.append("[vc]split="+str(1+len(raw_idx))+"[vc-camera]"+"".join(f"[layout-source-{i}]" for i in raw_idx))
                camera_input="vc-camera"
            else:
                camera_input="vc"
        else:
            camera_input="vc"
        gaming_assets=[]
        if edit_timeline.get('gaming_split'):
            from ..gaming_split import graph as gaming_graph
            extra,gaming_assets=gaming_graph(edit_timeline['gaming_split'],out_w,out_h,1 + len(edit_timeline['tracks'].get('logo') or []) + len(edit_timeline['tracks'].get('overlay') or []) + int(mask_path is not None))
            graph.extend(part.replace('{duration}',f'{duration:.3f}') for part in extra)
        elif portrait_primary:
            graph.append(f"[{camera_input}]{','.join(vf_parts)}[camera-tracked]")
            graph.append("[camera-tracked]split="+str(1+len(portrait_primary))+"[camera]"+"".join(f"[layout-cam-{i}]" for i in sorted(portrait_primary)))
        else:
            graph.append(f"[{camera_input}]{','.join(vf_parts)}[camera]")
        image_count = len(edit_timeline["tracks"].get("logo") or []) + len(edit_timeline["tracks"].get("overlay") or [])
        composition, video_label, image_assets = _timeline_video_graph(
            edit_timeline, mask_input=1 + image_count if mask_path else None, output_size=(out_w,out_h), include_images=not bool(dynamic))
        graph.extend(composition)
        layout_assets = gaming_assets
        if dynamic:
            extra, video_label, layout_assets = _layout_video_graph(edit_timeline, dynamic, primary_labels, video_label,
                1+image_count+int(mask_path is not None), out_w, out_h, src_w, src_h, portrait_primary=portrait_primary)
            graph.extend(extra)
            images,video_label,image_assets=_timeline_image_graph(edit_timeline,video_label,out_w,out_h)
            graph.extend(images)
        if ass_path is not None:
            sub = f"subtitles=filename={_q(ass_path)}"
            if fonts_dir is not None:
                sub += f":fontsdir={_q(fonts_dir)}"
            graph.append(f"[{video_label}]{sub}[final-video]")
        else:
            graph.append(f"[{video_label}]null[final-video]")
        audio_item = (edit_timeline["tracks"].get("audio") or [{}])[0]
        # Gaming retains source audio exactly through joins; the existing final
        # mix normalizer in RenderStage/CLI meters and normalizes the encoded mix.
        # One-pass loudnorm can truncate short concatenated audio before muxing.
        audio_filters = ['anull'] if edit_timeline.get('gaming_split') else [f"loudnorm=I={lufs}:TP={true_peak}:LRA=11"]
        gain = float(audio_item.get("gain", 1))
        if gain != 1:
            audio_filters.append(f"volume={gain:.5f}")
        fade_in = max(0, int(audio_item.get("fade_in_ms", 0))) / 1000
        fade_out = max(0, int(audio_item.get("fade_out_ms", 0))) / 1000
        if fade_in:
            audio_filters.append(f"afade=t=in:st=0:d={fade_in:.3f}")
        if fade_out:
            audio_filters.append(f"afade=t=out:st={max(0,duration-fade_out):.3f}:d={fade_out:.3f}")
        sfx_items = [s for s in (edit_timeline["tracks"].get("sfx") or []) if Path(str(s.get("asset", ""))).is_file()]
        music_items = [m for m in (edit_timeline["tracks"].get("music") or []) if Path(str(m.get("asset", ""))).is_file()]
        extra_audio_inputs: list[str] = []
        audio_input_start = 1 + len(image_assets) + int(mask_path is not None) + len(layout_assets)
        if not sfx_items and not music_items:
            graph.append(f"[ac]{','.join(audio_filters)}[final-audio]")
        else:
            graph.append(f"[ac]{','.join(audio_filters)},aresample=48000[speech-norm]")
            mix_labels: list[str] = []
            if music_items:
                graph.append("[speech-norm]asplit=2[speech-main][speech-sc]")
                mix_labels.append("speech-main")
                m_item = music_items[0]
                m_idx = audio_input_start + len(extra_audio_inputs)
                extra_audio_inputs.append(str(m_item["asset"]))
                m_gain = float(m_item.get("gain", 0.1))
                m_fi = max(0, int(m_item.get("fade_in_ms", 0))) / 1000.0
                m_fo = max(0, int(m_item.get("fade_out_ms", 0))) / 1000.0
                m_chain = ["aresample=48000", f"atrim=0:{duration:.3f}", "asetpts=PTS-STARTPTS", f"volume={m_gain:.5f}"]
                if m_fi:
                    m_chain.append(f"afade=t=in:st=0:d={m_fi:.3f}")
                if m_fo:
                    m_chain.append(f"afade=t=out:st={max(0, duration - m_fo):.3f}:d={m_fo:.3f}")
                graph.append(f"[{m_idx}:a]{','.join(m_chain)}[music-pre]")
                graph.append("[music-pre][speech-sc]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=250[music-ducked]")
                mix_labels.append("music-ducked")
            else:
                mix_labels.append("speech-norm")

            # Deduplicate SFX inputs by asset path so identical assets are decoded once
            sfx_by_asset: dict[str, list[tuple[int, dict]]] = {}
            for s_idx, s_item in enumerate(sfx_items):
                sfx_by_asset.setdefault(str(s_item["asset"]), []).append((s_idx, s_item))
            for asset_path, occurrences in sfx_by_asset.items():
                in_idx = audio_input_start + len(extra_audio_inputs)
                extra_audio_inputs.append(asset_path)
                if len(occurrences) == 1:
                    occ_idx, s_item = occurrences[0]
                    delay_ms = max(0, int(s_item.get("start_ms", 0)))
                    s_gain = float(s_item.get("gain", 0.15))
                    lbl = f"sfx-{occ_idx}"
                    graph.append(f"[{in_idx}:a]aresample=48000,volume={s_gain:.5f},adelay={delay_ms}|{delay_ms},apad=whole_dur={duration:.3f}[{lbl}]")
                    mix_labels.append(lbl)
                else:
                    split_lbls = [f"sfx-src-{in_idx}-{k}" for k in range(len(occurrences))]
                    graph.append(f"[{in_idx}:a]aresample=48000,asplit={len(occurrences)}" + "".join(f"[{l}]" for l in split_lbls))
                    for split_lbl, (occ_idx, s_item) in zip(split_lbls, occurrences):
                        delay_ms = max(0, int(s_item.get("start_ms", 0)))
                        s_gain = float(s_item.get("gain", 0.15))
                        lbl = f"sfx-{occ_idx}"
                        graph.append(f"[{split_lbl}]volume={s_gain:.5f},adelay={delay_ms}|{delay_ms},apad=whole_dur={duration:.3f}[{lbl}]")
                        mix_labels.append(lbl)

            amix_in = "".join(f"[{l}]" for l in mix_labels)
            graph.append(f"{amix_in}amix=inputs={len(mix_labels)}:duration=first:dropout_transition=0:normalize=0,atrim=0:{duration:.3f},asetpts=PTS-STARTPTS,alimiter=limit=0.891:attack=5:release=50[final-audio]")

        args = [ffmpeg_bin.ffmpeg(), "-nostdin", "-y", "-v", "error", *hwaccel_args,
                "-ss", f"{span_a:.3f}", "-t", f"{span_b-span_a:.3f}", "-i", media_path]
        for asset in image_assets:
            args += ["-loop", "1", "-t", f"{duration + 1:.3f}", "-i", asset]
        if mask_path:
            args += ["-loop", "1", "-i", str(mask_path)]
        for asset,event in layout_assets:
            if asset.get('loop_for_gaming'):
                args += ['-stream_loop','-1','-ss',str(asset.get('source_start_s',0)),'-t',f'{duration+1:.3f}','-i',asset['asset']]
                continue
            if asset.get("kind","image")=="image":
                args += ["-loop","1","-framerate","1","-t",f"{duration+1:.3f}","-i",asset["asset"]]
            else:
                import json
                probe = subprocess.run([ffmpeg_bin.ffprobe(), '-v', 'error', '-show_format', '-show_streams',
                    '-of', 'json', asset['asset']], capture_output=True, text=True, timeout=30)
                info = json.loads(probe.stdout or '{}')
                if not any(s.get('codec_type')=='video' for s in info.get('streams',[])) or float(info.get('format',{}).get('duration',0)) < float(asset.get('source_start_s',0)) + event['end_s']-event['start_s']-.05:
                    raise ValueError('Secondary video does not cover its declared layout interval')
                args += ["-ss",f"{float(asset.get('source_start_s',0)):.3f}","-t",f"{event['end_s']-event['start_s']:.3f}","-i",asset["asset"]]
        for audio_asset in extra_audio_inputs:
            args += ["-i", audio_asset]
        args += ["-filter_complex", ";".join(graph), "-map", "[final-video]", "-map", "[final-audio]",
                 *vcodec, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                 "-t", f"{duration:.3f}",
                 "-movflags", "+faststart", "-map_metadata", "-1",
                 "-progress", "pipe:1", "-nostats", str(out_path)]
        _run_ffmpeg(args, duration, timeout, progress)
        cmd_path.unlink(missing_ok=True)
        if mask_path:
            mask_path.unlink(missing_ok=True)
        return
    if ranges == [(clip_start, clip_end)]:
        args = [
            ffmpeg_bin.ffmpeg(), "-nostdin", "-y", "-v", "error",
            *hwaccel_args,
            "-ss", f"{clip_start:.3f}", "-t", f"{duration:.3f}",
            "-i", media_path,
            "-vf", ",".join(vf_parts),
            "-af", f"loudnorm=I={lufs}:TP={true_peak}:LRA=11",
            *vcodec,
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", "-map_metadata", "-1",
            "-progress", "pipe:1", "-nostats", str(out_path),
        ]
    else:
        span_a, span_b = ranges[0][0], ranges[-1][1]
        graph: list[str] = []
        for i, (a, b) in enumerate(ranges):
            ra, rb = a - span_a, b - span_a
            graph.append(f"[0:v]trim=start={ra:.3f}:end={rb:.3f},setpts=PTS-STARTPTS[v{i}]")
            graph.append(f"[0:a]atrim=start={ra:.3f}:end={rb:.3f},asetpts=PTS-STARTPTS[a{i}]")
        graph.append("".join(f"[v{i}]" for i in range(len(ranges))) + f"concat=n={len(ranges)}:v=1:a=0[vc]")
        audio_label = "a0"
        fades = crossfades_ms or []
        for i in range(1, len(ranges)):
            output_label = f"aj{i}"
            fade_ms = max(0, min(80, int(fades[i - 1] if i - 1 < len(fades) else 0)))
            if fade_ms:
                # No overlap: adjacent short fades suppress discontinuities
                # without smearing separate spoken words or shortening audio.
                graph.append(f"[{audio_label}][a{i}]acrossfade=d={fade_ms / 1000:.3f}:o=0:c1=tri:c2=tri[{output_label}]")
            else:
                graph.append(f"[{audio_label}][a{i}]concat=n=2:v=0:a=1[{output_label}]")
            audio_label = output_label
        graph.append(f"[vc]{','.join(vf_parts)}[vo]")
        graph.append(f"[{audio_label}]loudnorm=I={lufs}:TP={true_peak}:LRA=11[ao]")
        args = [
            ffmpeg_bin.ffmpeg(), "-nostdin", "-y", "-v", "error", *hwaccel_args,
            "-ss", f"{span_a:.3f}", "-t", f"{span_b - span_a:.3f}", "-i", media_path,
            "-filter_complex", ";".join(graph), "-map", "[vo]", "-map", "[ao]",
            *vcodec, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-shortest", "-movflags", "+faststart", "-map_metadata", "-1",
            "-progress", "pipe:1", "-nostats", str(out_path),
        ]
    _run_ffmpeg(args, duration, timeout, progress)
    cmd_path.unlink(missing_ok=True)


def verify_output(out_path: Path, expected_duration: float) -> dict:
    """Post-render sanity: exists, has both streams, duration within 1.5 s."""
    proc = subprocess.run(
        [
            ffmpeg_bin.ffprobe(), "-v", "error", "-print_format", "json",
            "-show_format", "-show_streams", str(out_path),
        ],
        capture_output=True, text=True, timeout=120,
    )
    import json

    info = json.loads(proc.stdout or "{}")
    streams = info.get("streams", [])
    has_v = any(s.get("codec_type") == "video" for s in streams)
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    duration = float(info.get("format", {}).get("duration", 0.0))
    video = next((s for s in streams if s.get("codec_type") == "video"), {})
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    video_duration = float(video.get("duration", duration) or duration)
    audio_duration = float(audio.get("duration", duration) or duration)
    av_sync_delta = abs(video_duration - audio_duration)
    return {
        "ok": has_v and has_a and abs(duration - expected_duration) < 1.5 and av_sync_delta < .12,
        "duration": duration,
        "video_duration": video_duration, "audio_duration": audio_duration,
        "av_sync_delta": av_sync_delta,
        "width": video.get("width"),
        "height": video.get("height"),
    }


def verify_clipping_output(out_path: Path, expected_duration: float) -> dict:
    """Ignore matte/title bands; reject sustained black frames in the media region."""
    import re
    check = verify_output(out_path, expected_duration)
    proc = subprocess.run([ffmpeg_bin.ffmpeg(), '-nostdin', '-v', 'info', '-i', str(out_path),
        '-an', '-vf', 'crop=iw:ih*0.8:0:ih*0.18,scale=160:-2,blackdetect=d=0.15:pix_th=0.04:pic_th=0.98',
        '-f', 'null', '-'], capture_output=True, text=True, timeout=120)
    black = [{'start_s':float(a),'end_s':float(b),'duration_s':float(d)} for a,b,d in
             re.findall(r'black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)', proc.stderr)]
    check.update(black_intervals=black, ok=check['ok'] and proc.returncode==0 and not black)
    return check
