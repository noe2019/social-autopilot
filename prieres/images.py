# -*- coding: utf-8 -*-
"""Vidéos de nature libres de droits : Pexels (portrait) puis Pixabay, avec les clés déjà
utilisées par le robot. Aucun visage ; un clip déjà utilisé récemment n'est pas repris."""
import os
import re

import requests

HUMAIN = re.compile(r"\b(wom[ae]n|m[ae]n|people|person|girl|boy|child|children|kid|family|couple|face|model|hand|hands|"
                    r"hiker|tourist|crowd|city|car|drone pilot|mosque|temple|buddha|church)\b", re.I)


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
    """[(fichier, identifiant, crédit)] : un clip par recherche, puis on complète."""
    os.makedirs(dossier, exist_ok=True)
    pris, deja = [], set(deja_vus)
    for q in requetes:
        if len(pris) >= combien:
            break
        for nom, source in (("Pexels", _pexels), ("Pixabay", _pixabay)):
            ok = False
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
                    pris.append((chemin, ident, credit))
                    print(f"   Clip {len(pris)}/{combien} : {q} ({credit})")
                    ok = True
                    break
            except Exception as e:
                print(f"   ⚠ {nom} ({q}) : {type(e).__name__} {getattr(getattr(e, 'response', None), 'status_code', '')}")
            if ok:
                break
    return pris
