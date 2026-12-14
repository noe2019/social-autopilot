# -*- coding: utf-8 -*-
"""
Sous-titres + montage vertical 1080x1920 (ffmpeg)
=================================================
Fond dégradé (couleurs propres à chaque thème) avec léger zoom, voix off,
sous-titres calés exactement sur chaque segment, pseudo du compte en bas.
"""
import os
import subprocess

from PIL import Image

from . import config

W, H, FPS = 1080, 1920, 30

PALETTES = {
    "study": ((0x6C, 0x3F, 0xF0), (0xFF, 0x5C, 0x8A)),
    "writing": ((0x0F, 0x76, 0x6E), (0x2D, 0xD4, 0xBF)),
    "research": ((0x1E, 0x3A, 0x8A), (0x38, 0xBD, 0xF8)),
    "organization": ((0x7C, 0x2D, 0x12), (0xF5, 0x9E, 0x0B)),
    "coding": ((0x11, 0x18, 0x27), (0x63, 0x66, 0xF1)),
    "jobsearch": ((0x83, 0x18, 0x43), (0xF4, 0x72, 0xB6)),
    "focus": ((0x14, 0x53, 0x2D), (0x84, 0xCC, 0x16)),
}


def make_background(theme, out_path):
    c1, c2 = PALETTES.get(theme, PALETTES["study"])
    mask = Image.linear_gradient("L").resize((W, H))
    img = Image.composite(Image.new("RGB", (W, H), c2), Image.new("RGB", (W, H), c1), mask)
    img.save(out_path)
    return out_path


def _ts(t):
    t = max(t, 0)
    h, m, s = int(t // 3600), int((t % 3600) // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _esc(text):
    return text.replace("\n", " ").replace("{", "(").replace("}", ")")


def build_ass(segments, durations, out_path):
    """segments : [(texte_lu, texte_affiché, style)] ; durations : durée de chaque segment."""
    f = config.FONT
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Pop,{f},78,&H00FFFFFF,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,6,3,5,110,110,80,1
Style: Accent,{f},88,&H0066E0FF,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,5,110,110,80,1
Style: Tool,{f},112,&H0080FF5C,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,8,3,5,110,110,80,1
Style: Handle,{f},46,&H00FFFFFF,&H000000FF,&H00201010,&H64000000,-1,0,0,0,100,100,0,0,1,3,0,2,60,60,150,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events, t = [], 0.0
    for (_, shown, style), d in zip(segments, durations):
        events.append(f"Dialogue: 0,{_ts(t)},{_ts(t + d)},{style},,0,0,0,,"
                      f"{{\\fad(100,60)}}{_esc(shown)}")
        t += d
    if config.BRAND_HANDLE:
        events.append(f"Dialogue: 1,{_ts(0)},{_ts(t)},Handle,,0,0,0,,{_esc(config.BRAND_HANDLE)}")
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(header + "\n".join(events) + "\n")
    return out_path


def assemble(theme, audio_path, ass_path, out_path, total_dur, workdir):
    bg = make_background(theme, os.path.join(workdir, "bg.png"))
    ass_esc = os.path.abspath(ass_path).replace("\\", "/").replace(":", "\\:")
    frames = int(total_dur * FPS) + FPS
    vf = (f"zoompan=z='min(zoom+0.0005,1.10)':d={frames}:s={W}x{H}:fps={FPS},"
          f"subtitles='{ass_esc}'")
    cmd = ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "1", "-i", bg,
           "-i", audio_path, "-filter_complex", f"[0:v]{vf}[v]", "-map", "[v]", "-map", "1:a",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-r", str(FPS), "-t", f"{total_dur:.2f}", "-c:a", "aac", "-b:a", "160k",
           "-ar", "44100", "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)
    return out_path
