"""Keep-range timeline math + dead-space detection.

A clip with dead space removed is a list of (start, end) KEEP ranges in
source time. Everything downstream — captions, crop trajectory, overlay
windows — must be remapped onto the concatenated output timeline. All pure
functions; the remap arithmetic is the part that silently ruins A/V sync if
it's wrong, so it lives here under tests.

Intentional-pause protection (the user's spec: "keep intentional pauses
only when they add emphasis or make the pacing feel natural"): a silence
survives the cut when it sits within EVENT_PROTECT_SEC of a detected
laugh/gasp (comedic timing beat), or when it is shorter than
NATURAL_PAUSE_MAX after a sentence-ending word (normal cadence).
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Iterable
from dataclasses import dataclass, field
import math

MIN_CUT_GAP = 0.5          # silences shorter than this always stay
BREATH_PAD = 0.15          # seconds kept on each side of a cut silence
EVENT_PROTECT_SEC = 2.0    # pauses near laughter/gasps are comedic timing
NATURAL_PAUSE_MAX = 1.1    # post-sentence pauses up to this feel natural
MAX_SOURCE_SECONDS = 366 * 86400


def _finite_number(value, label, maximum=MAX_SOURCE_SECONDS):
    # Compare before conversion: enormous JSON integers can overflow float().
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= maximum or not math.isfinite(value):
        raise ValueError(f'{label} must be a finite number between 0 and {maximum}')
    return float(value)


@dataclass
class Overlay:
    id: str
    query: str
    source: str = "pexels"          # 'pexels' | 'gemini' | 'upload'
    image_path: str = ""
    start: float = 0.0              # OUTPUT-timeline seconds
    end: float = 2.0
    # x/y are fractions of the LEFTOVER space, matching ffmpeg's
    # overlay=(W-w)*x:(H-h)*y — an overlay mathematically cannot leave the
    # frame. y=0.10 sits in the top zone, clear of a centered face.
    # Face-safe default: the director centers the face mid-frame, captions
    # own the bottom third — the safe band is the very top. y=0.04 with
    # scale 0.38 keeps the overlay's bottom edge above ~26% of the frame.
    x: float = 0.5
    y: float = 0.04
    scale: float = 0.38             # width as fraction of frame width
    animation: str = "none"         # 'none' | 'pop' | 'ping' (opt-in)
    phrase: str = ""

    def to_json(self) -> dict:
        return self.__dict__.copy()


@dataclass
class ClipEdit:
    """Per-clip overrides. Absent fields fall back to the run's globals."""

    start: float
    end: float
    caption_preset: str | None = None
    camera_mode: str | None = None
    remove_dead_space: bool = False
    disabled_cuts: list[int] = field(default_factory=list)  # legacy indices into auto cuts
    overlays: list[Overlay] = field(default_factory=list)
    caption_corrections: list[dict] = field(default_factory=list)
    cut_policy: str = 'inherit'
    retained_ranges: list[list[float]] | None = None
    kept_pauses: list[list[float]] | None = None  # exceptions in absolute source seconds

    def to_json(self) -> dict:
        d = self.__dict__.copy()
        d["overlays"] = [o.to_json() for o in self.overlays]
        return d

    @classmethod
    def from_json(cls, data: dict) -> "ClipEdit":
        from .caption_corrections import validate_corrections
        if not isinstance(data, dict):
            raise ValueError('Clip edit must be an object')
        start = _finite_number(data.get('start'), 'Clip start')
        end = _finite_number(data.get('end'), 'Clip end')
        if start >= end:
            raise ValueError('Clip source bounds are invalid')
        remove_dead_space = data.get('remove_dead_space', False)
        if not isinstance(remove_dead_space, bool):
            raise ValueError('Remove dead space must be a boolean')
        disabled_cuts = data.get('disabled_cuts', [])
        if not isinstance(disabled_cuts, list) or len(disabled_cuts) > 10000 or any(type(i) is not int or not 0 <= i < 10000 for i in disabled_cuts):
            raise ValueError('Disabled cuts must be a list of nonnegative cut indices')
        kept_pauses = data.get('kept_pauses')
        if kept_pauses is not None:
            if not isinstance(kept_pauses, list) or len(kept_pauses) > 10000:
                raise ValueError('Kept pauses must be a bounded list of source intervals')
            for interval in kept_pauses:
                if not isinstance(interval, list) or len(interval) != 2:
                    raise ValueError('Kept pauses must contain source start and end')
                a, b = (_finite_number(v, 'Kept pause timestamp') for v in interval)
                if b <= a:
                    raise ValueError('Kept pause bounds must be increasing')
        raw_overlays = data.get('overlays', [])
        if not isinstance(raw_overlays, list) or len(raw_overlays) > 1000:
            raise ValueError('Overlays must be a bounded list')
        overlays = []
        seen = set()
        for raw in raw_overlays:
            if not isinstance(raw, dict):
                raise ValueError('Each overlay must be an object')
            try:
                overlay = Overlay(**raw)
            except TypeError as exc:
                raise ValueError('Invalid overlay fields') from exc
            if not isinstance(overlay.id, str) or not overlay.id or len(overlay.id) > 200 or overlay.id in seen:
                raise ValueError('Overlay identities must be nonempty and unique')
            seen.add(overlay.id)
            if any(not isinstance(getattr(overlay, name), str) for name in ('query', 'source', 'image_path', 'phrase')):
                raise ValueError('Overlay text and asset fields must be strings')
            a = _finite_number(overlay.start, 'Overlay start')
            b = _finite_number(overlay.end, 'Overlay end')
            if b <= a:
                raise ValueError('Overlay bounds must be increasing')
            _finite_number(overlay.x, 'Overlay x', 1)
            _finite_number(overlay.y, 'Overlay y', 1)
            if _finite_number(overlay.scale, 'Overlay scale', 1) == 0:
                raise ValueError('Overlay scale must be positive')
            if overlay.animation not in ('none', 'pop', 'ping'):
                raise ValueError('Unknown overlay animation')
            overlays.append(overlay)
        policy=data.get('cut_policy','manual')  # Existing manual edit files retain their behavior.
        if policy not in ('inherit','manual'):
            raise ValueError('Unknown cut policy')
        for name in ('caption_preset', 'camera_mode'):
            value = data.get(name)
            if value is not None and (not isinstance(value, str) or not value or len(value) > 200):
                raise ValueError(f'{name} must be a nonempty string or null')
        if data.get('camera_mode') not in (None, 'cut', 'pan', 'locked'):
            raise ValueError('Unknown camera mode')
        ranges=data.get('retained_ranges')
        if ranges is not None:
            validate_retained_ranges(ranges,float(data['start']),float(data['end']))
        return cls(
            start=start,
            end=end,
            caption_preset=data.get("caption_preset"),
            camera_mode=data.get("camera_mode"),
            remove_dead_space=remove_dead_space,
            disabled_cuts=list(disabled_cuts),
            overlays=overlays,
            caption_corrections=validate_corrections(data.get('caption_corrections', [])),
            cut_policy=policy,retained_ranges=ranges,kept_pauses=kept_pauses,
        )


