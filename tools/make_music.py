#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Compose des musiques de fond ORIGINALES (lo-fi calme), sans aucun droit d'auteur tiers :
aucune réclamation Content ID possible, utilisables sur toutes les plateformes.

  python tools/make_music.py            # écrit assets/music/hackia_01.mp3 … hackia_08.mp3
  python tools/make_music.py --n 3      # seulement 3 morceaux

Chaque morceau boucle sans coupure (la fin rejoint le début) et dure environ 90 s.
Il faut numpy, scipy et ffmpeg.
"""
import argparse
import os
import subprocess
import wave

import numpy as np
from scipy import signal

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "assets", "music")

# Progressions (accords en notes MIDI relatives à la tonique), une par morceau
PROGS = [
    [[0, 3, 7, 10], [-4, 0, 3, 7], [-9, -5, -2, 3], [-2, 2, 5, 9]],      # i7 – VI – IV – VII
    [[0, 4, 7, 11], [-3, 0, 4, 7], [5, 9, 12, 16], [7, 11, 14, 17]],     # Imaj7 – vi – IV – V
    [[0, 3, 7, 10], [5, 8, 12, 15], [-2, 2, 5, 9], [3, 7, 10, 14]],      # i7 – iv7 – VII – III
    [[0, 4, 7, 14], [-5, -1, 2, 7], [-3, 0, 4, 9], [-7, -3, 0, 4]],      # I – V – vi – IV
    [[0, 3, 7, 14], [-4, 0, 3, 10], [-7, -4, 0, 7], [-5, -1, 2, 9]],     # i – VI – iv – V
    [[0, 4, 7, 11], [2, 5, 9, 12], [4, 7, 11, 14], [5, 9, 12, 16]],      # Imaj7 – ii7 – iii7 – IVmaj7
    [[0, 3, 7, 10], [-2, 2, 5, 9], [-4, 0, 3, 7], [-5, -1, 2, 5]],       # i7 – VII – VI – V7
    [[0, 4, 9, 14], [-3, 0, 4, 11], [-5, -1, 2, 9], [-7, -3, 0, 7]],     # I6/9 – vi – V – IV
]
KEYS = [57, 60, 55, 62, 52, 58, 53, 59]          # tonique (MIDI) par morceau
BPMS = [82, 88, 76, 90, 80, 86, 78, 84]
DRUMS = [True, True, False, True, True, False, True, True]


def f(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def env(n, a, r, sustain=1.0):
    e = np.ones(n) * sustain
    na, nr = min(int(a * SR), n), min(int(r * SR), n)
    if na:
        e[:na] = np.linspace(0, sustain, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def pad_voice(freq, dur, rng):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for det in (-0.12, 0.0, 0.11):
        ff = freq * 2 ** (det / 12)
        ph = rng.uniform(0, 2 * np.pi)
        for k in range(1, 7):                       # dent de scie douce (6 harmoniques)
            out += np.sin(2 * np.pi * ff * k * t + ph * k) / (k ** 1.4)
    return out * env(len(t), 0.9, 1.2)


def keys_note(freq, dur):
    t = np.arange(int(dur * SR)) / SR
    tone = (np.sin(2 * np.pi * freq * t) + 0.35 * np.sin(2 * np.pi * 2 * freq * t) * np.exp(-t * 5)
            + 0.12 * np.sin(2 * np.pi * 3 * freq * t) * np.exp(-t * 8))
    return tone * np.exp(-t * 1.7) * env(len(t), 0.005, 0.08)


def kick(dur=0.32):
    t = np.arange(int(dur * SR)) / SR
    fr = 45 + 70 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t * 11)


def noise_hit(dur, lo, hi, decay, rng):
    n = int(dur * SR)
    b, a = signal.butter(2, [lo / (SR / 2), min(hi / (SR / 2), 0.99)], btype="band")
    return signal.lfilter(b, a, rng.uniform(-1, 1, n)) * np.exp(-np.arange(n) / SR * decay)


def add(buf, clip, start):
    s = int(start * SR)
    e = min(s + len(clip), len(buf))
    if s < e:
        buf[s:e] += clip[: e - s]


def track(i, bars=32):
    rng = np.random.default_rng(1000 + i)
    prog, key, bpm, drums = PROGS[i % len(PROGS)], KEYS[i % len(KEYS)], BPMS[i % len(BPMS)], DRUMS[i % len(DRUMS)]
    beat = 60 / bpm
    bar = 4 * beat
    total = bars * bar
    tail = 4.0
    n = int((total + tail) * SR)
    pad, keys, bass, drum = (np.zeros(n) for _ in range(4))
    arp_pat = [[0, 1, 2, 3, 2, 1, 2, 3], [0, 2, 1, 3, 0, 2, 3, 1], [0, 1, 2, 1, 3, 2, 1, 2]][i % 3]
    for b in range(bars):
        ch = prog[b % len(prog)]
        t0 = b * bar
        for m in ch:
            add(pad, pad_voice(f(key + m), bar + 0.9, rng), t0)
        add(bass, np.sin(2 * np.pi * f(key - 24 + ch[0]) * np.arange(int(bar * SR)) / SR)
            * np.exp(-np.arange(int(bar * SR)) / SR * 1.2), t0)
        if b % 8 >= 2:                                # le piano entre après 2 mesures, respire toutes les 8
            for k, idx in enumerate(arp_pat):
                if rng.random() < 0.85:
                    add(keys, keys_note(f(key + 12 + ch[idx % len(ch)]), 1.6) * rng.uniform(0.7, 1.0),
                        t0 + k * beat / 2 + rng.uniform(0, 0.012))
        if drums and b % 16 not in (0, 15):
            for q in range(4):
                if q in (0, 2):
                    add(drum, kick() * 0.9, t0 + q * beat)
                if q in (1, 3):
                    add(drum, noise_hit(0.14, 900, 4000, 28, rng) * 0.35, t0 + q * beat)
                for h in (0, 0.5):
                    add(drum, noise_hit(0.04, 6000, 14000, 90, rng) * 0.12 * rng.uniform(0.6, 1.0),
                        t0 + (q + h) * beat + (0.03 if h else 0))
    lp = signal.butter(2, 1400 / (SR / 2), output="sos")
    pad = signal.sosfilt(lp, pad)
    mix = 0.10 * pad / (np.abs(pad).max() + 1e-9) + 0.22 * keys / (np.abs(keys).max() + 1e-9) \
        + 0.22 * bass / (np.abs(bass).max() + 1e-9) + (0.30 * drum / (np.abs(drum).max() + 1e-9) if drums else 0)
    # léger « pompage » au rythme du kick, filtre lo-fi, saturation douce, souffle de vinyle
    t = np.arange(n) / SR
    mix *= 1 - 0.18 * np.exp(-((t % beat) / 0.12)) if drums else 1
    mix = signal.sosfilt(signal.butter(2, 6500 / (SR / 2), output="sos"), mix)
    mix = np.tanh(mix * 1.6) / 1.6
    mix += signal.sosfilt(signal.butter(1, 3000 / (SR / 2), output="sos"), rng.normal(0, 0.004, n))
    # boucle sans coupure : la queue (résonances) revient au début
    m = int(total * SR)
    loop = mix[:m].copy()
    loop[: n - m] += mix[m:]
    loop = loop / (np.abs(loop).max() + 1e-9) * 0.7
    stereo = np.stack([loop, np.roll(loop, int(0.011 * SR)) * 0.96], axis=1)
    return (stereo * 32767).astype(np.int16), bpm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for i in range(a.n):
        pcm, bpm = track(i)
        wav = os.path.join(a.out, f"hackia_{i + 1:02d}.wav")
        with wave.open(wav, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
        mp3 = wav[:-4] + ".mp3"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-af", "loudnorm=I=-18:TP=-2:LRA=11",
                        "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "160k", mp3], check=True)
        os.remove(wav)
        print(f"✓ {os.path.relpath(mp3, ROOT)}  ({len(pcm) / SR:.0f} s, {bpm} BPM)")


if __name__ == "__main__":
    main()
