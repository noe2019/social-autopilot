# -*- coding: utf-8 -*-
"""
Génération du contenu du jour (texte)
=====================================
Format : UN cas concret par vidéo, pour professionnels et entrepreneurs.
  accroche (le problème) → l'outil → 3 étapes précises → le résultat → appel à l'action

1. Gemini (palier gratuit) rédige chaque langue SÉPARÉMENT, directement dans
   cette langue (pas de traduction), en évitant ce qui a déjà été publié.
   Le français est contrôlé : un texte mélangé d'anglais est refusé et réécrit.
2. Si l'IA est absente ou échoue, repli sur la banque hors-ligne (bank.py).

Sortie : {"theme", "source", "en": {...}, "fr": {...}}
Chaque langue : title, hook, tool, steps[{n, label, say}], result, cta,
                ig_caption, hashtags, description, tags, source
"""
import json
import random
import re
import os
import time

import requests

from . import config
from . import bank

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"

THEMES = {
    "email": ("managing email and client replies", "gérer ses courriels et ses réponses clients"),
    "meetings": ("meetings: preparing, note-taking and follow-up", "les réunions : préparation, notes et suivi"),
    "writing": ("business writing: proposals, posts, reports", "la rédaction pro : offres, posts, rapports"),
    "research": ("market watch and research", "la veille et la recherche d'informations"),
    "planning": ("planning the week and prioritising", "planifier sa semaine et prioriser"),
    "sales": ("prospecting and sales follow-up", "la prospection et le suivi commercial"),
    "automation": ("automating repetitive admin tasks", "automatiser les tâches administratives répétitives"),
    "data": ("spreadsheets, numbers and reporting", "les tableurs, les chiffres et le reporting"),
}


# --------------------------------------------------------------------------- #
#  Gemini
# --------------------------------------------------------------------------- #
def _version_key(name):
    nums = [int(n) for n in re.findall(r"\d+", name)[:3]]
    return nums + [0] * (3 - len(nums))


def pick_gemini_model():
    """Modèle principal (utilisé par tools/check_setup.py)."""
    return pick_gemini_models()[0]


def pick_gemini_models():
    """Modèles « flash » stables, du plus récent au plus ancien
    (les noms changent souvent ; GEMINI_MODEL permet d'imposer le premier)."""
    if config.GEMINI_MODEL:
        return [config.GEMINI_MODEL]
    r = requests.get(f"{GEMINI_BASE}/models", params={"pageSize": 200},
                     headers={"x-goog-api-key": config.GEMINI_API_KEY}, timeout=30)
    if r.status_code >= 400:
        try:
            msg = r.json().get("error", {}).get("message", r.text)
        except Exception:
            msg = r.text
        raise RuntimeError(f"liste des modèles {r.status_code} : {msg[:200]}")
    models = []
    for m in r.json().get("models", []):
        name = m.get("name", "").replace("models/", "")
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if "flash" not in name or any(x in name for x in (
                "image", "tts", "audio", "live", "embedding", "exp", "thinking", "8b")):
            continue
        models.append(name)
    if not models:
        raise RuntimeError("Aucun modèle Gemini « flash » disponible pour cette clé.")
    stable = [m for m in models if "preview" not in m] or models
    stable.sort(key=lambda n: _version_key(n), reverse=True)
    full = [m for m in stable if "lite" not in m][:2]
    lite = [m for m in stable if "lite" in m][:2]
    # les modèles « lite » ont leurs propres quotas et sont moins demandés : bon secours
    order = []
    for a, b in zip(full + [None] * 2, lite + [None] * 2):
        order += [x for x in (a, b) if x]
    return order[:4] or stable[:3]


