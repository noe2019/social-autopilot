# -*- coding: utf-8 -*-
"""
Les 4 formats de la chaîne
==========================
Inspirés des chaînes IA sans visage les plus suivies (séries reconnaissables,
preuve visuelle, actualité rapide, récapitulatif long), mais avec un contenu
propre à Hackia Daily : en français et en anglais, pour pros et entrepreneurs.

  actu    L'actu IA utile        Short : une nouveauté officielle + ce qu'elle change pour ton travail
  outil   Un outil en 60 s       Short : un outil, 3 usages concrets, pour qui, une alternative
  methode La méthode du jour     Short : un problème, un outil, 3 étapes précises (format d'origine)
  recap   Le récap de la semaine Vidéo longue 16:9 (8 à 10 min) avec chapitres, YouTube seulement

Planning par défaut (lundi → dimanche) : actu, methode, outil, actu, methode, outil, recap.
Variable FORMAT_PLAN pour le changer, colonne « format » de data/calendar.csv pour un jour précis.
"""
import re

import requests

from . import config, content, news

# Lundi → dimanche : 3 vidéos longues, des Shorts tirés de ces vidéos les autres jours
DEFAULT_PLAN = ["extrait", "guide", "extrait", "hebdo", "extrait", "extrait", "comparatif"]
# Short de remplacement si un format est impossible ce jour-là (pas encore de vidéo longue, etc.)
SHORT_FALLBACK = ["methode", "versus", "outil", "methode", "versus", "actu", "methode"]   # surtout des méthodes à refaire

SERIES = {
    "actu": {"en": "AI News That Matters", "fr": "L'actu IA utile"},
    "outil": {"en": "One Tool in 60s", "fr": "Un outil en 60 s"},
    "methode": {"en": "Daily AI Workflow", "fr": "La méthode du jour"},
    "recap": {"en": "Weekly AI Recap", "fr": "Le récap IA de la semaine"},
    "versus": {"en": "Which AI Tool For…?", "fr": "Quel outil IA pour… ?"},
}

CTA = {
    "en": "Follow for one practical AI tip every day.",
    "fr": "Abonne-toi : une astuce IA concrète chaque jour.",
}

COMMENT_Q = {
    "en": "Would you use it? Tell me in the comments.",
    "fr": "Tu l'utiliserais pour quoi ? Dis-le en commentaire.",
}


def prompts_of(d):
    """Consignes exactes citées dans le script (pour la description et la légende)."""
    from .layout import PROMPT_RE
    out = []
    for seg in d.get("segments", []):
        for m in PROMPT_RE.finditer(seg[0]):
            p = m.group(1).strip()
            if p not in out:
                out.append(p)
    return out


def prompt_block(d, lang):
    ps = prompts_of(d)
    if not ps:
        return ""
    head = "📋 Prompt to copy:" if lang == "en" else "📋 Consigne à copier :"
    q = ("“{}”" if lang == "en" else "« {} »")
    return head + "\n" + "\n".join(q.format(p) for p in ps)


def plan():
    p = [x.strip() for x in config.env("FORMAT_PLAN", "").split(",") if x.strip()]
    return p if len(p) == 7 else DEFAULT_PLAN


def pick_format(date, override=None):
    return override or plan()[date.weekday()]


def episode(history, fmt):
    return 1 + sum(1 for h in history if h.get("format") == fmt and (h.get("youtube") or h.get("instagram")))


def _c(x):
    return str(x).replace("{", "(").replace("}", ")")


def _check_fr(d, texts, names=()):
    bad = content.english_words(" ".join(texts), d.get("tool", ""), names)
    if bad:
        raise ValueError(f"texte français mélangé d'anglais : {', '.join(bad)}")


def _tags(d, lang):
    t = [x if x.startswith("#") else f"#{x}" for x in (d.get("hashtags") or [])][:5]
    return [re.sub(r"\s+", "", x) for x in t] or (
        ["#IA", "#productivité", "#entrepreneur"] if lang == "fr" else ["#AI", "#productivity", "#business"])