def same_source_ranges(timeline: dict, ranges: list[tuple[float, float]]) -> bool:
    saved = (timeline.get('edit_decisions') or {}).get('retained_ranges_ms')
    return saved == [[round(a * 1000), round(b * 1000)] for a, b in ranges]


def validate_retained_ranges(ranges,start,end):
    if not isinstance(ranges,list) or not ranges or len(ranges)>1000:
        raise ValueError('Saved cuts must contain valid source intervals')
    previous=start
    for row in ranges:
        if not isinstance(row,(list,tuple)) or len(row)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not 0 <= v <= MAX_SOURCE_SECONDS*1000 or not math.isfinite(v) for v in row):
            raise ValueError('Saved cut timestamps are invalid')
        a,b=row
        if a < start-.001 or b > end+.001 or b<=a or a < previous-.001:
            raise ValueError('Saved cuts exceed the selected source or overlap')
        previous=b
    return [(float(a),float(b)) for a,b in ranges]


def migrate_pause_choices(edit: ClipEdit, cuts: list[dict]) -> None:
    """Convert old choices using the proposals for their original bounds."""
    if edit.kept_pauses is None:
        disabled = set(edit.disabled_cuts)
        edit.kept_pauses = [[cut['start'], cut['end']] for i, cut in enumerate(cuts)
                            if i in disabled and not cut['kept']]
        edit.disabled_cuts = []


def resolve_edit_ranges(edit, words, events, saved_ranges_ms=None, *, cuts=None):
    """Caption/style edits inherit saved cuts; explicit source edits own new cuts."""
    if edit.cut_policy=='inherit':
        ranges=edit.retained_ranges
        if ranges is None and saved_ranges_ms is not None:
            validated=validate_retained_ranges(saved_ranges_ms,edit.start*1000,edit.end*1000)
            ranges=[[a/1000,b/1000] for a,b in validated]
        if ranges is not None:
            return validate_retained_ranges(ranges,edit.start,edit.end),[]
    if edit.remove_dead_space:
        if cuts is None:
            cuts = detect_dead_space(words, events, edit.start, edit.end)
        disabled = set(edit.disabled_cuts) if edit.kept_pauses is None else set()
        proposals = []
        for i, cut in enumerate(cuts):
            # A pause at either clip edge may grow or shrink during a trim.
            # Match the overlapping source interval, even if its index changes.
            matches = [] if cut['kept'] else [
                j for j, (a, b) in enumerate(edit.kept_pauses or [])
                if min(b, cut['end']) - max(a, cut['start']) > .001
            ]
            if matches:
                disabled.add(i)
            proposals.append({**cut, 'active': not cut['kept'] and i not in disabled,
                              'kept_pause_indexes': matches})
        return keep_ranges(edit.start, edit.end, cuts, disabled), proposals
    return [(edit.start,edit.end)],[]


