# -*- coding: utf-8 -*-
"""Narration. Trois moteurs, choisis par la variable VEILLE_VOIX :
- « edge:fr-FR-VivienneMultilingualNeural » (défaut) : voix neuronale Microsoft, gratuite ;
- « gemini:Sulafat » : la plus expressive, on lui donne une consigne de jeu ; demande une clé Gemini
  avec facturation (le palier gratuit s'arrête à 10 demandes par jour, un épisode en prend 15 à 25) ;
- « 0 » à « 9 » : voix Supertonic, sans réseau, utilisée en dernier secours.
Tout est retranscrit par Whisper et recommencé si c'est mal dit. Jamais deux voix dans un épisode."""
import base64
import difflib
import glob
import json
import os
import re
import shutil
import subprocess
import tarfile
import time

from .episode import norm, phrases

CACHE = os.getenv("VEILLE_CACHE", os.path.expanduser("~/.cache/veille"))
PAQUETS = ["donki-lle-voice-multi", "donki-lle-voice-multi-2", "donki-lle-voice-multi-3"]
VERSION = "0.1.1"
CHOIX = (os.getenv("VEILLE_VOIX") or "edge:fr-FR-VivienneMultilingualNeural").strip()
VOIX = int(CHOIX) if CHOIX.isdigit() else 9
MODELES = (os.getenv("VEILLE_VOIX_MODELE") or "gemini-3.8-flash-tts").split(",")
BUDGET = int(os.getenv("VEILLE_VOIX_DEMANDES") or 45)          # demandes Gemini par épisode, au plus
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


# --- Voix Gemini ---------------------------------------------------------------------------------
STYLE = ("speaking very slowly and softly, warm, tender and hushed, "
         "like a loving parent soothing a tired child at bedtime")


class Quota(Exception):
    pass


