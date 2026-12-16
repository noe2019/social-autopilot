# -*- coding: utf-8 -*-
"""
Orchestrateur quotidien
=======================
  python -m autopilot.main                 # run du jour (génère + publie)
  python -m autopilot.main --dry-run       # génère les vidéos, ne publie rien
  python -m autopilot.main --date 2027-01-05 --force

Étapes : format du jour (actu, outil, méthode, récap) → texte (Gemini / banque)
→ capture d'écran de la source → voix off → vidéo EN + FR → YouTube (chaque langue)
→ Instagram Reel (langue IG_LANG, sauf récap) → historique data/history.json.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import traceback
from zoneinfo import ZoneInfo

from . import config, facebook, formats, instagram, tts, video, visuals, youtube

TZ = ZoneInfo(os.getenv("TIMEZONE", "America/Toronto"))


def load_history():
    if os.path.exists(config.HISTORY_PATH):
        with open(config.HISTORY_PATH, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_history(h):
    with open(config.HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=2)


def _calendar(date, col):
    if os.path.exists(config.CALENDAR_PATH):
        with open(config.CALENDAR_PATH, newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                if (r.get("date") or "").strip() == date.isoformat() and (r.get(col) or "").strip():
                    return r[col].strip()
    return None


def pick_theme(date):
    """Thème imposé par data/calendar.csv s'il existe, sinon rotation quotidienne."""
    return _calendar(date, "theme") or config.THEMES[date.toordinal() % len(config.THEMES)]


def _mmss(t):
    t = int(t)
    return f"{t // 60}:{t % 60:02d}" if t < 3600 else f"{t // 3600}:{(t % 3600) // 60:02d}:{t % 60:02d}"


def _write_txt(mp4, d):
    with open(mp4.replace(".mp4", ".txt"), "w", encoding="utf-8") as f:
        f.write(f"{d.get('title', '')}\n\n{d.get('description', '')}\n\n--- Instagram ---\n"
                f"{d.get('ig_caption', '')}\n\n{' '.join(d.get('hashtags', []))}\n")


def render_short(d, lang, fmt, theme, shot, credit, work, mp4):
    """Short vertical : une image de fond (capture éventuelle), léger zoom."""
    segs = d["segments"]
    audio, durs, voice = tts.synthesize_segments([s[0] for s in segs], lang, work)
    total = sum(durs)
    ass = video.build_ass(segs, durs, os.path.join(work, "captions.ass"), "vertical", with_shot=bool(shot))
    bg = video.make_background(os.path.join(work, "bg.png"), theme, fmt, "vertical", d.get("series", ""),
                               shot=shot, credit=credit)
    video.assemble(audio, ass, mp4, total, "vertical", bg_path=bg)
    print(f"   Vidéo : {mp4} ({total:.1f} s)")
    return voice


def _chapters_text(d, durs, lang):
    starts = [sum(durs[:i]) for _, i in d["chapter_marks"]]
    chap = "\n".join(f"{_mmss(t)} {name}" for (name, _), t in zip(d["chapter_marks"], starts))
    return ("Chapters" if lang == "en" else "Chapitres") + " :\n" + chap


