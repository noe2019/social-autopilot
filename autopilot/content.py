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


PROMPT_EN = """You write the script of a 35-45 second YouTube Short / Instagram Reel.
Channel: one concrete, ready-to-use AI workflow per day for professionals, freelancers and entrepreneurs.
Today's topic: {topic}.

Pick ONE real work situation and ONE real tool, then explain exactly how to do it in 3 steps.
Rules:
- Real tools only, and only features they really have today. No invented features, prices, numbers or statistics.
- Each step is a precise action: what to open, click or type. When the step uses a chat AI, give the exact instruction to type, in quotes, under 15 words.
- No generic advice ("use AI to save time", "be more organised"). A viewer must be able to repeat it right after watching.
- The hook (under 14 words) shows the end result first, as if the viewer were looking at it (e.g. "Your follow-up email is written before you leave the meeting."), or names a very specific work pain. No clichés like "stop wasting time", no invented numbers.
- The result describes the concrete outcome, without percentages or invented time savings.
- Tone: direct, confident, friendly, second person. No emojis except in ig_caption.
- Do NOT reuse a tool + situation already published recently: {avoid}

Return JSON only:
{{"title": "max 60 characters, no hashtag: the concrete benefit, with the tool name",
  "hook": "max 14 words",
  "tool": "main tool name",
  "tool_url": "official https homepage of the tool",
  "steps": [{{"label": "max 5 words, shown on screen", "say": "max 28 words, spoken"}}, {{...}}, {{...}}],
  "result": "max 18 words",
  "cta": "max 14 words: the exact prompt is in the description, and follow for one method a day",
  "ig_caption": "3-5 short lines for Instagram summarising the 3 steps, ends with a question, emojis allowed, no hashtags",
  "hashtags": ["#...", "#...", "#...", "#..."]}}"""