def _finish(d, fmt, lang, n, extra_desc=""):
    """Titre orienté bénéfice (la série reste à l'écran et dans la description),
    consigne exacte en tête de description et de légende, question pour les commentaires."""
    series = SERIES[fmt][lang]
    shorts = "" if fmt == "recap" else " #Shorts"
    # fin en boucle : la dernière phrase s'enchaîne avec l'accroche quand le Short recommence
    if d.get("loop") and d.get("segments") and d["segments"][-1][2] != "Loop" and fmt != "recap":
        d["segments"].append((d["loop"], _c(d["loop"]), "Loop"))
    d["title"] = (d["title"].split(" | ")[0][: 100 - len(shorts)] + shorts).strip()
    base = "#productivité #IA #entrepreneur" if lang == "fr" else "#productivity #AI #entrepreneur"
    serie_line = f"{series} · n°{n}" if lang == "fr" else f"{series} · #{n}"
    pb = prompt_block(d, lang) if d.get("segments") else ""
    d["description"] = "\n\n".join(x for x in (pb, d["hook"], extra_desc, COMMENT_Q[lang], d["cta"],
                                                serie_line, base) if x)
    if d.get("ig_caption") and pb and pb not in d["ig_caption"]:
        d["ig_caption"] = f"{d['ig_caption']}\n\n{pb}"
    d["tags"] = content.bank.TAGS[lang]
    d["series"] = f"{series} · n°{n}" if lang == "fr" else f"{series} · #{n}"
    d["format"], d["lang"] = fmt, lang
    return d


# --------------------------------------------------------------------------- #
#  ACTU
# --------------------------------------------------------------------------- #
PICK_PROMPT = """You select today's AI news for a channel about practical AI for professionals and entrepreneurs.
Pick the ONE item below that will change something concrete in how people work (new feature, new tool, price or access change).
Avoid research-only papers, funding rounds, lawsuits and opinion pieces.
Return JSON only: {{"index": <number>, "why": "<one short sentence>"}}

{items}"""

ACTU_EN = """Write a 30-40 second YouTube Short / Instagram Reel script about this AI news, for professionals and entrepreneurs.
Use ONLY the facts in the source below. Do not add facts, numbers, prices, dates or availability that are not in it.

Source ({source}): {title}
{text}

Return JSON only:
{{"title": "max 55 characters, no hashtag: the concrete benefit or change for the viewer, names the product",
  "hook": "max 12 words: the most concrete consequence for the viewer's work, said first (no 'big news', no 'game changer')",
  "headline": "max 12 words, what was announced",
  "points": ["max 25 words", "max 25 words"],
  "impact": "max 30 words: what it concretely changes in someone's work, or how to try it",
  "loop": "max 8 words: an unfinished last sentence that flows straight back into the hook when the Short replays",
  "names": ["product and company names used"],
  "ig_caption": "3-4 short lines, ends with a question, emojis allowed, no hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""

ACTU_FR = """Écris le script d'un Short YouTube / Reel Instagram de 30 à 40 secondes sur cette nouveauté IA, pour des professionnels et des entrepreneurs.
Utilise UNIQUEMENT les faits de la source ci-dessous. N'ajoute aucun fait, chiffre, prix, date ou disponibilité qui n'y figure pas.
Tout le texte est en français naturel (tutoiement). Aucun mot anglais sauf les noms propres de produits et d'entreprises, que tu listes dans "names".
Écris « courriel », « réunion », « consigne », jamais « email », « meeting », « prompt ».

Source ({source}) : {title}
{text}

