# -*- coding: utf-8 -*-
"""
Upload YouTube (Data API v3), sans interaction
==============================================
Le jeton OAuth (avec refresh_token) est créé UNE fois sur ton ordinateur par
tools/get_youtube_token.py, puis collé dans le secret GitHub YT_TOKEN_JSON.
"""
import json
import os

from . import config

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def is_configured():
    return bool(config.YT_TOKEN_JSON or os.path.exists(config.YT_TOKEN_FILE))


def has_channel(lang):
    """Une chaîne dédiée existe pour cette langue (2e jeton) ?"""
    return lang == "en" and bool(config.YT_TOKEN_JSON_EN or os.path.exists(config.YT_TOKEN_FILE_EN))


def _token_info(lang=None):
    if lang == "en" and config.YT_TOKEN_JSON_EN:
        return json.loads(config.YT_TOKEN_JSON_EN)
    if lang == "en" and os.path.exists(config.YT_TOKEN_FILE_EN):
        with open(config.YT_TOKEN_FILE_EN, encoding="utf-8") as f:
            return json.load(f)
    if config.YT_TOKEN_JSON:
        return json.loads(config.YT_TOKEN_JSON)
    with open(config.YT_TOKEN_FILE, encoding="utf-8") as f:
        return json.load(f)


_SERVICES = {}


def _service(lang=None):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    key = "en" if has_channel(lang) else "main"
    if key in _SERVICES:
        return _SERVICES[key]
    creds = Credentials.from_authorized_user_info(_token_info(lang), SCOPES)
    if not creds.valid:
        try:
            creds.refresh(Request())
        except Exception as e:
            raise RuntimeError(
                "Jeton YouTube refusé (expiré ou révoqué). Si l'écran de consentement "
                "OAuth est en mode « Test », les jetons expirent après 7 jours : passe-le "
                "« En production », puis relance tools/get_youtube_token.py. "
                f"Détail : {e}")
    _SERVICES[key] = build("youtube", "v3", credentials=creds, cache_discovery=False)
    return _SERVICES[key]


def set_thumbnail(video_id, png, lang=None):
    """Miniature personnalisée (la chaîne doit être validée par téléphone sur YouTube)."""
    from googleapiclient.http import MediaFileUpload
    _service(lang).thumbnails().set(videoId=video_id, media_body=MediaFileUpload(png, mimetype="image/png")).execute()
    print("   ✓ YouTube : miniature ajoutée")


def upload(file_path, title, description, tags, privacy=None, lang=None):
    from googleapiclient.http import MediaFileUpload

    body = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": tags[:30], "categoryId": config.YT_CATEGORY_ID},
        "status": {"privacyStatus": privacy or config.YT_PRIVACY,
                   "selfDeclaredMadeForKids": False},
    }
    req = _service(lang).videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(file_path, chunksize=-1, resumable=True, mimetype="video/mp4"))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    print(f"   ✓ YouTube : https://youtu.be/{resp['id']}")
    return resp["id"]
