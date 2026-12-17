# -*- coding: utf-8 -*-
"""
Voix off gratuite
=================
Ordre : ElevenLabs (si clé) → Microsoft Edge TTS (gratuit, voix neuronales,
sans clé) → gTTS (gratuit, repli). Chaque segment est synthétisé séparément,
ce qui donne un calage exact des sous-titres.
"""
import json
import os
import re
import subprocess
import time

import requests

from . import config

PAUSE = 0.18  # silence ajouté après chaque segment (s)


def _elevenlabs(text, lang, out_path):
    voice = os.getenv("ELEVENLABS_VOICE_" + lang.upper(), "21m00Tcm4TlvDq8ikWAM")
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}",
                      headers={"xi-api-key": config.ELEVENLABS_API_KEY,
                               "Content-Type": "application/json", "Accept": "audio/mpeg"},
                      json={"text": text, "model_id": "eleven_multilingual_v2"}, timeout=120)
    if r.status_code >= 400:
        raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:200]}")
    with open(out_path, "wb") as f:
        f.write(r.content)


def _edge_voice(voice):
    def fn(text, lang, out_path):
        import edge_tts
        meta = out_path + ".words.jsonl"
        try:
            edge_tts.Communicate(text, voice, rate=config.TTS_RATE,
                                 boundary="WordBoundary").save_sync(out_path, meta)
        except TypeError:  # ancienne version d'edge-tts : sans minutage des mots
            edge_tts.Communicate(text, voice, rate=config.TTS_RATE).save_sync(out_path)
        if not os.path.exists(out_path) or os.path.getsize(out_path) < 1000:
            raise RuntimeError(f"Edge TTS ({voice}) : audio vide")
    return fn


def _edge_words(meta):
    """Minutage des mots fourni par Edge TTS : [(début, fin, mot)] en secondes."""
    out = []
    if os.path.exists(meta):
        with open(meta, encoding="utf-8") as f:
            for line in f:
                try:
                    m = json.loads(line)
                except ValueError:
                    continue
                if m.get("type") == "WordBoundary" and m.get("text", "").strip():
                    t0 = m["offset"] / 1e7
                    out.append((t0, t0 + m["duration"] / 1e7, m["text"].strip()))
    return out


def _estimate_words(text, dur):
    """Minutage estimé (autres moteurs de voix) : proportionnel à la longueur des mots."""
    words = text.split()
    if not words:
        return []
    weights = [len(re.sub(r"\W", "", w)) + 2 for w in words]
    total, t, out = sum(weights), 0.0, []
    for w, k in zip(words, weights):
        d = dur * k / total
        out.append((t, t + d, w))
        t += d
    return out


def _attach_punct(text, words):
    """Remet la ponctuation du texte sur les mots minutés (pour couper les sous-titres)."""
    toks = text.split()
    res, j = [], 0
    for (a, b, w) in words:
        core = re.sub(r"\W", "", w).lower()
        shown = w
        for k in range(j, min(j + 4, len(toks))):
            if re.sub(r"\W", "", toks[k]).lower().endswith(core) and core:
                shown, j = toks[k], k + 1
                break
        res.append((a, b, shown))
    return res


def _gtts(text, lang, out_path):
    from gtts import gTTS
    gTTS(text=text, lang=lang).save(out_path)


def _engines(lang="en"):
    engines = []
    if config.ELEVENLABS_API_KEY:
        engines.append(("ElevenLabs", _elevenlabs))
    voices = [config.TTS_VOICE[lang]]
    if config.TTS_BACKUP[lang] not in voices:
        voices.append(config.TTS_BACKUP[lang])
    engines += [(f"Edge TTS {v}", _edge_voice(v)) for v in voices]
    engines.append(("gTTS (voix de secours, robotique)", _gtts))
    return engines


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=noprint_wrappers=1:nokey=1", path],
                         capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def synthesize_segments(texts, lang, workdir, with_words=False):
    """Synthétise chaque texte, ajoute une courte pause, concatène.
    Renvoie (chemin_audio_final, [durées par segment], moteur_utilisé)
    et, si with_words, aussi [[(début, fin, mot)] par segment] (temps relatifs au segment)."""
    os.makedirs(workdir, exist_ok=True)
    engines = _engines(lang)
    used = None
    wavs, durs, words = [], [], []
    for i, text in enumerate(texts):
        mp3 = os.path.join(workdir, f"seg{i:02d}.mp3")
        if os.path.exists(mp3 + ".words.jsonl"):
            os.remove(mp3 + ".words.jsonl")
        last_err = None
        for name, fn in engines:
            ok = False
            for attempt in range(3):          # Edge coupe parfois une connexion : on réessaie la même voix
                try:
                    fn(text, lang, mp3)
                    ok = True
                    break
                except Exception as e:
                    last_err = e
                    print(f"   ⚠ {name} (essai {attempt + 1}/3) : {str(e)[:160]}")
                    time.sleep(3 * (attempt + 1))
            if ok:
                used = used or name
                break
            engines = [x for x in engines if x[0] != name]  # ne pas réessayer un moteur en panne
        else:
            raise RuntimeError(f"Aucun moteur de voix n'a fonctionné : {last_err}")
        wav = os.path.join(workdir, f"seg{i:02d}.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-af", f"apad=pad_dur={PAUSE}",
                        "-ar", "44100", "-ac", "1", wav], check=True)
        wavs.append(wav)
        durs.append(duration(wav))
        ws = _edge_words(mp3 + ".words.jsonl")
        words.append(_attach_punct(text, ws) if ws else _estimate_words(text, max(durs[-1] - PAUSE, 0.3)))

    lst = os.path.join(workdir, "concat.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(w)}'\n" for w in wavs)
    final = os.path.join(workdir, "voice.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", final], check=True, cwd=workdir)
    print(f"   Voix : {used} ({sum(durs):.1f} s)")
    if with_words:
        return final, durs, used, words
    return final, durs, used
