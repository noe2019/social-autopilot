#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Vérifie la configuration sans rien publier :
  python tools/check_setup.py
Lit le fichier .env (et config/token.json pour YouTube).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from autopilot import config, content, facebook, instagram, youtube  # noqa: E402

ok = True


def line(status, what, detail=""):
    global ok
    ok &= status is not False
    mark = {True: "✓", False: "✗", None: "–"}[status]
    print(f" {mark} {what}" + (f" : {detail}" if detail else ""))


print("Vérification de la configuration\n")
if config.GEMINI_API_KEY:
    try:
        line(True, "Gemini", content.pick_gemini_model())
    except Exception as e:
        line(False, "Gemini", e)
else:
    line(None, "Gemini", "pas de clé → banque hors-ligne (contenu répétitif)")

if youtube.is_configured():
    try:
        youtube._service()
        line(True, "YouTube", "jeton valide")
    except Exception as e:
        line(False, "YouTube", e)
else:
    line(None, "YouTube", "pas de jeton → pas d'upload")

for _lang, _name in (("fr", "chaîne principale"), ("en", "2e chaîne")):
    if _lang == "en" and not youtube.has_channel("en"):
        continue
    try:
        _cid, _cname = youtube.channel_of(_lang)
        line(True, f"YouTube ({_name}) : publie sur", f"« {_cname} » ({_cid})")
    except Exception as _e:
        line(False, f"YouTube ({_name}) : chaîne", _e)
    miss = [f for f in ("analytics", "playlists") if not youtube.can(f, _lang)]
    line(None if miss else True, f"YouTube ({_name}) : statistiques et playlists",
         "à autoriser : relance tools/get_youtube_token.py" + (" --lang en" if _lang == "en" else "")
         if miss else "autorisées")

if youtube.has_channel("en"):
    try:
        youtube._service("en")
        line(True, "YouTube (2e chaîne, anglais)", "jeton valide")
    except Exception as e:
        line(False, "YouTube (2e chaîne, anglais)", e)
else:
    line(None, "YouTube (2e chaîne, anglais)", "pas encore créée → l'anglais va sur la chaîne principale")

if config.IG_ACCESS_TOKEN and config.IG_USER_ID:
    import requests  # noqa: E402
    try:
        _r = requests.get(f"https://{config.IG_API_HOST}/{config.META_API_VERSION}/{config.IG_USER_ID}/insights",
                          timeout=30, params={"metric": "reach", "period": "day", "metric_type": "total_value",
                                              "access_token": config.IG_ACCESS_TOKEN})
        line(True if _r.ok else None, "Instagram : statistiques",
             "lisibles" if _r.ok else "permission instagram_manage_insights à ajouter au jeton Meta")
    except Exception as _e:
        line(None, "Instagram : statistiques", _e)

from autopilot import visuals  # noqa: E402
if os.getenv("PIXABAY_API_KEY") or os.getenv("PEXELS_API_KEY"):
    import tempfile
    tmp = os.path.join(tempfile.gettempdir(), "photo_test.jpg")
    res = visuals.pexels_photo("office laptop", tmp)
    line(bool(res), "Photos", res[1] if res else "clé refusée ou aucune photo trouvée")
else:
    line(None, "Photos", "pas de clé PIXABAY_API_KEY → vidéos longues sans photos")

from autopilot import audio  # noqa: E402
n_music = len([f for f in os.listdir(audio.MUSIC_DIR) if f.lower().endswith((".mp3", ".m4a", ".wav", ".ogg"))]) \
    if os.path.isdir(audio.MUSIC_DIR) else 0
line(True if n_music else None, "Musique", f"{n_music} morceau(x) dans assets/music" if n_music
     else "aucun morceau dans assets/music → vidéos sans musique")

if instagram.is_configured():
    try:
        line(True, "Instagram", "@" + str(instagram.account_name()))
    except Exception as e:
        line(False, "Instagram", e)
else:
    line(None, "Instagram", "IG_USER_ID / IG_ACCESS_TOKEN absents → pas de publication")

if facebook.is_configured() and config.ENABLE_FACEBOOK:
    try:
        pid, _, name = facebook.page()
        granted = facebook.granted_permissions()
        need = ["pages_show_list", "pages_read_engagement", "pages_manage_posts"]
        missing = [x for x in need if granted is not None and x not in granted]
        if missing:
            line(False, "Facebook", f"Page « {name} » trouvée, mais permission(s) absente(s) du jeton : {', '.join(missing)}")
        else:
            line(True, "Facebook", f"Page « {name} » ({pid}) ; permission de publier : oui")
    except Exception as e:
        line(False, "Facebook", e)
else:
    line(None, "Facebook", "désactivé ou jeton absent")

if not ok:
    print("\nCorrige les points marqués ✗.")
elif not (youtube.is_configured() or instagram.is_configured()):
    print("\nAucune plateforme configurée : rien ne sera publié (voir README, étapes 3 et 4).")
else:
    print("\nTout ce qui est configuré fonctionne (les points « – » sont désactivés).")
sys.exit(0 if ok else 1)
