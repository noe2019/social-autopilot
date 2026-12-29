#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compose les musiques instrumentales ORIGINALES de « Ma Minute avec Dieu » (aucun droit tiers).
Quatre ambiances, trois morceaux chacune :  python tools/make_prayer_music.py
  paisible  : piano rare et nappe douce       lumineux : arpèges clairs, cloches légères
  fort      : cordes graves qui s'élèvent     recueilli : piano feutré, très simple
Il faut numpy, scipy et ffmpeg."""
import os
import subprocess
import sys
import wave

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_music as m  # noqa: E402

OUT = os.path.join(m.ROOT, "prieres", "assets", "music")
SR = m.SR
# accords (demi-tons depuis la tonique), 4 mesures
PROG = {
    "paisible": [[[0, 7, 12, 16], [-3, 4, 7, 12], [5, 9, 12, 19], [0, 7, 12, 14]],
                 [[0, 4, 7, 14], [5, 9, 12, 16], [-3, 0, 4, 11], [5, 9, 12, 14]],
                 [[0, 7, 11, 16], [-3, 4, 7, 11], [-7, 0, 5, 9], [-5, 2, 7, 12]]],
    "lumineux": [[[0, 4, 7, 12], [7, 11, 14, 19], [-3, 4, 9, 12], [5, 9, 12, 17]],
                 [[0, 7, 12, 16], [5, 12, 17, 21], [7, 11, 14, 19], [0, 7, 12, 16]],
                 [[5, 9, 12, 16], [0, 4, 7, 12], [7, 11, 14, 17], [-3, 4, 9, 12]]],
    "fort": [[[-3, 4, 9, 12], [5, 9, 12, 17], [0, 7, 12, 16], [-5, 2, 7, 11]],
             [[-3, 0, 4, 9], [-7, 0, 5, 9], [0, 4, 7, 12], [-5, -1, 2, 7]],
             [[0, 7, 12, 16], [-5, 2, 7, 11], [-3, 4, 9, 12], [-7, 0, 5, 9]]],
    "recueilli": [[[-3, 4, 7, 12], [5, 9, 12, 16], [0, 4, 7, 11], [-5, 2, 5, 11]],
                  [[0, 4, 7, 11], [-3, 0, 4, 7], [2, 5, 9, 12], [-5, 2, 5, 9]],
                  [[-3, 0, 4, 11], [-7, -3, 0, 7], [0, 4, 7, 14], [-5, -1, 2, 9]]],
    # chaleureux : nappe enveloppante, piano feutré, accords majeurs ouverts (chaud et apaisant)
    "chaleureux": [[[0, 7, 12, 16], [-5, 2, 7, 14], [-3, 4, 9, 12], [5, 9, 12, 16]],
                   [[0, 4, 7, 14], [5, 9, 12, 16], [-3, 0, 4, 11], [-5, 2, 7, 12]],
                   [[0, 7, 11, 16], [-3, 4, 7, 12], [5, 9, 14, 17], [0, 7, 12, 16]]],
}
KEY = {"paisible": (53, 55, 50), "lumineux": (55, 57, 52), "fort": (50, 53, 55), "recueilli": (52, 50, 57), "chaleureux": (50, 52, 48)}
BPM = {"paisible": (52, 56, 50), "lumineux": (66, 62, 70), "fort": (60, 64, 58), "recueilli": (54, 58, 52), "chaleureux": (50, 52, 48)}
# volumes : nappe, piano, basse, cloches
MIX = {"paisible": (.17, .26, .08, 0), "lumineux": (.13, .28, .10, .07), "fort": (.30, .17, .20, 0), "recueilli": (.10, .32, .07, 0), "chaleureux": (.24, .22, .11, .05)}


def cloche(f, d=3.5):
    t = np.arange(int(d * SR)) / SR
    return (np.sin(2 * np.pi * f * t) + .4 * np.sin(2 * np.pi * 2.76 * f * t) * np.exp(-4 * t)) * np.exp(-1.6 * t) * m.env(len(t), .004, .2)


def morceau(mood, i):
    rng = np.random.default_rng(sum(map(ord, mood)) * 10 + i)
    prog, key, beat = PROG[mood][i], KEY[mood][i], 60 / BPM[mood][i]
    bar, bars, tail = 4 * beat, 20, 6.0
    n = int((bars * bar + tail) * SR)
    pad, piano, basse, cl = (np.zeros(n) for _ in range(4))
    pas = {"paisible": [0, 2, 3], "recueilli": [0, 1, 2, 3], "fort": [0, 2], "lumineux": [0, 1, 2, 3, 2, 1, 2, 3], "chaleureux": [0, 2, 3]}[mood]
    for b in range(bars):
        ch, t0 = prog[b % 4], b * bar
        elan = .55 + .45 * np.sin(np.pi * (b % 8 + .5) / 8) if mood == "fort" else 1.0
        for x in ch[:3]:
            m.add(pad, m.pad_voice(m.f(key + x), bar + 1.3, rng) * elan, t0)
        tb = np.arange(int(bar * SR)) / SR
        m.add(basse, np.sin(2 * np.pi * m.f(key - 12 + ch[0]) * tb) * np.exp(-tb * .5) * m.env(len(tb), .06, .4) * elan, t0)
        for k, ix in enumerate(pas):
            if b % 8 == 7 and k > len(pas) // 2:
                continue                                      # la phrase respire toutes les 8 mesures
            m.add(piano, m.keys_note(m.f(key + 12 + ch[ix]), 3.2) * rng.uniform(.6, .95),
                  t0 + k * bar / len(pas) + rng.uniform(0, .02))
        if b % 4 == 0:
            m.add(cl, cloche(m.f(key + 24 + ch[2])), t0 + 2 * beat)
    norm = lambda x: x / (np.abs(x).max() + 1e-9)             # noqa: E731
    pad = signal.sosfilt(signal.butter(2, (1300 if mood == "fort" else 900) / (SR / 2), output="sos"), pad)
    piano = signal.sosfilt(signal.butter(2, (1500 if mood in ("recueilli", "chaleureux") else 4000) / (SR / 2), output="sos"), piano)
    x = sum(v * norm(s) for v, s in zip(MIX[mood], (pad, piano, basse, cl)))
    t, voies = np.arange(int(2.8 * SR)) / SR, []
    for g in (1, 2):                                          # réverbération stéréo douce
        ir = np.random.default_rng(g).normal(0, 1, len(t)) * np.exp(-t * 2.3)
        ir = signal.sosfilt(signal.butter(1, 2600 / (SR / 2), output="sos"), ir)
        y = x + .38 * signal.fftconvolve(x, ir / np.sqrt((ir ** 2).sum()))[:n]
        fin = int(bars * bar * SR)
        boucle = y[:fin].copy()
        boucle[:n - fin] += y[fin:]                           # boucle sans coupure
        voies.append(boucle)
    s = np.stack(voies, 1)
    return (s / np.abs(s).max() * .7 * 32767).astype(np.int16)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for mood in PROG:
        for i in range(3):
            pcm, wav = morceau(mood, i), os.path.join(OUT, "tmp.wav")
            with wave.open(wav, "wb") as w:
                w.setnchannels(2)
                w.setsampwidth(2)
                w.setframerate(SR)
                w.writeframes(pcm.tobytes())
            mp3 = os.path.join(OUT, f"{mood}_{i + 1}.mp3")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af", "loudnorm=I=-20:TP=-2", "-ar", "44100",
                            "-b:a", "128k", mp3], check=True)
            os.remove(wav)
            print(f"✓ {os.path.relpath(mp3, m.ROOT)} ({len(pcm) / SR:.0f} s)")
