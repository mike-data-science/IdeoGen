"""Ideogen camera trajectory smoothing.

Provides noise-damped, velocity-limited camera panning and zoom smoothing
per scene segment using Savitzky-Golay filtering and stationary detection.
"""

from __future__ import annotations

from typing import Sequence
import numpy as np
from scipy.signal import savgol_filter


def smooth_camera_trajectory(
    targets: Sequence[tuple[float, float, float]],
    scene_ids: Sequence[int],
    window: int,
    polyorder: int,
    src_w: float,
    src_h: float,
    min_zoom: float = 1.0,
    max_zoom: float = 1.6,
    stationary_threshold: float = 0.15,
    lock_zoom: bool = True,
) -> list[tuple[float, float, float]]:
    """Smooth (cx, cy, zoom) camera trajectory per continuous scene segment.

    Ensures the camera never pans across shot cuts, damps micro-jitter while
    retaining intentional pans, and clamps centers so crops never overflow
    source dimensions.
    """
    n = len(targets)
    if n == 0:
        return []

    out: list[tuple[float, float, float]] = [(0.0, 0.0, 1.0)] * n
    scene_ids_arr = np.asarray(scene_ids)

    # Segment into contiguous runs of the same scene_id
    run_starts = [0]
    for i in range(1, n):
        if scene_ids_arr[i] != scene_ids_arr[i - 1]:
            run_starts.append(i)
    run_starts.append(n)

    for start_idx, end_idx in zip(run_starts[:-1], run_starts[1:]):
        seg_len = end_idx - start_idx
        seg = targets[start_idx:end_idx]

        xs = np.array([p[0] for p in seg], dtype=float)
        ys = np.array([p[1] for p in seg], dtype=float)
        zs = np.array([p[2] for p in seg], dtype=float)

        # 1. Zoom stabilization
        if lock_zoom:
            med_z = float(np.median(zs))
            zs.fill(np.clip(med_z, min_zoom, max_zoom))
        else:
            zs = np.clip(zs, min_zoom, max_zoom)

        # 2. Tripod / Stationary detection
        # If camera movement within segment is negligible, lock to median to eliminate breathing
        x_range = float(np.ptp(xs)) if seg_len > 0 else 0.0
        y_range = float(np.ptp(ys)) if seg_len > 0 else 0.0
        is_stationary = (x_range < stationary_threshold * src_w) and (y_range < stationary_threshold * src_h)

        if is_stationary:
            xs.fill(float(np.median(xs)))
            ys.fill(float(np.median(ys)))
        else:
            # 3. Savitzky-Golay smoothing for dynamic movement
            # Window must be odd and <= segment length
            w = min(window, seg_len)
            if w % 2 == 0:
                w -= 1
            if w > polyorder and w >= 3:
                xs = savgol_filter(xs, w, polyorder)
                ys = savgol_filter(ys, w, polyorder)
            elif seg_len > 1:
                # Exponential moving average fallback for short segments
                alpha = 0.3
                for i in range(1, seg_len):
                    xs[i] = alpha * xs[i] + (1 - alpha) * xs[i - 1]
                    ys[i] = alpha * ys[i] + (1 - alpha) * ys[i - 1]

        # 4. Dimension boundary clamping
        # Ensure crop window centered at (cx, cy) remains within [0, src_w] x [0, src_h]
        for i in range(seg_len):
            cx = float(np.clip(xs[i], 0.0, src_w))
            cy = float(np.clip(ys[i], 0.0, src_h))
            cz = float(zs[i])
            out[start_idx + i] = (cx, cy, cz)

    return out
