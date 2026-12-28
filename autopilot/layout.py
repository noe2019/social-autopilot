# -*- coding: utf-8 -*-
"""
Mise en images : quel visuel à quel moment
==========================================
Règle des chaînes qui retiennent : l'image change toutes les 2 à 4 secondes.
Chaque passage du script devient une ou deux cartes (brand.py) :
  accroche → grand texte (+ capture : on montre d'abord le résultat)
  outil    → nom de l'outil + capture de son site (puis un zoom)
  étape    → pastille numérotée + intitulé, puis la consigne à copier (ou un zoom)
  autres   → grand texte
Les sous-titres mot à mot s'affichent quand la carte ne montre pas déjà la phrase.
"""
import os
import re

from . import brand

HEAD_RE = re.compile(r"^\{\\c&H[0-9A-Fa-f]+&\\fs\d+\}(.*?)\{\\r\}\\N(.*)$", re.S)
PROMPT_RE = re.compile(r"[«“\"]\s*([^«»“”\"]{12,}?)\s*[»”\"]")


def strip_ass(s):
    s = re.sub(r"\{[^}]*\}", "", s)
    return re.sub(r"\s+", " ", s.replace("\\N", " ").replace("\\h", " ")).strip()


def prompt_in(text):
    m = PROMPT_RE.search(text or "")
    return m.group(1).strip() if m else ""


def _norm(w):
    return re.sub(r"\W", "", w).lower()


def _switch_time(words, dur, prompt=""):
    """Moment où passer à la 2e image : début de la consigne si elle est lue, sinon ~45 %."""
    if prompt and words:
        first = _norm(prompt.split()[0])
        for a, _, w in words:
            if _norm(w) == first and a > 0.8:
                return a
    target = dur * 0.45
    if words:
        return min((a for a, _, _ in words), key=lambda a: abs(a - target))
    return target


def short_slides(d, lang, words, durs, shot, credit, work):
    """Renvoie (slides [(image, durée)], sous-titres affichés [bool], coupes [t], pops [t])."""
    os.makedirs(work, exist_ok=True)
    series = d.get("series", "")
    tool = (d.get("tool") or "").strip()
    has_shot = bool(shot and os.path.exists(shot))
    slides, show, cuts, pops = [], [], [], []
    tl = "L'OUTIL" if lang == "fr" else "THE TOOL"
    t = 0.0
    n = 0

    def img(name):
        nonlocal n
        n += 1
        return os.path.join(work, f"card{n:03d}_{name}.png")

    for i, (seg, dur, ws) in enumerate(zip(d["segments"], durs, words)):
        say, shown, style = seg[0], seg[1], seg[2]
        m = HEAD_RE.match(shown)
        parts = []          # [(image, part de la durée)] ; None = jusqu'à la fin
        captions = True
        if style == "Loop" and slides:
            # même image que l'accroche : la boucle est invisible quand le Short recommence
            parts = [(slides[0][0], None)]
        elif i == 0:
            hook = strip_ass(shown)
            last = [w for w in hook.split() if re.search(r"\w", w)][-1:]
            parts = [(brand.v_text(img("hook"), hook, series, shot=shot if has_shot else None,
                                   credit=credit, highlight=last), None)]
            captions = False
        elif style == "Tool" and not m:
            name = strip_ass(shown)
            a = brand.v_tool(img("tool"), name, "", series, shot=shot, variant=0, credit=credit, label=tl)
            parts = [(a, None)]
            if has_shot and dur > 3.5:
                parts = [(a, dur * 0.5), (brand.v_tool(img("tool2"), name, "", series, shot=shot, variant=2), None)]
        elif m:
            head, body = strip_ass(m.group(1)), strip_ass(m.group(2))
            sm = re.match(r"^(\d+)\.\s*(.+)$", head)
            vs = re.match(r"^(\d)/(\d) · (.+)$", head)
            if vs:                                         # comparatif : un outil par carte, nom en grand
                parts = [(brand.v_tool(img("vs"), vs.group(3), body, series, label=f"{vs.group(1)}/{vs.group(2)}"), None)]
                pops.append(t)
                captions = False
            elif sm:                                         # étape numérotée
                num, label = sm.group(1), sm.group(2)
                pr = prompt_in(say) or prompt_in(body)
                a = brand.v_step(img("step"), num, label, series, shot=shot if has_shot else None, variant=1)
                parts = [(a, None)]
                pops.append(t)
                if dur > 3.5 and (pr or has_shot):
                    sw = _switch_time(ws, dur, pr)
                    b = (brand.v_prompt(img("prompt"), pr, lang, series) if pr else
                         brand.v_step(img("step2"), num, label, series, shot=shot, variant=2))
                    parts = [(a, sw), (b, None)]
            elif "\\N" in m.group(2) and re.search(r"\d+\.", m.group(2)):   # liste (programme)
                items = [strip_ass(x) for x in re.split(r"\\N", m.group(2))]
                items = [re.sub(r"^\d+\.\s*", "", x) for x in items if x]
                parts = [(brand.v_list(img("list"), head, items, series), None)]
                captions = False
            elif tool and head.lower() == tool.lower():    # nom de l'outil + description
                a = brand.v_tool(img("tool"), head, body, series, shot=shot, variant=0, credit=credit, label=tl)
                parts = [(a, None)]
                if has_shot and dur > 3.5:
                    parts = [(a, dur * 0.5),
                             (brand.v_tool(img("tool2"), head, body, series, shot=shot, variant=2), None)]
            elif head.lower() in ("exemple de résultat", "example of the result"):
                parts = [(brand.v_result(img("result"), body, head, series, tool=tool), None)]
                captions = False
            else:                                          # étiquette + phrase
                parts = [(brand.v_text(img("label"), body, series, label=head), None)]
                captions = False
        else:
            text = strip_ass(shown)
            pr = prompt_in(say)
            if pr and dur > 3.5:
                sw = _switch_time(ws, dur, pr)
                parts = [(brand.v_text(img("text"), text, series), sw),
                         (brand.v_prompt(img("prompt"), pr, lang, series), None)]
            else:
                parts = [(brand.v_text(img("text"), text, series), None)]
            captions = False
        # durées des sous-parties
        acc = 0.0
        for k, (path, upto) in enumerate(parts):
            end = dur if upto is None else min(max(upto, 0.6), dur - 0.6)
            du = max(end - acc, 0.1)
            if slides or k:
                cuts.append(t + acc)
            slides.append((path, du))
            acc += du
        show.append(captions)
        t += dur
    return slides, show, cuts, pops


def long_slides(d, lang, durs, cache, work, render_image):
    """Vidéos longues : une image par phrase (render_image(spec) → chemin), fusion des
    images identiques consécutives. Renvoie (slides, sous-titres affichés, coupes de chapitre)."""
    slides, show, chapter_cuts, t = [], [], [], 0.0
    for v, du in zip(d["visuals"], durs):
        path = render_image(v)
        if v.get("kind") == "chapter":
            chapter_cuts.append(t)
        show.append(v.get("kind") != "chapter")
        if slides and slides[-1][0] == path:
            slides[-1] = (path, slides[-1][1] + du)
        else:
            slides.append((path, du))
        t += du
    return slides, show, chapter_cuts
