#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optimise les chaînes YouTube (à lancer une fois, ou après un changement de ligne éditoriale) :
- crée une bande-annonce de ~30 s par chaîne (mêmes visuels, voix et musique que les Shorts),
  la publie et la met en avant pour les visiteurs non abonnés ;
- règle les mots-clés de la chaîne, sa langue et son pays.
La description et le nom de la chaîne ne sont pas modifiés.

GitHub : Actions > Publication quotidienne > Run workflow > cocher « setup_channels ».
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from autopilot import config, main, youtube  # noqa: E402

G = "{\\c&H0080FF5C&\\fs80}"


def lab(label, body):
    return f"{G}{label}{{\\r}}\\N{body}"


TRAILER = {
    "fr": {
        "title": "Hackia Daily : une méthode IA concrète par jour",
        "series": "Hackia Daily",
        "segments": [
            ("Une méthode IA concrète par jour, prête à refaire.",
             "Une méthode IA concrète par jour, prête à refaire.", "Accent"),
            ("Pour les pros, les indépendants et les entrepreneurs qui veulent passer moins de temps sur les tâches répétitives.",
             lab("Pour qui", "Pros, indépendants et entrepreneurs"), "Pop"),
            ("Chaque vidéo te donne un outil, trois étapes, et la consigne exacte à copier.",
             lab("Chaque jour", "Un outil, 3 étapes, la consigne exacte à copier"), "Pop"),
            ("Courriels, réunions, rédaction, recherche, ventes et automatisation.",
             lab("Au programme", "1. Courriels et réunions\\N2. Rédaction et recherche\\N3. Ventes et automatisation"),
             "Pop"),
            ("Deux Shorts chaque jour, et des vidéos complètes le mardi, le jeudi et le dimanche.",
             lab("Quand", "2 Shorts par jour · vidéos complètes mardi, jeudi et dimanche"), "Pop"),
            ("Abonne-toi pour ne rien manquer.", "Abonne-toi pour ne rien manquer.", "Accent"),
        ],
        "keywords": '"intelligence artificielle" "outils IA" "astuces IA" productivité ChatGPT entrepreneur '
                    'automatisation "consigne IA" travail Québec',
        "description": "Bande-annonce de Hackia Daily : une méthode IA concrète par jour pour les professionnels, "
                       "les indépendants et les entrepreneurs. Un outil, 3 étapes, la consigne exacte à copier.",
    },
    "en": {
        "title": "Hackia Daily EN: one practical AI method a day",
        "series": "Hackia Daily",
        "segments": [
            ("One practical AI method a day, ready to repeat.",
             "One practical AI method a day, ready to repeat.", "Accent"),
            ("For professionals, freelancers and founders who want to spend less time on repetitive work.",
             lab("Who it's for", "Professionals, freelancers and founders"), "Pop"),
            ("Every video gives you one tool, three steps, and the exact prompt to copy.",
             lab("Every day", "One tool, 3 steps, the exact prompt to copy"), "Pop"),
            ("Email, meetings, writing, research, sales and automation.",
             lab("What you'll learn", "1. Email and meetings\\N2. Writing and research\\N3. Sales and automation"),
             "Pop"),
            ("Two Shorts every day, and full videos on Tuesday, Thursday and Sunday.",
             lab("When", "2 Shorts a day · full videos Tue, Thu and Sun"), "Pop"),
            ("Subscribe so you don't miss one.", "Subscribe so you don't miss one.", "Accent"),
        ],
        "keywords": '"artificial intelligence" "AI tools" "AI tips" productivity ChatGPT entrepreneur automation '
                    '"prompt engineering" "AI for business"',
        "description": "Hackia Daily EN trailer: one practical AI method a day for professionals, freelancers and "
                       "founders. One tool, 3 steps, the exact prompt to copy.",
    },
}


def setup(lang, dry=False):
    if lang == "en" and not youtube.has_channel("en"):
        print("– pas de 2e chaîne anglaise : ignorée")
        return
    t = TRAILER[lang]
    cid, cname = youtube.channel_of(lang)
    print(f"\n=== {cname} ({cid}) ===")
    expected = {"fr": "Hackia Daily", "en": "Hackia Daily EN"}[lang]
    if cname != expected:
        raise RuntimeError(f"le jeton {lang.upper()} publie sur « {cname} », pas sur « {expected} » : rien n'est fait")
    work = os.path.join(config.OUT_DIR, f"trailer_{lang}")
    os.makedirs(work, exist_ok=True)
    mp4 = os.path.join(config.OUT_DIR, f"bande-annonce_{lang}.mp4")
    d = {"segments": t["segments"], "series": t["series"], "tool": ""}
    main.render_short(d, lang, "trailer", "", None, "", work, mp4)
    if dry:
        print("[simulation] bande-annonce créée, rien n'est publié ni modifié")
        return
    vid = youtube.upload(mp4, t["title"], t["description"], ["Hackia Daily"], privacy="public", lang=lang)
    print(f"✓ bande-annonce publiée : https://youtu.be/{vid}")
    yt = youtube._service(lang)
    ch = yt.channels().list(part="brandingSettings", mine=True).execute()["items"][0]
    bs = ch.get("brandingSettings", {})
    c = bs.setdefault("channel", {})
    c["keywords"] = t["keywords"]
    c["unsubscribedTrailer"] = vid
    c["defaultLanguage"] = lang
    c["country"] = "CA"
    yt.channels().update(part="brandingSettings", body={"id": ch["id"], "brandingSettings": bs}).execute()
    print("✓ mots-clés, langue, pays et bande-annonce (visiteurs non abonnés) enregistrés")


if __name__ == "__main__":
    ok = True
    dry = "--dry-run" in sys.argv
    for lang in ("fr", "en"):
        try:
            setup(lang, dry)
        except Exception as e:
            ok = False
            print(f"✗ [{lang}] {e}")
    sys.exit(0 if ok else 1)