PROMPT_EN = """You write the script of a 45-60 second YouTube Short / Instagram Reel.
Channel: one concrete, ready-to-use AI method per day for professionals, freelancers and entrepreneurs.
Today's topic: {topic}.
{query_rule}
The viewer must be able to REPEAT the method right after watching, step by step, and get the same result.
Pick ONE real work situation and ONE real tool, then explain exactly how to do it in 3 steps.
Rules:
- Real tools only, and only features they really have today. No invented features, prices, numbers or statistics.
- "situation": who and when, concrete (e.g. "Monday morning, 40 unread client emails and a 9am call.").
- "needs": what the viewer needs before starting (tool, free plan or not if you are sure, the file or data to have ready).
- Each step is a precise action: what to open, what to paste, what to type. One step gives the exact prompt to type, in double quotes, 12-25 words, ready to copy: it names the role, the task, the input and the output format.
- "prompt": that exact prompt again, word for word.
- "example": a short realistic sample of what the tool returns with that prompt (max 20 words), so the viewer sees the result.
- "pitfall": the one mistake that ruins the result, and how to avoid it.
- No generic advice ("use AI to save time"). The hook (under 14 words) shows the end result first, as if the viewer were looking at it. No clichés, no invented numbers.
- Tone: direct, confident, friendly, second person. No emojis except in ig_caption.
- Do NOT reuse a tool + situation already published recently: {avoid}

Return JSON only:
{{"title": "max 60 characters, no hashtag: {title_rule}",
  "hook": "max 14 words",
  "situation": "max 14 words",
  "tool": "main tool name",
  "tool_url": "official https homepage of the tool",
  "needs": "max 14 words",
  "steps": [{{"label": "max 5 words, shown on screen", "say": "max 22 words, spoken"}}, {{...}}, {{...}}],
  "prompt": "12-25 words, the exact prompt to copy",
  "example": "max 20 words, sample output",
  "pitfall": "max 12 words",
  "result": "max 18 words",
  "cta": "max 14 words: the written steps and the prompt are in the description; follow for one method a day",
  "loop": "max 8 words: an unfinished last sentence that flows straight back into the hook when the Short replays",
  "ig_caption": "3-5 short lines summarising the 3 steps, ends with a question, emojis allowed, no hashtags",
  "hashtags": ["#...", "#...", "#...", "#..."]}}"""

PROMPT_FR = """Tu écris le script d'un Short YouTube / Reel Instagram de 45 à 60 secondes.
Chaîne : une méthode IA concrète et prête à l'emploi chaque jour, pour les professionnels, les indépendants et les entrepreneurs.
Sujet du jour : {topic}.
{query_rule}
Le spectateur doit pouvoir REFAIRE la méthode juste après la vidéo, étape par étape, et obtenir le même résultat.
Choisis UNE situation de travail réelle et UN outil réel, puis explique exactement comment faire en 3 étapes.
Règles :
- Uniquement des outils réels et des fonctions qui existent vraiment aujourd'hui. Aucune fonction, aucun prix, aucun chiffre ni statistique inventés.
- « situation » : qui et quand, concret (ex. « Lundi matin, 40 courriels clients non lus et un appel à 9 h. »).
- « needs » : ce qu'il faut avant de commencer (l'outil, version gratuite ou non si tu en es sûr, le fichier ou les données à avoir sous la main).
- Chaque étape est une action précise : quoi ouvrir, quoi coller, quoi taper. Une étape donne la consigne exacte à taper, entre guillemets « », de 12 à 25 mots, prête à copier : elle précise le rôle, la tâche, ce qu'on fournit et la forme du résultat.
- « prompt » : cette consigne exacte, mot pour mot.
- « example » : un court extrait réaliste de ce que l'outil répond avec cette consigne (20 mots max), pour que le spectateur voie le résultat.
- « pitfall » : l'erreur qui gâche le résultat, et comment l'éviter.
- Pas de conseil générique. L'accroche (moins de 14 mots) montre d'abord le résultat final, comme si le spectateur l'avait sous les yeux. Pas de clichés, aucun chiffre inventé.
- Ton : direct, assuré, chaleureux, tutoiement. Pas d'émoji sauf dans ig_caption.
- TOUT le texte est en français correct et naturel. Aucun mot ni aucune phrase en anglais, sauf le nom propre de l'outil. Écris « courriel », « réunion », « consigne », « tableur », « méthode », jamais « email », « meeting », « prompt », « workflow », « tips ».
- Ne reprends pas un outil + une situation déjà publiés récemment : {avoid}

Réponds uniquement en JSON :
{{"title": "60 caractères max, sans hashtag : {title_rule}",
  "hook": "14 mots max",
  "situation": "14 mots max",
  "tool": "nom de l'outil principal",
  "tool_url": "adresse https officielle de l'outil",
  "needs": "14 mots max",
  "steps": [{{"label": "5 mots max, affiché à l'écran", "say": "22 mots max, lu par la voix"}}, {{...}}, {{...}}],
  "prompt": "12 à 25 mots, la consigne exacte à copier",
  "example": "20 mots max, extrait de réponse",
  "pitfall": "12 mots max",
  "result": "18 mots max",
  "cta": "14 mots max : les étapes écrites et la consigne sont dans la description ; invite à s'abonner pour une méthode par jour",
  "loop": "8 mots max : une dernière phrase inachevée qui s'enchaîne directement avec l'accroche quand le Short recommence",
  "ig_caption": "3 à 5 lignes courtes qui résument les 3 étapes, finit par une question, émojis permis, sans hashtags",
  "hashtags": ["#...", "#...", "#...", "#..."]}}"""

