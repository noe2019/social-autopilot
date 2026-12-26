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
# Autorisations complètes (tools/get_youtube_token.py) : envoi + playlists + lecture des statistiques
FULL_SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
               "https://www.googleapis.com/auth/youtube",
               "https://www.googleapis.com/auth/yt-analytics.readonly"]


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
    creds = _creds(lang)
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


_CREDS = {}


def _creds(lang=None):
    """Identifiants du jeton tels qu'ils ont été accordés (sans redemander d'autorisations)."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    key = "en" if has_channel(lang) else "main"
    if key not in _CREDS:
        info = _token_info(lang)
        creds = Credentials.from_authorized_user_info(info, info.get("scopes") or SCOPES)
        if not creds.valid:
            creds.refresh(Request())
        _CREDS[key] = creds
    return _CREDS[key]


def granted(lang=None):
    """Autorisations accordées au jeton de cette chaîne."""
    try:
        return set(_token_info(lang).get("scopes") or [])
    except Exception:
        return set()


def can(feature, lang=None):
    g = granted(lang)
    if feature == "playlists":
        return "https://www.googleapis.com/auth/youtube" in g or "https://www.googleapis.com/auth/youtube.force-ssl" in g
    if feature == "analytics":
        return "https://www.googleapis.com/auth/yt-analytics.readonly" in g
    return True


def channel_of(lang=None):
    """(id, nom) de la chaîne à laquelle ce jeton publie vraiment."""
    if not can("playlists", lang):
        return None, "inconnu (autorisation de lecture absente)"
    r = _service(lang).channels().list(part="snippet", mine=True).execute()
    it = (r.get("items") or [{}])[0]
    return it.get("id"), it.get("snippet", {}).get("title", "?")


def add_to_playlist(video_id, title, lang=None):
    """Range la vidéo dans la playlist de sa série (créée si besoin, publique)."""
    import json as _json
    if not can("playlists", lang):
        return None
    path = os.path.join(config.DATA_DIR, "playlists.json")
    cache = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cache = _json.load(f)
    key = f"{'en' if has_channel(lang) else 'main'}|{lang}|{title}"
    yt = _service(lang)
    pid = cache.get(key)
    if not pid:
        res = yt.playlists().insert(part="snippet,status", body={
            "snippet": {"title": title[:150], "defaultLanguage": lang or "fr"},
            "status": {"privacyStatus": "public"}}).execute()
        pid = res["id"]
        cache[key] = pid
        with open(path, "w", encoding="utf-8") as f:
            _json.dump(cache, f, ensure_ascii=False, indent=1)
    yt.playlistItems().insert(part="snippet", body={"snippet": {
        "playlistId": pid, "resourceId": {"kind": "youtube#video", "videoId": video_id}}}).execute()
    print(f"   ✓ YouTube : ajoutée à la playlist « {title} »")
    return pid


def video_stats(lang=None, days=28):
    """Statistiques par vidéo de la chaîne (YouTube Analytics) : {id: {...}}."""
    import datetime as _dt
    from googleapiclient.discovery import build
    if not can("analytics", lang):
        return None
    ya = build("youtubeAnalytics", "v2", credentials=_creds(lang), cache_discovery=False)
    end = _dt.date.today()
    start = end - _dt.timedelta(days=days)
    res = ya.reports().query(ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat(),
                             metrics="views,averageViewPercentage,averageViewDuration,likes,comments,shares,"
                                     "subscribersGained",
                             dimensions="video", sort="-views", maxResults=200).execute()
    cols = [h["name"] for h in res.get("columnHeaders", [])]
    out = {}
    for row in res.get("rows", []) or []:
        r = dict(zip(cols, row))
        out[r.pop("video")] = r
    return out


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