def render_long(pack, d, lang, theme, work, mp4, cache):
    """Vidéo longue 16:9 : une image par phrase (capture de source, photo, carte), animée."""
    fmt, orient = pack["format"], "horizontal"
    segs = d["segments"]
    audio, durs, voice = tts.synthesize_segments([s[0] for s in segs], lang, work)
    total = sum(durs)
    ass = video.build_ass(segs, durs, os.path.join(work, "captions.ass"), orient)
    imgs = {}

    def image_for(v):
        kind = v.get("kind")
        key = (kind, v.get("url") or v.get("query") or v.get("text"), v.get("n", 0))
        if key in imgs:
            return imgs[key]
        path = None
        if kind == "shot":
            if v["url"] not in cache["shots"]:
                cache["shots"][v["url"]] = visuals.screenshot(
                    v["url"], os.path.join(config.OUT_DIR, f"shot_{len(cache['shots'])}.png"))
            shot = cache["shots"][v["url"]]
            if shot:
                credit = v["url"].split("/")[2].replace("www.", "")
                path = video.make_background(os.path.join(work, f"s{len(imgs)}.png"), theme, fmt, orient,
                                             d["series"], shot=shot, credit=credit)
        elif kind == "photo":
            pk = (v["query"], v.get("n", 0))
            if pk not in cache["photos"]:
                cache["photos"][pk] = visuals.pexels_photo(
                    v["query"], os.path.join(config.OUT_DIR, f"photo_{len(cache['photos'])}.jpg"), v.get("n", 0))
            ph = cache["photos"][pk]
            if ph:
                path = video.make_photo_slide(os.path.join(work, f"p{len(imgs)}.png"), ph[0], orient,
                                              d["series"], ph[1])
        if path is None:
            text = v.get("text") or v.get("fallback") or d["title"].split(" | ")[0]
            ck = ("card", text, 0)
            if ck not in imgs:
                imgs[ck] = video.make_background(os.path.join(work, f"c{len(imgs)}.png"), theme, fmt, orient,
                                                 d["series"], card=text)
            path = imgs[ck]
        imgs[key] = path
        return path

    slides = []
    for v, du in zip(d["visuals"], durs):
        img = image_for(v)
        if slides and slides[-1][0] == img:
            slides[-1] = (img, slides[-1][1] + du)
        else:
            slides.append((img, du))
    silent = os.path.join(work, "silent.mp4")
    video.slideshow(slides, silent, orient, work)
    video.assemble(audio, ass, mp4, total, orient, video_in=silent)
    d["description"] = d["description"].replace("{CHAPITRES}", _chapters_text(d, durs, lang))
    print(f"   Vidéo longue : {mp4} ({total / 60:.1f} min, {len(slides)} images)")
    return voice


