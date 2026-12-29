# -*- coding: utf-8 -*-
"""Narration : voix neuronale Supertonic (licence OpenRAIL-M), chaque phrase est retranscrite
par Whisper et recommencée si elle est mal dite."""
import base64
import difflib
import glob
import json
import os
import re
import subprocess
import tarfile

from .episode import norm, phrases

CACHE = os.getenv("VEILLE_CACHE", os.path.expanduser("~/.cache/veille"))
PAQUETS = ["donki-lle-voice-multi", "donki-lle-voice-multi-2", "donki-lle-voice-multi-3"]
VERSION = "0.1.1"
VOIX = int(os.getenv("VEILLE_VOIX") or 9)
PRON = {"Charan": "Karane", "Beer Schéba": "Ber Chéba", "Luz.": "Louz.", "aîné": "éné", "Ésaü": "Éza-u"}


def modele():
    d = os.path.join(CACHE, "supertonic")
    if os.path.exists(os.path.join(d, "ok")):
        return d
    os.makedirs(d, exist_ok=True)
    for p in PAQUETS:
        x = os.path.join(CACHE, p)
        os.makedirs(x, exist_ok=True)
        subprocess.run(["npm", "pack", f"@3sln/{p}@{VERSION}", "--silent", "--ignore-scripts"], cwd=x, check=True, stdout=subprocess.DEVNULL)
        with tarfile.open(glob.glob(os.path.join(x, "*.tgz"))[0]) as t:
            t.extractall(x, filter="data")
    r = open(os.path.join(CACHE, PAQUETS[0], "package", "voice.js"), encoding="utf-8").read()
    j = json.loads(r[r.index("{"):r.rindex("}") + 1])
    for f, v in j["files"].items():
        b = b""
        for part in v["parts"]:
            n, c = re.match(r"@3sln/(donki-lle-voice-multi(?:-\d)?)@[\d.]+/(c/\d+\.js)$", part).groups()
            s = open(os.path.join(CACHE, n, "package", c), encoding="utf-8").read()
            b += base64.b64decode(s[s.index('"') + 1:s.rindex('"')])
        if len(b) != v["size"]:
            raise RuntimeError(f"modèle vocal incomplet : {f}")
        with open(os.path.join(d, os.path.basename(f)), "wb") as o:
            o.write(b)
    open(os.path.join(d, "ok"), "w").close()
    return d


def _tts():
    import sherpa_onnx as s
    D = modele() + "/"
    return s.OfflineTts(s.OfflineTtsConfig(model=s.OfflineTtsModelConfig(
        supertonic=s.OfflineTtsSupertonicModelConfig(D + "duration_predictor.onnx", D + "text_encoder.onnx", D + "vector_estimator.onnx",
                                                     D + "vocoder.onnx", D + "tts.json", D + "unicode_indexer.bin", D + "voice.bin"), num_threads=1)))


def _dire(t, texte, vitesse, pas):
    import numpy as np
    import sherpa_onnx as s
    g = s.GenerationConfig()
    g.sid, g.speed, g.num_steps, g.silence_scale = VOIX, vitesse, pas, 1.0
    g.extra = {"lang": "fr"}
    a = t.generate(texte, g)
    return np.array(a.samples, dtype=np.float32), a.sample_rate


def _oral(s, pron):
    s = s.replace("…", ".")
    for a, b in pron.items():
        s = s.replace(a, b)
    return re.sub(r"\.\s*\.", ".", re.sub(r" ([;:!?])", r"\1", s).replace(":.", "."))


def _travail(arg):
    part, total, liste, pron, dossier = arg
    import soundfile as sf
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly
    w = WhisperModel(os.getenv("VEILLE_WHISPER") or "small", device="cpu", compute_type="int8", cpu_threads=1, download_root=None)
    t, bilan = _tts(), []
    for i, s in enumerate(liste):
        f = os.path.join(dossier, f"{i:03d}.wav")
        if i % total != part or os.path.exists(f):
            continue
        meilleur = None
        for k in range(5):
            x, sr = _dire(t, _oral(s, pron), (.76, .8, .76, .73, .82)[k] if len(s) > 25 else .8, 12 if k < 2 else 16)
            g, _ = w.transcribe(resample_poly(x, 16000 // 100, sr // 100).astype("float32"), language="fr", beam_size=3, condition_on_previous_text=False)
            h = " ".join(q.text for q in g)
            r = difflib.SequenceMatcher(None, norm(s), norm(h), autojunk=False).ratio()
            if meilleur is None or r > meilleur[0]:
                meilleur = (r, x, h)
            if r > .96:
                break
        sf.write(f, meilleur[1], sr)
        bilan.append((i, round(meilleur[0], 3), s, meilleur[2]))
    return bilan


def narrer(lignes, m, dossier, procs=None):
    """Une voix .wav par phrase. Renvoie les phrases douteuses [(n°, note, texte, entendu)]."""
    from multiprocessing import get_context
    os.makedirs(dossier, exist_ok=True)
    archive = m["base"] + ".voix.tar"
    liste = [p[0] for p in phrases(lignes)]
    if os.path.exists(archive):                         # voix déjà enregistrée et approuvée
        with tarfile.open(archive) as t:
            t.extractall(dossier, filter="data")
        for f in glob.glob(os.path.join(dossier, "*.ogg")):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-ar", "44100", "-ac", "1", f[:-4] + ".wav"], check=True)
        n = len(glob.glob(os.path.join(dossier, "*.wav")))
        if n != len(liste):
            raise RuntimeError(f"voix enregistrée : {n} fichiers pour {len(liste)} phrases")
        return []
    modele()
    n = procs or max(1, (os.cpu_count() or 2) - 1)
    pron = {**PRON, **m.get("prononciation", {})}
    with get_context("spawn").Pool(n) as p:
        res = [x for r in p.map(_travail, [(k, n, liste, pron, dossier) for k in range(n)]) for x in r]
    ratees = [x for x in res if x[1] < .6 and len(x[2]) > 15]
    if len(ratees) > 3:
        raise RuntimeError(f"voix : {len(ratees)} phrases incompréhensibles, par exemple « {ratees[0][2]} »")
    return sorted((x for x in res if x[1] < .9), key=lambda x: x[1])
