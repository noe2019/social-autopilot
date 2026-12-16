# -*- coding: utf-8 -*-
"""
Son : musique de fond discrète + petits effets aux changements d'image
======================================================================
- Musique : un morceau pris dans assets/music/ (mp3, m4a, wav, ogg), en boucle,
  à volume bas, baissé automatiquement quand la voix parle. Aucun morceau → pas
  de musique (la vidéo fonctionne quand même).
- Effets : « souffle » très court synthétisé ici (aucun fichier, aucun droit),
  placé aux changements d'image.
"""
import glob
import math
import os
import random
import struct
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUSIC_DIR = os.path.join(ROOT, "assets", "music")
RATE = 44100


def pick_music(seed):
    files = sorted(f for ext in ("mp3", "m4a", "wav", "ogg")
                   for f in glob.glob(os.path.join(MUSIC_DIR, f"*.{ext}")))
    if not files:
        return None
    return files[random.Random(seed).randrange(len(files))]


def _whoosh(dur=0.32, amp=0.22, seed=7):
    """Bruit filtré dont la brillance monte puis descend : un « souffle » doux."""
    rnd = random.Random(seed)
    n = int(dur * RATE)
    out, y = [], 0.0
    for i in range(n):
        x = i / n
        env = math.sin(math.pi * x) ** 2
        cutoff = 0.04 + 0.30 * math.sin(math.pi * x)        # filtre passe-bas variable
        y += cutoff * (rnd.uniform(-1, 1) - y)
        out.append(int(max(-1, min(1, y * env * amp * 3.2)) * 32767))
    return struct.pack(f"<{n}h", *out)


def _pop(dur=0.09, amp=0.18, freq=880):
    n = int(dur * RATE)
    out = [int(amp * math.exp(-8 * i / n) * math.sin(2 * math.pi * freq * i / RATE) * 32767) for i in range(n)]
    return struct.pack(f"<{n}h", *out)


def sfx_track(times, total, out_path, pops=()):
    """Piste d'effets (wav mono) : un souffle à chaque instant de `times`, un « pop » à `pops`."""
    buf = bytearray(int(total * RATE) * 2 + 2)
    wh, pp = _whoosh(), _pop()

    def put(t, clip):
        o = int(max(t, 0) * RATE) * 2
        end = min(o + len(clip), len(buf))
        if o < end:
            buf[o:end] = clip[: end - o]

    for t in times:
        put(t - 0.12, wh)    # le souffle commence juste avant la coupe
    for t in pops:
        put(t + 0.02, pp)
    with wave.open(out_path, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(bytes(buf))
    return out_path


def mix_filter(voice_idx, music_idx=None, sfx_idx=None, music_vol=0.16):
    """Graphe ffmpeg : voix + musique (baissée sous la voix) + effets → [a]."""
    parts = [f"[{voice_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[vo][vk]"]
    mix = ["[vo]"]
    if music_idx is not None:
        parts.append(f"[{music_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo,volume={music_vol},"
                     f"afade=t=in:d=1.5[mu]")
        parts.append("[mu][vk]sidechaincompress=threshold=0.02:ratio=6:attack=15:release=350[md]")
        mix.append("[md]")
    else:
        parts.append("[vk]anullsink")
    if sfx_idx is not None:
        parts.append(f"[{sfx_idx}:a]aformat=sample_rates=44100:channel_layouts=stereo[fx]")
        mix.append("[fx]")
    if len(mix) == 1:
        parts.append("[vo]alimiter=limit=0.95[a]")
    else:
        parts.append(f"{''.join(mix)}amix=inputs={len(mix)}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    return ";".join(parts)