# Mots anglais qui ne doivent jamais apparaître dans le texte français
EN_WORDS = {"the", "and", "your", "you", "with", "this", "that", "for", "from", "then",
            "click", "meeting", "meetings", "workflow", "workflows", "prompt", "prompts",
            "email", "emails", "tips", "hack", "hacks", "boost", "team", "check", "follow",
            "save", "now", "just", "time", "how"}


class Exhausted(Exception):
    """Quota gratuit du jour épuisé pour ce modèle : inutile de réessayer aujourd'hui."""


class Busy(Exception):
    """Modèle saturé ou quota momentané (429 / 500 / 503) : réessayer."""


def _avoid_list(history):
    seen = []
    for h in history[-30:]:
        for lang in ("en", "fr"):
            tool = (h.get("tool") or {}).get(lang) if isinstance(h.get("tool"), dict) else None
            title = (h.get("titles") or {}).get(lang)
            if tool or title:
                seen.append(f"{tool or '?'} — {title or ''}")
    return "; ".join(seen[-40:]) or "(none)"


def _gemini_generate(theme, lang, history, model, query=""):
    topic = THEMES.get(theme, (theme, theme))[0 if lang == "en" else 1]
    if query:
        qr = (f'The video must directly answer this real search typed on YouTube: "{query}". '
              "Use those exact words, naturally, in the title and the hook." if lang == "en" else
              f"La vidéo doit répondre directement à cette recherche réelle tapée sur YouTube : « {query} ». "
              "Reprends ces mots exacts, naturellement, dans le titre et l'accroche.")
        tr = ("starts with the words of the search, then the benefit" if lang == "en" else
              "commence par les mots de la recherche, puis le bénéfice")
    else:
        qr = ""
        tr = "the concrete benefit, with the tool name" if lang == "en" else "le bénéfice concret, avec le nom de l'outil"
    prompt = (PROMPT_EN if lang == "en" else PROMPT_FR).format(topic=topic, avoid=_avoid_list(history),
                                                               query_rule=qr, title_rule=tr)
    print(f"   IA [{lang}] : Gemini ({model})")
    return gemini_call(prompt, model)


