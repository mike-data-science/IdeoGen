"""Normalize chat replay evidence without storing commenter identities."""
import json
import math
import re
from pathlib import Path
import numpy as np

REACTION = re.compile(r"\b(?:lol|lmao|kekw|omegalul|haha+|clip|wtf)\b|😂|🤣|💀", re.I)


def chat_events(path):
    """Yield seconds and reaction text from TwitchDownloader or YouTube replay."""
    path = Path(path)
    with path.open(encoding="utf-8") as stream:
        try:
            data = json.load(stream)
        except json.JSONDecodeError:
            stream.seek(0)
            data = None
        if data is not None:
            rows = data if isinstance(data, list) else data.get("comments", data.get("messages", [data]))
        else:
            rows = (json.loads(line) for line in stream if line.strip())
        for row in rows:
            replay = row.get("replayChatItemAction")
            if replay:
                try:
                    timestamp = float(replay["videoOffsetTimeMsec"]) / 1000
                except (ValueError, TypeError, KeyError):
                    continue
                text = " ".join(_message_text(action) for action in replay.get("actions", []))
            else:
                timestamp = row.get("content_offset_seconds", row.get("time_in_seconds"))
                text = (row.get("message") or {}).get("body", "") if isinstance(row.get("message"), dict) else row.get("message", "")
            if isinstance(timestamp, bool):
                continue
            try:
                timestamp = float(timestamp)
            except (ValueError, TypeError):
                continue
            if math.isfinite(timestamp) and timestamp >= 0:
                yield timestamp, str(text)


def _message_text(action):
    renderer = (action.get("addChatItemAction", {}).get("item", {}).get("liveChatTextMessageRenderer") or {})
    def content(run):
        if 'text' in run:
            return run['text']
        emoji = run.get('emoji', {})
        return ' '.join(emoji.get('shortcuts', [])) or emoji.get('emojiId', '')
    return " ".join(content(run) for run in renderer.get("message", {}).get("runs", []))


def chat_buckets(path, duration, bucket_s=10):
    count = np.zeros(math.ceil(duration / bucket_s), dtype=float)
    reactions = np.zeros_like(count)
    if path is None:
        return {"available": False, "counts": count, "reaction_counts": reactions}
    for timestamp, text in chat_events(path):
        index = int(timestamp // bucket_s)
        if index < len(count):
            count[index] += 1
            reactions[index] += bool(REACTION.search(text))
    return {"available": bool(count.sum()), "counts": count, "reaction_counts": reactions}


def propose_moments(rms_db, segments, chat, *, top=6, min_s=18., max_s=52., pre_roll_s=20.):
    """Use local loudness and delayed chat as proposal evidence, then close on speech edges."""
    if not 0 < min_s <= max_s or top < 1 or pre_roll_s < 0:
        raise ValueError("Invalid proposal bounds")
    levels = np.asarray(rms_db, dtype=float)
    if levels.ndim != 1 or not np.isfinite(levels).all():
        raise ValueError('Audio levels must be finite mono values')
    segments = speech_units(segments)
    duration = len(levels)
    if duration < min_s:
        return []
    # Compare each second with the preceding 90 seconds; silence is not a reaction.
    baseline = np.array([np.median(levels[max(0, i - 90):i + 1]) for i in range(duration)])
    loud = np.maximum(0, levels - baseline - 4) / 8
    loud[levels < -45] = 0
    chat_strength = np.zeros(duration)
    funny_strength = np.zeros(duration)
    if chat["available"]:
        for i, count in enumerate(chat["counts"]):
            preceding = chat["counts"][max(0, i - 30):i]
            median = max(1., float(np.median(preceding))) if len(preceding) else 1.
            if count < max(8., median * 2.5):
                continue
            # The reaction delay is a discovery assumption, recorded in every proposal.
            at = max(0, min(duration - 1, round(i * 10 - pre_roll_s)))
            chat_strength[at] = min(8., count / median)
            funny_strength[at] = chat["reaction_counts"][i] / max(1., count)
    scores = loud + chat_strength
    picked = []
    for peak in np.argsort(-scores, kind="stable"):
        if len(picked) >= top or scores[peak] <= 0:
            break
        start = max(0., float(peak) - 8.)
        end = min(float(duration), start + max_s)
        speech = [s for s in segments if start <= s["start"] < end]
        if speech:
            start = float(speech[0]["start"])
            complete = [s for s in speech if s["end"] - start <= max_s]
            if complete:
                end = float(complete[-1]["end"])
        if end - start < min_s or any(start < item["end"] + 2 and end > item["start"] - 2 for item in picked):
            continue
        picked.append({
            "id": f"moment-{len(picked) + 1}", "start": start, "end": end,
            "rank_score": round(float(scores[peak]), 4), "peak_s": int(peak),
            "signals": {"loudness_above_local_db": round(float(levels[peak] - baseline[peak]), 2),
                        "chat_available": chat["available"], "chat_spike": bool(chat_strength[peak]),
                        "chat_reaction_share": round(float(funny_strength[peak]), 3),
                        "chat_pre_roll_s": pre_roll_s},
            "transcript": " ".join(s["text"].strip() for s in segments if s["start"] >= start and s["end"] <= end),
        })
    return picked


def speech_units(segments):
    """Close proposals on word-level sentence edges; omit obvious ASR repetition loops."""
    out = []
    for segment in segments:
        words = [w for w in segment.get('words', []) if w['end'] > w['start']
                 and w.get('probability', 1.) >= .35]
        if not words:
            continue
        tokens = [w['word'].lower() for w in words]
        if len(tokens) > 15 and len(set(tokens)) / len(tokens) < .2:
            continue
        current = []
        for word in words:
            current.append(word)
            if re.search(r'[.!?]$', word['word']) or word['end'] - current[0]['start'] >= 12:
                out.append({'start': current[0]['start'], 'end': word['end'],
                            'text': ' '.join(w['word'] for w in current), 'words': current})
                current = []
        if current:
            out.append({'start': current[0]['start'], 'end': current[-1]['end'],
                        'text': ' '.join(w['word'] for w in current), 'words': current})
    return out


def attach_chat_context(moments, path, *, limit=12):
    """Sample anonymous, deduplicated reaction text in one replay pass."""
    if path is None:
        return moments
    for moment in moments:
        moment['chat_context'] = []
    for timestamp, text in chat_events(path):
        text = ' '.join(text.split())[:160]
        if not text:
            continue
        for moment in moments:
            reaction_at = moment['peak_s'] + moment['signals']['chat_pre_roll_s']
            sample = moment['chat_context']
            if reaction_at - 5 <= timestamp <= reaction_at + 20 and len(sample) < limit:
                if not any(row['text'] == text for row in sample):
                    sample.append({'source_time_s': timestamp, 'text': text})
    return moments
