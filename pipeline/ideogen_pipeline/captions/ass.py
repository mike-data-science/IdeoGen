"""ASS caption engine — word-accurate animated captions burned via libass.

Approach follows FujiwaraChoki/supoclip's ASS engine (AGPL-3.0, same
license) and openclaw-easy/ViralMint's chunking rule (AGPL-3.0), rebuilt
over our own word/event structures:

  - ONE Dialogue event per word transition, redrawing the whole chunk with
    the active word color-switched. NEVER native \\k karaoke tags — both
    shipping clones avoid them for cross-build libass reliability.
  - Words are never individually scaled (advance-width reflow makes the
    line vibrate); the chunk gets one entrance pop via \\fscx/\\fscy on the
    whole line's first event only.
  - Chunk breaks at punctuation OR a pause > 0.6 s OR the word budget.
  - Emphasis is OR-combined: power-word/numeric baseline + prosodic
    per-word RMS (top quantile within the clip) — the layer nobody
    surveyed implements (RESEARCH gap, cheap and deterministic).
  - [laughs]-style event tags come from the Stage-4 bus (never Whisper's
    hallucinated tokens), styled per the WCAG bracketed-non-speech
    convention.

Fonts are bundled OFL faces (Anton / Archivo Black / Inter) — supoclip's
THEBOLDFONT has unresolved licensing, so it was deliberately not vendored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from .styles import STYLE_PRESETS, STYLES, font_metrics, wrap_text, caption_width

FONTS_DIR = Path(__file__).parent / "fonts"

CHUNK_MAX_WORDS = 1
CHUNK_PAUSE_BREAK = 0.6
EMPHASIS_RMS_QUANTILE = 0.85

PLAY_RES_X = 1080
PLAY_RES_Y = 1920

_PUNCT_BREAK = re.compile(r"[.!?,;:]$")
_NUMERIC = re.compile(r"\d")

POWER_WORDS = {
    "insane", "crazy", "never", "secret", "worst", "best", "free", "money",
    "dead", "shocked", "literally", "truth", "million", "billion", "hate",
    "love", "wild", "unbelievable", "actually", "exposed", "huge", "zero",
}

EVENT_LABELS = {
    "laugh": "[laughs]",
    "gasp": "[gasps]",
    "scream": "[screaming]",
    "shout": "[shouting]",
    "applause": "[applause]",
    "cheer": "[cheering]",
}


@dataclass
class Preset:
    name: str
    font: str
    font_file: str
    size: int
    # ASS colors are &HAABBGGRR (alpha, blue, green, red)
    primary: str        # base word color
    active: str         # currently-spoken word
    emphasis: str       # emphasized words (prosodic/power)
    outline_color: str
    outline: int
    shadow: int
    bold: bool
    uppercase: bool
    margin_v: int       # from bottom, in PlayRes units
    pop: bool           # chunk entrance pop
    event_tag_color: str


PRESETS: dict[str, Preset] = {
    p.name: p
    for p in [
        Preset(
            name="classic",
            font="Archivo Black", font_file="ArchivoBlack-Regular.ttf", size=84,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=8, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
        Preset(
            name="beast",
            font="Archivo Black", font_file="ArchivoBlack-Regular.ttf", size=84,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=8, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
        Preset(
            name="hormozi",
            font="Montserrat", font_file="Montserrat-Black.ttf", size=90,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=10, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
        Preset(
            name="minimal",
            font="Archivo Black", font_file="ArchivoBlack-Regular.ttf", size=84,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=8, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
        Preset(
            name="karaoke-pop",
            font="Archivo Black", font_file="ArchivoBlack-Regular.ttf", size=84,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=8, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
        Preset(
            name="neon-glow",
            font="Archivo Black", font_file="ArchivoBlack-Regular.ttf", size=84,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=8, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
        Preset(
            name="redbull",
            font="Archivo Black", font_file="ArchivoBlack-Regular.ttf", size=84,
            primary="&H00FFFFFF&", active="&H00FFFFFF&", emphasis="&H0000E5FF&",
            outline_color="&H00000000&", outline=8, shadow=0,
            bold=False, uppercase=True, margin_v=560, pop=False,
            event_tag_color="&H00FFFFFF&",
        ),
    ]
}


@dataclass
class Word:
    text: str
    start: float   # relative to clip start
    end: float
    emphasized: bool = False
    speaker: str | int | None = None


@dataclass
class Chunk:
    words: list[Word] = field(default_factory=list)

    @property
    def start(self) -> float:
        return self.words[0].start

    @property
    def end(self) -> float:
        return self.words[-1].end


def chunk_words(words: list[Word], max_words: int = CHUNK_MAX_WORDS) -> list[Chunk]:
    """Punctuation OR pause > 0.6 s OR budget (ViralMint rule)."""
    chunks: list[Chunk] = []
    current = Chunk()
    for i, word in enumerate(words):
        current.words.append(word)
        nxt = words[i + 1] if i + 1 < len(words) else None
        should_break = (
            len(current.words) >= max_words
            or _PUNCT_BREAK.search(word.text) is not None
            or (nxt is not None and nxt.start - word.end > CHUNK_PAUSE_BREAK)
        )
        if should_break:
            chunks.append(current)
            current = Chunk()
    if current.words:
        chunks.append(current)
    return chunks


_STOP_WORDS = set("a an the and but or so if to of in on at for with as is was were be been being i we you he she it they this that my our their like know just really very um uh then get can do did have has had will would could should there here up down out".split())


def phrase_chunks(words, style):
    """Deterministic phrase groups with timing, speaker and measured-width budgets."""
    cleaned = []
    seen = set()
    duration = style.get("duration_s", float("inf"))
    for w in sorted(words, key=lambda w: (w.start,w.end)):
        key = (w.text,w.start,w.end)
        if key in seen or not w.text.strip() or w.end <= w.start or w.start >= duration or w.end <= 0:
            continue
        seen.add(key)
        cleaned.append(replace(w, start=max(0,w.start), end=min(duration,w.end)))
    for left,right in zip(cleaned,cleaned[1:]):
        left.end = min(left.end,right.start)
    cleaned = [w for w in cleaned if w.end > w.start]
    if style.get("display_mode") == "one-word":
        return [Chunk([word]) for word in cleaned]
    chunks=[]; current=[]
    budget = int(style["words_per_phrase"])
    font = font_metrics(style["font"],style["size"])
    width = caption_width(style)
    def text(ws):return " ".join(w.text.upper() if style.get("uppercase") else w.text for w in ws)
    for i,w in enumerate(cleaned):
        prospective=current+[w]
        if current and (w.speaker is not None and current[-1].speaker is not None and w.speaker != current[-1].speaker
                        or w.start-current[-1].end > style["pause_break_s"]
                        or w.end-current[0].start > style["max_duration_s"]
                        or font.getlength(text(prospective)) > width*style["max_lines"]):
            chunks.append(Chunk(current));current=[]
        current.append(w)
        nxt=cleaned[i+1] if i+1<len(cleaned) else None
        protected=bool(nxt and (w.text[:1].isupper() and nxt.text[:1].isupper() or _NUMERIC.search(w.text)))
        trailing=protected or w.text.casefold().strip(".,!?;:") in _STOP_WORDS or w.text.casefold().strip(".,!?;:") in {"one", "two", "three", "four", "five"}
        full=len(current)>=budget or len(text(current))>=style["max_characters"]
        can_attach=bool(nxt and trailing and len(current)<budget+2 and nxt.start-w.end<=style["pause_break_s"]
                        and nxt.speaker==w.speaker and nxt.end-current[0].start<=style["max_duration_s"]
                        and font.getlength(text(current+[nxt]))<=width*style["max_lines"])
        punctuation=bool(re.search(r"[.!?]$",w.text) or (len(current)>=3 and re.search(r"[,;:]$",w.text)))
        if punctuation or (full and not can_attach):
            chunks.append(Chunk(current));current=[]
    if current:chunks.append(Chunk(current))
    # Keep a trailing word with its phrase when no timing or speaker boundary requires it.
    for i in range(1,len(chunks)):
        left,right=chunks[i-1].words,chunks[i].words
        while len(left)>2 and left[-1].text.casefold().strip(".,!?;:") in _STOP_WORDS and not re.search(r"[.!?,;:]$",left[-1].text) and left[-1].speaker==right[0].speaker and right[0].start-left[-1].end<=style["pause_break_s"] and right[-1].end-left[-1].start<=style["max_duration_s"] and len(right)<budget+2:
            right.insert(0,left.pop())
        if len(right)==1 and len(left)>=3 and budget>1 and not re.search(r"[.!?,;:]$",left[-1].text) and right[0].speaker==left[-1].speaker and right[0].start-left[-1].end<=style["pause_break_s"]:
            pair=[left[-1],right[0]]
            if pair[-1].end-pair[0].start<=style["max_duration_s"] and font.getlength(text(pair))<=width*style["max_lines"]:
                right.insert(0,left.pop())
    return chunks


def caption_chunks(words, style, mode):
    if not style or style.get("style_schema_version") != 2:
        budget = 1 if mode == "one-word" else max(2, int((style or {}).get("words_per_phrase") or 5))
        return chunk_words(words, budget)
    chunks = phrase_chunks(words, style)
    for chunk in chunks:
        chosen = sorted(range(len(chunk.words)), key=lambda i: (-_emphasis_rank(chunk.words[i]), i))[:style["emphasis_per_group"]]
        chunk.words = [replace(word, emphasized=i in chosen and _emphasis_rank(word) > 0)
                       for i, word in enumerate(chunk.words)]
    return chunks


def caption_intervals(chunk, mode, style):
    karaoke = mode == "karaoke"
    for index in range(len(chunk.words) if karaoke else 1):
        start = chunk.words[index].start if karaoke else chunk.start
        end = chunk.words[index + 1].start if karaoke and index + 1 < len(chunk.words) else chunk.end
        active = index if mode in {"karaoke", "one-word"} else None
        if style and style.get("style_schema_version") == 2:
            active = index if style["active_word_style"] == "color" and chunk.words[index].emphasized else None
        yield index, start, end if end > start else start + .04, active


def caption_position_intervals(start, end, style):
    windows = (style or {}).get("layout_positions") or []
    boundaries = sorted({start, end, *[time for window in windows
                                       for time in (window["start_s"], window["end_s"]) if start < time < end]})
    for first, last in zip(boundaries, boundaries[1:]):
        position = next((window["position"] for window in windows
                         if window["start_s"] <= first < window["end_s"]), None)
        yield first, last, position


def _emphasis_rank(w):
    token=w.text.casefold().strip(".,!?;:")
    return (4 if _NUMERIC.search(w.text) else 3 if token in {"not","never","no","but","instead","without"}
            else 2 if token not in _STOP_WORDS and (w.emphasized or token in STYLES["emphasis_words"] or w.text[:1].isupper() and len(token)>2) else 1 if token not in _STOP_WORDS and len(token)>4 else 0)


def mark_emphasis(words: list[Word], rms_curve, grid_sec: float, clip_start: float, hook_terms=()) -> None:
    """OR-combine: power-word/numeric baseline + per-word RMS top quantile."""
    import numpy as np

    rms = np.asarray(rms_curve, dtype=float)
    word_rms = []
    for w in words:
        a = int((clip_start + w.start) / grid_sec)
        b = max(a + 1, int((clip_start + w.end) / grid_sec))
        word_rms.append(float(np.mean(rms[a : min(b, len(rms))])) if a < len(rms) else 0.0)
    threshold = float(np.quantile(word_rms, EMPHASIS_RMS_QUANTILE)) if word_rms else 1e9
    for w, r in zip(words, word_rms):
        token = w.text.lower().strip(".,!?\"'")
        w.emphasized = bool(
            token in POWER_WORDS or token in {"not", "no", "but", "instead", "without", "build", "built", "create", "lost", "failed", "software", "business", "revenue"}
            or token in {str(t).casefold().strip(".,!?;:") for t in hook_terms if len(str(t))>3 and str(t).casefold() not in _STOP_WORDS}
            or _NUMERIC.search(w.text) or (w.text[:1].isupper() and token not in _STOP_WORDS and len(token)>2)
            or (r >= threshold and r > 0)
        )


def _fmt_time(t: float) -> str:
    t = max(0.0, t)
    h = int(t // 3600)
    m = int(t % 3600 // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc(text: str) -> str:
    return text.replace("{", "(").replace("}", ")").replace("\\", "/")


def _ass_color(hex_color: str) -> str:
    color = hex_color.lstrip("#")
    if len(color) != 6 or not all(ch in "0123456789abcdefABCDEF" for ch in color):
        raise ValueError(f"invalid caption color {hex_color!r}")
    return f"&H00{color[4:6]}{color[2:4]}{color[0:2]}&".upper()


for _id,_style in STYLE_PRESETS.items():
    PRESETS[_id] = Preset(name=_id,font=_style["font_family"],font_file=_style["font_file"],size=_style["font_size"],
        primary=_ass_color(_style["base_color"]),active=_ass_color(_style["emphasis_color"]),emphasis=_ass_color(_style["emphasis_color"]),
        outline_color=_ass_color(_style["outline"]["color"]),outline=_style["outline"]["width"],shadow=_style["shadow"]["depth"],
        bold=False,uppercase=_style["uppercase"],margin_v=round(1920*(1-_style["position"]["y"])),
        pop=_style["animation_style"]=="chunk_pop",event_tag_color=_ass_color(_style["base_color"]))


def _header(preset: Preset) -> str:
    bold = -1 if preset.bold else 0
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {PLAY_RES_X}\nPlayResY: {PLAY_RES_Y}\n"
        "ScaledBorderAndShadow: yes\nWrapStyle: 1\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
        "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Cap,{preset.font},{preset.size},{preset.primary},{preset.primary},"
        f"{preset.outline_color},&H96000000,{bold},0,0,0,100,100,0,0,1,"
        f"{preset.outline},{preset.shadow},2,60,60,{preset.margin_v},1\n"
        f"Style: Tag,{preset.font},{int(preset.size * 0.55)},{preset.event_tag_color},"
        f"{preset.event_tag_color},{preset.outline_color},&H96000000,0,-1,0,0,100,100,0,0,1,"
        f"{max(2, preset.outline - 2)},0,2,60,60,{preset.margin_v + int(preset.size * 1.5)},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Text\n"
    )


def _chunk_text(chunk: Chunk, active_idx: int | None, preset: Preset, entrance: bool) -> str:
    parts: list[str] = []
    for i, word in enumerate(chunk.words):
        text = _esc(word.text.upper() if preset.uppercase else word.text)
        color = preset.active if i == active_idx else (preset.emphasis if word.emphasized else preset.primary)
        color_tag = color if color.endswith("&") else f"{color}&"
        parts.append(f"{{\\c{color_tag}}}{text}")
    line = " ".join(parts)
    if entrance and preset.pop:
        return f"{{\\fscx96\\fscy96\\t(0,110,\\fscx100\\fscy100)}}{line}"
    return line


def _strip_emojis(text: str) -> str:
    """Strip emojis and variation selectors that render as .notdef tofu boxes in libass."""
    import re
    pattern = re.compile(
        "["
        "\U00010000-\U0010ffff"
        "\u2600-\u27bf"
        "\u2300-\u23ff"
        "\u2b50-\u2b55"
        "\ufe00-\ufe0f"
        "]+",
        flags=re.UNICODE
    )
    res = pattern.sub("", text)
    return re.sub(r"\s+", " ", res).strip()


def build_ass(
    words: list[Word],
    events: list[dict],
    preset_name: str = "hormozi",
    emoji_ok: bool = False,
    primary_color: str | None = None,
    style: dict | None = None,
    headline: dict | None = None,
) -> str:
    """The full ASS document for one clip. `events` carry clip-relative
    start/end + type; only bus-detected non-speech events become tags.
    `primary_color` overrides the preset's idle-word colour: 'white' or 'yellow'."""
    import copy
    preset = copy.copy(PRESETS.get(preset_name, PRESETS["hormozi"]))
    _COLOR_MAP = {
        "white":  "&H00FFFFFF&",
        "yellow": "&H0000E5FF&",
        "cyan":   "&H00FFFFFF&",
    }
    if primary_color and primary_color in _COLOR_MAP:
        preset.primary = _COLOR_MAP[primary_color]
    if style:
        preset.font = str(style.get("font") or preset.font)
        if style.get("style_schema_version") == 2:
            preset.bold = int(style.get("font_weight",700)) >= 700
        preset.size = int(style.get("size") or preset.size)
        preset.primary = _ass_color(style["base_color"])
        preset.active = _ass_color(style["active_color"])
        preset.emphasis = _ass_color(style.get("emphasis_color") or style["active_color"])
        preset.outline_color = _ass_color(style["stroke_color"])
        preset.outline = int(style.get("stroke_width", preset.outline))
        preset.shadow = int(style.get("shadow", preset.shadow))
        preset.uppercase = bool(style.get("uppercase",preset.uppercase))
        preset.pop = style.get("animation_style", "chunk_pop" if preset.pop else "none") == "chunk_pop"
    lines = [_header(preset)]
    if style and style.get('letter_spacing'):
        header=lines[0].splitlines()
        for j,line in enumerate(header):
            if line.startswith('Style: Cap,'):
                fields=line.split(',');fields[13]=str(style['letter_spacing']);header[j]=','.join(fields)
        lines[0]='\n'.join(header)+'\n'

    mode = (style or {}).get("display_mode", "one-word")
    position_tag = ""
    if style and style.get("position_explicit"):
        pos = style["position"]
        alignment = {"left": 1, "center": 2, "right": 3}.get(style.get("alignment"), 2)
        position_tag = f"{{\\an{alignment}\\pos({round(pos['x'] * PLAY_RES_X)},{round(pos['y'] * PLAY_RES_Y)})}}"
    # A stale background colour must never draw a box once a style/template
    # has explicitly chosen background_style="none" (letters keep only their
    # outline + drop shadow, e.g. the Dylan Page DNA captions).
    has_box = bool(style and style.get("background") and style.get("background_style", "soft_box") not in (None, "", "none"))
    if style and not has_box and style.get("shadow_color"):
        shadow_color = _ass_color(style["shadow_color"])
        if style.get("shadow_opacity") is not None:
            alpha = round(255 * (1 - max(0.0, min(1.0, float(style["shadow_opacity"])))))
            shadow_color = shadow_color.replace("&H00", f"&H{alpha:02X}", 1)
        lines[0] = lines[0].replace("&H96000000", shadow_color, 1)
    if has_box:
        # ASS opaque boxes use BorderStyle 3; this is the same production
        # libass path as all captions, not a separate browser-only renderer.
        background = _ass_color(style["background"])
        if style.get("style_schema_version") == 2:
            alpha = round(255*(1-float(style.get("background_opacity",.7))))
            background = background.replace("&H00", f"&H{alpha:02X}")
            header_lines=lines[0].splitlines()
            for j,line in enumerate(header_lines):
                if line.startswith("Style: Cap,"):
                    fields=line.split(",");fields[5]=background;fields[15]="3";fields[16]="8";fields[17]="0"
                    header_lines[j]=",".join(fields)
            lines[0]="\n".join(header_lines)+"\n"
        else:
            lines[0] = lines[0].replace(
                f"{preset.outline_color},&H96000000,", f"{preset.outline_color},{background},", 1
            ).replace(f",0,0,1,{preset.outline},{preset.shadow},2,", f",0,0,3,{preset.outline},{preset.shadow},2,", 1)

    v2 = bool(style and style.get("style_schema_version") == 2)
    chunks = caption_chunks(words, style, mode)
    for chunk in chunks:
        if v2:
            display = " ".join(w.text.upper() if preset.uppercase else w.text for w in chunk.words)
            wrapped,fitted = wrap_text(display,preset.font,preset.size,caption_width(style),style["max_lines"])
            break_after = len(wrapped.split("\n")[0].split()) if "\n" in wrapped else None
        for i, start, end, active_idx in caption_intervals(chunk, mode, style):
            if v2 and style["active_word_style"] == "color":
                display_chunk = Chunk([replace(w,emphasized=False) for w in chunk.words])
            else:
                display_chunk = chunk
            text = _chunk_text(display_chunk, active_idx, preset, entrance=(i == 0))
            if v2:
                parts=text.split(" ")
                if break_after is not None:
                    parts.insert(break_after,r"\N")
                text=" ".join(parts)
                text=f"{{\\q2\\fs{fitted}}}"+text
            if not v2 and mode == "multi-line" and len(chunk.words) > 2:
                words_text = text.split(" ")
                words_text.insert(len(words_text) // 2, r"\N")
                text = " ".join(words_text)
            for a, b, pos in caption_position_intervals(start, end, style):
                tag = position_tag
                if pos is not None:
                    tag=f"{{\\an2\\pos({round(pos['x']*PLAY_RES_X)},{round(pos['y']*PLAY_RES_Y)})}}"
                lines.append(f"Dialogue: 0,{_fmt_time(a)},{_fmt_time(b)},Cap,,0,0,0,{tag+text}\n")

    if headline:
        raw_head_text = _strip_emojis(headline.get("text", ""))
        head_style = headline.get("style", {})
        template_hook = head_style.get("template_hook")
        raw_size = head_style.get("size") or (template_hook.get("size") if template_hook else 48)
        size = round(float(raw_size) * float(headline.get("scale", 1)))
        if template_hook:
            from ..creative_templates import fit_hook
            head_wrapped,size = fit_hook(raw_head_text, template_hook)
        else:
            font_name = head_style.get("font", "Montserrat-Black")
            head_wrapped,size = wrap_text(raw_head_text, font_name, size, PLAY_RES_X*.82, 2)
        font_name = template_hook.get("font", head_style.get("font", "Inter")) if template_hook else head_style.get("font", "Montserrat-Black")
        from .styles import resolve_font_path
        def _ass_font_family(fam: str) -> str:
            norm = str(fam).lower().replace('-', '').replace(' ', '').replace('_', '')
            if 'bebas' in norm: return 'Bebas Neue'
            if 'banger' in norm: return 'Bangers'
            if 'obelix' in norm: return 'ObelixPro'
            if 'montserrat' in norm: return 'Montserrat Black'
            if 'archivo' in norm: return 'Archivo Black'
            if 'anton' in norm: return 'Anton'
            return 'Inter'
        ass_family = _ass_font_family(font_name)
        fill = _ass_color(head_style.get("fill", "#111111" if template_hook else "#FFFFFF"))
        background = _ass_color(head_style.get("background", "#FFFFFF"))
        stroke = _ass_color(head_style.get("stroke", "#000000"))
        preset_id = head_style.get("preset_id")
        box = 3 if preset_id in {"boxed", "marker"} else 1
        if template_hook:box=1
        back_color = background if box == 3 else _ass_color(head_style.get("shadow", "#000000"))
        bold_flag = -1 if ass_family in {"Inter", "Inter Bold", "Archivo Black"} else 0
        header = (f"Style: Head,{ass_family},{size},{fill},{fill},{stroke},{back_color},"
                  f"{bold_flag},0,0,0,100,100,0,0,{box},3,1,2,0,0,0,1\n")
        lines[0] = lines[0].replace("[Events]\n", header + "\n[Events]\n")
        position = headline.get("position", {"x": 0.5, "y": 0.16})
        head_text = _esc(head_wrapped).replace("\n", r"\N")
        h_start_s = headline.get("start_s", headline.get("start_ms", 0) / 1000.0 if "start_ms" in headline else 0.0)
        h_end_s = headline.get("end_s", headline.get("end_ms", 3000) / 1000.0 if "end_ms" in headline else 3.0)
        if template_hook:
            import re
            accent_words = template_hook.get('accent_words', 0)
            accent_color = template_hook.get('accent', '#111111')
            fill_color = head_style.get('fill', '#111111')

            lines_list = [l for l in head_wrapped.split('\n') if l]
            num_lines = len(lines_list)

            styled_lines = []
            word_idx = 0
            for l_str in lines_list:
                parts = re.split(r'(\s+)', l_str)
                s_parts = []
                for part in parts:
                    clean_part = _strip_emojis(part)
                    if clean_part and not clean_part.isspace():
                        color = accent_color if word_idx < accent_words else fill_color
                        s_parts.append(r"{\1c" + _ass_color(color) + "}" + _esc(clean_part))
                        word_idx += 1
                    elif part and part.isspace():
                        s_parts.append(part)
                styled_lines.append(''.join(s_parts).strip())

            if template_hook.get('card'):
                from .styles import font_metrics
                # Calibrate font size for PIL metrics to match libass rendered width exactly
                calibrated_font_size = round(size / 1.2258)
                font = font_metrics(font_name, calibrated_font_size)
                pad_x = float(template_hook.get('card_padding_x', template_hook.get('card_padding', 22)))
                pad_y = float(template_hook.get('card_padding_y', 14))
                r = float(template_hook.get('card_radius', 16))

                k = 0.55228475
                cap_h = size * 0.72
                h_line = round(cap_h + 2 * pad_y)
                total_h = num_lines * h_line

                pos_x = position['x'] * PLAY_RES_X
                pos_y = position['y'] * PLAY_RES_Y
                top_y = pos_y - total_h / 2

                for line_idx, line_str in enumerate(lines_list):
                    clean_line = _strip_emojis(re.sub(r'\{.*?\}', '', line_str))
                    text_len = font.getlength(clean_line)

                    w_line = min(PLAY_RES_X * 0.94, round(text_len + 2 * pad_x))
                    center_y = top_y + (line_idx + 0.5) * h_line
                    y_pill = center_y - h_line / 2
                    x_pill = pos_x - w_line / 2
                    h_pill = h_line + (2 if line_idx < num_lines - 1 else 0)

                    r_curr = min(r, h_pill / 2, w_line / 2)
                    c_curr = (1.0 - k) * r_curr

                    path = (
                        f"m {r_curr:.1f} 0 "
                        f"l {w_line - r_curr:.1f} 0 "
                        f"b {w_line - c_curr:.1f} 0 {w_line:.1f} {c_curr:.1f} {w_line:.1f} {r_curr:.1f} "
                        f"l {w_line:.1f} {h_pill - r_curr:.1f} "
                        f"b {w_line:.1f} {h_pill - c_curr:.1f} {w_line - c_curr:.1f} {h_pill:.1f} {w_line - r_curr:.1f} {h_pill:.1f} "
                        f"l {r_curr:.1f} {h_pill:.1f} "
                        f"b {c_curr:.1f} {h_pill:.1f} 0 {h_pill - c_curr:.1f} 0 {h_pill - r_curr:.1f} "
                        f"l 0 {r_curr:.1f} "
                        f"b 0 {c_curr:.1f} {c_curr:.1f} 0 {r_curr:.1f} 0"
                    )
                    # Pill (Layer 1)
                    lines.append(f"Dialogue: 1,{_fmt_time(h_start_s)},{_fmt_time(h_end_s)},Head,,0,0,0,"
                                 f"{{\\an7\\pos({x_pill:.1f},{y_pill:.1f})\\p1\\bord0\\shad0\\1c&HFFFFFF&}}{path}\n")

                    # Text (Layer 2) - centered at (pos_x, center_y) with \an5
                    lines.append(f"Dialogue: 2,{_fmt_time(h_start_s)},{_fmt_time(h_end_s)},Head,,0,0,0,"
                                 f"{{\\an5\\pos({pos_x:.1f},{center_y:.1f})\\bord0\\shad0}}{styled_lines[line_idx]}\n")
            else:
                head_text = r"\N".join(styled_lines)
                lines.append(f"Dialogue: 2,{_fmt_time(h_start_s)},{_fmt_time(h_end_s)},Head,,0,0,0,"
                             f"{{\\bord0\\shad0\\q2\\pos({round(position['x'] * PLAY_RES_X)},{round(position['y'] * PLAY_RES_Y)})}}{head_text}\n")
        else:
            lines.append(f"Dialogue: 2,{_fmt_time(h_start_s)},{_fmt_time(h_end_s)},Head,,0,0,0,"
                         f"{{\\bord3\\shad1\\q2\\pos({round(position['x'] * PLAY_RES_X)},{round(position['y'] * PLAY_RES_Y)})}}{head_text}\n")

    for event in events:
        label = EVENT_LABELS.get(event["type"])
        if not label:
            continue
        start, end = event["start"], min(event["end"], event["start"] + 2.5)
        if emoji_ok and event["type"] == "laugh":
            label = f"{label} 😂"
        lines.append(
            f"Dialogue: 1,{_fmt_time(start)},{_fmt_time(end)},Tag,,0,0,0,"
            f"{{\\alpha&H30&}}{label}\n"
        )
    return "".join(lines)


def emoji_probe(fonts_dir: Path = FONTS_DIR) -> bool:
    """Mandatory libass guard: render one frame with an emoji through the
    subtitles filter and check it differs from a frame with plain text.
    Graceful degradation — emoji are dropped, never tofu'd."""
    import subprocess
    import tempfile

    from ..render import ffmpeg_bin

    if not ffmpeg_bin.supports_captions():
        return False

    with tempfile.TemporaryDirectory() as tmp:
        results = []
        for text in ("", "😂"):
            ass_path = Path(tmp) / f"probe_{len(results)}.ass"
            ass_path.write_text(
                "[Script Info]\nScriptType: v4.00+\nPlayResX: 192\nPlayResY: 108\n\n"
                "[V4+ Styles]\n"
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
                "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
                "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
                "MarginL, MarginR, MarginV, Encoding\n"
                "Style: D,Inter,60,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,"
                "100,100,0,0,1,0,0,5,0,0,0,1\n\n[Events]\n"
                "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Text\n"
                f"Dialogue: 0,0:00:00.00,0:00:01.00,D,,0,0,0,{text}\n"
            )
            out = Path(tmp) / f"probe_{len(results)}.png"
            proc = subprocess.run(
                [
                    ffmpeg_bin.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=black:s=192x108:d=1",
                    "-vf", f"subtitles=filename='{ass_path}':fontsdir='{fonts_dir}'",
                    "-frames:v", "1", str(out),
                ],
                capture_output=True, timeout=60,
            )
            if proc.returncode != 0 or not out.exists():
                return False
            results.append(out.read_bytes())
        # Emoji renders iff its frame differs from the empty-text baseline —
        # a tofu box also differs, but libass draws missing glyphs as nothing
        # (not tofu) with these fonts, so identical frames == no emoji.
        return results[0] != results[1]
