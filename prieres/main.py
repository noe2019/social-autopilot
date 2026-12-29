# -*- coding: utf-8 -*-
"""
« Ma Minute avec Dieu » : une prière verticale d'environ une minute, chaque jour.
  python -m prieres.main                 # crée et publie
  python -m prieres.main --dry-run       # crée la vidéo sans rien publier
  python -m prieres.main --check         # vérifie les comptes, sans rien créer
Étapes : verset du jour → prière (Gemini) → voix → clips de nature → montage
→ YouTube Shorts, Reel Instagram, Reel Facebook → historique.
"""
import argparse
import datetime as dt
import json
import os
import shutil
import sys
import traceback
import unicodedata
from zoneinfo import ZoneInfo

from autopilot import config

ICI = os.path.dirname(os.path.abspath(__file__))
config.DATA_DIR = os.path.join(ICI, "data")          # rien n'est écrit dans les données de Hackia
config.OUT_DIR = os.path.join(config.ROOT, "output", "prieres")
HISTO = os.path.join(config.DATA_DIR, "historique.json")
TZ = ZoneInfo("America/Toronto")
NOM = os.getenv("PRIERE_NOM", "").strip() or "Ma Minute avec Dieu"
COMPTE = (os.getenv("PRIERE_COMPTE", "").strip() or "maminuteavecdieu").lstrip("@")
NB_CLIPS = 6


def _cle(t):
    t = unicodedata.normalize("NFD", t or "")
    return "".join(c for c in t.lower() if c.isalnum())


def historique():
    if os.path.exists(HISTO):
        with open(HISTO, encoding="utf-8") as f:
            return json.load(f)
    return []


def resume(lignes):
    texte = "\n".join(lignes)
    print("\n" + texte)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texte + "\n")


def comptes():
    """Vérifie que chaque jeton mène bien aux comptes de prière, et jamais à ceux de Hackia.
    Renvoie {plateforme: (prêt, message)}."""
    from autopilot import facebook, instagram, youtube
    etat = {}
    if not config.YT_TOKEN_JSON:
        etat["youtube"] = (False, "secret YT_TOKEN_JSON_PRIERE absent")
    else:
        try:
            _, nom = youtube.channel_of("fr")
            etat["youtube"] = (_cle(NOM) in _cle(nom), f"chaîne « {nom} »")
        except Exception as e:
            etat["youtube"] = (False, f"jeton refusé : {str(e)[:160]}")
    # Facebook : indépendant d'Instagram (jeton + FB_PAGE_ID suffisent)
    if not config.IG_ACCESS_TOKEN:
        etat["facebook"] = (False, "secret IG_ACCESS_TOKEN_PRIERE absent")
    else:
        try:
            nom = facebook.page()[2]
            etat["facebook"] = (_cle(NOM) in _cle(nom), f"Page « {nom} »")
        except Exception as e:
            etat["facebook"] = (False, str(e)[:200])
    # Instagram : nécessite en plus l'identifiant du compte pro
    if not (config.IG_USER_ID and config.IG_ACCESS_TOKEN):
        etat["instagram"] = (False, "secret IG_USER_ID_PRIERE absent")
    else:
        try:
            nom = instagram.account_name()
            etat["instagram"] = (_cle(COMPTE) in _cle(nom), f"@{nom}")
        except Exception as e:
            etat["instagram"] = (False, str(e)[:200])
    return etat


def creer(date, histo):
    from autopilot import tts

    from . import images, montage, texte, versets
    d = texte.composer(date, histo)
    print(f"   {d['titre']} — {d['ref']} — texte : {d['source']}")
    dossier = os.path.join(config.OUT_DIR, f"{date}_travail")
    shutil.rmtree(dossier, ignore_errors=True)
    os.makedirs(dossier)
    tts.PAUSE = 0.65                                  # respirations entre les phrases
    voix, durees, moteur, mots = tts.synthesize_segments(d["segments"], "fr", dossier, with_words=True)
    vus = [c for h in histo[-60:] for c in h.get("clips", [])]
    clips = images.clips(d["images"], NB_CLIPS, dossier, vus)
    if len(clips) < 3:
        raise RuntimeError("moins de 3 clips de nature trouvés : vérifie les clés PIXABAY_API_KEY ou PEXELS_API_KEY")
    mp4 = os.path.join(config.OUT_DIR, f"{date}_priere.mp4")
    ambiance = os.getenv("PRIERE_AMBIANCE") or versets.AMBIANCES[d["theme"]]
    morceau = montage.musique(ambiance, [h.get("musique") for h in histo])
    d["musique"] = os.path.basename(morceau)
    duree = montage.assembler([c[0] for c in clips], voix, d, durees, mots, mp4, dossier, morceau, "@" + COMPTE)
    credits = "Images : " + ", ".join(dict.fromkeys(c[2] for c in clips))
    d["description"] = d["description"].replace("{CREDITS}", credits)
    with open(mp4[:-4] + ".txt", "w", encoding="utf-8") as f:
        f.write(f"{d['youtube_titre']}\n\n{d['description']}\n\n--- Reel ---\n{d['legende_reel']}\n")
    print(f"   Vidéo : {mp4} ({duree:.0f} s)")
    return d, mp4, [c[1] for c in clips], moteur, duree