def render(pack, lang, date, theme, shot, work, cache):
    """Voix + sous-titres + montage pour une langue. Renvoie (mp4, voix)."""
    d = pack[lang]
    fmt = pack["format"]
    mp4 = os.path.join(config.OUT_DIR, f"{date.isoformat()}_{fmt}_{lang}.mp4")
    if pack.get("long"):
        voice = render_long(pack, d, lang, theme, work, mp4, cache)
    elif fmt == "recap":
        segs, orient = d["segments"], "horizontal"
        audio, durs, voice = tts.synthesize_segments([s[0] for s in segs], lang, work)
        total = sum(durs)
        ass = video.build_ass(segs, durs, os.path.join(work, "captions.ass"), orient)
        slides, cur, acc = [], None, 0.0
        for s, du in zip(segs, durs):
            k = s[3] if len(s) > 3 else 0
            if k != cur and cur is not None:
                slides.append((cur, acc))
                acc = 0.0
            cur = k
            acc += du
        slides.append((cur, acc))
        imgs = [(video.make_background(os.path.join(work, f"card{k}.png"), theme, fmt, orient, d["series"],
                                       card=d["cards"][k]), du) for k, du in slides]
        video.assemble(audio, ass, mp4, total, orient, slides=imgs)
        label = "Chapters" if lang == "en" else "Chapitres"
        chap = _chapters_text(d, durs, lang)
        d["description"] = d["description"].replace("\n\n", f"\n\n{chap}\n\n", 1)
    else:
        voice = render_short(d, lang, fmt, theme, shot, pack.get("credit", ""), work, mp4)
    _write_txt(mp4, d)
    return mp4, voice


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
    done_fb = prev.get("facebook") if (prev and not force) else None

    theme = pick_theme(date)
    fmt = formats.pick_format(date, os.getenv("FORMAT_OVERRIDE", "").strip() or _calendar(date, "format"))
    print(f"=== Social Autopilot — {date} — format : {fmt} — thème : {theme} "
          f"{'(DRY-RUN)' if dry_run else ''} ===")
    pack = formats.make_pack(fmt, theme, date, history)
    fmt = pack["format"]

    os.makedirs(config.OUT_DIR, exist_ok=True)
    entry = {"date": date.isoformat(), "format": fmt, "episode": pack["episode"], "theme": theme,
             "source": pack["source_note"], "tool": {}, "titles": {}, "brief": {}, "voice": {},
             "youtube": {}, "instagram": None, "facebook": None, "errors": []}
    for k in ("news", "chapters", "sources", "clip_of"):
        if pack.get(k):
            entry[k] = pack[k]
    videos, cache = {}, {"shots": {}, "photos": {}}

    # 1) preuve visuelle (capture de la source ou du site de l'outil)
    shot = None
    if pack.get("visual_url"):
        shot = visuals.screenshot(pack["visual_url"], os.path.join(config.OUT_DIR, f"{date.isoformat()}_shot.png"))

    # 2) vidéos
    for lang in config.LANGS:
        d = pack[lang]
        entry["titles"][lang] = d["title"]
        if d.get("tool"):
            entry["tool"][lang] = d["tool"]
        entry["brief"][lang] = d.get("brief", "")
        print(f"\n▶ Vidéo [{lang}] {d['title']}")
        work = os.path.join(config.OUT_DIR, f"{date.isoformat()}_{lang}_work")
        videos[lang], entry["voice"][lang] = render(pack, lang, date, theme, shot, work, cache)

    # bande-annonce verticale pour Instagram les jours de vidéo longue
    teaser = None
    if pack.get("long") and config.ENABLE_INSTAGRAM and config.IG_LANG in pack:
        from . import long_formats
        teaser = long_formats.teaser(pack, config.IG_LANG)
        first_shot = next(iter(v for v in cache["shots"].values() if v), None)
        work = os.path.join(config.OUT_DIR, f"{date.isoformat()}_teaser_work")
        teaser["file"] = os.path.join(config.OUT_DIR, f"{date.isoformat()}_teaser_{config.IG_LANG}.mp4")
        print(f"\n▶ Bande-annonce Instagram [{config.IG_LANG}]")
        render_short(teaser, config.IG_LANG, pack["format"], theme, first_shot, "", work, teaser["file"])

    # 3) YouTube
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

    # 4) Instagram (bande-annonce les jours de vidéo longue)
    if fmt == "recap" or (pack.get("long") and not teaser):
        print("   Instagram : pas de Reel aujourd'hui")
    elif not dry_run and config.ENABLE_INSTAGRAM and done_ig:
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
                d = teaser or pack[lang]
                reel = teaser["file"] if teaser else videos[lang]
                caption = f"{d['ig_caption']}\n\n{' '.join(d['hashtags'])}".strip()[:2200]
                try:
                    entry["instagram"] = instagram.publish_reel_file(reel, caption)
                except Exception as e:
                    entry["errors"].append(f"Instagram Reel : {e}")
                    print(f"   ✗ Instagram : {e}")

    # 5) Facebook : vidéo longue sur la Page, ou Reel (même vidéo qu'Instagram)
    fb_lang = config.IG_LANG if config.IG_LANG in videos else next(iter(videos))
    if not dry_run and config.ENABLE_FACEBOOK and done_fb:
        entry["facebook"] = done_fb
        print("   Facebook déjà publié aujourd'hui → ignoré")
    elif not dry_run and config.ENABLE_FACEBOOK and fmt != "recap" and facebook.is_configured():
        d = pack[fb_lang]
        try:
            if pack.get("long"):
                desc = d["description"]
                entry["facebook"] = facebook.publish_video(videos[fb_lang], d["title"].split(" | ")[0], desc)
            else:
                cap = f"{d.get('ig_caption') or d.get('hook', '')}\n\n{' '.join(d.get('hashtags', []))}".strip()
                entry["facebook"] = facebook.publish_reel(videos[fb_lang], cap)
        except Exception as e:
            entry["errors"].append(f"Facebook : {e}")
            print(f"   ✗ Facebook : {e}")

    entry["ok"] = not entry["errors"]
    if not dry_run:
        history = [h for h in history if h.get("date") != date.isoformat()] + [entry]
        save_history(history[-365:])

    lines = [f"## Publication du {date} — format « {fmt} » n°{pack['episode']} — thème « {theme} »"]
    if pack.get("news"):
        lines.append(f"- Source : {pack['news']['link']}")
    n_shots = sum(1 for v in cache["shots"].values() if v) + (1 if shot else 0)
    lines.append(f"- Captures d'écran réussies : {n_shots}")
    if pack.get("long"):
        n_ph = sum(1 for v in cache["photos"].values() if v)
        lines.append(f"- Photos Pexels : {n_ph}" + ("" if n_ph else " (ajoute le secret PEXELS_API_KEY pour plus de variété)"))
    if pack.get("clip_of"):
        lines.append(f"- Extrait de la vidéo longue du {pack['clip_of']['date']}, chapitre {pack['clip_of']['chapter'] + 1}")
    if teaser:
        lines.append("- Bande-annonce Instagram créée")
    if entry.get("facebook"):
        lines.append(f"- Facebook : publié (id {entry['facebook']})")
    for lang in videos:
        yt = entry["youtube"].get(lang)
        lines.append(f"- [{lang}] {pack[lang]['title']}" + (f" → https://youtu.be/{yt}" if yt else ""))
        lines.append(f"    - texte : {pack[lang].get('source', '?')}")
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
