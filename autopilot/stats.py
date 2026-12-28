# -*- coding: utf-8 -*-
"""
Mesurer et ajuster
==================
Une fois par semaine, le robot lit les statistiques de chaque vidéo :
- YouTube (les deux chaînes) : vues, part de la vidéo regardée, abonnés gagnés,
  j'aime, commentaires, partages — via YouTube Analytics (autorisation de lecture) ;
- Instagram : vues, portée, j'aime, enregistrements, partages — si le jeton Meta a la
  permission instagram_manage_insights.

Il en tire un score par vidéo, puis un poids par thème et par format de Short :
ce qui retient le mieux revient plus souvent, sans jamais abandonner le reste
(30 % des choix restent de l'exploration). Bilan hebdomadaire publié en « issue » GitHub
(GitHub t'envoie un courriel) et dans data/report.md.
"""
import datetime as dt
import json
import os
import random

import requests

from . import config, youtube

PATH = os.path.join(config.DATA_DIR, "stats.json")
REPORT = os.path.join(config.DATA_DIR, "report.md")
SHORT_FORMATS = ["methode", "versus", "outil", "actu"]
EXPLORE = 0.3


def load():
    if os.path.exists(PATH):
        with open(PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _ig_insights(media_id):
    base = f"https://{config.IG_API_HOST}/{config.META_API_VERSION}"
    r = requests.get(f"{base}/{media_id}/insights", timeout=30, params={
        "metric": "views,reach,likes,comments,saved,shares", "access_token": config.IG_ACCESS_TOKEN})
    if not r.ok:
        raise RuntimeError(r.json().get("error", {}).get("message", r.text)[:200])
    return {m["name"]: (m.get("values") or [{}])[0].get("value", 0) for m in r.json().get("data", [])}


def yt_score(m):
    return (float(m.get("views", 0)) * float(m.get("averageViewPercentage", 0)) / 100
            + 30 * float(m.get("subscribersGained", 0)) + 3 * float(m.get("likes", 0))
            + 5 * float(m.get("comments", 0)) + 5 * float(m.get("shares", 0)))


def ig_score(m):
    return (0.5 * float(m.get("views", 0)) + 5 * float(m.get("likes", 0)) + 10 * float(m.get("saved", 0))
            + 10 * float(m.get("shares", 0)) + 5 * float(m.get("comments", 0)))


def _weights(rows, key, k=2.0):
    """Moyenne lissée (vers la moyenne générale) par valeur de `key`, rapportée à la moyenne."""
    rows = [r for r in rows if r.get(key)]
    if not rows:
        return {}
    g = sum(r["score"] for r in rows) / len(rows) or 1.0
    acc = {}
    for r in rows:
        acc.setdefault(r[key], []).append(r["score"])
    return {v: round(max(0.5, min(2.0, ((sum(s) + k * g) / (len(s) + k)) / g)), 2) for v, s in acc.items()}


def refresh(history, force=False):
    """Relit les statistiques si le dernier relevé a plus de 6 jours. Renvoie (stats, nouveau?)."""
    st = load()
    last = st.get("updated", "")
    if not force and last and (dt.date.today() - dt.date.fromisoformat(last)).days < 6:
        return st, False
    rows, notes = [], []
    by_yt = {}
    for h in history:
        for lang, vid in (h.get("youtube") or {}).items():
            if vid and vid != "non relancé":
                by_yt[vid] = (h, lang)
    for lang in sorted({l for _, l in by_yt.values()}):
        try:
            res = youtube.video_stats(lang)
        except Exception as e:
            res = None
            notes.append(f"YouTube [{lang}] : {str(e)[:160]}")
        if res is None:
            if not any("YouTube" in n and lang in n for n in notes):
                notes.append(f"YouTube [{lang}] : autorisation de lecture des statistiques absente "
                             "(relancer tools/get_youtube_token.py)")
            continue
        for vid, m in res.items():
            if vid in by_yt and by_yt[vid][1] == lang:
                h = by_yt[vid][0]
                rows.append({"platform": "youtube", "id": vid, "lang": lang, "date": h.get("date"),
                             "format": h.get("format"), "theme": h.get("theme"),
                             "title": (h.get("titles") or {}).get(lang, ""), "metrics": m, "score": yt_score(m)})
    if config.IG_ACCESS_TOKEN:
        recent = [h for h in history if h.get("instagram") and str(h["instagram"]).isdigit()][-30:]
        for h in recent:
            try:
                m = _ig_insights(h["instagram"])
            except Exception as e:
                notes.append(f"Instagram : {str(e)[:160]} (permission instagram_manage_insights ?)")
                break
            rows.append({"platform": "instagram", "id": h["instagram"], "lang": config.IG_LANG,
                         "date": h.get("date"), "format": h.get("format"), "theme": h.get("theme"),
                         "title": (h.get("titles") or {}).get(config.IG_LANG, ""), "metrics": m,
                         "score": ig_score(m)})
    st = {"updated": dt.date.today().isoformat(), "rows": rows, "notes": notes,
          "weights": {"theme": _weights(rows, "theme"),
                      "format": _weights([r for r in rows if r.get("format") in SHORT_FORMATS], "format")}}
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    write_report(st)
    return st, True


def weighted_choice(options, weights, rnd, default):
    """Choix pondéré par les statistiques, avec 30 % d'exploration (ou le défaut s'il n'y a rien)."""
    if not weights or rnd.random() < EXPLORE:
        return default
    w = [weights.get(o, 1.0) for o in options]
    return rnd.choices(options, weights=w, k=1)[0]


def write_report(st):
    rows = st.get("rows", [])
    L = [f"# Bilan Hackia Daily — semaine du {st['updated']}", ""]
    for plat in ("youtube", "instagram"):
        rs = [r for r in rows if r["platform"] == plat]
        if not rs:
            continue
        m = lambda k: sum(float(r["metrics"].get(k, 0)) for r in rs)  # noqa: E731
        L.append(f"## {'YouTube' if plat == 'youtube' else 'Instagram'} (28 derniers jours)")
        if plat == "youtube":
            L.append(f"- Vues : {m('views'):.0f} · abonnés gagnés : {m('subscribersGained'):.0f} · "
                     f"j'aime : {m('likes'):.0f} · commentaires : {m('comments'):.0f}")
            pct = [float(r["metrics"].get("averageViewPercentage", 0)) for r in rs]
            L.append(f"- Part moyenne de la vidéo regardée : {sum(pct) / len(pct):.0f} %")
        else:
            L.append(f"- Vues : {m('views'):.0f} · portée : {m('reach'):.0f} · j'aime : {m('likes'):.0f} · "
                     f"enregistrements : {m('saved'):.0f} · partages : {m('shares'):.0f}")
        L.append("")
        L.append("| Vidéo | Date | Format | Thème | Vues | Score |")
        L.append("|---|---|---|---|---|---|")
        for r in sorted(rs, key=lambda r: -r["score"])[:8]:
            L.append(f"| {r['title'][:60].replace('|', '/')} ({r['lang']}) | {r['date']} | {r['format']} | {r['theme']} | "
                     f"{float(r['metrics'].get('views', 0)):.0f} | {r['score']:.0f} |")
        L.append("")
    w = st.get("weights", {})
    if w.get("theme") or w.get("format"):
        L.append("## Ajustements automatiques pour la semaine qui vient")
        for kind, label in (("theme", "Thèmes"), ("format", "Formats de Short")):
            if w.get(kind):
                items = sorted(w[kind].items(), key=lambda x: -x[1])
                L.append(f"- {label} : " + ", ".join(f"{k} ×{v}" for k, v in items))
        L.append("- (×1 = normal ; plus le nombre est grand, plus ce choix revient souvent ; "
                 "30 % des choix restent libres pour continuer à tester.)")
        L.append("")
    if st.get("notes"):
        L.append("## À régler")
        L += [f"- {n}" for n in st["notes"]]
    if not rows:
        L.append("Aucune statistique lisible pour l'instant.")
    text = "\n".join(L) + "\n"
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(text)
    _post_issue(f"Bilan de la semaine du {st['updated']}", text)
    return text


def _post_issue(title, body):
    """Publie le bilan en issue GitHub (GitHub envoie un courriel au propriétaire du dépôt)."""
    token, repo = os.getenv("GITHUB_TOKEN"), os.getenv("GITHUB_REPOSITORY")
    if not token or not repo:
        return
    try:
        r = requests.post(f"https://api.github.com/repos/{repo}/issues", timeout=30,
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                          json={"title": title, "body": body[:60000]})
        print(f"   {'✓' if r.ok else '⚠'} Bilan hebdomadaire publié en issue GitHub" +
              ("" if r.ok else f" ({r.status_code})"))
    except Exception as e:
        print(f"   ⚠ Bilan : {e}")


def pick(history, theme_default, fmt_default_short, seed):
    """(thème, format de repli) ajustés par les statistiques."""
    st = load()
    rnd = random.Random(seed)
    w = st.get("weights", {})
    theme = weighted_choice(config.THEMES, w.get("theme"), rnd, theme_default)
    fmt = weighted_choice(SHORT_FORMATS, w.get("format"), rnd, fmt_default_short)
    return theme, fmt
