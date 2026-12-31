# -*- coding: utf-8 -*-
"""Vidéos de nature libres de droits : Pexels (portrait) puis Pixabay, avec les clés déjà
utilisées par le robot. Aucun visage ; un clip déjà utilisé récemment n'est pas repris."""
import os
import re
import shutil
import subprocess

import requests

HUMAIN = re.compile(r"\b(wom[ae]n|m[ae]n|people|person|girl|boy|child|children|kid|family|couple|face|model|hand|hands|"
                    r"hiker|tourist|crowd|city|car|drone pilot|mosque|temple|buddha|church)\b", re.I)


CLARTE = 110            # luminosité moyenne minimale (0-255) : ambiance de jour, pas de crépuscule ni de contre-jour


def clarte(chemin):
    """Luminosité moyenne du clip au début, au milieu et vers la fin ; None si la mesure échoue."""
    vals = []
    for t in (0.5, 3, 6):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t), "-i", chemin, "-frames:v", "1", "-vf",
                            "scale=160:-2,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-"],
                           capture_output=True, text=True)
        m = re.search(r"YAVG=([\d.]+)", r.stdout)
        if m:
            vals.append(float(m.group(1)))
    return sum(vals) / len(vals) if vals else None


def _pexels(q):
    cle = os.getenv("PEXELS_API_KEY", "").strip()
    if not cle:
        return
    r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": cle}, timeout=30,
                     params={"query": q, "per_page": 20, "orientation": "portrait"})
    r.raise_for_status()
    for v in r.json().get("videos", []):
        if HUMAIN.search(v.get("url", "").replace("-", " ")) or v.get("duration", 0) < 7:
            continue
        f = [x for x in v.get("video_files", []) if (x.get("height") or 0) >= 1280 and (x.get("width") or 0) >= 720]
        if f:
            f = min(f, key=lambda x: abs(x["height"] - 1920))
            yield f"pexels:{v['id']}", f["link"], f"{v.get('user', {}).get('name', '')} / Pexels"


def _pixabay(q):
    cle = os.getenv("PIXABAY_API_KEY", "").strip()
    if not cle:
        return
    r = requests.get("https://pixabay.com/api/videos/", timeout=30, params={
        "key": cle, "q": q[:100], "video_type": "film", "safesearch": "true", "per_page": 30})
    r.raise_for_status()
    for v in r.json().get("hits", []):
        if HUMAIN.search(v.get("tags", "")) or v.get("duration", 0) < 7:
            continue
        # il faut assez de hauteur pour recadrer un plan horizontal en vertical
        f = [x for x in v["videos"].values() if x.get("url") and x.get("height", 0) >= 1080]
        if f:
            f = min(f, key=lambda x: abs(x["height"] - 1920))
            yield f"pixabay:{v['id']}", f["url"], f"{v.get('user', '')} / Pixabay"


def clips(requetes, combien, dossier, deja_vus=()):
    """[(fichier, identifiant, crédit)] : un clip lumineux par recherche, puis on complète.
    Les clips trop sombres sont mis de côté et ne servent que s'il en manque."""
    os.makedirs(dossier, exist_ok=True)
    pris, sombres, deja = [], [], set(deja_vus)
    for q in requetes:
        if len(pris) >= combien:
            break
        for nom, source in (("Pexels", _pexels), ("Pixabay", _pixabay)):
            ok, refus = False, 0
            try:
                for ident, url, credit in source(q):
                    if ident in deja:
                        continue
                    chemin = os.path.join(dossier, f"clip{len(pris)}.mp4")
                    with requests.get(url, stream=True, timeout=120) as r:
                        r.raise_for_status()
                        with open(chemin, "wb") as f:
                            for b in r.iter_content(1 << 20):
                                f.write(b)
                    if os.path.getsize(chemin) < 50_000:
                        continue
                    deja.add(ident)
                    y = clarte(chemin)
                    if y is not None and y < CLARTE:
                        cote = os.path.join(dossier, f"sombre{len(sombres)}.mp4")
                        shutil.move(chemin, cote)
                        sombres.append((y, cote, ident, credit))
                        print(f"   – trop sombre ({y:.0f}) : {q} ({ident})")
                        refus += 1
                        if refus >= 3:
                            break
                        continue
                    pris.append((chemin, ident, credit))
                    print(f"   Clip {len(pris)}/{combien} : {q} ({credit})")
                    ok = True
                    break
            except Exception as e:
                print(f"   ⚠ {nom} ({q}) : {type(e).__name__} {getattr(getattr(e, 'response', None), 'status_code', '')}")
            if ok:
                break
    for y, chemin, ident, credit in sorted(sombres, reverse=True)[:max(combien - len(pris), 0)]:
        pris.append((chemin, ident, credit))          # à défaut, les moins sombres
    return pris