def gemini_call(prompt, model, temperature=0.8):
    """Un appel Gemini qui renvoie du JSON décodé (Busy si saturé)."""
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": temperature},
    }
    r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent",
                      headers={"x-goog-api-key": config.GEMINI_API_KEY,
                               "Content-Type": "application/json"},
                      json=body, timeout=(10, 120))
    if r.status_code == 429 and "quota" in r.text.lower():
        raise Exhausted(f"Gemini 429 : quota du jour atteint pour {model}")
    if r.status_code in (429, 500, 503):
        try:
            msg = r.json().get("error", {}).get("message", "")
        except Exception:
            msg = r.text
        raise Busy(f"Gemini {r.status_code} : {msg[:160]}")
    if r.status_code >= 400:
        raise RuntimeError(f"Gemini {r.status_code}: {r.text[:300]}")
    parts = r.json()["candidates"][0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    text = re.sub(r"^```(?:json)?|```$", "", text.strip()).strip()
    return json.loads(text)


def _clean(s, maxlen):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s[:maxlen].rstrip()


def english_words(text, tool="", names=()):
    """Mots anglais trouvés dans un texte censé être en français
    (les noms propres d'outils et de produits sont ignorés)."""
    t = text.lower()
    for n in sorted([tool, *names], key=len, reverse=True):
        if n:
            t = t.replace(n.lower(), " ")
    for name in re.split(r"[\s/,]+", tool.lower()):
        if name:
            t = t.replace(name, " ")
    words = set(re.findall(r"[a-zà-ÿ']+", t))
    return sorted(words & EN_WORDS)


def _validate(d, lang):
    steps = d.get("steps") or []
    if len(steps) < 3:
        raise ValueError("moins de 3 étapes")
    steps = [{"n": i + 1, "label": _clean(s.get("label"), 45), "say": _clean(s.get("say"), 220)}
             for i, s in enumerate(steps[:3])]
    if not all(s["label"] and s["say"] for s in steps):
        raise ValueError("étape incomplète")
    tags = [t if t.startswith("#") else f"#{t}" for t in (d.get("hashtags") or [])][:5]
    out = {
        "title": _clean(d.get("title"), 70),
        "hook": _clean(d.get("hook"), 140),
        "tool": _clean(d.get("tool"), 40),
        "tool_url": _clean(d.get("tool_url"), 200),
        "steps": steps,
        "result": _clean(d.get("result"), 160),
        "situation": _clean(d.get("situation"), 130),
        "needs": _clean(d.get("needs"), 130),
        "prompt": _clean(d.get("prompt"), 300).strip("«»\"“” "),
        "example": _clean(d.get("example"), 180),
        "pitfall": _clean(d.get("pitfall"), 110),
        "loop": _clean(d.get("loop"), 80),
        "cta": _clean(d.get("cta"), 120),
        "ig_caption": str(d.get("ig_caption") or "").strip()[:1500],
        "hashtags": [re.sub(r"\s+", "", t) for t in tags],
    }
    for k in ("title", "hook", "tool", "result", "cta", "prompt", "situation"):
        if not out[k]:
            raise ValueError(f"champ manquant : {k}")
    if len(out["prompt"].split()) < 8:
        raise ValueError("consigne trop courte pour être refaite")
    if lang == "fr":
        texts = [out["title"], out["hook"], out["result"], out["cta"], out["ig_caption"], out["situation"],
                 out["needs"], out["prompt"], out["example"], out["pitfall"], out["loop"]] + \
                [s["label"] + " " + s["say"] for s in steps]
        bad = english_words(" ".join(texts), out["tool"])
        if bad:
            raise ValueError(f"texte français mélangé d'anglais : {', '.join(bad)}")
    return out


def _mask(e):
    note = str(e)
    if config.GEMINI_API_KEY:
        note = note.replace(config.GEMINI_API_KEY, "***")
    return re.sub(r"AIza[0-9A-Za-z_-]+", "***", note)[:240]


_MODELS_CACHE = []


def gemini_models():
    if not _MODELS_CACHE:
        _MODELS_CACHE.extend(pick_gemini_models())
    return list(_MODELS_CACHE)


# État partagé pendant un lancement : modèles épuisés ou lents, et budget d'appels.
_DEAD = set()          # quota du jour épuisé → on ne le rappelle plus
_SLOW = {}             # modèle → nombre d'échecs (saturé / délai dépassé)
_BUDGET = {"calls": int(os.getenv("GEMINI_MAX_CALLS", "16"))}


def _ordered(models):
    """Modèles encore utilisables, les plus fiables d'abord pendant ce lancement."""
    alive = [m for m in models if m not in _DEAD]
    return sorted(alive, key=lambda m: (_SLOW.get(m, 0) >= 2, models.index(m)))


def try_models(call):
    """Essaie call(modèle) sur les modèles disponibles, sans gaspiller le quota gratuit :
    - quota du jour épuisé → modèle abandonné pour tout le lancement ;
    - saturé ou trop lent → un seul nouvel essai court, puis modèle suivant ;
    - réponse invalide → un nouvel essai, puis modèle suivant ;
    - au plus GEMINI_MAX_CALLS appels par lancement (16 par défaut).
    Renvoie (résultat, '', modèle) ou (None, raison, None)."""
    try:
        models = gemini_models()
    except Exception as e:
        return None, _mask(e), None
    note = ""
    for model in _ordered(models):
        for attempt in (1, 2):
            if _BUDGET["calls"] <= 0:
                return None, (note + " ; " if note else "") + "budget d'appels Gemini atteint pour ce lancement", None
            _BUDGET["calls"] -= 1
            try:
                return call(model), "", model
            except Exhausted as e:
                note = _mask(e)
                _DEAD.add(model)
                print(f"   ⚠ {note} → modèle suivant")
                break
            except (Busy, requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                note = _mask(e)
                _SLOW[model] = _SLOW.get(model, 0) + 1
                print(f"   ⚠ {model} saturé ou lent (essai {attempt}/2) : {note[:140]}")
                if attempt == 1 and _SLOW[model] < 2:
                    time.sleep(8)
                else:
                    break
            except Exception as e:
                note = _mask(e)
                print(f"   ⚠ {model} : réponse inutilisable (essai {attempt}/2) : {note[:140]}")
        print(f"   → {model} laissé de côté")
    return None, note or "aucun modèle Gemini disponible", None


def ask_json(prompt, validate, temperature=0.8):
    """Demande un JSON à Gemini et le valide ; modèles de secours si saturé.
    Renvoie (données validées, '') ou (None, raison de l'échec)."""
    if not config.GEMINI_API_KEY:
        return None, "pas de secret GEMINI_API_KEY"
    d, note, model = try_models(lambda m: validate(gemini_call(prompt, m, temperature)))
    if d is not None and isinstance(d, dict):
        d["source"] = f"gemini:{model}"
    return d, note


def _from_gemini(theme, lang, history, models, query=""):
    d, note, model = try_models(lambda m: _validate(_gemini_generate(theme, lang, history, m, query), lang))
    if d is not None:
        d["query"] = query
    if d is not None:
        d["source"] = f"gemini:{model}"
    return d, note


# --------------------------------------------------------------------------- #
#  Point d'entrée
# --------------------------------------------------------------------------- #
def tutorial(d, lang, compact=False):
    """Mode d'emploi écrit, pour refaire la méthode sans revoir la vidéo."""
    en = lang == "en"
    L = []
    if d.get("situation"):
        L.append(("🎯 Situation: " if en else "🎯 Situation : ") + d["situation"])
    if d.get("needs"):
        L.append(("🧰 You need: " if en else "🧰 Il te faut : ") + d["needs"])
    elif d.get("tool"):
        L.append(("🧰 Tool: " if en else "🧰 Outil : ") + d["tool"])
    L.append("")
    for s in d["steps"]:
        L.append(f"{s['n']}. {s['label']}" + ("" if compact else f" — {s['say']}"))
    if d.get("prompt"):
        L += ["", ("📋 Prompt to copy:" if en else "📋 Consigne à copier :"),
              (f"“{d['prompt']}”" if en else f"« {d['prompt']} »")]
    if d.get("example") and not compact:
        L += ["", ("✅ Example of the result: " if en else "✅ Exemple de résultat : ") + d["example"]]
    if d.get("pitfall"):
        L += ["", ("⚠️ Avoid: " if en else "⚠️ À éviter : ") + d["pitfall"]]
    return "\n".join(L).strip()


def _finalize(d, theme, lang):
    d["title"] = f"{d['title']} #Shorts"[:100]
    base = "#Shorts #productivity #AItools #entrepreneur" if lang == "en" \
        else "#Shorts #productivité #IA #entrepreneur"
    d["description"] = f"{d['hook']}\n\n{tutorial(d, lang)}\n\n{d['result']}\n\n{d['cta']}\n\n{base}"
    last = (d.get("ig_caption") or "").strip().splitlines()[-1:]
    q = last[0] if last and last[0].rstrip().endswith("?") else ""
    d["ig_caption"] = "\n".join([d["hook"], "", tutorial(d, lang, compact=True)] + (["", q] if q else []))[:1900]
    d["tags"] = bank.TAGS[lang] + ([d["query"]] if d.get("query") else [])
    d["theme"], d["lang"] = theme, lang
    return d


def make_content(theme, history, seed=None, queries=None):
    """queries : {"en": "recherche réelle", "fr": "..."} (facultatif) — sujet tiré des recherches YouTube."""
    queries = queries or {}
    seed = seed if seed is not None else random.randint(0, 10**9)
    models, note = [], "pas de secret GEMINI_API_KEY"
    if config.GEMINI_API_KEY:
        try:
            models = gemini_models()
        except Exception as e:
            note = _mask(e)
            print(f"   ⚠ Gemini : {note}")
    pack = {"theme": theme}
    sources = []
    for lang in ("en", "fr"):
        d, err = (_from_gemini(theme, lang, history, models, queries.get(lang, "")) if models else (None, note))
        if d is None:
            print(f"   → [{lang}] repli sur la banque hors-ligne")
            d = bank.build(theme, lang, seed)
            d["source"] = f"bank (Gemini non utilisé : {err or note})"
        pack[lang] = _finalize(d, theme, lang)
        sources.append(f"{lang} = {d['source']}")
    pack["source"] = " · ".join(sources)
    return pack


def segments_for(d, lang):
    """Découpe le script en segments : (texte lu, texte affiché, style).
    Ordre : accroche → situation → outil (+ ce qu'il faut) → 3 étapes (consigne à copier)
    → exemple de résultat → piège à éviter → récapitulatif des 3 étapes (à refaire)."""
    def c(x):
        return str(x).replace("{", "(").replace("}", ")")

    def labelled(label, body):
        return f"{{\\c&H0080FF5C&\\fs80}}{c(label)}{{\\r}}\\N{body}"

    en = lang == "en"
    step_word = "Step" if en else "Étape"
    segs = [(d["hook"], c(d["hook"]), "Accent")]
    if d.get("situation"):
        segs.append((d["situation"], labelled("The situation" if en else "La situation", c(d["situation"])), "Pop"))
    if d.get("needs"):
        need_say = f"You need {d['needs'].rstrip('.')}." if en else f"Il te faut : {d['needs'].rstrip('.')}."
        segs.append((need_say, labelled(d["tool"], c(d["needs"])), "Tool"))
    else:
        segs.append((f"The tool: {d['tool']}." if en else f"L'outil : {d['tool']}.", c(d["tool"]), "Tool"))
    has_quote = any(re.search(r"[«“\"]", s["say"]) for s in d["steps"])
    for s in d["steps"]:
        shown = f"{{\\c&H0080FF5C&\\fs92}}{s['n']}. {c(s['label'])}{{\\r}}\\N{{\\fs26}}\\h{{\\r}}\\N{c(s['say'])}"
        say = s["say"]
        if d.get("prompt") and not has_quote and s["n"] == 2:   # la consigne doit être lue et affichée
            say = f"{say} " + (f"Type: “{d['prompt']}”" if en else f"Tape : « {d['prompt']} »")
        segs.append((f"{step_word} {s['n']}. {say}", shown, "Pop"))
    if d.get("example"):
        segs.append((("Here is what you get: " if en else "Voici ce que tu obtiens : ") + d["example"],
                     labelled("Example of the result" if en else "Exemple de résultat", c(d["example"])), "Pop"))
    else:
        segs.append((d["result"], c(d["result"]), "Accent"))
    if d.get("pitfall"):
        segs.append((("One mistake to avoid: " if en else "L'erreur à éviter : ") + d["pitfall"],
                     labelled("Avoid" if en else "À éviter", c(d["pitfall"])), "Pop"))
    recap = "\\N".join(f"{s['n']}. {c(s['label'])}" for s in d["steps"])
    segs.append((d["cta"], labelled("Your 3 steps" if en else "Tes 3 étapes", recap), "Accent"))
    if d.get("loop"):      # fin en boucle : enchaîne avec l'accroche quand le Short recommence
        segs.append((d["loop"], c(d["loop"]), "Loop"))
    return segs
