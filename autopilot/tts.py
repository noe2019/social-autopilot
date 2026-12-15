# -*- coding: utf-8 -*-
"""
Voix off gratuite
=================
Ordre : ElevenLabs (si clé) → Microsoft Edge TTS (gratuit, voix neuronales,
sans clé) → gTTS (gratuit, repli). Chaque segment est synthétisé séparément,
ce qui donne un calage exact des sous-titres.
"""
import os
import subprocess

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
        edge_tts.Communicate(text, voice, rate=config.TTS_RATE).save_sync(out_path)
        if not os.path.exists(out_path) or os.path.getsize(out_path) < 1000:
            raise RuntimeError(f"Edge TTS ({voice}) : audio vide")
    return fn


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


def synthesize_segments(texts, lang, workdir):
    """Synthétise chaque texte, ajoute une courte pause, concatène.
    Renvoie (chemin_audio_final, [durées par segment], moteur_utilisé)."""
    os.makedirs(workdir, exist_ok=True)
    engines = _engines(lang)
    used = None
    wavs, durs = [], []
    for i, text in enumerate(texts):
        mp3 = os.path.join(workdir, f"seg{i:02d}.mp3")
        last_err = None
        for name, fn in engines:
            try:
                fn(text, lang, mp3)
                used = used or name
                break
            except Exception as e:
                last_err = e
                print(f"   ⚠ {name} : {e}")
                engines = [x for x in engines if x[0] != name]  # ne pas réessayer un moteur en panne
        else:
            raise RuntimeError(f"Aucun moteur de voix n'a fonctionné : {last_err}")
        wav = os.path.join(workdir, f"seg{i:02d}.wav")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", mp3, "-af", f"apad=pad_dur={PAUSE}",
                        "-ar", "44100", "-ac", "1", wav], check=True)
        wavs.append(wav)
        durs.append(duration(wav))

    lst = os.path.join(workdir, "concat.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.basename(w)}'\n" for w in wavs)
    final = os.path.join(workdir, "voice.wav")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c", "copy", final], check=True, cwd=workdir)
    print(f"   Voix : {used} ({sum(durs):.1f} s)")
    return final, durs, used