def _gemini(textes, style, nom, modele_voix):
    """Un passage → signal mono 44,1 kHz. Une demande ratée compte aussi dans le quota : peu de relances."""
    import requests
    import soundfile as sf
    if "3.8" in modele_voix:
        contenu = {"type": "text", "text": " <long pause> ".join(textes), "annotations": [{"type": "speech_metadata", "style": style}]}
    else:                                               # modèles précédents : la consigne se donne en toutes lettres
        contenu = {"type": "text", "text": f"Read this aloud in French, {style}. Leave a long silence between paragraphs:\n\n" + "\n\n".join(textes)}
    corps = {"model": modele_voix, "input": [{"type": "user_input", "content": [contenu]}],
             "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": nom}]}}
    err = ""
    for k in range(3):
        t0 = time.time()
        try:
            r = requests.post("https://generativelanguage.googleapis.com/v1beta/interactions", json=corps, timeout=900,
                              headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        except requests.RequestException as e:
            err = type(e).__name__
        else:
            if r.status_code == 200:
                a = [c for x in r.json().get("steps", []) for c in (x.get("content") or []) if c.get("type") == "audio"]
                if a:
                    os.makedirs(CACHE, exist_ok=True)
                    f = os.path.join(CACHE, f"g{os.getpid()}_{time.time_ns()}")
                    b = base64.b64decode(a[-1]["data"])
                    with open(f, "wb") as o:
                        o.write(b)
                    brut = [] if b[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
                    subprocess.run(["ffmpeg", "-v", "error", "-y", *brut, "-i", f, "-ar", "44100", "-ac", "1", "-f", "wav", f + ".wav"], check=True)
                    w, _ = sf.read(f + ".wav", dtype="float32")
                    os.remove(f)
                    os.remove(f + ".wav")
                    print(f"      passage de {sum(map(len, textes))} caractères : {len(w) / 44100:.0f} s de voix en {time.time() - t0:.0f} s", flush=True)
                    return w
                err = f"réponse sans audio {r.text[:300]}"
            else:
                err = f"HTTP {r.status_code} {r.text[:400]}"
                if (r.status_code in (400, 401, 403, 404) and "could not be completed" not in r.text) or (r.status_code == 429 and re.search(r"per.?day|daily", r.text, re.I)):
                    raise Quota(err)
        print(f"      demande ratée après {time.time() - t0:.0f} s : {err[:300]}", flush=True)
        time.sleep(35 if "429" in err else 10)
    raise Quota(err)


def _decouper(w, textes, whisper):
    """Retrouve chaque phrase dans le paragraphe : [(début, fin, note, entendu)] en échantillons."""
    import numpy as np
    from scipy.signal import resample_poly
    sr = 44100
    seg, _ = whisper.transcribe(resample_poly(w, 160, 441).astype("float32"), language="fr", beam_size=3, word_timestamps=True, condition_on_previous_text=False)
    mots = [(q.start, q.end, q.word) for x in seg for q in (x.words or [])]
    if not mots:
        return None
    entendu, tm = "", []
    for a, b, m in mots:
        n = norm(m)
        entendu += n
        tm += [(a, b)] * len(n)
    ref = "".join(norm(t) for t in textes)
    vers = {}
    for bl in difflib.SequenceMatcher(None, ref, entendu, autojunk=False).get_matching_blocks():
        for k in range(bl.size):
            vers[bl.a + k] = bl.b + k
    pas = int(.02 * sr)
    n = len(w) // pas
    niv = np.sqrt((w[:n * pas].reshape(n, pas) ** 2).mean(1))
    coupes, pos = [0], 0
    for t in textes[:-1]:
        pos += len(norm(t))
        av = next((vers[k] for k in range(pos - 1, max(-1, pos - 9), -1) if k in vers), None)
        ap = next((vers[k] for k in range(pos, min(len(ref), pos + 8)) if k in vers), None)
        if av is None or ap is None:
            return None
        a, b = max(tm[av][0], tm[av][1] - .35), tm[ap][0] + .25          # entre la fin d'un mot et le début du suivant
        i, j = int(a * sr / pas), max(int(a * sr / pas) + 3, int(b * sr / pas))
        z = niv[i:j]
        if not len(z):
            return None
        calme = z <= max(z.min() * 2.5, .004)                             # plus long silence de cette zone
        deb, best = None, (0, int(z.argmin()))
        for k, c in enumerate(list(calme) + [False]):
            if c and deb is None:
                deb = k
            elif not c and deb is not None:
                best = max(best, (k - deb, (k + deb) // 2))
                deb = None
        coupes.append((i + best[1]) * pas)
    coupes.append(len(w))
    out, pos = [], 0
    for t, a, b in zip(textes, coupes, coupes[1:]):
        L = len(norm(t))
        q = [vers[k] for k in range(pos, pos + L) if k in vers]
        h = entendu[min(q):max(q) + 1] if q else ""
        pos += L
        out.append((a, b, difflib.SequenceMatcher(None, norm(t), h, autojunk=False).ratio(), h))
    return out


def _paragraphes(ph, nombre=None):
    """Découpe l'épisode en `nombre` longs passages, de préférence avant une phrase de récit :
    la voix garde son élan. Au-delà d'environ 1 300 caractères, Gemini interrompt souvent le son."""
    nombre = nombre or max(1, round(sum(len(t) for t, _, _ in ph) / 1250))
    cible = sum(len(t) for t, _, _ in ph) / nombre
    g, n = [[]], 0
    for i, (t, genre, _) in enumerate(ph):
        plein = n >= cible * .93 and genre == "" or n >= cible * 1.12
        if g[-1] and plein and len(g) < nombre:
            g.append([])
            n = 0
        g[-1].append((i, t))
        n += len(t)
    return g


def _gemini_tout(ph, pron, dossier, nom, modele_voix):
    import numpy as np
    import soundfile as sf
    from concurrent.futures import ThreadPoolExecutor
    from faster_whisper import WhisperModel
    w8 = WhisperModel(os.getenv("VEILLE_WHISPER") or "small", device="cpu", compute_type="int8", cpu_threads=max(1, (os.cpu_count() or 2) - 1))
    bilan, appels, relances = [], 0, 0

    def demander(bloc, neuf=False):
        import hashlib
        import soundfile as sf
        L = [_oral(t, pron) for _, t in bloc]
        # chaque passage réussi est gardé (cache GitHub) : une relance du robot ne le redemande pas
        os.makedirs(os.path.join(CACHE, "passages"), exist_ok=True)
        f = os.path.join(CACHE, "passages", hashlib.sha256("|".join([modele_voix, nom, STYLE, *L]).encode()).hexdigest()[:24])
        if not neuf and os.path.exists(f + ".ogg"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f + ".ogg", "-ar", "44100", "-ac", "1", f + ".wav"], check=True)
            w, _ = sf.read(f + ".wav", dtype="float32")
            os.remove(f + ".wav")
            return w
        w = _gemini(L, STYLE, nom, modele_voix)
        sf.write(f + ".wav", w, 44100)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f + ".wav", "-c:a", "libopus", "-b:a", "64k", f + ".ogg"], check=True)
        os.remove(f + ".wav")
        return w

    def ecrire(w, bloc, dec):
        voise = np.abs(w) > .02
        gain = .085 / max(1e-4, float(np.sqrt((w[voise] ** 2).mean()))) if voise.any() else 1.0
        for (i, t), (a, b, r, h) in zip(bloc, dec):
            sf.write(os.path.join(dossier, f"{i:03d}.wav"), np.clip(w[a:b] * gain, -.98, .98), 44100)
            bilan.append((i, round(r, 3), t, h))

    blocs = _paragraphes(ph)
    print(f"   voix Gemini « {nom} » ({modele_voix}) : {len(blocs)} passages", flush=True)
    with ThreadPoolExecutor(2) as px:
        file = [(b, px.submit(demander, b), None) for b in blocs]
        while file:
            bloc, fut, avant = file.pop(0)
            try:
                w = fut.result()
                appels += 1
                dec = _decouper(w, [t for _, t in bloc], w8)
            except Quota:
                if avant is None:
                    for _, f, _ in file:
                        f.cancel()
                    raise
                w, dec = None, None                                     # la première prise servira
            mal = lambda d: 999 if d is None else sum(len(norm(t)) > 12 and r < .75 for (_, _, r, _), (_, t) in zip(d, bloc))
            if avant is not None and mal(avant[1]) <= mal(dec):          # garder la meilleure des deux prises
                w, dec = avant
            if mal(dec) == 0 or (avant is not None and mal(dec) <= max(1, len(bloc) // 15)):
                ecrire(w, bloc, dec)
            elif avant is None and len(blocs) + relances < BUDGET:
                relances += 1
                file.append((bloc, px.submit(demander, bloc, True), (w, dec)))
            elif mal(dec) <= max(1, len(bloc) // 15):
                ecrire(w, bloc, dec)
            else:
                raise RuntimeError(f"passage mal dit ({mal(dec)} phrases) : {bloc[0][1][:80]}")
    print(f"   {appels} appels à Gemini", flush=True)
    return bilan


# --- Voix Edge -----------------------------------------------------------------------------------
# (débit, hauteur) : le récit coule, l'Écriture se pose, la prière ralentit encore
JEU = {"": ("-17%", "-3Hz"), ">": ("-21%", "-5Hz"), "&": ("-23%", "-5Hz")}


def respirer(w, sr=44100, facteur=1.7, maxi=1.3):
    """Allonge les petits silences à l'intérieur d'une phrase : la voix prend le temps de respirer."""
    import numpy as np
    pas = int(.01 * sr)
    n = len(w) // pas
    niv = np.sqrt((w[:n * pas].reshape(n, pas) ** 2).mean(1))
    calme = niv < max(.004, float(np.percentile(niv, 90)) * .03)
    voix_ = np.where(~calme)[0]
    if not len(voix_):
        return w
    out, k, dernier = [], int(voix_[0]), 0
    while k < voix_[-1]:
        if not calme[k]:
            k += 1
            continue
        j = k
        while j < voix_[-1] and calme[j]:
            j += 1
        d = (j - k) * pas / sr
        if d >= .16:
            m = (k + j) // 2 * pas
            out += [w[dernier:m], np.zeros(int(min(maxi, d * (facteur - 1)) * sr), w.dtype)]
            dernier = m
        k = j
    return np.concatenate(out + [w[dernier:]])


def _edge_tout(ph, dossier, nom):
    import edge_tts
    import numpy as np
    import soundfile as sf
    from concurrent.futures import ThreadPoolExecutor
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly

    def prise(i, essai=0):
        t, genre, _ = ph[i]
        debit, haut = JEU[genre]
        f, err = os.path.join(dossier, f"{i:03d}_{essai}"), None
        for k in range(6):
            try:
                edge_tts.Communicate(t.replace("…", "."), nom, rate=debit if not essai else f"{int(debit[:-1]) + 4 * essai}%", pitch=haut).save_sync(f + ".mp3")
                if os.path.getsize(f + ".mp3") > 1500:
                    break
                err = "son vide"
            except Exception as e:
                err = str(e)[:200]
            time.sleep(4 * (k + 1))
        else:
            raise RuntimeError(f"Edge : {err}")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f + ".mp3", "-ar", "44100", "-ac", "1", f + ".wav"], check=True)
        w, _ = sf.read(f + ".wav", dtype="float32")
        os.remove(f + ".mp3")
        os.remove(f + ".wav")
        return w

    w8 = WhisperModel(os.getenv("VEILLE_WHISPER") or "small", device="cpu", compute_type="int8", cpu_threads=os.cpu_count() or 2)

    def note(w, t):
        g, _ = w8.transcribe(resample_poly(w, 160, 441).astype("float32"), language="fr", beam_size=1, condition_on_previous_text=False)
        h = " ".join(q.text for q in g)
        return difflib.SequenceMatcher(None, norm(t), norm(h), autojunk=False).ratio(), h

    bilan = []
    with ThreadPoolExecutor(3) as px:
        for i, w in enumerate(px.map(prise, range(len(ph)))):
            t = ph[i][0]
            r, h = note(w, t)
            for essai in (1, 2):
                if r > .88 or len(norm(t)) < 12:
                    break
                w2 = prise(i, essai)
                r2, h2 = note(w2, t)
                if r2 > r:
                    w, r, h = w2, r2, h2
            v = np.abs(w) > .02
            w = w * (.085 / max(1e-4, float(np.sqrt((w[v] ** 2).mean()))) if v.any() else 1.0)
            sf.write(os.path.join(dossier, f"{i:03d}.wav"), np.clip(respirer(w), -.98, .98), 44100)
            bilan.append((i, round(r, 3), t, h))
    rates = [x for x in bilan if x[1] < .6 and len(x[2]) > 15]
    if len(rates) > 3:
        raise RuntimeError(f"{len(rates)} phrases mal dites, par exemple « {rates[0][2]} »")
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
    essais = []
    if CHOIX.startswith("gemini:") and os.getenv("GEMINI_API_KEY"):
        nom = CHOIX.split(":", 1)[1]
        essais += [(f"{nom} ({x.strip()})", lambda x=x: _gemini_tout(phrases(lignes), {}, dossier, nom, x.strip())) for x in MODELES]
    if not CHOIX.isdigit():
        voix_edge = CHOIX.split(":", 1)[1] if CHOIX.startswith("edge:") else "fr-FR-VivienneMultilingualNeural"
        essais.append((voix_edge, lambda: _edge_tout(phrases(lignes), dossier, voix_edge)))
    for titre, dire in essais:
        try:
            res = dire()
            m["voix_utilisee"] = titre
            return sorted((x for x in res if x[1] < .9), key=lambda x: x[1])
        except Exception as e:                          # jamais deux voix dans un épisode : on recommence tout
            print(f"   ⚠ {titre} indisponible : {str(e)[:500]}", flush=True)
            shutil.rmtree(dossier)
            os.makedirs(dossier)
    m["voix_utilisee"] = f"secours ({VOIX})"
    modele()
    n = procs or max(1, (os.cpu_count() or 2) - 1)
    pron = {**PRON, **m.get("prononciation", {})}
    with get_context("spawn").Pool(n) as p:
        res = [x for r in p.map(_travail, [(k, n, liste, pron, dossier) for k in range(n)]) for x in r]
    ratees = [x for x in res if x[1] < .6 and len(x[2]) > 15]
    if len(ratees) > 3:
        raise RuntimeError(f"voix : {len(ratees)} phrases incompréhensibles, par exemple « {ratees[0][2]} »")
    return sorted((x for x in res if x[1] < .9), key=lambda x: x[1])


def archiver(dossier, tar):
    """Garde les phrases enregistrées : un épisode refait réutilise la même voix, sans nouvelle demande."""
    with tarfile.open(tar, "w") as t:
        for f in sorted(glob.glob(os.path.join(dossier, "[0-9][0-9][0-9].wav"))):
            o = f[:-4] + ".ogg"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f, "-c:a", "libopus", "-b:a", "48k", o], check=True)
            t.add(o, os.path.basename(o))
            os.remove(o)