Réponds uniquement en JSON :
{{"title": "55 caractères max, sans hashtag : le bénéfice ou le changement concret pour le spectateur, avec le nom du produit",
  "hook": "12 mots max : la conséquence la plus concrète pour le travail du spectateur, dite d'emblée (pas de « grosse nouvelle », pas de « révolution »)",
  "headline": "12 mots max : ce qui a été annoncé",
  "points": ["25 mots max", "25 mots max"],
  "impact": "30 mots max : ce que ça change concrètement dans le travail, ou comment l'essayer",
  "loop": "8 mots max : une dernière phrase inachevée qui s'enchaîne directement avec l'accroche quand le Short recommence",
  "names": ["noms de produits et d'entreprises utilisés"],
  "ig_caption": "3 à 4 lignes courtes, finit par une question, émojis permis, sans hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""


def _val_actu(lang):
    def v(raw):
        cl = content._clean
        d = {"title": cl(raw.get("title"), 60), "hook": cl(raw.get("hook"), 110),
             "headline": cl(raw.get("headline"), 110),
             "points": [cl(p, 200) for p in (raw.get("points") or [])[:3] if cl(p, 200)],
             "impact": cl(raw.get("impact"), 240), "names": [str(x) for x in raw.get("names") or []],
             "loop": cl(raw.get("loop"), 80),
             "ig_caption": str(raw.get("ig_caption") or "").strip()[:1500], "hashtags": raw.get("hashtags")}
        if not (d["title"] and d["hook"] and d["headline"] and d["impact"] and len(d["points"]) >= 2):
            raise ValueError("champ manquant")
        if lang == "fr":
            _check_fr(d, [d["title"], d["hook"], d["headline"], d["impact"], d["ig_caption"], d["loop"]] + d["points"],
                      d["names"])
        return d
    return v


def make_actu(history, n):
    used = {h.get("news", {}).get("link") for h in history if h.get("news")}
    for h in history:
        used.update(h.get("sources", []))
    cands = news.candidates(used)
    if not cands:
        return None, "aucune nouveauté récente dans les flux"
    listing = "\n".join(f"{i}. [{c['source']}] {c['title']} — {c['summary'][:200]}" for i, c in enumerate(cands))
    pick, err = content.ask_json(PICK_PROMPT.format(items=listing),
                                 lambda r: {"index": int(r.get("index", 0))}, temperature=0.2)
    item = cands[min(max((pick or {}).get("index", 0), 0), len(cands) - 1)]
    text = news.article_text(item["link"]) or item["summary"]
    pack = {"format": "actu", "news": {"title": item["title"], "link": item["link"], "source": item["source"]},
            "visual_url": item["link"], "credit": item["source"]}
    for lang in ("en", "fr"):
        prompt = (ACTU_EN if lang == "en" else ACTU_FR).format(source=item["source"], title=item["title"],
                                                                text=text[:5000])
        d, err = content.ask_json(prompt, _val_actu(lang), temperature=0.5)
        if d is None:
            return None, err
        d["cta"] = CTA[lang]
        d["hashtags"] = _tags(d, lang)
        lab = ("What's new", "What it changes for you") if lang == "en" else ("Ce qui change", "Pour ton travail")
        d["segments"] = [(d["hook"], _c(d["hook"]), "Accent"),
                         (d["headline"], f"{{\\c&H0080FF5C&\\fs84}}{_c(lab[0])}{{\\r}}\\N{_c(d['headline'])}", "Pop")]
        d["segments"] += [(p, _c(p), "Pop") for p in d["points"]]
        d["segments"] += [(d["impact"], f"{{\\c&H0066E0FF&\\fs84}}{_c(lab[1])}{{\\r}}\\N{_c(d['impact'])}", "Pop"),
                          (d["cta"], _c(d["cta"]), "Accent")]
        src = f"Source: {item['link']}" if lang == "en" else f"Source : {item['link']}"
        pts = "\n".join(f"• {p}" for p in d["points"])
        d["brief"] = f"{d['headline']}. {' '.join(d['points'])} {d['impact']}"
        pack[lang] = _finish(d, "actu", lang, n, f"{d['headline']}\n{pts}\n\n{d['impact']}\n\n{src}")
        if not d.get("ig_caption"):
            d["ig_caption"] = f"{d['hook']}\n\n{d['impact']}"
    return pack, ""


# --------------------------------------------------------------------------- #
#  OUTIL EN 60 SECONDES
# --------------------------------------------------------------------------- #
OUTIL_EN = """Write a 40-50 second YouTube Short / Instagram Reel presenting ONE AI tool useful for {topic}, for professionals and entrepreneurs.
Rules: a real, well-known tool and only features it really has. Do not mention prices. Do not reuse these recent tools: {avoid}.
Each use is concrete: what you do with it at work, in one sentence.

Return JSON only:
{{"tool": "tool name", "url": "official homepage https URL",
  "title": "max 55 characters, no hashtag: what the viewer gets, with the tool name (e.g. 'Meeting notes that write themselves with Otter')",
  "hook": "max 12 words: show the end result first, as if the viewer were looking at it",
  "what": "max 20 words: what the tool is",
  "uses": [{{"label": "max 4 words", "say": "max 22 words"}}, {{...}}, {{...}}],
  "for_who": "max 18 words: who it's best for",
  "alternative": "max 16 words: one alternative tool and when to prefer it",
  "loop": "max 8 words: an unfinished last sentence that flows straight back into the hook when the Short replays",
  "ig_caption": "3-4 short lines, ends with a question, emojis allowed, no hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""

OUTIL_FR = """Écris le script d'un Short YouTube / Reel Instagram de 40 à 50 secondes qui présente UN outil d'IA utile pour {topic}, pour des professionnels et des entrepreneurs.
Règles : un outil réel et connu, uniquement des fonctions qui existent vraiment. Ne mentionne aucun prix. Ne reprends pas ces outils récents : {avoid}.
Chaque usage est concret : ce qu'on en fait au travail, en une phrase.
Tout le texte est en français naturel (tutoiement). Aucun mot anglais sauf le nom de l'outil. Écris « courriel », « réunion », « consigne », jamais « email », « meeting », « prompt ».

Réponds uniquement en JSON :
{{"tool": "nom de l'outil", "url": "adresse https de la page d'accueil officielle",
  "title": "55 caractères max, sans hashtag : ce que le spectateur obtient, avec le nom de l'outil (ex. « Des comptes rendus qui s'écrivent seuls avec Otter »)",
  "hook": "12 mots max : montre d'abord le résultat final, comme si le spectateur l'avait sous les yeux",
  "what": "20 mots max : ce qu'est l'outil",
  "uses": [{{"label": "4 mots max", "say": "22 mots max"}}, {{...}}, {{...}}],
  "for_who": "18 mots max : pour qui il est le plus utile",
  "alternative": "16 mots max : un outil alternatif et quand le préférer",
  "loop": "8 mots max : une dernière phrase inachevée qui s'enchaîne directement avec l'accroche quand le Short recommence",
  "names": ["noms d'outils utilisés"],
  "ig_caption": "3 à 4 lignes courtes, finit par une question, émojis permis, sans hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""


def _val_outil(lang, forced_tool=None):
    def v(raw):
        cl = content._clean
        uses = [{"label": cl(u.get("label"), 40), "say": cl(u.get("say"), 180)} for u in (raw.get("uses") or [])[:3]]
        d = {"tool": forced_tool or cl(raw.get("tool"), 40), "url": cl(raw.get("url"), 200),
             "title": cl(raw.get("title"), 60), "hook": cl(raw.get("hook"), 110), "what": cl(raw.get("what"), 160),
             "uses": uses, "for_who": cl(raw.get("for_who"), 150), "alternative": cl(raw.get("alternative"), 140),
             "names": [str(x) for x in raw.get("names") or []],
             "loop": cl(raw.get("loop"), 80),
             "ig_caption": str(raw.get("ig_caption") or "").strip()[:1500], "hashtags": raw.get("hashtags")}
        if not (d["tool"] and d["title"] and d["hook"] and d["what"] and len(uses) == 3
                and all(u["label"] and u["say"] for u in uses)):
            raise ValueError("champ manquant")
        if lang == "fr":
            _check_fr(d, [d["title"], d["hook"], d["what"], d["for_who"], d["alternative"], d["ig_caption"],
                          d["loop"]] + [u["label"] + " " + u["say"] for u in uses], d["names"])
        return d
    return v


def _url_ok(url):
    if not url.startswith("https://"):
        return False
    try:
        r = requests.get(url, timeout=15, headers=news.UA, allow_redirects=True)
        return r.status_code < 400
    except Exception:
        return False


def make_outil(theme, history, n):
    avoid = ", ".join(sorted({(h.get("tool") or {}).get("en", "") for h in history[-40:]} - {""})) or "(none)"
    topic = content.THEMES.get(theme, (theme, theme))
    en, err = content.ask_json(OUTIL_EN.format(topic=topic[0], avoid=avoid), _val_outil("en"))
    if en is None:
        return None, err
    tool = en["tool"]
    fr_prompt = OUTIL_FR.format(topic=topic[1], avoid=avoid) + \
        f"\nL'outil à présenter est obligatoirement : {tool}."
    fr, err = content.ask_json(fr_prompt, _val_outil("fr", tool))
    if fr is None:
        return None, err
    url = en["url"] if _url_ok(en["url"]) else ""
    pack = {"format": "outil", "visual_url": url,
            "credit": re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url) if url else ""}
    for lang, d in (("en", en), ("fr", fr)):
        d["cta"] = CTA[lang]
        d["hashtags"] = _tags(d, lang)
        lab_for, lab_alt = ("Best for", "Alternative") if lang == "en" else ("Pour qui", "Alternative")
        d["segments"] = [(d["hook"], _c(d["hook"]), "Accent"),
                         (f"{d['tool']}. {d['what']}",
                          f"{{\\c&H0080FF5C&\\fs104}}{_c(d['tool'])}{{\\r}}\\N{_c(d['what'])}", "Pop")]
        for i, u in enumerate(d["uses"], 1):
            d["segments"].append((u["say"], f"{{\\c&H0080FF5C&\\fs84}}{i}. {_c(u['label'])}{{\\r}}\\N{_c(u['say'])}", "Pop"))
        d["segments"] += [(d["for_who"], f"{{\\c&H0066E0FF&\\fs80}}{lab_for}{{\\r}}\\N{_c(d['for_who'])}", "Pop"),
                          (d["alternative"], f"{{\\c&H0066E0FF&\\fs80}}{lab_alt}{{\\r}}\\N{_c(d['alternative'])}", "Pop"),
                          (d["cta"], _c(d["cta"]), "Accent")]
        uses = "\n".join(f"{i}. {u['label']} : {u['say']}" for i, u in enumerate(d["uses"], 1))
        link = f"\n\n{url}" if url else ""
        d["brief"] = f"{d['tool']} : {d['what']} " + " ".join(u["say"] for u in d["uses"])
        pack[lang] = _finish(d, "outil", lang, n,
                             f"{d['tool']} : {d['what']}\n\n{uses}\n\n{lab_for} : {d['for_who']}\n"
                             f"{lab_alt} : {d['alternative']}{link}")
    return pack, ""


# --------------------------------------------------------------------------- #
#  QUEL OUTIL IA POUR… ? (la question la plus cherchée de la niche)
# --------------------------------------------------------------------------- #
VERSUS_EN = """Write a 45-55 second YouTube Short / Instagram Reel answering: "Which AI tool for {task}?"
Audience: professionals, freelancers and entrepreneurs. {query_rule}
Compare 3 real, well-known tools, with only features they really have today. No prices, no numbers, no statistics.
For each tool: what it is best at for this task, and its main limit. End with a clear verdict: which one to pick, for whom.
Do not reuse these recent tools as the winner: {avoid}.

Return JSON only:
{{"task": "the task, max 8 words",
  "title": "max 60 characters, no hashtag: starts with 'Best AI tool for' or the search words",
  "hook": "max 12 words: the question, made concrete",
  "tools": [{{"name": "tool", "url": "official https homepage", "best": "max 14 words: best at", "limit": "max 12 words: main limit"}}, {{...}}, {{...}}],
  "verdict": "max 22 words: which to pick, for whom",
  "loop": "max 8 words: an unfinished last sentence that flows straight back into the hook when the Short replays",
  "ig_caption": "3-4 short lines, ends with a question, emojis allowed, no hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""

VERSUS_FR = """Écris le script d'un Short YouTube / Reel Instagram de 45 à 55 secondes qui répond à : « Quel outil IA pour {task} ? »
Public : professionnels, indépendants et entrepreneurs. {query_rule}
Compare 3 outils réels et connus, uniquement avec des fonctions qui existent vraiment aujourd'hui. Aucun prix, aucun chiffre, aucune statistique.
Pour chaque outil : ce qu'il fait le mieux pour cette tâche, et sa principale limite. Termine par un verdict clair : lequel choisir, et pour qui.
Ne fais pas gagner ces outils récents : {avoid}.
Tout le texte est en français naturel (tutoiement). Aucun mot anglais sauf les noms d'outils. Écris « courriel », « réunion », « consigne », jamais « email », « meeting », « prompt ».

Réponds uniquement en JSON :
{{"task": "la tâche, 8 mots max",
  "title": "60 caractères max, sans hashtag : commence par « Quel outil IA pour » ou par les mots de la recherche",
  "hook": "12 mots max : la question, rendue concrète",
  "tools": [{{"name": "outil", "url": "adresse https officielle", "best": "14 mots max : ce qu'il fait le mieux", "limit": "12 mots max : sa principale limite"}}, {{...}}, {{...}}],
  "verdict": "22 mots max : lequel choisir, et pour qui",
  "loop": "8 mots max : une dernière phrase inachevée qui s'enchaîne directement avec l'accroche quand le Short recommence",
  "names": ["noms d'outils utilisés"],
  "ig_caption": "3 à 4 lignes courtes, finit par une question, émojis permis, sans hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""


def _val_versus(lang, forced=None):
    def v(raw):
        cl = content._clean
        tools = [{"name": cl(t.get("name"), 40), "url": cl(t.get("url"), 200), "best": cl(t.get("best"), 120),
                  "limit": cl(t.get("limit"), 110)} for t in (raw.get("tools") or [])[:3]]
        d = {"task": cl(raw.get("task"), 70), "title": cl(raw.get("title"), 62), "hook": cl(raw.get("hook"), 110),
             "tools": tools, "verdict": cl(raw.get("verdict"), 180), "loop": cl(raw.get("loop"), 80),
             "names": [str(x) for x in raw.get("names") or []] + [t["name"] for t in tools],
             "ig_caption": str(raw.get("ig_caption") or "").strip()[:1500], "hashtags": raw.get("hashtags")}
        if not (d["title"] and d["hook"] and d["verdict"] and len(tools) == 3
                and all(t["name"] and t["best"] for t in tools)):
            raise ValueError("champ manquant")
        if forced and [t["name"].lower() for t in tools] != [x.lower() for x in forced]:
            raise ValueError("outils différents de la version anglaise")
        if lang == "fr":
            _check_fr(d, [d["title"], d["hook"], d["verdict"], d["task"], d["ig_caption"], d["loop"]]
                      + [t["best"] + " " + t["limit"] for t in tools], d["names"])
        return d
    return v


def make_versus(theme, history, n):
    from . import search
    avoid = ", ".join(sorted({(h.get("tool") or {}).get("en", "") for h in history[-30:]} - {""})) or "(none)"
    task_en, task_fr = content.THEMES.get(theme, (theme, theme))
    q = search.pick_versus_queries(theme, history)
    qr = {"en": (f'It must answer this real YouTube search: "{q["en"]}". Use those words in the title.'
                 if q.get("en") else ""),
          "fr": (f"Elle doit répondre à cette recherche YouTube réelle : « {q['fr']} ». Reprends ces mots dans le titre, avec l'orthographe et les accords corrigés."
                 if q.get("fr") else "")}
    en, err = content.ask_json(VERSUS_EN.format(task=task_en, avoid=avoid, query_rule=qr["en"]), _val_versus("en"))
    if en is None:
        return None, err
    names = [t["name"] for t in en["tools"]]
    fr_prompt = VERSUS_FR.format(task=task_fr, avoid=avoid, query_rule=qr["fr"]) + \
        f"\nLes 3 outils à comparer sont obligatoirement, dans cet ordre : {', '.join(names)}."
    fr, err = content.ask_json(fr_prompt, _val_versus("fr", names))
    if fr is None:
        return None, err
    url = ""   # une capture d'un seul des 3 outils induirait en erreur : cartes seules
    pack = {"format": "versus", "visual_url": url,
            "credit": re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url) if url else ""}
    for lang, d in (("en", en), ("fr", fr)):
        d["query"] = q.get(lang, "")
        d["tool"] = d["tools"][0]["name"]
        d["cta"] = CTA[lang]
        d["hashtags"] = _tags(d, lang)
        lab_lim, lab_v = ("Limit", "Verdict") if lang == "en" else ("Limite", "Verdict")
        d["segments"] = [(d["hook"], _c(d["hook"]), "Accent")]
        for i, t in enumerate(d["tools"], 1):
            say = f"{i}. {t['name']}. {t['best']}" + (f" {lab_lim} : {t['limit']}" if lang == "fr" and t["limit"]
                                                      else f" {lab_lim}: {t['limit']}" if t["limit"] else "")
            d["segments"].append((say, f"{{\\c&H0080FF5C&\\fs80}}{i}/3 · {_c(t['name'])}{{\\r}}\\N{_c(t['best'])}",
                                  "Pop"))
        d["segments"] += [(d["verdict"], f"{{\\c&H0080FF5C&\\fs80}}{lab_v}{{\\r}}\\N{_c(d['verdict'])}", "Pop"),
                          (d["cta"], _c(d["cta"]), "Accent")]
        lines = "\n".join(f"{i}. {t['name']} — {t['best']}" + (f" ({lab_lim.lower()} : {t['limit']})" if t["limit"] else "")
                          for i, t in enumerate(d["tools"], 1))
        d["brief"] = f"{d['hook']} " + ", ".join(t["name"] for t in d["tools"]) + f". {d['verdict']}"
        pack[lang] = _finish(d, "versus", lang, n, f"{lines}\n\n{lab_v} : {d['verdict']}")
        if d["query"]:
            pack[lang]["tags"] = pack[lang].get("tags", []) + [d["query"]]
    return pack, ""


# --------------------------------------------------------------------------- #
#  MÉTHODE (format d'origine)
# --------------------------------------------------------------------------- #
def make_methode(theme, history, n, seed):
    from . import search
    queries = search.pick_queries(theme, history)
    p = content.make_content(theme, history, seed=seed, queries=queries)
    url = (p.get("en") or {}).get("tool_url", "")
    url = url if url and _url_ok(url) else ""
    pack = {"format": "methode", "visual_url": url,
            "credit": re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url) if url else "",
            "source_note": p["source"]}
    for lang in ("en", "fr"):
        d = p[lang]
        d["title"] = d["title"].replace(" #Shorts", "")
        d["segments"] = content.segments_for(d, lang)
        d["brief"] = f"{d['hook']} {d['tool']} : " + " ; ".join(s["label"] for s in d["steps"])
        desc = d["description"].split("\n\n#Shorts")[0]
        d2 = _finish(d, "methode", lang, n)
        parts = d2["description"].split("\n\n")
        # la description de la méthode contient déjà le mode d'emploi complet (avec la consigne)
        d2["description"] = "\n\n".join(x for x in ([desc, COMMENT_Q[lang]] + parts[-2:]) if x)
        pack[lang] = d2
    return pack, ""


# --------------------------------------------------------------------------- #
#  RÉCAP DE LA SEMAINE (vidéo longue)
# --------------------------------------------------------------------------- #
RECAP_EN = """Write the script of an 8-10 minute YouTube video: the weekly recap of a channel about practical AI for professionals and entrepreneurs.
Use ONLY the items below (published on the channel this week). For each, explain it more deeply than the Short did: context, a concrete work example, one pitfall to avoid. Do not invent facts, prices or numbers.

This week's items:
{items}

Return JSON only:
{{"title": "max 60 characters, no hashtag",
  "intro": "60-80 words, hook + what the viewer will get",
  "chapters": [{{"title": "max 6 words", "text": "130-170 words"}}, ...one per item, max 7],
  "conclusion": "50-70 words: the 3 things to remember",
  "ig_caption": "unused, empty string",
  "hashtags": ["#...", "#...", "#..."]}}"""

RECAP_FR = """Écris le script d'une vidéo YouTube de 8 à 10 minutes : le récapitulatif de la semaine d'une chaîne sur l'IA pratique pour les professionnels et les entrepreneurs.
Utilise UNIQUEMENT les sujets ci-dessous (publiés cette semaine sur la chaîne). Pour chacun, va plus loin que le Short : contexte, un exemple concret au travail, un piège à éviter. N'invente aucun fait, prix ou chiffre.
Tout le texte est en français naturel (tutoiement). Aucun mot anglais sauf les noms propres, que tu listes dans "names". Écris « courriel », « réunion », « consigne », jamais « email », « meeting », « prompt ».

Sujets de la semaine :
{items}

Réponds uniquement en JSON :
{{"title": "60 caractères max, sans hashtag",
  "intro": "60 à 80 mots : accroche + ce que le spectateur va retenir",
  "chapters": [{{"title": "6 mots max", "text": "130 à 170 mots"}}, ...un par sujet, 7 max],
  "conclusion": "50 à 70 mots : les 3 choses à retenir",
  "names": ["noms propres utilisés"],
  "ig_caption": "",
  "hashtags": ["#...", "#...", "#..."]}}"""


def _val_recap(lang):
    def v(raw):
        cl = content._clean
        ch = [{"title": cl(c.get("title"), 60), "text": cl(c.get("text"), 1600)} for c in (raw.get("chapters") or [])[:7]]
        d = {"title": cl(raw.get("title"), 60), "intro": cl(raw.get("intro"), 700), "chapters": ch,
             "conclusion": cl(raw.get("conclusion"), 600), "names": [str(x) for x in raw.get("names") or []],
             "hashtags": raw.get("hashtags"), "ig_caption": ""}
        if not (d["title"] and d["intro"] and d["conclusion"] and len(ch) >= 3 and all(c["title"] and c["text"] for c in ch)):
            raise ValueError("champ manquant")
        if lang == "fr":
            _check_fr(d, [d["title"], d["intro"], d["conclusion"]] + [c["title"] + " " + c["text"] for c in ch],
                      d["names"])
        return d
    return v


def _sentences(text, max_chars=230):
    """Découpe un long texte en phrases (une par segment audio, pour des sous-titres calés)."""
    parts, cur = [], ""
    for s in re.split(r"(?<=[.!?…])\s+", text.strip()):
        if cur and len(cur) + len(s) > max_chars:
            parts.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        parts.append(cur)
    return parts


def make_recap(history, date, n):
    week = [h for h in history if h.get("brief") and h.get("format") != "recap"][-6:]
    if len(week) < 3:
        return None, "moins de 3 vidéos dans la semaine"
    pack = {"format": "recap", "visual_url": "", "credit": "", "orientation": "horizontal"}
    for lang in ("en", "fr"):
        items = "\n".join(f"- {(h.get('titles') or {}).get(lang, '').split(' | ')[0]} : {(h.get('brief') or {}).get(lang, '')}"
                          for h in week)
        d, err = content.ask_json((RECAP_EN if lang == "en" else RECAP_FR).format(items=items), _val_recap(lang),
                                  temperature=0.6)
        if d is None:
            return None, err
        d["cta"] = CTA[lang]
        d["hook"] = _sentences(d["intro"])[0]
        d["hashtags"] = _tags(d, lang)
        intro_t = "This week" if lang == "en" else "Cette semaine"
        concl_t = "To remember" if lang == "en" else "À retenir"
        segs, chapters = [], [(intro_t, 0)]
        for s in _sentences(d["intro"]):
            segs.append((s, _c(s), "Pop", 0))
        for i, c in enumerate(d["chapters"], 1):
            chapters.append((c["title"], len(segs)))
            segs.append((f"{i}. {c['title']}.", f"{i}. {_c(c['title'])}", "Tool", i))
            for s in _sentences(c["text"]):
                segs.append((s, _c(s), "Pop", i))
        chapters.append((concl_t, len(segs)))
        k = len(d["chapters"]) + 1
        for s in _sentences(d["conclusion"]) + [d["cta"]]:
            segs.append((s, _c(s), "Pop", k))
        d["segments"] = segs
        d["chapter_marks"] = chapters          # (titre, index du premier segment)
        d["cards"] = [intro_t] + [f"{i}. {c['title']}" for i, c in enumerate(d["chapters"], 1)] + [concl_t]
        d["brief"] = ""
        pack[lang] = _finish(d, "recap", lang, n, "")
    return pack, ""


# --------------------------------------------------------------------------- #
#  Point d'entrée
# --------------------------------------------------------------------------- #
def _try(fmt, theme, date, history, n):
    from . import long_formats as lf
    if fmt == "actu":
        return make_actu(history, n)
    if fmt == "outil":
        return make_outil(theme, history, n)
    if fmt == "versus":
        return make_versus(theme, history, n)
    if fmt == "recap":
        return make_recap(history, date, n)
    if fmt in lf.LONG_FORMATS:
        return lf.make_long(fmt, theme, history, n)
    if fmt == "extrait":
        return lf.make_extrait(history, date, n)
    return None, f"format inconnu : {fmt}"


def make_pack(fmt, theme, date, history, fallback=None):
    chain = [fmt]
    fb = fallback or SHORT_FALLBACK[date.weekday()]
    for f in (fb, "methode"):
        if f not in chain:
            chain.append(f)
    pack, err = None, ""
    for f in chain:
        n = episode(history, f)
        if f == "methode":
            pack, err = make_methode(theme, history, n, date.toordinal())
        else:
            try:
                pack, err = _try(f, theme, date, history, n)
            except Exception as e:
                pack, err = None, str(e)[:200]
        if pack is not None:
            break
        print(f"   ⚠ format « {f} » impossible aujourd'hui ({err}) → format suivant")
    pack.setdefault("orientation", "vertical")
    pack["episode"] = n
    if "source_note" not in pack:
        pack["source_note"] = " · ".join(f"{l} = {pack[l].get('source', '?')}" for l in ("en", "fr"))
    return pack