def detect_dead_space(
    words: list[dict],
    events: list[dict],
    clip_start: float,
    clip_end: float,
) -> list[dict]:
    """Candidate cut ranges (source time) with the reason each pause was or
    wasn't protected — the UI shows every decision, click-to-toggle."""
    inside = [w for w in words if clip_start <= w["start"] < clip_end]
    cuts: list[dict] = []
    # Saved manual toggles use indices into these proposals. Keep their order
    # and veto unsafe cuts against all speech, including overlapping speakers
    # and words that start before the clip and continue inside it.
    starts = []
    latest_ends = []
    for start, end in sorted((word["start"], word["end"]) for word in words
                             if word["start"] < clip_end and word["end"] > clip_start
                             and word["end"] > word["start"]):
        starts.append(start)
        latest_ends.append(max(latest_ends[-1], end) if latest_ends else end)
    protect_spans = [
        (e["start"] - EVENT_PROTECT_SEC, e["end"] + EVENT_PROTECT_SEC)
        for e in events
        if e["type"] in ("laugh", "gasp", "scream", "applause", "cheer")
    ]

    def protected_by_event(a: float, b: float) -> bool:
        return any(a < pe and b > ps for ps, pe in protect_spans)

    boundary_pairs = []
    if inside:
        boundary_pairs.append((clip_start, inside[0]["start"], None))
        for prev, cur in zip(inside, inside[1:]):
            boundary_pairs.append((prev["end"], cur["start"], prev))
        boundary_pairs.append((inside[-1]["end"], clip_end, inside[-1]))

    for gap_start, gap_end, prev_word in boundary_pairs:
        gap = gap_end - gap_start
        if gap < MIN_CUT_GAP:
            continue
        if protected_by_event(gap_start, gap_end):
            cuts.append(
                {"start": gap_start, "end": gap_end, "kept": True, "reason": "comedic timing (near a reaction)"}
            )
            continue
        sentence_end = bool(prev_word and prev_word.get("word", "").rstrip().endswith((".", "!", "?")))
        if sentence_end and gap <= NATURAL_PAUSE_MAX:
            cuts.append(
                {"start": gap_start, "end": gap_end, "kept": True, "reason": "natural sentence pacing"}
            )
            continue
        cut_a = gap_start + BREATH_PAD
        cut_b = gap_end - BREATH_PAD
        if cut_b - cut_a < 0.2:
            continue
        cut_a, cut_b = round(cut_a, 3), round(cut_b, 3)
        prior = bisect_left(starts, cut_b) - 1
        overlaps_word = prior >= 0 and latest_ends[prior] > cut_a
        cuts.append({
            "start": cut_a, "end": cut_b, "kept": overlaps_word,
            "reason": "overlaps recorded speech" if overlaps_word else f"silence {gap:.1f}s",
        })
    return cuts


def keep_ranges(
    clip_start: float,
    clip_end: float,
    cuts: list[dict],
    disabled: Iterable[int] | None = None,
) -> list[tuple[float, float]]:
    """Subtract active cuts. Short surviving regions can contain whole words."""
    disabled = set(disabled or [])
    active = [
        c for i, c in enumerate(cuts)
        if not c.get("kept") and i not in disabled and c["end"] > clip_start and c["start"] < clip_end
    ]
    active.sort(key=lambda c: c["start"])
    ranges: list[tuple[float, float]] = []
    cursor = clip_start
    for cut in active:
        a = max(clip_start, cut["start"])
        b = min(clip_end, cut["end"])
        if a > cursor:
            ranges.append((cursor, a))
        cursor = max(cursor, b)
    if clip_end > cursor:
        ranges.append((cursor, clip_end))
    if not ranges:
        ranges = [(clip_start, clip_end)]
    return ranges


