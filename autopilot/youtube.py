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


def _service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    if config.YT_TOKEN_JSON:
        info = json.loads(config.YT_TOKEN_JSON)
    else:
        with open(config.YT_TOKEN_FILE, encoding="utf-8") as f:
            info = json.load(f)
    creds = Credentials.from_authorized_user_info(info, SCOPES)
    if not creds.valid:
        try:
            creds.refresh(Request())
        except Exception as e:
            raise RuntimeError(
                "Jeton YouTube refusé (expiré ou révoqué). Si l'écran de consentement "
                "OAuth est en mode « Test », les jetons expirent après 7 jours : passe-le "
                "« En production », puis relance tools/get_youtube_token.py. "
                f"Détail : {e}")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(file_path, title, description, tags, privacy=None):
    from googleapiclient.http import MediaFileUpload

    body = {
        "snippet": {"title": title[:100], "description": description[:4900],
                    "tags": tags[:30], "categoryId": config.YT_CATEGORY_ID},
        "status": {"privacyStatus": privacy or config.YT_PRIVACY,
                   "selfDeclaredMadeForKids": False},
    }
    req = _service().videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(file_path, chunksize=-1, resumable=True, mimetype="video/mp4"))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    print(f"   ✓ YouTube : https://youtu.be/{resp['id']}")
    return resp["id"]
