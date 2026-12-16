# -*- coding: utf-8 -*-
"""
Montage vidéo (ffmpeg)
======================
Pratiques reprises des chaînes populaires :
  - bandeau de série numéroté en haut (« Un outil en 60 s · n°12 ») ;
  - preuve visuelle : capture de la page source ou du site de l'outil ;
  - sous-titres découpés en courtes phrases (5 à 7 mots), calés sur la voix ;
  - barre de progression en bas ;
  - vertical 1080x1920 pour les Shorts, 1920x1080 avec cartes de chapitre pour le récap.
"""
import os
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageFilter

from . import config

FPS = 30
SIZES = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}

PALETTES = {
    "email": ((0x1E, 0x3A, 0x8A), (0x38, 0xBD, 0xF8)),
    "meetings": ((0x0F, 0x76, 0x6E), (0x2D, 0xD4, 0xBF)),
    "writing": ((0x6C, 0x3F, 0xF0), (0xFF, 0x5C, 0x8A)),
    "research": ((0x11, 0x18, 0x27), (0x63, 0x66, 0xF1)),
    "planning": ((0x7C, 0x2D, 0x12), (0xF5, 0x9E, 0x0B)),
    "sales": ((0x83, 0x18, 0x43), (0xF4, 0x72, 0xB6)),
    "automation": ((0x14, 0x53, 0x2D), (0x84, 0xCC, 0x16)),
    "data": ((0x0C, 0x4A, 0x6E), (0x22, 0xD3, 0xEE)),
}
FORMAT_PALETTE = {"actu": ((0x0B, 0x10, 0x20), (0x1D, 0x4E, 0xD8)), "recap": ((0x11, 0x18, 0x27), (0x4C, 0x1D, 0x95))}
ACCENT = (0x5C, 0xFF, 0x80)


