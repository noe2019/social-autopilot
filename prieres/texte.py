# -*- coding: utf-8 -*-
"""Texte de la prière du jour : Gemini (palier gratuit), sinon une prière de secours."""
import re

from autopilot import config, content

from . import secours, versets

PROMPT = """Tu écris le texte d'une vidéo de prière chrétienne d'une minute, « Ma Minute avec Dieu ».
Public : des chrétiens francophones de toutes les Églises, au Québec, en Afrique et en Europe.
Intention du jour : {intention}. Jour : {jour}.
Le verset du jour, lu juste après l'accroche, est : « {verset} » ({ref}).

Règles :
- Ne cite AUCUN autre passage de la Bible et ne donne aucune référence : le verset est déjà fourni. La prière lui répond, sans le recopier.
- Pars d'une situation concrète et précise de la vie d'aujourd'hui (une seule), pas de généralités.
- La prière est à la première personne du singulier, adressée à Dieu, en français simple et chaleureux. Phrases courtes, faites pour être dites à voix haute.
- Ne promets jamais de miracle, de guérison, d'argent ni de réussite. N'annonce rien au nom de Dieu. Pas de culpabilité, pas de peur, pas de politique, aucune critique d'une autre Église ou religion.
- Ne demande pas de commenter, de partager ou d'écrire « amen » pour recevoir quelque chose.
- Aucun mot anglais, aucun chiffre, aucun émoji (sauf dans « legende »).
- Évite les titres et les tournures déjà utilisés récemment : {eviter}

Réponds uniquement en JSON :
{{"titre": "3 à 7 mots, sans point ni émoji",
  "accroche": "10 à 18 mots, tutoiement : une situation ou une question qui rejoint la personne",
  "priere": ["22 à 32 mots", "22 à 32 mots", "22 à 32 mots"],
  "amen": "6 à 14 mots, finit par : Au nom de Jésus, amen.",
  "legende": "2 à 4 lignes courtes qui prolongent la prière, finit par une question ouverte, 1 ou 2 émojis",
  "hashtags": ["#...", "#...", "#...", "#...", "#..."],
  "images": ["6 recherches EN ANGLAIS de 2 à 4 mots pour des vidéos de nature DE JOUR, lumineuses, paisibles et chaleureuses (ex. sunrise mist hills, forest sunbeams, golden wheat field, calm blue lake, wildflower meadow sunlight), liées au texte, en plein jour ou au petit matin clair, jamais de nuit, de crépuscule ni de contre-jour, sans personne ni bâtiment religieux"]}}"""

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
INTERDITS = re.compile(r"\d|\bverset\b|\bpsaume\b|\bmiracle|\bguéri|\brichesse|\bcommente|\bpartage cette|\babonne", re.I)


def _mots(t):
    return len(re.findall(r"[\wà-ÿœ]+(?:['’-][\wà-ÿœ]+)*", t or "", re.I))


def _net(t):
    return re.sub(r"\s+", " ", str(t or "")).strip()


def valider(d):
    out = {"titre": _net(d.get("titre")).rstrip(". "), "accroche": _net(d.get("accroche")),
           "priere": [_net(p) for p in (d.get("priere") or [])], "amen": _net(d.get("amen")),
           "legende": str(d.get("legende") or "").strip()[:900]}
    if not 2 <= _mots(out["titre"]) <= 9 or len(out["titre"]) > 60:
        raise ValueError("titre trop court ou trop long")
    if not 6 <= _mots(out["accroche"]) <= 24:
        raise ValueError("accroche hors limites")
    if len(out["priere"]) != 3 or not all(14 <= _mots(p) <= 40 for p in out["priere"]):
        raise ValueError("la prière doit avoir 3 paragraphes de 22 à 32 mots")
    if not re.search(r"amen\W*$", out["amen"], re.I) or _mots(out["amen"]) > 20:
        raise ValueError("fin sans « amen »")
    parle = " ".join([out["titre"], out["accroche"], *out["priere"], out["amen"]])
    m = INTERDITS.search(parle)
    if m:
        raise ValueError(f"formulation refusée : « {m.group(0)} »")
    anglais = content.english_words(parle)
    if anglais:
        raise ValueError(f"mots anglais : {', '.join(anglais)}")
    tags = [("#" + re.sub(r"[^\wà-ÿœ]", "", str(t))) for t in (d.get("hashtags") or [])]
    out["hashtags"] = [t for t in tags if len(t) > 2][:5]
    out["images"] = [_net(q)[:60] for q in (d.get("images") or []) if _net(q)][:6]
    return out


def composer(date, historique):
    theme, ref, ref_lue, verset = versets.choisir(date, historique)
    recents = [h["titre"] for h in historique[-30:] if h.get("titre")]
    d, source = None, ""
    if config.GEMINI_API_KEY:
        prompt = PROMPT.format(intention=versets.THEMES[theme], jour=JOURS[date.weekday()], verset=verset,
                               ref=ref, eviter=" ; ".join(recents) or "aucun")
        d, note, modele = content.try_models(lambda m: valider(content.gemini_call(prompt, m, 0.9)))
        source = f"Gemini ({modele})" if d else f"secours ({note})"
    if not d:
        vus = [h.get("titre") for h in historique]
        libres = [p for p in secours.P if p["titre"] not in vus] or secours.P
        d = dict(libres[date.toordinal() % len(libres)], amen=secours.AMEN, legende="", hashtags=[], images=[])
        source = source or "secours (pas de clé Gemini)"
    d["images"] = (d["images"] + secours.IMAGES)[:12]
    d["hashtags"] = list(dict.fromkeys(["#prière", "#priere", "#foi", *d["hashtags"]]))[:7]
    d.update(theme=theme, ref=ref, verset=verset, source=source)
    # ponctuation collée au mot : la voix et les sous-titres la gardent (l'affichage remet l'espace insécable)
    d["segments"] = [re.sub(r"\s+([?!;:»])", r"\1", t)
                     for t in (d["accroche"], f"{verset} {ref_lue}.", *d["priere"], d["amen"])]
    note = "Texte et voix créés avec l'aide de l'intelligence artificielle. Bible Louis Segond 1910."
    corps = d["legende"] or d["accroche"]
    d["youtube_titre"] = f"{d['titre']} | Prière du jour ({ref})"[:100]
    d["description"] = (f"« {verset} »\n{ref}\n\n{corps}\n\nUne prière d'une minute, chaque matin.\n\n{note}\n"
                        "{CREDITS}\n" + " ".join(["#Shorts", *d["hashtags"]]))
    d["legende_reel"] = f"{d['titre']} 🙏\n\n« {verset} » {ref}\n\n{corps}\n\n{note}\n\n{' '.join(d['hashtags'])}"[:2200]
    return d
