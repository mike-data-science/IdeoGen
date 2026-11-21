"""Bounded, crop/scale-tolerant ORB matching around existing temporal anchors."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SAMPLE_MS = 500
FRAME_SIZE = 512
MATCH_RADIUS_MS = 5000


@dataclass
class FrameFeatures:
    time_ms: int
    points: np.ndarray
    descriptors: np.ndarray | None


def describe_frame(frame: np.ndarray, time_ms: int = 0) -> FrameFeatures:
    """ORB descriptors on resized grayscale content; black padding is masked."""
    if frame.ndim == 3:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    else:
        gray = frame
    height, width = gray.shape
    ratio = min(FRAME_SIZE / max(1, width), FRAME_SIZE / max(1, height))
    scaled = cv2.resize(gray, (max(1, round(width * ratio)), max(1, round(height * ratio))),
                        interpolation=cv2.INTER_AREA if ratio < 1 else cv2.INTER_LINEAR)
    canvas = np.zeros((FRAME_SIZE, FRAME_SIZE), dtype=np.uint8)
    top = (FRAME_SIZE - scaled.shape[0]) // 2
    left = (FRAME_SIZE - scaled.shape[1]) // 2
    canvas[top:top + scaled.shape[0], left:left + scaled.shape[1]] = scaled
    mask = np.zeros_like(canvas)
    mask[top:top + scaled.shape[0], left:left + scaled.shape[1]] = 255
    detector = cv2.ORB_create(nfeatures=900, edgeThreshold=12, fastThreshold=8)
    keypoints, descriptors = detector.detectAndCompute(canvas, mask)
    points = np.float32([point.pt for point in keypoints]).reshape(-1, 2)
    return FrameFeatures(time_ms, points, descriptors)


def match_features(short: FrameFeatures, source: FrameFeatures) -> dict[str, Any] | None:
    """Ratio-test ORB matches, then demand spatially spread affine-RANSAC inliers."""
    if short.descriptors is None or source.descriptors is None or min(len(short.points), len(source.points)) < 10:
        return None
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(short.descriptors, source.descriptors, k=2)
    good = [left for pair in pairs if len(pair) == 2 for left, right in [pair]
            if left.distance < .77 * right.distance and left.distance <= 72]
    if len(good) < 10:
        return None
    short_points = np.float32([short.points[match.queryIdx] for match in good])
    source_points = np.float32([source.points[match.trainIdx] for match in good])
    affine, mask = cv2.estimateAffinePartial2D(source_points, short_points, method=cv2.RANSAC,
                                               ransacReprojThreshold=4, maxIters=1000, confidence=.995)
    if affine is None or mask is None:
        return None
    keep = mask.ravel().astype(bool)
    inliers = int(keep.sum())
    if inliers < 8 or inliers / len(good) < .5:
        return None
    spread = np.ptp(source_points[keep], axis=0)
    if spread[0] < 45 or spread[1] < 35:
        return None
    scale = float(np.hypot(affine[0, 0], affine[0, 1]))
    if not .25 <= scale <= 6:
        return None
    return {"matches": len(good), "inliers": inliers,
            "inlier_fraction": round(inliers / len(good), 4), "scale": round(scale, 3),
            "affine": affine.tolist(), "spatial_span_px": spread.tolist()}


def _frame_stream(path: Path, start_ms: int, end_ms: int):
    """FFmpeg seeks to one candidate window; emit only low-res sampled frames."""
    if end_ms <= start_ms:
        return
    command = ["ffmpeg", "-v", "error", "-ss", f"{start_ms / 1000:.3f}", "-i", str(path),
               "-t", f"{(end_ms - start_ms) / 1000:.3f}", "-an",
               "-vf", f"fps={1000 / SAMPLE_MS:g},scale={FRAME_SIZE}:{FRAME_SIZE}:force_original_aspect_ratio=decrease,"
                      f"pad={FRAME_SIZE}:{FRAME_SIZE}:(ow-iw)/2:(oh-ih)/2",
               "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"]
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frame_bytes = FRAME_SIZE * FRAME_SIZE
    index = 0
    try:
        assert proc.stdout is not None
        while True:
            chunk = proc.stdout.read(frame_bytes)
            if not chunk:
                break
            if len(chunk) != frame_bytes:
                raise RuntimeError(f"Partial decoded frame from {path}")
            yield describe_frame(np.frombuffer(chunk, dtype=np.uint8).reshape(FRAME_SIZE, FRAME_SIZE),
                                 start_ms + index * SAMPLE_MS)
            index += 1
        if proc.wait() != 0:
            raise RuntimeError(f"Visual frame sampling failed: {path}")
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        if proc.poll() is None:
            proc.kill()
            proc.wait()


def _prediction(final_ms: int, anchors: list[dict[str, Any]]) -> int | None:
    if not anchors:
        return None
    for row in anchors:
        if row["final_start_ms"] <= final_ms < row["final_end_ms"]:
            return row["source_start_ms"] + final_ms - row["final_start_ms"]
    left = next((row for row in reversed(anchors) if row["final_end_ms"] <= final_ms), None)
    right = next((row for row in anchors if row["final_start_ms"] > final_ms), None)
    if left and right:
        final_gap = right["final_start_ms"] - left["final_end_ms"]
        source_gap = right["source_start_ms"] - left["source_end_ms"]
        if 0 < final_gap <= 12000 and 0 <= source_gap <= 45000:
            return round(left["source_end_ms"] + (final_ms - left["final_end_ms"]) * source_gap / final_gap)
        return None
    if left:
        return left["source_end_ms"] + final_ms - left["final_end_ms"]
    if right:
        return right["source_start_ms"] + final_ms - right["final_start_ms"]
    return None


def _windows(anchors: list[dict[str, Any]], short_duration_ms: int,
             source_duration_ms: int) -> list[tuple[int, int]]:
    windows = []
    for final_ms in range(0, short_duration_ms, SAMPLE_MS):
        predicted = _prediction(final_ms, anchors)
        if predicted is None:
            continue
        begin = max(0, (predicted - MATCH_RADIUS_MS) // SAMPLE_MS * SAMPLE_MS)
        end = min(source_duration_ms, (predicted + MATCH_RADIUS_MS + SAMPLE_MS - 1) // SAMPLE_MS * SAMPLE_MS)
        if begin < end:
            windows.append((begin, end))
    merged: list[list[int]] = []
    for begin, end in sorted(windows):
        if merged and begin <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([begin, end])
    return [(begin, end) for begin, end in merged]


def local_visual_candidates(*, source_path: str | Path, short_path: str | Path,
                            alignment: list[dict[str, Any]], source_duration_ms: int,
                            short_duration_ms: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Search candidate windows only; ambiguous/isolated frame hits abstain."""
    anchors = sorted((row for row in alignment if row["decision"] in {"KEEP", "MOVE"}
                      and row["source_start_ms"] is not None), key=lambda row: row["final_start_ms"])
    windows = _windows(anchors, short_duration_ms, source_duration_ms)
    if not windows:
        return [], {"warning": "no_temporal_anchors_for_visual_search", "sampled_source_frames": 0,
                    "sampled_short_frames": 0, "weak_matches": 0, "ambiguous_matches": 0}
    source_frames = [frame for begin, end in windows for frame in _frame_stream(Path(source_path), begin, end)]
    short_frames = list(_frame_stream(Path(short_path), 0, short_duration_ms))
    hits = []
    weak = ambiguous = 0
    densities = []
    for frame in short_frames:
        predicted = _prediction(frame.time_ms, anchors)
        if predicted is None:
            continue
        options = []
        for candidate in source_frames:
            if abs(candidate.time_ms - predicted) > MATCH_RADIUS_MS:
                continue
            metrics = match_features(frame, candidate)
            if metrics:
                options.append((metrics["inliers"], candidate.time_ms, metrics))
        if not options:
            weak += 1
            continue
        options.sort(key=lambda item: -item[0])
        best = options[0]
        far_rivals = [item for item in options[1:] if abs(item[1] - best[1]) >= 1500]
        if far_rivals and far_rivals[0][0] >= max(best[0] - 2, best[0] * .85):
            ambiguous += 1
            continue
        hits.append({"final_ms": frame.time_ms, "source_ms": best[1], **best[2]})
        densities.append(best[2])
    runs = []
    for hit in hits:
        source_step = hit["source_ms"] - runs[-1][-1]["source_ms"] if runs else 0
        if runs and hit["final_ms"] - runs[-1][-1]["final_ms"] == SAMPLE_MS and \
                SAMPLE_MS // 2 <= source_step <= SAMPLE_MS * 3 // 2:
            runs[-1].append(hit)
        else:
            runs.append([hit])
    candidates = []
    for run in runs:
        if len(run) < 2:
            weak += len(run)
            continue
        count = len(run)
        inliers = round(sum(item["inliers"] for item in run) / count, 2)
        candidates.append({"final_start_ms": run[0]["final_ms"],
                           "final_end_ms": min(short_duration_ms, run[-1]["final_ms"] + SAMPLE_MS),
                           "source_start_ms": run[0]["source_ms"],
                           "source_end_ms": run[-1]["source_ms"] + SAMPLE_MS,
                           "confidence": round(min(.88, .48 + .025 * inliers + .04 * count), 4),
                           "evidence": [{"kind": "visual_local_feature_match", "method": "orb_affine_ransac",
                                         "final_start_ms": run[0]["final_ms"],
                                         "final_end_ms": min(short_duration_ms, run[-1]["final_ms"] + SAMPLE_MS),
                                         "source_start_ms": run[0]["source_ms"],
                                         "source_end_ms": run[-1]["source_ms"] + SAMPLE_MS,
                                         "sampled_frames": count, "mean_matches": round(sum(x["matches"] for x in run) / count, 2),
                                         "mean_inliers": inliers,
                                         "mean_inlier_fraction": round(sum(x["inlier_fraction"] for x in run) / count, 4)}]})
    return candidates, {"source_windows_ms": windows, "sampled_source_frames": len(source_frames),
                        "sampled_short_frames": len(short_frames), "weak_matches": weak,
                        "ambiguous_matches": ambiguous,
                        "accepted_visual_runs": len(candidates),
                        "mean_inlier_count": round(sum(x["inliers"] for x in densities) / len(densities), 2) if densities else None,
                        "mean_match_count": round(sum(x["matches"] for x in densities) / len(densities), 2) if densities else None}
