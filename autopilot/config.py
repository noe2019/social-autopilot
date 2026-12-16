# -*- coding: utf-8 -*-
"""Configuration centralisée : tout vient des variables d'environnement
(secrets GitHub en production, fichier .env en local)."""
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
OUT_DIR = os.path.join(ROOT, "output")
HISTORY_PATH = os.path.join(DATA_DIR, "history.json")
CALENDAR_PATH = os.path.join(DATA_DIR, "calendar.csv")   # optionnel (thème imposé par date)
POSTS_PATH = os.path.join(DATA_DIR, "posts.csv")         # optionnel (posts Instagram manuels)


def env(name, default=""):
    """Lit une variable ; une valeur vide (variable GitHub non définie) = défaut."""
    v = os.getenv(name)
    return v.strip() if v and v.strip() else default


def env_bool(name, default=True):
    v = env(name, "")
    if not v:
        return default
    return v.lower() in ("1", "true", "yes", "oui", "on")


THEMES = [t.strip() for t in env(
    "THEMES", "email,meetings,writing,research,planning,sales,automation,data").split(",") if t.strip()]
LANGS = [l.strip() for l in env("LANGS", "en,fr").split(",") if l.strip()]

# --- IA (texte) : Gemini, palier gratuit ---
GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL")          # vide = choix automatique d'un modèle « flash »

# --- Voix off ---
ELEVENLABS_API_KEY = env("ELEVENLABS_API_KEY")   # optionnel (payant au-delà du quota gratuit)
TTS_VOICE = {
    "en": env("TTS_VOICE_EN", "en-US-AndrewMultilingualNeural"),
    "fr": env("TTS_VOICE_FR", "fr-FR-VivienneMultilingualNeural"),
}
TTS_RATE = env("TTS_RATE", "+5%")
# Voix de secours si la voix choisie est indisponible (avant gTTS, très robotique)
TTS_BACKUP = {"en": "en-US-AvaMultilingualNeural", "fr": "fr-FR-RemyMultilingualNeural"}

# --- Habillage vidéo ---
FONT = env("VIDEO_FONT", "Liberation Sans")
BRAND_HANDLE = env("BRAND_HANDLE")          # ex. @mon_compte (affiché en bas de la vidéo)

# --- YouTube ---
ENABLE_YOUTUBE = env_bool("ENABLE_YOUTUBE", True)
YT_TOKEN_JSON = env("YT_TOKEN_JSON")        # contenu JSON produit par tools/get_youtube_token.py
YT_TOKEN_JSON_EN = env("YT_TOKEN_JSON_EN")   # facultatif : 2e chaîne YouTube (anglais)
YT_TOKEN_FILE_EN = os.path.join(ROOT, "config", "token_en.json")
PUBLISH_AT = env("PUBLISH_AT", "07:30")    # heure de publication (heure de Toronto), vide = immédiat
YT_TOKEN_FILE = env("YT_TOKEN_FILE", os.path.join(ROOT, "config", "token.json"))
YT_PRIVACY = env("YT_PRIVACY", "public")
YT_CATEGORY_ID = env("YT_CATEGORY_ID", "27")

# --- Instagram ---
ENABLE_INSTAGRAM = env_bool("ENABLE_INSTAGRAM", True)
ENABLE_FACEBOOK = env_bool("ENABLE_FACEBOOK", True)   # Page Facebook reliée au compte Instagram
IG_USER_ID = env("IG_USER_ID")
IG_ACCESS_TOKEN = env("IG_ACCESS_TOKEN")
IG_LANG = env("IG_LANG", "fr")              # langue de la vidéo publiée en Reel
IG_API_HOST = env("IG_API_HOST", "graph.facebook.com")
META_API_VERSION = env("META_API_VERSION", "v27.0")
# "auto" : Reel automatique sauf si un post manuel est prévu ce jour-là dans data/posts.csv
# "always" : Reel automatique en plus du post manuel ; "never" : seulement les posts manuels
IG_AUTO_REEL = env("IG_AUTO_REEL", "auto").lower()