PROMPT_FR = """Tu écris le script d'un Short YouTube / Reel Instagram de 35 à 45 secondes.
Chaîne : une méthode IA concrète et prête à l'emploi chaque jour, pour les professionnels, les indépendants et les entrepreneurs.
Sujet du jour : {topic}.

Choisis UNE situation de travail réelle et UN outil réel, puis explique exactement comment faire en 3 étapes.
Règles :
- Uniquement des outils réels et des fonctions qui existent vraiment aujourd'hui. Aucune fonction, aucun prix, aucun chiffre ni statistique inventés.
- Chaque étape est une action précise : quoi ouvrir, sur quoi cliquer, quoi taper. Quand l'étape utilise une IA conversationnelle, donne la consigne exacte à taper, entre guillemets « », en moins de 15 mots, en français.
- Pas de conseil générique (« utilise l'IA pour gagner du temps », « organise-toi mieux »). Le spectateur doit pouvoir refaire la méthode juste après la vidéo.
- L'accroche (moins de 14 mots) montre d'abord le résultat final, comme si le spectateur l'avait sous les yeux (ex. « Ton courriel de suivi est écrit avant même la fin de la réunion. »), ou nomme une difficulté de travail très précise. Pas de clichés, aucun chiffre inventé.
- Le résultat décrit le bénéfice concret, sans pourcentage ni gain de temps inventé.
- Ton : direct, assuré, chaleureux, tutoiement. Pas d'émoji sauf dans ig_caption.
- TOUT le texte est en français correct et naturel. Aucun mot ni aucune phrase en anglais, sauf le nom propre de l'outil. Écris « courriel », « réunion », « consigne », « tableur », « méthode », jamais « email », « meeting », « prompt », « workflow », « tips ».
- Ne reprends pas un outil + une situation déjà publiés récemment : {avoid}

Réponds uniquement en JSON :
{{"title": "60 caractères max, sans hashtag : le bénéfice concret, avec le nom de l'outil",
  "hook": "14 mots max",
  "tool": "nom de l'outil principal",
  "steps": [{{"label": "5 mots max, affiché à l'écran", "say": "28 mots max, lu par la voix"}}, {{...}}, {{...}}],
  "result": "18 mots max",
  "cta": "14 mots max : la consigne exacte est dans la description, et invite à s'abonner pour une méthode par jour",
  "ig_caption": "3 à 5 lignes courtes pour Instagram qui résument les 3 étapes, finit par une question, émojis permis, sans hashtags",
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


def _gemini_generate(theme, lang, history, model):
    topic = THEMES.get(theme, (theme, theme))[0 if lang == "en" else 1]
    prompt = (PROMPT_EN if lang == "en" else PROMPT_FR).format(topic=topic, avoid=_avoid_list(history))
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
        "cta": _clean(d.get("cta"), 120),
        "ig_caption": str(d.get("ig_caption") or "").strip()[:1500],
        "hashtags": [re.sub(r"\s+", "", t) for t in tags],
    }
    for k in ("title", "hook", "tool", "result", "cta"):
        if not out[k]:
            raise ValueError(f"champ manquant : {k}")
    if lang == "fr":
        texts = [out["title"], out["hook"], out["result"], out["cta"], out["ig_caption"]] + \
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


def _from_gemini(theme, lang, history, models):
    d, note, model = try_models(lambda m: _validate(_gemini_generate(theme, lang, history, m), lang))
    if d is not None:
        d["source"] = f"gemini:{model}"
    return d, note


# --------------------------------------------------------------------------- #
#  Point d'entrée
# --------------------------------------------------------------------------- #
def _finalize(d, theme, lang):
    d["title"] = f"{d['title']} #Shorts"[:100]
    steps_txt = "\n".join(f"{s['n']}. {s['label']} : {s['say']}" for s in d["steps"])
    tool_line = f"Tool: {d['tool']}" if lang == "en" else f"Outil : {d['tool']}"
    base = "#Shorts #productivity #AItools #entrepreneur" if lang == "en" \
        else "#Shorts #productivité #IA #entrepreneur"
    d["description"] = f"{d['hook']}\n\n{tool_line}\n{steps_txt}\n\n{d['result']}\n\n{d['cta']}\n\n{base}"
    if not d.get("ig_caption"):
        d["ig_caption"] = "\n".join([d["hook"], ""] +
                                    [f"{s['n']}️⃣ {s['label']}" for s in d["steps"]] +
                                    ["", d["result"]])
    d["tags"] = bank.TAGS[lang]
    d["theme"], d["lang"] = theme, lang
    return d


def make_content(theme, history, seed=None):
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
        d, err = (_from_gemini(theme, lang, history, models) if models else (None, note))
        if d is None:
            print(f"   → [{lang}] repli sur la banque hors-ligne")
            d = bank.build(theme, lang, seed)
            d["source"] = f"bank (Gemini non utilisé : {err or note})"
        pack[lang] = _finalize(d, theme, lang)
        sources.append(f"{lang} = {d['source']}")
    pack["source"] = " · ".join(sources)
    return pack


def segments_for(d, lang):
    """Découpe le script en segments : (texte lu, texte affiché, style)."""
    def c(x):
        return str(x).replace("{", "(").replace("}", ")")

    step_word = "Step" if lang == "en" else "Étape"
    tool_say = f"The tool: {d['tool']}." if lang == "en" else f"L'outil : {d['tool']}."
    segs = [(d["hook"], c(d["hook"]), "Accent"),
            (tool_say, c(d["tool"]), "Tool")]
    for s in d["steps"]:
        shown = f"{{\\c&H0080FF5C&\\fs92}}{s['n']}. {c(s['label'])}{{\\r}}\\N{{\\fs26}}\\h{{\\r}}\\N{c(s['say'])}"
        segs.append((f"{step_word} {s['n']}. {s['say']}", shown, "Pop"))
    segs.append((d["result"], c(d["result"]), "Accent"))
    segs.append((d["cta"], c(d["cta"]), "Accent"))
    return segs
