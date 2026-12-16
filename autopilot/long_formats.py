# -*- coding: utf-8 -*-
"""
Vidéos longues (10 à 12 min, 16:9, avec chapitres)
==================================================
  guide       Le guide complet          (mardi)    une méthode ou un outil de A à Z
  hebdo       L'actu IA de la semaine   (jeudi)    les 4 à 5 nouveautés utiles de la semaine, sources à l'appui
  comparatif  Le comparatif             (dimanche) 3 outils pour un même besoin, verdict par profil

Structure qui retient (pratique des chaînes populaires) : promesse concrète dans les
15 premières secondes, annonce du programme, chapitres courts, transition vers la
suite à la fin de chaque chapitre, rappel des 3 points à retenir.
L'anglais est écrit d'abord ; le français suit le même plan (mêmes chapitres, mêmes
outils, mêmes sources) mais est rédigé directement en français.

Aussi dans ce module :
  extrait     Short tiré d'un chapitre d'une vidéo longue récente, avec lien vers la vidéo complète
  teaser      bande-annonce verticale (Instagram) les jours de vidéo longue
"""
import datetime as dt
import re

from . import content, news
from .formats import CTA, _c, _check_fr, _tags, _url_ok

SERIES_LONG = {
    "guide": {"en": "The Complete Guide", "fr": "Le guide complet"},
    "hebdo": {"en": "This Week in AI", "fr": "L'actu IA de la semaine"},
    "comparatif": {"en": "Head to Head", "fr": "Le comparatif"},
    "extrait": {"en": "AI in 60s", "fr": "L'IA en 60 s"},
}
LONG_FORMATS = ("guide", "hebdo", "comparatif")
MIN_WORDS = 1300

STYLE_EN = """Spoken style for a voice-over: short sentences, second person, concrete examples from real work situations.
Structure: the intro gives a concrete promise in the first two sentences, then announces the chapters.
Each chapter ends with one sentence that teases the next one. No filler, no repetition, no emojis.
Never invent prices, numbers, statistics, release dates or features. If unsure, stay general."""

STYLE_FR = """Style parlé pour une voix off : phrases courtes, tutoiement, exemples concrets tirés de vraies situations de travail.
Structure : l'introduction fait une promesse concrète dès les deux premières phrases, puis annonce les chapitres.
Chaque chapitre se termine par une phrase qui donne envie du suivant. Pas de remplissage, pas de répétition, pas d'émoji.
N'invente jamais de prix, de chiffres, de statistiques, de dates de sortie ni de fonctions. En cas de doute, reste général.
Tout le texte est en français naturel. Aucun mot anglais sauf les noms propres (outils, entreprises, produits), que tu listes dans "names".
Écris « courriel », « réunion », « consigne », « tableur », jamais « email », « meeting », « prompt », « workflow »."""

JSON_SHAPE = """Return JSON only:
{{"title": "max 60 characters, no hashtag, no series name: a specific benefit or a curiosity gap, names the tool when there is one",
  "thumb": "2-4 punchy words for the thumbnail, different from the title (e.g. 'EMAILS ON AUTOPILOT')",
  "intro": "90-120 words; the first sentence states the concrete result the viewer will get",
  "chapters": [{{"title": "max 6 words", "text": "{words} words", "points": ["3 or 4 on-screen key points, max 6 words each, in the order they are said"], "broll": "2-3 English keywords for a stock photo"}}, ...exactly {n} chapters],
  "conclusion": "90-120 words: the 3 things to remember, then invite to subscribe",
  "names": ["proper nouns used"],
  "hashtags": ["#...", "#...", "#..."]}}"""

JSON_SHAPE_FR = """Réponds uniquement en JSON :
{{"title": "60 caractères max, sans hashtag, sans nom de série : un bénéfice précis ou une question qui intrigue, avec le nom de l'outil s'il y en a un",
  "thumb": "2 à 4 mots percutants pour la miniature, différents du titre (ex. « TES COURRIELS EN PILOTE AUTO »)",
  "intro": "90 à 120 mots ; la première phrase annonce le résultat concret que le spectateur va obtenir",
  "chapters": [{{"title": "6 mots max", "text": "{words} mots", "points": ["3 ou 4 points clés affichés à l'écran, 6 mots max chacun, dans l'ordre où ils sont dits"], "broll": "2-3 mots-clés en anglais pour une photo d'illustration"}}, ...exactement {n} chapitres],
  "conclusion": "90 à 120 mots : les 3 choses à retenir, puis invitation à s'abonner",
  "names": ["noms propres utilisés"],
  "hashtags": ["#...", "#...", "#..."]}}"""