def publier(d, mp4, pret, fait):
    from autopilot import facebook, instagram, youtube
    res, erreurs = dict(fait), []
    if pret["youtube"][0] and not res.get("youtube"):
        try:
            tags = ["prière", "prière du matin", "prière du jour", "foi", "Bible", d["ref"], NOM]
            res["youtube"] = youtube.upload(mp4, d["youtube_titre"], d["description"], tags, lang="fr")
        except Exception as e:
            erreurs.append(f"YouTube : {str(e)[:300]}")
    if pret["facebook"][0] and not res.get("facebook"):
        try:
            res["facebook"] = facebook.publish_reel(mp4, d["legende_reel"])
        except Exception as e:
            erreurs.append(f"Facebook : {str(e)[:300]}")
    if pret["instagram"][0] and not res.get("instagram"):
        try:
            res["instagram"] = instagram.publish_reel_file(mp4, d["legende_reel"])
        except Exception as e:
            try:
                res["instagram"] = instagram.publish_reel_fallback(mp4, d["legende_reel"], res.get("facebook"))
            except Exception as e2:
                erreurs.append(f"Instagram : {str(e)[:200]} ; secours : {str(e2)[:200]}")
    return res, erreurs


def lancer(date, essai=False, force=False):
    histo = historique()
    prec = next((h for h in histo if h["date"] == str(date)), None)
    if prec and not essai and not force:
        if prec.get("ok") or prec.get("essais", 1) >= 2:
            print(f"Déjà traité pour {date}.")
            return True
    print(f"=== {NOM} — {date} {'(simulation)' if essai else ''} ===")
    pret = {}
    if not essai:
        pret = comptes()
        for p, (ok, msg) in pret.items():
            print(f"   {'✓' if ok else '–'} {p} : {msg}")
        if not any(ok for ok, _ in pret.values()):
            resume([f"## {NOM} : aucun compte prêt, rien n'est publié", *(f"- {p} : {m}" for p, (_, m) in pret.items())])
            return True
    d, mp4, clips, moteur, duree = creer(date, [h for h in histo if h["date"] != str(date)])
    lignes = [f"## {NOM} — {date}", f"- {d['titre']} ({d['ref']}), {duree:.0f} s", f"- texte : {d['source']}", f"- voix : {moteur}", f"- musique : {d['musique']}"]
    if essai:
        resume(lignes + ["- simulation : rien n'est publié, la vidéo est dans les artefacts"])
        return True
    from autopilot.main import wait_until_publish_time
    wait_until_publish_time(date)
    fait = {k: prec[k] for k in ("youtube", "instagram", "facebook") if prec and prec.get(k) and not force}
    res, erreurs = publier(d, mp4, pret, fait)
    histo = [h for h in histo if h["date"] != str(date)]
    histo.append({"date": str(date), "titre": d["titre"], "theme": d["theme"], "verset": d["ref"], "clips": clips, "musique": d["musique"],
                  "texte": d["source"], **res, "ok": not erreurs, "erreurs": erreurs,
                  "essais": (prec.get("essais", 1) + 1) if prec and not force else 1})
    with open(HISTO, "w", encoding="utf-8") as f:
        json.dump(sorted(histo, key=lambda h: h["date"])[-400:], f, ensure_ascii=False, indent=1)
    lignes += [f"- ✓ {k} : {v}" for k, v in res.items()]
    lignes += [f"- – {p} : ignoré ({m})" for p, (ok, m) in pret.items() if not ok]
    resume(lignes + [f"- ❌ {e}" for e in erreurs])
    return not erreurs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    date = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(TZ).date()
    os.makedirs(config.OUT_DIR, exist_ok=True)
    try:
        if a.check:
            etat = comptes()
            resume([f"## Comptes de {NOM}", *(f"- {'✓' if ok else '✗'} {p} : {m}" for p, (ok, m) in etat.items())])
            sys.exit(0 if all(ok for ok, _ in etat.values()) else 1)
        ok = lancer(date, a.dry_run, a.force)
    except Exception:
        traceback.print_exc()
        resume([f"## ❌ {NOM} : échec du {date}", "Voir le journal du lancement."])
        ok = False
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