def _font(size, bold=True):
    for name in (["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else
                 ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"]):
        for d in ("/usr/share/fonts/truetype/liberation", "/usr/share/fonts/truetype/dejavu",
                  "/usr/share/fonts/truetype/liberation2", "C:/Windows/Fonts"):
            p = os.path.join(d, name)
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def _gradient(size, colors):
    w, h = size
    mask = Image.linear_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", size, colors[1]), Image.new("RGB", size, colors[0]), mask)


def _pill(draw, xy_center, text, font, fill=(0, 0, 0), color=(255, 255, 255)):
    cx, cy = xy_center
    l, t, r, b = draw.textbbox((0, 0), text, font=font)
    w, h = r - l + 56, b - t + 30
    draw.rounded_rectangle([cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2], radius=h // 2, fill=fill)
    draw.text((cx, cy), text, font=font, fill=color, anchor="mm")


def make_background(out_path, theme, fmt, orientation, series="", shot=None, credit="", card=None):
    """Fond : dégradé + bandeau de série + capture d'écran en carte (+ carte de chapitre)."""
    size = SIZES[orientation]
    w, h = size
    colors = FORMAT_PALETTE.get(fmt) or PALETTES.get(theme) or PALETTES["writing"]
    img = _gradient(size, colors).convert("RGBA")
    d = ImageDraw.Draw(img)
    if series:
        _pill(d, (w // 2, 120 if orientation == "vertical" else 70), series.upper(),
              _font(40 if orientation == "vertical" else 34), fill=(0, 0, 0, 170))
    if shot and os.path.exists(shot):
        s = Image.open(shot).convert("RGB")
        maxw = 960 if orientation == "vertical" else 1180
        maxh = 720 if orientation == "vertical" else 640
        s.thumbnail((maxw, maxh))
        x = (w - s.width) // 2
        y = 220 if orientation == "vertical" else 150
        shadow = Image.new("RGBA", (s.width + 40, s.height + 40), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).rounded_rectangle([20, 20, s.width + 20, s.height + 20], 28, fill=(0, 0, 0, 140))
        img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(14)), (x - 20, y - 6))
        m = Image.new("L", s.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, s.width, s.height], 24, fill=255)
        img.paste(s, (x, y), m)
        if credit:
            d.text((w // 2, y + s.height + 34), f"Source : {credit}", font=_font(30, False),
                   fill=(255, 255, 255, 220), anchor="mm")
    if card:
        f = _font(88 if orientation == "horizontal" else 72)
        d.text((w // 2, h // 2 - 120), card, font=f, fill=ACCENT + (255,), anchor="mm")
    img.convert("RGB").save(out_path)
    return out_path


def _ts(t):
    t = max(t, 0)
    h, m, s = int(t // 3600), int((t % 3600) // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _chunks(text, max_words=7):
    """Courtes phrases à l'écran, coupées de préférence sur la ponctuation."""
    words = text.split()
    out, cur = [], []
    for wd in words:
        cur.append(wd)
        if len(cur) >= max_words or (len(cur) >= 4 and re.search(r"[,.;:!?…]$", wd)):
            out.append(" ".join(cur))
            cur = []
    if cur:
        if out and len(cur) <= 2:
            out[-1] += " " + " ".join(cur)
        else:
            out.append(" ".join(cur))
    return out


def build_ass(segments, durations, out_path, orientation="vertical", with_shot=False):
    """segments : [(texte_lu, texte_affiché, style[, carte])] ; durations : durée de chaque segment."""
    w, h = SIZES[orientation]
    f = config.FONT
    if orientation == "vertical":
        align, mv = (2, 360) if with_shot else (5, 80)
        pop, acc, tool, hd = 64, 76, 104, 46
    else:
        align, mv = 2, 110
        pop, acc, tool, hd = 58, 64, 84, 36
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Pop,{f},{pop},&H00FFFFFF,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,6,3,{align},110,110,{mv},1
Style: Accent,{f},{acc},&H0066E0FF,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,{align},110,110,{mv},1
Style: Tool,{f},{tool},&H0080FF5C,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,{align},110,110,{mv},1
Style: Handle,{f},{hd},&H00FFFFFF,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,3,0,{9 if orientation == 'horizontal' else 2},60,60,{50 if orientation == 'horizontal' else 150},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events, t = [], 0.0
    for seg, dur in zip(segments, durations):
        shown, style = seg[1].replace("\n", " "), seg[2]
        # texte simple et long → courtes phrases successives (style des Shorts populaires)
        if "{" not in shown and len(shown) > 48 and style in ("Pop", "Accent"):
            parts = _chunks(shown)
            total = sum(len(p) for p in parts)
            tt = t
            for p in parts:
                pd = dur * len(p) / total
                events.append(f"Dialogue: 0,{_ts(tt)},{_ts(tt + pd)},{style},,0,0,0,,{{\\fad(60,40)}}{p}")
                tt += pd
        else:
            events.append(f"Dialogue: 0,{_ts(t)},{_ts(t + dur)},{style},,0,0,0,,{{\\fad(100,60)}}{shown}")
        t += dur
    if config.BRAND_HANDLE:
        hdl = config.BRAND_HANDLE.replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 1,{_ts(0)},{_ts(t)},Handle,,0,0,0,,{hdl}")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(header + "\n".join(events) + "\n")
    return out_path


def _filters(ass_path, total_dur, orientation, zoom):
    w, h = SIZES[orientation]
    ass_esc = os.path.abspath(ass_path).replace("\\", "/").replace(":", "\\:")
    frames = int(total_dur * FPS) + FPS
    base = (f"zoompan=z='min(zoom+0.0003,1.05)':d={frames}:s={w}x{h}:fps={FPS}" if zoom
            else f"scale={w}:{h},fps={FPS}")
    bar = 12 if orientation == "vertical" else 8
    return (f"[0:v]{base},subtitles='{ass_esc}'[v0];"
            f"color=c=0x5CFF80:s={w}x{bar}:r={FPS}[bar];"
            f"[v0][bar]overlay=x='-W+W*t/{total_dur:.2f}':y=H-{bar}:shortest=1[v]")


def assemble(audio_path, ass_path, out_path, total_dur, orientation, bg_path=None, slides=None):
    """bg_path : une image (Shorts, léger zoom) ; slides : [(image, durée)] (récap)."""
    if slides:
        lst = os.path.join(os.path.dirname(out_path), os.path.basename(out_path) + ".slides.txt")
        with open(lst, "w") as f:
            for img, dur in slides:
                f.write(f"file '{os.path.abspath(img)}'\nduration {dur:.3f}\n")
            f.write(f"file '{os.path.abspath(slides[-1][0])}'\n")
        inputs = ["-f", "concat", "-safe", "0", "-i", lst]
        zoom = False
    else:
        inputs = ["-loop", "1", "-framerate", "1", "-i", bg_path]
        zoom = True
    cmd = (["ffmpeg", "-y", "-v", "error"] + inputs +
           ["-i", audio_path, "-filter_complex", _filters(ass_path, total_dur, orientation, zoom),
            "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-t", f"{total_dur:.2f}",
            "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-movflags", "+faststart", out_path])
    subprocess.run(cmd, check=True)
    return out_path