def _words(s):
    return len(re.findall(r"\w+", s))


def _val_long(lang, n):
    def v(raw):
        cl = content._clean
        ch = [{"title": cl(c.get("title"), 60), "text": cl(c.get("text"), 3000), "broll": cl(c.get("broll"), 60),
               "points": [cl(x, 60) for x in (c.get("points") or [])[:4] if cl(x, 60)]}
              for c in (raw.get("chapters") or [])[:n]]
        d = {"title": cl(raw.get("title"), 62), "thumb": cl(raw.get("thumb"), 40),
             "intro": cl(raw.get("intro"), 1200), "chapters": ch,
             "conclusion": cl(raw.get("conclusion"), 1200), "names": [str(x) for x in raw.get("names") or []],
             "hashtags": raw.get("hashtags")}
        if not (d["title"] and d["intro"] and d["conclusion"] and len(ch) == n
                and all(c["title"] and c["text"] for c in ch)):
            raise ValueError("champ manquant ou nombre de chapitres incorrect")
        total = _words(d["intro"] + " " + d["conclusion"] + " " + " ".join(c["text"] for c in ch))
        if total < MIN_WORDS:
            raise ValueError(f"texte trop court ({total} mots, minimum {MIN_WORDS})")
        d["words"] = total
        if lang == "fr":
            _check_fr(d, [d["title"], d["thumb"], d["intro"], d["conclusion"]]
                      + [c["title"] + " " + c["text"] + " " + " ".join(c["points"]) for c in ch], d["names"])
        return d
    return v


def _outline(en):
    return "\n".join(f"{i}. {c['title']}" for i, c in enumerate(en["chapters"], 1))


# --------------------------------------------------------------------------- #
#  Les trois formats longs
# --------------------------------------------------------------------------- #
def _guide(theme, history):
    topic = content.THEMES.get(theme, (theme, theme))
    avoid = "; ".join(sorted({(h.get("titles") or {}).get("en", "").split(" | ")[0] for h in history[-30:]} - {""})) or "(none)"
    n = 6
    p_en = (f"Write the script of a 10-12 minute YouTube video: a complete, practical guide for professionals and "
            f"entrepreneurs about {topic[0]} with AI. Pick ONE concrete job to be done and ONE main real tool, "
            f"and teach it from zero to an advanced use: setup, step-by-step method, real examples, pitfalls, "
            f"how to go further. Do not repeat these recent videos: {avoid}.\n{STYLE_EN}\n"
            + JSON_SHAPE.format(words="230-270", n=n).replace(
                '"names"', '"tool": "main tool name", "tool_url": "official https homepage", "names"'))
    en, err = content.ask_json(p_en, _with_tool(_val_long("en", n)), temperature=0.7)
    if en is None:
        return None, err
    p_fr = (f"Écris le script d'une vidéo YouTube de 10 à 12 minutes : un guide complet et pratique pour les "
            f"professionnels et les entrepreneurs, sur {topic[1]} avec l'IA. Garde EXACTEMENT ce plan et cet outil "
            f"({en['tool']}), mais rédige directement en français, sans traduire mot à mot :\n"
            f"Titre anglais : {en['title']}\nChapitres :\n{_outline(en)}\n{STYLE_FR}\n"
            + JSON_SHAPE_FR.format(words="230 à 270", n=n))
    fr, err = content.ask_json(p_fr, _val_long("fr", n), temperature=0.7)
    if fr is None:
        return None, err
    url = en.get("tool_url") if _url_ok(en.get("tool_url", "")) else ""
    urls = [url] * n
    return {"en": en, "fr": fr, "urls": urls, "intro_url": url, "tool": en["tool"]}, ""


def _with_tool(val):
    def v(raw):
        d = val(raw)
        d["tool"] = content._clean(raw.get("tool"), 40)
        d["tool_url"] = content._clean(raw.get("tool_url"), 200)
        if not d["tool"]:
            raise ValueError("outil manquant")
        return d
    return v