def cut_metadata_by_gap(rows: object) -> dict[tuple[int, int], dict]:
    """Index saved cut evidence using its executed source boundaries in ms."""
    metadata = {}
    if not isinstance(rows, list):
        return metadata
    for row in rows:
        if not isinstance(row, dict):
            continue
        for start_key, end_key, scale in (
            ('refined_left_boundary_ms', 'refined_right_boundary_ms', 1),
            ('start_ms', 'end_ms', 1),
            ('start', 'end', 1000),
        ):
            start, end = row.get(start_key), row.get(end_key)
            if (type(start) in (int, float) and type(end) in (int, float)
                    and 0 <= start < end <= MAX_SOURCE_SECONDS * (1000 // scale)):
                metadata[(round(start * scale), round(end * scale))] = row
                break
    return metadata


def removed_ranges(clip_start: float, clip_end: float, ranges: list[tuple[float, float]],
                   previous: object = None) -> list[dict]:
    """Record the gaps in the rendered mapping, including any edge trims."""
    cursor = round(clip_start * 1000)
    removed = []
    metadata = cut_metadata_by_gap(previous)
    bounds = [(round(a * 1000), round(b * 1000)) for a, b in ranges]
    end = round(clip_end * 1000)
    for start_ms, end_ms in [*bounds, (end, end)]:
        if start_ms > cursor:
            removed.append({**metadata.get((cursor, start_ms), {}),
                            "start": cursor / 1000, "end": start_ms / 1000,
                            "start_ms": cursor, "end_ms": start_ms})
        cursor = max(cursor, end_ms)
    return removed


class TimeRemap:
    """Source time → concatenated output time across keep ranges."""

    def __init__(self, ranges: list[tuple[float, float]]):
        self.ranges = ranges
        self._offsets: list[float] = []
        acc = 0.0
        for a, b in ranges:
            self._offsets.append(acc)
            acc += b - a
        self.output_duration = acc

    def to_output(self, t: float) -> float | None:
        """None when t falls inside a cut."""
        for (a, b), off in zip(self.ranges, self._offsets):
            if a <= t <= b:
                return round(off + (t - a), 3)
        return None

    def to_output_clamped(self, t: float) -> float:
        """Nearest output time — cut interiors snap to the following keep."""
        for (a, b), off in zip(self.ranges, self._offsets):
            if t < a:
                return round(off, 3)
            if t <= b:
                return round(off + (t - a), 3)
        return round(self.output_duration, 3)

    def remap_words(self, words: list[dict]) -> list[dict]:
        """Words surviving the cuts, times moved to the output timeline.
        A word whose middle falls in a cut is dropped (its audio is gone)."""
        out = []
        for w in words:
            mid = (w["start"] + w["end"]) / 2
            if self.to_output(mid) is None:
                continue
            a = self.to_output_clamped(w["start"])
            b = self.to_output_clamped(w["end"])
            if b <= a:
                b = a + 0.04
            out.append({**w, "start": a, "end": b})
        return out

    def remap_trajectory(self, frames: list, fps: float, clip_start: float) -> list:
        """Per-frame crop rects re-sampled onto the output timeline: output
        frame k at time k/fps maps back to a source frame inside some keep
        range."""
        out = []
        n_out = int(self.output_duration * fps)
        for k in range(n_out):
            t_out = k / fps
            # invert: half-open ranges so a frame exactly on a cut boundary
            # maps to the NEXT keep range, not the end of the previous one
            src_t = None
            for i, ((a, b), off) in enumerate(zip(self.ranges, self._offsets)):
                span = b - a
                last = i == len(self.ranges) - 1
                if off <= t_out < off + span or (last and t_out <= off + span):
                    src_t = a + (t_out - off)
                    break
            if src_t is None:
                src_t = self.ranges[-1][1]
            idx = int((src_t - clip_start) * fps)
            idx = max(0, min(idx, len(frames) - 1))
            out.append(frames[idx])
        return out or frames[:1]

    def remap_interval_ms(self, start_ms: int, end_ms: int) -> tuple[int, int] | None:
        """Convert a source-time [start_ms, end_ms] interval into output-time ms.
        Returns None if the interval falls completely inside removed speech cuts."""
        start_s = float(start_ms) / 1000.0
        end_s = float(end_ms) / 1000.0
        if end_s <= start_s:
            return None
        overlapping = [
            (max(a, start_s), min(b, end_s))
            for a, b in self.ranges
            if min(b, end_s) > max(a, start_s)
        ]
        if not overlapping:
            return None
        out_start = round(self.to_output_clamped(overlapping[0][0]) * 1000)
        out_end = round(self.to_output_clamped(overlapping[-1][1]) * 1000)
        if out_end <= out_start:
            return None
        return out_start, out_end

    def remap_cuts(self, cuts: list[int], fps: float, clip_start: float) -> list[int]:
        """Convert source-frame cut indices (relative to clip_start) into output-frame indices."""
        out: list[int] = []
        n_out = max(1, int(self.output_duration * fps))
        for cut_frame in cuts:
            src_t = clip_start + (float(cut_frame) / max(fps, 1.0))
            out_t = self.to_output(src_t)
            if out_t is None:
                continue
            idx = round(out_t * fps)
            if 0 < idx < n_out and idx not in out:
                out.append(idx)
        return sorted(out)
