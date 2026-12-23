# -*- coding: utf-8 -*-
"""
Sous-titres « mot à mot » (style des Shorts populaires)
=======================================================
Groupes de 2 à 4 mots (6 en horizontal) ; le mot prononcé passe en vert et
grossit légèrement. Minutage exact grâce aux temps de mots d'Edge TTS.
Police Montserrat Black (assets/fonts, passée à ffmpeg avec fontsdir).
"""
import re

from . import config

GREEN_ASS = "&H0080FF5C&"   # #5CFF80 en BGR
WHITE_ASS = "&H00FFFFFF&"


def _ts(t):
    t = max(t, 0)
    h, m, s = int(t // 3600), int((t % 3600) // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc(w):
    return w.replace("{", "(").replace("}", ")").replace("\\", "/")


def groups(words, max_words, max_chars):
    """Coupe la liste [(début, fin, mot)] en groupes courts, de préférence après la ponctuation."""
    words = [w for w in words if re.search(r"\w", w[2])]     # pas de ponctuation seule à l'écran
    out, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        text = " ".join(x[2] for x in cur)
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt[0] - w[1]) if nxt else 0
        if (len(cur) >= max_words or len(text) >= max_chars or re.search(r"[,.;:!?…»]$", w[2])
                or gap > 0.35):
            out.append(cur)
            cur = []
    if cur:
        if out and len(cur) == 1 and len(out[-1]) < max_words:
            out[-1] += cur
        else:
            out.append(cur)
    return out


def build(words_per_seg, durations, show, out_path, orientation="vertical"):
    """words_per_seg : [[(début, fin, mot)] par segment, temps relatifs au segment]
    durations : durée de chaque segment ; show : [bool] sous-titres affichés pour ce segment."""
    vertical = orientation == "vertical"
    w, h = (1080, 1920) if vertical else (1920, 1080)
    size, outline = (88, 8) if vertical else (62, 6)
    max_words, max_chars = (3, 18) if vertical else (6, 42)
    pos = r"\an5\pos(540,1470)" if vertical else r"\an2\pos(960,1030)"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Montserrat Black,{size},&H00FFFFFF,&H000000FF,&H00200B0B,&H00000000,0,0,0,0,100,100,0,0,1,{outline},0,5,40,40,40,1
Style: Handle,Montserrat ExtraBold,{34 if vertical else 30},&H00B0A296,&H000000FF,&H00200B0B,&H00000000,0,0,0,0,100,100,0,0,1,2,0,{2 if vertical else 9},60,60,{110 if vertical else 50},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events, t0 = [], 0.0
    for ws, dur, on in zip(words_per_seg, durations, show):
        if on and ws:
            gs = groups(ws, max_words, max_chars)
            for gi, g in enumerate(gs):
                g_end = gs[gi + 1][0][0] if gi + 1 < len(gs) else min(g[-1][1] + 0.25, dur)
                shown = [_esc(x[2].upper() if vertical else x[2]) for x in g]
                for k, (a, b, _) in enumerate(g):
                    end = g[k + 1][0] if k + 1 < len(g) else g_end
                    parts = []
                    for j, word in enumerate(shown):
                        if j == k:
                            parts.append(f"{{\\c{GREEN_ASS}\\fscx108\\fscy108}}{word}{{\\c{WHITE_ASS}\\fscx100\\fscy100}}")
                        else:
                            parts.append(word)
                    start = t0 + (g[0][0] if k == 0 else a)
                    events.append(f"Dialogue: 0,{_ts(start)},{_ts(t0 + end)},Cap,,0,0,0,,{{{pos}}}" + " ".join(parts))
        t0 += dur
    if config.BRAND_HANDLE:
        events.append(f"Dialogue: 1,{_ts(0)},{_ts(t0)},Handle,,0,0,0,,{_esc(config.BRAND_HANDLE)}")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(header + "\n".join(events) + "\n")
    return out_path