def _hebdo(history):
    used = {h.get("news", {}).get("link") for h in history if h.get("news")}
    for h in history:
        used.update(h.get("sources", []))
    cands = news.candidates(used, max_age_hours=24 * 7, limit=20)
    if len(cands) < 3:
        return None, "moins de 3 nouveautés cette semaine"
    listing = "\n".join(f"{i}. [{c['source']}] {c['title']} — {c['summary'][:160]}" for i, c in enumerate(cands))
    pick, _ = content.ask_json(
        "You select this week's AI news for professionals and entrepreneurs. Pick the 5 items that change something "
        "concrete in how people work (new features, new tools, access changes). Avoid funding, lawsuits, opinion, "
        "and duplicates about the same announcement.\nReturn JSON only: {\"indexes\": [numbers]}\n\n" + listing,
        lambda r: {"indexes": [int(i) for i in r.get("indexes", [])]}, temperature=0.2)
    idx = [i for i in (pick or {}).get("indexes", []) if 0 <= i < len(cands)][:5] or list(range(min(5, len(cands))))
    items = [cands[i] for i in dict.fromkeys(idx)]
    n = len(items)
    w = max(230, 1500 // n)
    srcs = "\n\n".join(f"ITEM {k} ({it['source']}) {it['title']}\n{(news.article_text(it['link'], 2500) or it['summary'])}"
                       for k, it in enumerate(items, 1))
    p_en = (f"Write the script of a 10-12 minute YouTube video: this week's AI news that matter for professionals "
            f"and entrepreneurs. One chapter per item, in the given order. For each: what was announced, what it "
            f"concretely changes at work, how to try it. Use ONLY the facts in the items below.\n{STYLE_EN}\n\n{srcs}\n\n"
            + JSON_SHAPE.format(words=f"{w}-{w + 50}", n=n))
    en, err = content.ask_json(p_en, _val_long("en", n), temperature=0.5)
    if en is None:
        return None, err
    p_fr = (f"Écris le script d'une vidéo YouTube de 10 à 12 minutes : l'actualité IA de la semaine utile pour les "
            f"professionnels et les entrepreneurs. Un chapitre par sujet, dans l'ordre donné, avec le même plan que "
            f"la version anglaise :\n{_outline(en)}\nPour chacun : ce qui a été annoncé, ce que ça change concrètement "
            f"au travail, comment l'essayer. Utilise UNIQUEMENT les faits des sources ci-dessous.\n{STYLE_FR}\n\n{srcs}\n\n"
            + JSON_SHAPE_FR.format(words=f"{w} à {w + 50}", n=n))
    fr, err = content.ask_json(p_fr, _val_long("fr", n), temperature=0.5)
    if fr is None:
        return None, err
    urls = [it["link"] for it in items]
    return {"en": en, "fr": fr, "urls": urls, "intro_url": urls[0], "sources": urls}, ""


def _comparatif(theme, history):
    topic = content.THEMES.get(theme, (theme, theme))
    avoid = ", ".join(sorted({(h.get("tool") or {}).get("en", "") for h in history[-40:]} - {""})) or "(none)"
    p_en = (f"Write the script of a 10-12 minute YouTube video comparing 3 real, well-known AI tools for the same job "
            f"in {topic[0]}, for professionals and entrepreneurs. Chapters: 1) the job and the 4 criteria used, "
            f"2-4) one chapter per tool (what it does best, a concrete example, its limits), 5) side-by-side on each "
            f"criterion, 6) the verdict by profile (freelancer, small team, larger company). Never mention prices. "
            f"Prefer tools not covered recently: {avoid}.\n{STYLE_EN}\n"
            + JSON_SHAPE.format(words="220-260", n=6).replace(
                '"names"', '"tools": [{"name": "...", "url": "official https homepage"}, x3], "names"'))
    def val(raw):
        d = _val_long("en", 6)(raw)
        d["tools"] = [{"name": content._clean(t.get("name"), 40), "url": content._clean(t.get("url"), 200)}
                      for t in (raw.get("tools") or [])[:3]]
        if len(d["tools"]) != 3:
            raise ValueError("il faut 3 outils")
        return d
    en, err = content.ask_json(p_en, val, temperature=0.6)
    if en is None:
        return None, err
    names = ", ".join(t["name"] for t in en["tools"])
    p_fr = (f"Écris le script d'une vidéo YouTube de 10 à 12 minutes qui compare 3 outils d'IA pour un même besoin "
            f"({topic[1]}), pour les professionnels et les entrepreneurs. Garde EXACTEMENT ces outils ({names}) et ce "
            f"plan :\n{_outline(en)}\nNe mentionne aucun prix.\n{STYLE_FR}\n" + JSON_SHAPE_FR.format(words="220 à 260", n=6))
    fr, err = content.ask_json(p_fr, _val_long("fr", 6), temperature=0.6)
    if fr is None:
        return None, err
    tu = [t["url"] if _url_ok(t["url"]) else "" for t in en["tools"]]
    urls = ["", tu[0], tu[1], tu[2], "", ""]
    return {"en": en, "fr": fr, "urls": urls, "intro_url": next((u for u in tu if u), ""),
            "tool": en["tools"][0]["name"]}, ""


# --------------------------------------------------------------------------- #
#  Assemblage d'une vidéo longue
# --------------------------------------------------------------------------- #
def sentences(text, max_chars=150):
    """Phrases courtes : une image par phrase → l'image change toutes les 5 à 10 s."""
    out, cur = [], ""
    for s in re.split(r"(?<=[.!?…])\s+", text.strip()):
        if cur and len(cur) + len(s) > max_chars:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def _points_for(c):
    """Points affichés pour un chapitre : ceux de l'IA, sinon le début de chaque phrase."""
    if len(c.get("points") or []) >= 2:
        return c["points"]
    pts = []
    for s in sentences(c["text"])[:4]:
        w = s.split()
        pts.append(" ".join(w[:6]) + ("…" if len(w) > 6 else ""))
    return pts


def _build_lang(d, lang, fmt, urls, intro_url, n):
    series = SERIES_LONG[fmt][lang]
    intro_t = "Introduction"
    concl_t = "To remember" if lang == "en" else "À retenir"
    chap_w = "Chapter" if lang == "en" else "Chapitre"
    segs, vis, marks = [], [], [(intro_t, 0)]

    def add(say, show, style, visual):
        segs.append((say, show, style))
        vis.append(visual)

    title_card = {"kind": "title", "text": d["title"]}
    intro_s = sentences(d["intro"])
    for i, s in enumerate(intro_s):
        v = title_card
        if intro_url and i % 2 == 1:
            v = {"kind": "shot", "url": intro_url, "n": (i // 2) % 3, "fallback": title_card}
        add(s, _c(s), "Pop", v)
    for i, c in enumerate(d["chapters"], 1):
        marks.append((c["title"], len(segs)))
        kicker = f"{chap_w} {i}"
        add(f"{i}. {c['title']}.", f"{i}. {_c(c['title'])}", "Tool",
            {"kind": "chapter", "text": c["title"], "kicker": kicker})
        url = urls[i - 1] if i - 1 < len(urls) else ""
        pts = _points_for(c)
        ss = sentences(c["text"])
        for j, s in enumerate(ss):
            k = min(j * len(pts) // max(len(ss), 1), len(pts) - 1)
            pv = {"kind": "points", "heading": c["title"], "points": pts, "k": k, "kicker": kicker}
            # alterne la liste de points avec une capture (3 cadrages) ou une photo
            if j % 2 == 1 and url:
                v = {"kind": "shot", "url": url, "n": (j // 2) % 3, "caption": pts[k], "fallback": pv}
            elif j % 4 == 3:
                v = {"kind": "photo", "query": c["broll"] or c["title"], "n": j // 4, "fallback": pv}
            else:
                v = pv
            add(s, _c(s), "Pop", v)
    marks.append((concl_t, len(segs)))
    recap = [c["title"] for c in d["chapters"]]
    cs = sentences(d["conclusion"])
    for j, s in enumerate(cs):
        k = min(j * len(recap) // max(len(cs), 1), len(recap) - 1)
        add(s, _c(s), "Pop", {"kind": "points", "heading": concl_t, "points": recap, "k": k})
    d["segments"], d["visuals"], d["chapter_marks"] = segs, vis, marks
    d["cta"] = CTA[lang]
    d["hook"] = intro_s[0]
    d["hashtags"] = _tags(d, lang)
    d["tags"] = content.bank.TAGS[lang]
    d["series"] = f"{series} · n°{n}" if lang == "fr" else f"{series} · #{n}"
    d["series_name"] = series
    d["title"] = d["title"][:100]
    d["brief"] = d["intro"][:400]
    src_label = "Sources"
    srcs = "\n".join(dict.fromkeys(u for u in urls if u))
    base = "#productivité #IA #entrepreneur" if lang == "fr" else "#productivity #AI #entrepreneur"
    serie_line = f"{series} · n°{n}" if lang == "fr" else f"{series} · #{n}"
    d["description"] = "\n\n".join(x for x in (d["hook"], "{CHAPITRES}",
                                                f"{src_label} :\n{srcs}" if srcs else "", d["cta"],
                                                serie_line, base) if x)
    d["ig_caption"] = ""
    d["format"], d["lang"] = fmt, lang
    return d


def make_long(fmt, theme, history, n):
    if fmt == "guide":
        res, err = _guide(theme, history)
    elif fmt == "hebdo":
        res, err = _hebdo(history)
    else:
        res, err = _comparatif(theme, history)
    if res is None:
        return None, err
    pack = {"format": fmt, "orientation": "horizontal", "long": True, "visual_url": "",
            "sources": res.get("sources", [u for u in res["urls"] if u])}
    for lang in ("en", "fr"):
        d = res[lang]
        if res.get("tool"):
            d["tool"] = res["tool"]
        pack[lang] = _build_lang(d, lang, fmt, res["urls"], res["intro_url"], n)
        pack[lang]["source"] = d.get("source", "")
        print(f"   [{lang}] {d['words']} mots, {len(d['chapters'])} chapitres")
    pack["chapters"] = {lang: [{"title": c["title"], "text": c["text"],
                                "url": res["urls"][i] if i < len(res["urls"]) else ""}
                               for i, c in enumerate(pack[lang]["chapters"])] for lang in ("en", "fr")}
    pack["source_note"] = " · ".join(f"{l} = {pack[l]['source']}" for l in ("en", "fr"))
    return pack, ""


# --------------------------------------------------------------------------- #
#  Bande-annonce Instagram (jours de vidéo longue)
# --------------------------------------------------------------------------- #
def teaser(pack, lang):
    d = pack[lang]
    head = "Today on YouTube" if lang == "en" else "Nouvelle vidéo sur YouTube"
    prog = "In this video" if lang == "en" else "Au programme"
    cta = ("Full video on YouTube: link in bio." if lang == "en"
           else "La vidéo complète est sur YouTube : lien dans la bio.")
    titles = [c["title"] for c in d["chapters"]]
    lines = "\\N".join(f"{i}. {_c(t)}" for i, t in enumerate(titles, 1))
    segs = [(d["hook"], _c(d["hook"]), "Accent"),
            (f"{prog} : " + ", ".join(titles) + ".", f"{{\\c&H0080FF5C&\\fs80}}{prog}{{\\r}}\\N{{\\fs56}}{lines}", "Pop"),
            (cta, _c(cta), "Accent")]
    short_title = d["title"].split(" | ")[0]
    cap = (f"{head} : {short_title}\n\n" + "\n".join(f"{i}️⃣ {t}" for i, t in enumerate(titles, 1))
           + f"\n\n{cta}")
    return {"segments": segs, "series": f"{head}", "ig_caption": cap, "hashtags": d["hashtags"],
            "title": short_title}


# --------------------------------------------------------------------------- #
#  Short tiré d'une vidéo longue
# --------------------------------------------------------------------------- #
EXTRAIT_EN = """Turn this chapter of a long YouTube video into a 35-45 second Short script for professionals and entrepreneurs.
Keep only the single most useful idea, as 3 short actionable points. Use only what the chapter says.

Chapter: {title}
{text}

Return JSON only:
{{"title": "max 55 characters, no hashtag", "hook": "max 12 words", "points": ["max 22 words", "max 22 words", "max 22 words"],
  "names": ["proper nouns used"], "ig_caption": "3 short lines, ends with a question, emojis allowed, no hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""

EXTRAIT_FR = """Transforme ce chapitre d'une vidéo YouTube longue en script de Short de 35 à 45 secondes pour des professionnels et des entrepreneurs.
Garde seulement l'idée la plus utile, en 3 points courts et concrets. Utilise uniquement ce que dit le chapitre.
Tout en français naturel (tutoiement), aucun mot anglais sauf les noms propres listés dans "names".

Chapitre : {title}
{text}

Réponds uniquement en JSON :
{{"title": "55 caractères max, sans hashtag", "hook": "12 mots max", "points": ["22 mots max", "22 mots max", "22 mots max"],
  "names": ["noms propres utilisés"], "ig_caption": "3 lignes courtes, finit par une question, émojis permis, sans hashtags",
  "hashtags": ["#...", "#...", "#..."]}}"""


def _val_extrait(lang):
    def v(raw):
        cl = content._clean
        d = {"title": cl(raw.get("title"), 60), "hook": cl(raw.get("hook"), 110),
             "points": [cl(p, 180) for p in (raw.get("points") or [])[:3] if cl(p, 180)],
             "names": [str(x) for x in raw.get("names") or []],
             "ig_caption": str(raw.get("ig_caption") or "").strip()[:1500], "hashtags": raw.get("hashtags")}
        if not (d["title"] and d["hook"] and len(d["points"]) == 3):
            raise ValueError("champ manquant")
        if lang == "fr":
            _check_fr(d, [d["title"], d["hook"], d["ig_caption"]] + d["points"], d["names"])
        return d
    return v


def pick_source(history, today):
    """Dernière vidéo longue (7 jours max) dont il reste un chapitre non extrait."""
    clipped = {(h["clip_of"]["date"], h["clip_of"]["chapter"]) for h in history if h.get("clip_of")}
    for h in reversed(history):
        if h.get("format") not in LONG_FORMATS or not h.get("chapters"):
            continue
        if (today - dt.date.fromisoformat(h["date"])).days > 7:
            break
        n = len(h["chapters"].get("en", []))
        for i in range(n):
            if (h["date"], i) not in clipped:
                return h, i
    return None, None


def make_extrait(history, today, n):
    src, i = pick_source(history, today)
    if src is None:
        return None, "pas de vidéo longue récente à découper"
    pack = {"format": "extrait", "clip_of": {"date": src["date"], "chapter": i}}
    url = src["chapters"]["en"][i].get("url", "")
    pack["visual_url"], pack["credit"] = url, (re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url) if url else "")
    for lang in ("en", "fr"):
        ch = src["chapters"].get(lang) or src["chapters"]["en"]
        c = ch[min(i, len(ch) - 1)]
        prompt = (EXTRAIT_EN if lang == "en" else EXTRAIT_FR).format(title=c["title"], text=c["text"])
        d, err = content.ask_json(prompt, _val_extrait(lang), temperature=0.6)
        if d is None:
            return None, err
        full_title = (src.get("titles") or {}).get(lang, "").split(" | ")[0]
        yt = (src.get("youtube") or {}).get(lang)
        link = f"https://youtu.be/{yt}" if yt else ""
        d["cta"] = (f"Full video on the channel: {full_title}." if lang == "en"
                    else f"La vidéo complète est sur la chaîne : {full_title}.")
        d["hashtags"] = _tags(d, lang)
        d["segments"] = [(d["hook"], _c(d["hook"]), "Accent")] + \
            [(p, f"{{\\c&H0080FF5C&\\fs84}}{k}.{{\\r}}\\N{_c(p)}", "Pop") for k, p in enumerate(d["points"], 1)] + \
            [(d["cta"], _c(d["cta"]), "Accent")]
        series = SERIES_LONG["extrait"][lang]
        suffix = f" | {series} n°{n}" if lang == "fr" else f" | {series} #{n}"
        d["series"] = f"{series} · n°{n}" if lang == "fr" else f"{series} · #{n}"
        d["title"] = d["title"][: 100 - len(suffix) - 8] + suffix + " #Shorts"
        full = (f"Full video: {link}" if lang == "en" else f"Vidéo complète : {link}") if link else d["cta"]
        base = "#productivité #IA #entrepreneur" if lang == "fr" else "#productivity #AI #entrepreneur"
        d["description"] = "\n\n".join([d["hook"], "\n".join(f"{k}. {p}" for k, p in enumerate(d["points"], 1)),
                                        full, base])
        if link:
            d["ig_caption"] = (d.get("ig_caption") or d["hook"]) + (
                "\n\nFull video on YouTube (link in bio)." if lang == "en" else "\n\nVidéo complète sur YouTube (lien dans la bio).")
        d["tags"] = content.bank.TAGS[lang]
        d["brief"] = ""
        d["format"], d["lang"] = "extrait", lang
        pack[lang] = d
    pack["source_note"] = " · ".join(f"{l} = {pack[l]['source']}" for l in ("en", "fr"))
    return pack, ""
