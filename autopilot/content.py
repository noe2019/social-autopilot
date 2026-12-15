# -*- coding: utf-8 -*-
"""
Génération du contenu du jour (texte)
=====================================
1. Gemini (palier gratuit) écrit un nouveau script EN + FR avec les mêmes hacks,
   en évitant les outils/astuces déjà publiés récemment.
2. Si l'IA est absente ou échoue, repli sur la banque hors-ligne (bank.py).

Sortie : {"en": {...}, "fr": {...}, "theme": str, "source": "gemini"|"bank"}
Chaque langue : title, hook, hacks[{n, tool, tip}], cta, description, tags,
                ig_caption, hashtags
"""
import json
import random
import re
import time

import requests

from . import config
from . import bank

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"

THEME_LABELS = {
    "study": ("Study", "Réviser"), "writing": ("Writing", "Écrire"),
    "research": ("Research", "Recherche"), "organization": ("Organization", "Organisation"),
    "coding": ("Coding", "Code"), "jobsearch": ("Job Search", "Recherche d'emploi"),
    "focus": ("Focus", "Concentration"),
}

YT_TAGS = bank.TAGS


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
    # préfère « flash » à « flash-lite » à version égale (meilleure qualité, 2 appels/jour)
    stable.sort(key=lambda n: (_version_key(n), "lite" not in n), reverse=True)
    return stable[:3]


PROMPT = """You write scripts for a daily 25-35 second YouTube Short / Instagram Reel.
Channel niche: practical day-to-day productivity hacks using AI tools, for university students and freshers (first job).
Today's theme: {theme}.

Write exactly 3 hacks. Rules:
- Use only real, widely available tools and only features they really have (no invented features, prices or statistics).
- Each tip is concrete and actionable in under 20 words, starting with a verb.
- Do NOT reuse any of these recently published tool+tip combos: {avoid}
- Vary the tools: at most one of ChatGPT / Claude / Gemini in the same video.
- Tone: energetic, friendly, second person ("you" / "tu"). No emojis in hook, tips or cta.
- The French version uses the same 3 hacks, natural French (tutoiement), not a literal translation.

Return JSON only, with this exact shape:
{{
  "en": {{"title": "max 60 chars, no hashtag", "hook": "max 12 words",
          "hacks": [{{"tool": "...", "tip": "..."}}, {{"tool": "...", "tip": "..."}}, {{"tool": "...", "tip": "..."}}],
          "cta": "max 14 words, invites to follow and comment",
          "ig_caption": "2-4 short lines for Instagram, ends with a question, emojis allowed, no hashtags",
          "hashtags": ["#...", "#...", "#...", "#..."]}},
  "fr": {{ same keys, in French }}
}}"""


class Busy(Exception):
    """Modèle saturé ou quota momentané (429 / 500 / 503) : réessayer."""


