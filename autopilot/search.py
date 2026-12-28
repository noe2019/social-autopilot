# -*- coding: utf-8 -*-
"""
Sujets tirés des recherches réelles
===================================
Chaque Short « méthode » répond à une phrase que des gens tapent vraiment dans
YouTube : on interroge les suggestions de recherche (la liste qui s'affiche sous
la barre de recherche), à partir de débuts de phrases propres à chaque thème.

- Les mots exacts de la recherche vont dans le titre, l'accroche et les mots-clés.
- Une recherche déjà traitée n'est pas reprise.
- Si le service ne répond pas, la vidéo est faite sans recherche imposée.
"""
import random
import re

import requests

SUGGEST = "https://suggestqueries.google.com/complete/search"

# Débuts de recherche par thème (fr, en) : ce qu'un pro tape quand il cherche une solution
SEEDS = {
    "email": (["chatgpt pour répondre", "rédiger un courriel avec", "ia pour gérer ses courriels",
               "comment répondre à un client"],
              ["chatgpt to write emails", "how to reply to emails with ai", "ai email assistant for",
               "how to write a follow up email"]),
    "meetings": (["résumer une réunion avec", "compte rendu de réunion ia", "prendre des notes de réunion",
                  "transcrire une réunion teams"],
                 ["how to summarize a meeting with", "ai meeting notes", "meeting minutes with chatgpt",
                  "transcribe teams meeting"]),
    "writing": (["chatgpt pour écrire", "rédiger une proposition commerciale", "écrire un post linkedin avec",
                 "corriger un texte avec"],
                ["chatgpt to write a proposal", "write a linkedin post with ai", "ai to rewrite",
                 "how to write a business plan with"]),
    "research": (["faire une veille avec", "perplexity pour", "résumer un pdf avec", "analyser un document avec"],
                 ["how to research with ai", "perplexity for", "summarize a pdf with", "ai to analyze documents"]),
    "planning": (["planifier sa semaine avec", "organiser ses tâches avec", "chatgpt pour organiser",
                  "faire un planning avec"],
                 ["plan your week with ai", "organize tasks with chatgpt", "ai to schedule", "chatgpt to plan"]),
    "sales": (["trouver des clients avec", "prospecter avec", "chatgpt pour vendre", "relancer un client"],
              ["find clients with ai", "cold email with chatgpt", "ai for sales", "how to follow up with a client"]),
    "automation": (["automatiser avec", "zapier pour", "automatiser une tâche répétitive", "make automatisation"],
                   ["automate with ai", "zapier automation for", "automate repetitive tasks", "n8n workflow for"]),
    "data": (["chatgpt excel formule", "analyser un tableur avec", "faire un tableau croisé avec",
              "ia pour excel"],
             ["chatgpt excel formula", "analyze spreadsheet with ai", "ai for excel", "google sheets ai"]),
}

BAD = re.compile(r"\b(gratuit illimité|crack|hack(er)? un compte|porn|xxx|apk|mod|bypass|détecteur|"
                 r"plagiat|devoir|homework|essay)\b", re.I)


def suggestions(q, lang):
    """Suggestions de recherche YouTube pour un début de phrase (liste vide si indisponible)."""
    try:
        r = requests.get(SUGGEST, timeout=10, params={
            "client": "firefox", "ds": "yt", "hl": lang, "gl": "CA" if lang == "fr" else "US", "q": q},
            headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        data = r.json()
        return [s for s in (data[1] if len(data) > 1 else []) if isinstance(s, str)]
    except Exception as e:
        print(f"   ⚠ Recherches [{lang}] « {q} » : {str(e)[:80]}")
        return []


def _used(history):
    out = set()
    for h in history:
        for v in (h.get("queries") or {}).values():
            out.add(v.lower())
    return out


def pick_query(theme, lang, history, rnd=None):
    rnd = rnd or random.Random()
    seeds = list(SEEDS.get(theme, SEEDS["email"])[0 if lang == "fr" else 1])
    rnd.shuffle(seeds)
    used = _used(history)
    cands = []
    for seed in seeds[:3]:
        for rank, s in enumerate(suggestions(seed, lang)):
            s = s.strip()
            words = s.split()
            if len(words) < 3 or len(s) > 70 or s.lower() in used or BAD.search(s):
                continue
            score = 10 - rank + (3 if re.match(r"^(comment|how to|how do)\b", s, re.I) else 0)
            cands.append((score, s))
    if not cands:
        return ""
    cands.sort(reverse=True)
    top = cands[:5]
    return rnd.choice(top)[1]


def pick_queries(theme, history):
    """{"en": "...", "fr": "..."} : une recherche réelle par langue (chaînes vides si indisponible)."""
    rnd = random.Random()
    q = {lang: pick_query(theme, lang, history, rnd) for lang in ("en", "fr")}
    for lang, v in q.items():
        if v:
            print(f"   Recherche réelle [{lang}] : « {v} »")
    return q


VERSUS_SEEDS = {"fr": ["meilleur outil ia pour", "quelle ia pour", "meilleure ia pour", "quel outil ia pour"],
                "en": ["best ai tool for", "which ai is best for", "best ai for", "ai tool for"]}
THEME_WORDS = {
    "email": ("courriels", "emails"), "meetings": ("réunions", "meetings"), "writing": ("rédiger", "writing"),
    "research": ("recherche", "research"), "planning": ("organiser", "planning"), "sales": ("prospection", "sales"),
    "automation": ("automatiser", "automation"), "data": ("excel", "excel"),
}


def pick_versus_queries(theme, history):
    """Recherches réelles du type « meilleur outil ia pour … » (une par langue)."""
    rnd = random.Random()
    used = _used(history)
    out = {}
    for lang in ("fr", "en"):
        word = THEME_WORDS.get(theme, ("", ""))[0 if lang == "fr" else 1]
        cands = []
        task = re.compile(r"\b(pour|for)\s+\w+", re.I)          # la recherche doit nommer une tâche
        stem = word[:5].lower()
        for seed in VERSUS_SEEDS[lang][:3]:
            for rank, s in enumerate(suggestions(f"{seed} {word}".strip(), lang)):
                if (len(s.split()) >= 4 and len(s) <= 70 and s.lower() not in used and not BAD.search(s)
                        and task.search(s) and not re.search(r"(étud|study|studi|student|school|école|homework|devoir|exam)", s, re.I)):
                    cands.append((10 - rank + (5 if stem and stem in s.lower() else 0), s))
        if cands:
            cands.sort(reverse=True)
            out[lang] = rnd.choice(cands[:5])[1]
            print(f"   Recherche réelle [{lang}] : « {out[lang]} »")
        else:
            out[lang] = ""
    return out
