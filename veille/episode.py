# -*- coding: utf-8 -*-
"""Lecture, contrôle et minutage d'un épisode (texte + réglages).

episodes/NNN-nom.txt, une ligne = une phrase dite :
  @decor            change de décor (nom défini dans le .json)
  #1 Titre|Sous-titre   début d'une partie (carton à l'écran + chapitre YouTube)
  >Psaume 4         première ligne « > » d'un bloc : la référence (affichée, non lue)
  >texte            verset lu ET affiché, mot pour mot dans la Segond 1910
  &texte            prière (pause plus longue après)
  ~8                silence de 8 secondes (musique seule)
  ligne vide        respiration
"""
import glob
import gzip
import json
import os
import re
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
SR = 44100
PROMESSES = r"\b(guéri(?:r|ra|ras|son) garantie?|argent (?:va|viendra)|d'ici \d+ (?:jours|heures)|dans les \d+ (?:jours|heures)|miracle (?:garanti|immédiat)|deviendras riche|partage cette vidéo|abonne[- ]toi|like)\b"


def norm(s):
    s = unicodedata.normalize("NFD", s.lower().replace("œ", "oe").replace("æ", "ae"))
    return re.sub("[^a-z0-9]", "", "".join(c for c in s if not unicodedata.combining(c)))


def fichiers():
    return sorted(f[:-4] for f in glob.glob(os.path.join(ICI, "episodes", "[0-9][0-9][0-9]-*.txt")))


def charger(base):
    with open(base + ".txt", encoding="utf-8") as f:
        lignes = [x.rstrip() for x in f.read().split("\n")]
    with open(base + ".json", encoding="utf-8") as f:
        meta = json.load(f)
    meta["id"] = os.path.basename(base)
    meta["base"] = base
    return lignes, meta


def phrases(lignes):
    """[(texte, genre, reference)] dans l'ordre de lecture ; genre : '>' verset, '&' prière, '' récit."""
    out, prec, ref = [], "", None
    for l in lignes:
        if l[:1] == ">" and prec[:1] != ">":
            ref = l[1:]
        elif l and l[0] not in "@#~":
            g = l[0] if l[0] in ">&" else ""
            out.append((l.lstrip(">&"), g, ref if g == ">" else None))
        prec = l
    return out


def bible():
    with gzip.open(os.path.join(ICI, "data", "segond1910.json.gz"), "rt", encoding="utf-8") as f:
        return json.load(f)


def valider(base):
    """Liste des problèmes ; vide = publiable."""
    from . import decors
    lignes, m = charger(base)
    ph, err = phrases(lignes), []
    for k in ("titre_youtube", "accroche", "passage", "miniature", "miniature_decor", "tags", "decors"):
        if not m.get(k):
            err.append(f"réglage manquant : {k}")
    if err:
        return err
    if len(m["titre_youtube"]) > 100:
        err.append("titre_youtube dépasse 100 caractères")
    if not 1 <= len(m["miniature"]) <= 3 or any(len(x) > 12 for x in m["miniature"]):
        err.append("miniature : 1 à 3 lignes de 12 caractères au plus")
    mots = sum(len(p[0].split()) for p in ph)
    if not 3400 <= mots <= 6500:
        err.append(f"{mots} mots : il en faut entre 3 400 et 6 500")
    toute = norm(" ".join(v for livre in bible().values() for ch in livre for v in ch))
    nv = 0
    for t, g, ref in ph:
        if g == ">":
            nv += 1
            if norm(t) not in toute:
                err.append(f"verset absent de la Segond 1910 ({ref}) : {t[:90]}")
    if nv < 25:
        err.append(f"{nv} lignes de versets : il en faut au moins 25")
    for t, g, _ in ph:
        if g != ">" and re.search(PROMESSES, t, re.I):
            err.append(f"promesse ou appel à l'action interdit : {t[:90]}")
        if len(t) > 330:
            err.append(f"phrase trop longue pour la voix ({len(t)} caractères) : {t[:60]}…")
        if re.search(r"\d", t):
            err.append(f"écrire les nombres en lettres : {t[:90]}")
    parties = [l for l in lignes if l[:1] == "#"]
    if len(parties) != 6:
        err.append("il faut 6 parties : #0 seuil, #1 à #4 les veilles, #5 repos")
    vus = [l[1:] for l in lignes if l[:1] == "@"]
    if len(set(vus)) < 6:
        err.append("au moins 6 décors différents")
    if not lignes or lignes[0][:1] != "@":
        err.append("la première ligne doit être un décor (@nom)")
    for n in set(vus) | {m["miniature_decor"]}:
        d = m["decors"].get(n)
        if not d:
            err.append(f"décor non défini : {n}")
            continue
        if d.get("ciel") not in decors.CIELS:
            err.append(f"ciel inconnu ({n}) : {d.get('ciel')}")
        for f in d.get("figures", []):
            if f[0] not in decors.FIGURES:
                err.append(f"figure inconnue ({n}) : {f[0]}")
    # pas deux fois la même phrase, ni dans l'épisode, ni d'un épisode à l'autre
    propres = [norm(t) for t, g, _ in ph if g != ">" and len(t) > 28]
    double = {p for p in propres if propres.count(p) > 1}
    if double:
        err.append(f"{len(double)} phrase(s) répétée(s) dans l'épisode, par exemple : {sorted(double)[0][:70]}")
    for autre in fichiers():
        if os.path.basename(autre) >= m["id"]:
            continue
        la = {norm(t) for t, g, _ in phrases(charger(autre)[0]) if g != ">" and len(t) > 28}
        com = [p for p in set(propres) if p in la]
        if len(com) > 6:
            err.append(f"{len(com)} phrases reprises de {os.path.basename(autre)} (6 au plus)")
    return err