def _gemini_generate(theme, history, model):
    recent = []
    for h in history[-21:]:
        for hk in h.get("hacks", []):
            recent.append(f"{hk.get('tool')}: {hk.get('tip')}")
    avoid = "; ".join(recent[-40:]) or "(none)"
    print(f"   IA : Gemini ({model})")
    body = {
        "contents": [{"role": "user", "parts": [{"text": PROMPT.format(theme=theme, avoid=avoid)}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9},
    }
    r = requests.post(f"{GEMINI_BASE}/models/{model}:generateContent",
                      headers={"x-goog-api-key": config.GEMINI_API_KEY,
                               "Content-Type": "application/json"},
                      json=body, timeout=90)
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
    return json.loads(text), model


def _clean(s, maxlen):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s[:maxlen].rstrip()


def _validate(raw):
    out = {}
    for lang in ("en", "fr"):
        d = raw.get(lang) or {}
        hacks = d.get("hacks") or []
        if len(hacks) < 3:
            raise ValueError(f"{lang}: moins de 3 hacks")
        hacks = [{"n": i + 1, "tool": _clean(h.get("tool"), 30), "tip": _clean(h.get("tip"), 160)}
                 for i, h in enumerate(hacks[:3])]
        if not all(h["tool"] and h["tip"] for h in hacks):
            raise ValueError(f"{lang}: hack incomplet")
        tags = [t if t.startswith("#") else f"#{t}" for t in (d.get("hashtags") or [])][:5]
        out[lang] = {
            "title": _clean(d.get("title"), 70),
            "hook": _clean(d.get("hook"), 120),
            "hacks": hacks,
            "cta": _clean(d.get("cta"), 140),
            "ig_caption": str(d.get("ig_caption") or "").strip()[:1500],
            "hashtags": [re.sub(r"\s+", "", t) for t in tags],
        }
        if not (out[lang]["title"] and out[lang]["hook"] and out[lang]["cta"]):
            raise ValueError(f"{lang}: champ manquant")
    return out


# --------------------------------------------------------------------------- #
#  Repli hors-ligne
# --------------------------------------------------------------------------- #
def _bank_generate(theme, seed):
    out = {}
    for lang in ("en", "fr"):
        s = bank.build_script(theme=theme, lang=lang, seed=seed)  # même graine = mêmes hacks EN/FR
        caption = "\n".join([s["hook"], ""] +
                            [f"{h['n']}. {h['tool']} : {h['tip']}" for h in s["hacks"]] +
                            ["", s["cta"]])
        tags = (["#productivité", "#étudiant", "#IA", "#astuces"] if lang == "fr"
                else ["#productivity", "#students", "#AItools", "#studytips"])
        out[lang] = {"title": s["title"].replace(" #Shorts", ""), "hook": s["hook"],
                     "hacks": s["hacks"], "cta": s["cta"], "ig_caption": caption,
                     "hashtags": tags}
    return out


# --------------------------------------------------------------------------- #
#  Point d'entrée
# --------------------------------------------------------------------------- #
def _finalize(per_lang, theme):
    for lang, d in per_lang.items():
        label = THEME_LABELS.get(theme, (theme, theme))[0 if lang == "en" else 1]
        title = d["title"] or (f"3 AI hacks for {label}" if lang == "en" else f"3 hacks IA : {label}")
        d["title"] = f"{title} #Shorts"[:100]
        lines = "\n".join(f"{h['n']}. {h['tool']} - {h['tip']}" for h in d["hacks"])
        base_tags = "#Shorts #productivity #AItools #students" if lang == "en" \
            else "#Shorts #productivité #IA #étudiants"
        d["description"] = f"{d['hook']}\n\n{lines}\n\n{d['cta']}\n\n{base_tags}"
        d["tags"] = YT_TAGS
        d["theme"], d["lang"] = theme, lang
    return per_lang


def _mask(e):
    note = str(e)
    if config.GEMINI_API_KEY:
        note = note.replace(config.GEMINI_API_KEY, "***")
    return re.sub(r"AIza[0-9A-Za-z_-]+", "***", note)[:240]


def make_content(theme, history, seed=None):
    seed = seed if seed is not None else random.randint(0, 10**9)
    note = "pas de secret GEMINI_API_KEY"
    if config.GEMINI_API_KEY:
        try:
            models = pick_gemini_models()
        except Exception as e:
            models = []
            note = _mask(e)
            print(f"   ⚠ Gemini : {note}")
        for model in models:
            for attempt in range(1, 4):
                try:
                    raw, _ = _gemini_generate(theme, history, model)
                    per_lang = _validate(raw)
                    return {"theme": theme, "source": f"gemini:{model}",
                            **_finalize(per_lang, theme)}
                except Busy as e:
                    note = _mask(e)
                    print(f"   ⚠ {model} saturé (essai {attempt}/3) : {note}")
                    if attempt < 3:
                        time.sleep(20 * attempt)
                except Exception as e:
                    note = _mask(e)
                    print(f"   ⚠ {model} (essai {attempt}/3) : {note}")
                    if attempt >= 2:
                        break
            print(f"   → {model} abandonné, modèle suivant")
        print("   → repli sur la banque hors-ligne")
    else:
        print("   IA : pas de GEMINI_API_KEY → banque hors-ligne")
    return {"theme": theme, "source": f"bank (Gemini non utilisé : {note})",
            **_finalize(_bank_generate(theme, seed), theme)}


def segments_for(d, lang):
    """Découpe le script en segments (texte lu, texte affiché, style)."""
    intro = "Number {i}:" if lang == "en" else "Numéro {i} :"
    segs = [(d["hook"], d["hook"], "Accent")]
    for h in d["hacks"]:
        segs.append((f"{intro.format(i=h['n'])} {h['tool']}.", f"{h['n']}. {h['tool']}", "Tool"))
        segs.append((h["tip"], h["tip"], "Pop"))
    segs.append((d["cta"], d["cta"], "Accent"))
    return segs
