# -*- coding: utf-8 -*-
"""
Orchestrateur quotidien
=======================
  python -m autopilot.main                 # run du jour (génère + publie)
  python -m autopilot.main --dry-run       # génère les vidéos, ne publie rien
  python -m autopilot.main --date 2027-01-05 --force

Étapes : thème du jour → texte (Gemini / banque) → voix off → vidéo EN + FR
→ YouTube Shorts (chaque langue) → Instagram Reel (langue IG_LANG)
→ historique data/history.json (évite les répétitions, empêche les doublons).
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import traceback
from zoneinfo import ZoneInfo

from . import config, content, instagram, tts, video, youtube

TZ = ZoneInfo(os.getenv("TIMEZONE", "America/Toronto"))


def load_history():
    if os.path.exists(config.HISTORY_PATH):
        with open(config.HISTORY_PATH, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_history(h):
    with open(config.HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=2)


def pick_theme(date):
    """Thème imposé par data/calendar.csv s'il existe, sinon rotation quotidienne."""
    if os.path.exists(config.CALENDAR_PATH):
        with open(config.CALENDAR_PATH, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if (r.get("date") or "").strip() == date.isoformat() and (r.get("theme") or "").strip():
                    return r["theme"].strip()
    return config.THEMES[date.toordinal() % len(config.THEMES)]


def summary(lines):
    path = os.getenv("GITHUB_STEP_SUMMARY")
    text = "\n".join(lines) + "\n"
    print("\n" + text)
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)


def run(date, dry_run=False, force=False):
    history = load_history()
    prev = next((h for h in reversed(history) if h.get("date") == date.isoformat()), None)
    if prev and prev.get("ok") and not force and not dry_run:
        print(f"Déjà publié pour {date} (utilise --force pour refaire).")
        return True
    # Ce qui a déjà réussi ce jour-là n'est pas republié (évite les doublons)
    done_ig = prev.get("instagram") if (prev and not force) else None
    done_yt = dict(prev.get("youtube") or {}) if (prev and not force) else {}

    theme = pick_theme(date)
    print(f"=== Social Autopilot — {date} — thème : {theme} {'(DRY-RUN)' if dry_run else ''} ===")
    pack = content.make_content(theme, history, seed=date.toordinal())

    os.makedirs(config.OUT_DIR, exist_ok=True)
    entry = {"date": date.isoformat(), "theme": theme, "source": pack["source"],
             "tool": {}, "titles": {}, "voice": {}, "youtube": {}, "instagram": None,
             "errors": []}
    videos = {}

    # 1) vidéos
    for lang in config.LANGS:
        d = pack[lang]
        entry["titles"][lang] = d["title"]
        entry["tool"][lang] = d["tool"]
        print(f"\n▶ Vidéo [{lang}] {d['title']}")
        work = os.path.join(config.OUT_DIR, f"{date.isoformat()}_{lang}_work")
        segs = content.segments_for(d, lang)
        audio, durs, voice = tts.synthesize_segments([s[0] for s in segs], lang, work)
        entry["voice"][lang] = voice
        ass = video.build_ass(segs, durs, os.path.join(work, "captions.ass"))
        mp4 = os.path.join(config.OUT_DIR, f"{date.isoformat()}_{theme}_{lang}.mp4")
        video.assemble(theme, audio, ass, mp4, sum(durs), work)
        videos[lang] = mp4
        print(f"   Vidéo : {mp4} ({sum(durs):.1f} s)")
        with open(mp4.replace(".mp4", ".txt"), "w", encoding="utf-8") as f:
            f.write(f"{d['title']}\n\n{d['description']}\n\n--- Instagram ---\n"
                    f"{d['ig_caption']}\n\n{' '.join(d['hashtags'])}\n")

    # 2) YouTube
    if dry_run:
        print("\n[dry-run] publication YouTube et Instagram ignorée")
    elif config.ENABLE_YOUTUBE:
        if not youtube.is_configured():
            entry["errors"].append("YouTube : secret YT_TOKEN_JSON manquant")
        for lang, mp4 in videos.items():
            if lang in done_yt:
                entry["youtube"][lang] = done_yt[lang]
                print(f"   YouTube [{lang}] déjà publié aujourd'hui → ignoré")
                continue
            if not youtube.is_configured():
                break
            d = pack[lang]
            try:
                entry["youtube"][lang] = youtube.upload(mp4, d["title"], d["description"], d["tags"])
            except Exception as e:
                entry["errors"].append(f"YouTube [{lang}] : {e}")
                print(f"   ✗ YouTube [{lang}] : {e}")

    # 3) Instagram
    if not dry_run and config.ENABLE_INSTAGRAM and done_ig:
        entry["instagram"] = done_ig
        print("   Instagram déjà publié aujourd'hui → ignoré")
    elif not dry_run and config.ENABLE_INSTAGRAM:
        if not instagram.is_configured():
            entry["errors"].append("Instagram : secrets IG_USER_ID / IG_ACCESS_TOKEN manquants")
        else:
            rows, manual = instagram.manual_posts_for(date.isoformat())
            for row in manual:
                try:
                    instagram.publish_manual(row)
                    row["status"] = "published"
                except Exception as e:
                    row["status"] = f"error: {e}"
                    entry["errors"].append(f"Instagram (post manuel) : {e}")
            if manual:
                instagram.save_posts(rows)
            if config.IG_AUTO_REEL == "always" or (config.IG_AUTO_REEL == "auto" and not manual):
                lang = config.IG_LANG if config.IG_LANG in videos else next(iter(videos))
                d = pack[lang]
                caption = f"{d['ig_caption']}\n\n{' '.join(d['hashtags'])}".strip()[:2200]
                try:
                    entry["instagram"] = instagram.publish_reel_file(videos[lang], caption)
                except Exception as e:
                    entry["errors"].append(f"Instagram Reel : {e}")
                    print(f"   ✗ Instagram : {e}")

    entry["ok"] = not entry["errors"]
    if not dry_run:
        history = [h for h in history if h.get("date") != date.isoformat()] + [entry]
        save_history(history[-365:])

    lines = [f"## Publication du {date} — thème « {theme} »"]
    for lang in videos:
        yt = entry["youtube"].get(lang)
        lines.append(f"- [{lang}] {pack[lang]['title']}" + (f" → https://youtu.be/{yt}" if yt else ""))
        lines.append(f"    - texte : {pack[lang]['source']}")
        lines.append(f"    - voix : {entry['voice'].get(lang)}")
    if entry["instagram"]:
        lines.append(f"- Instagram : Reel publié (id {entry['instagram']})")
    for e in entry["errors"]:
        lines.append(f"- ❌ {e}")
    if dry_run:
        lines.append("- (simulation : rien n'a été publié ; vidéos dans les artefacts du run)")
    summary(lines)
    return entry["ok"]


def main():
    ap = argparse.ArgumentParser(description="Social Autopilot — run quotidien")
    ap.add_argument("--date", help="AAAA-MM-JJ (défaut : aujourd'hui, heure de Toronto)")
    ap.add_argument("--dry-run", action="store_true", help="génère sans publier")
    ap.add_argument("--force", action="store_true", help="refaire même si déjà publié")
    a = ap.parse_args()
    date = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(TZ).date()
    try:
        ok = run(date, dry_run=a.dry_run, force=a.force)
    except Exception:
        traceback.print_exc()
        summary([f"## ❌ Échec du run du {date}", "Voir le journal du job pour le détail."])
        sys.exit(1)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