def minutage(lignes, dossier_voix, souffle=1.0):
    """`souffle` allonge les respirations entre les phrases. Place chaque phrase, carton, verset et décor sur la ligne de temps."""
    import numpy as np
    import soundfile as sf
    t, clips, ov, sc, ch, i, prec, ref = 0.0, [], [], [], [], 0, "", None
    for l in lignes:
        if not l:
            t += 1.5 * souffle
        elif l[0] == "@":
            if not sc or sc[-1][1] != l[1:]:
                sc.append((max(0.0, t - (0.8 if ch and prec[:1] != "~" else 0)), l[1:]))
        elif l[0] == "#":
            a, b = l[1:].split(" ", 1)[1].split("|")
            ch.append((t, a, b))
            ov.append([t + 1.5, t + 8.5, "T", a, b])
            t += 3.5
        elif l[0] == "~":
            t += float(l[1:])
        elif l[0] == ">" and prec[:1] != ">":
            ref = l[1:]
        else:
            w, _ = sf.read(os.path.join(dossier_voix, f"{i:03d}.wav"), dtype="float32")
            k = np.where(np.abs(w) > .012)[0]
            a, b = max(0, k[0] - 1300), min(len(w), k[-1] + 5000)
            d = (b - a) / SR
            s = l.lstrip(">&")
            clips.append((t, i, int(a), int(b), s))
            if l[0] == ">":
                ov.append([t - .5, t + d + .75, "V", s, ref])
            t += d + {">": 1.5, "&": 2.3}.get(l[0], 1.3) * souffle
            i += 1
        prec = l
    for x, y in zip(ov, ov[1:]):
        if x[2] == "V" == y[2] and x[4] == y[4] and y[0] - x[1] < 2:
            x[1] = y[0] + .1
    return dict(T=float(t), clips=clips, ov=ov, sc=sc, ch=ch)


def hms(t, ms=False):
    t = float(t)
    if ms:
        return f"{int(t // 3600):02d}:{int(t // 60 % 60):02d}:{int(t % 60):02d},{int(t % 1 * 1000):03d}"
    return (f"{int(t // 3600)}:" if t >= 3600 else "") + f"{int(t // 60 % 60):02d}:{int(t % 60):02d}"


def sous_titres(D, chemin):
    import textwrap
    o, n = [], 1
    for t, _, a, b, s in D["clips"]:
        W = textwrap.wrap(s, 84)
        tot, x, d = sum(map(len, W)), t, (b - a) / SR
        for w in W:
            y = x + d * len(w) / tot
            o.append(f"{n}\n{hms(x, 1)} --> {hms(y, 1)}\n" + "\n".join(textwrap.wrap(w, 44)) + "\n")
            n, x = n + 1, y
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(o))


def description(m, D):
    chap = [f"{hms(0 if k == 0 else t)} {a}" + (f", {b[:1].lower() + b[1:]}" if k else "") for k, (t, a, b) in enumerate(D["ch"])]
    return "\n\n".join([
        m["accroche"], "\n".join(chap),
        "Pour qui veux-tu que l'on prie cette nuit ? Un prénom suffit, en commentaire.",
        (m.get("note", "") + "\n\n" if m.get("note") else "") +
        "Texte original. Versets : Bible Segond 1910, domaine public. Images et musique originales. "
        "Texte écrit avec l'aide d'une IA, narration en voix de synthèse.",
        "#prièrepourdormir #prièredusoir #psaumes"])


if __name__ == "__main__":
    import sys
    choix = [f for f in fichiers() if len(sys.argv) < 2 or os.path.basename(f).startswith(sys.argv[1])]
    mal = 0
    for f in choix:
        e = valider(f)
        n = sum(len(p[0].split()) for p in phrases(charger(f)[0]))
        print(("✓" if not e else "✗"), os.path.basename(f), f"({n} mots)")
        for x in e:
            print("   -", x)
        mal += bool(e)
    sys.exit(1 if mal or not choix else 0)
