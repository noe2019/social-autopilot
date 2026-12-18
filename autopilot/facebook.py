# -*- coding: utf-8 -*-
"""
Publication sur la Page Facebook (publique)
===========================================
- Shorts et bandes-annonces → Reel Facebook (upload direct, sans hébergement).
- Vidéos longues 16:9 → vidéo publiée sur la Page.

Le jeton est celui de l'utilisateur système (secret IG_ACCESS_TOKEN). La Page est
trouvée automatiquement : celle qui est reliée au compte Instagram IG_USER_ID
(ou la variable FB_PAGE_ID si elle est définie). Le jeton doit inclure la
permission pages_manage_posts (voir README, étape Facebook).
"""
import os
import time

import requests

from . import config


class FBError(Exception):
    pass


def _base(host="graph.facebook.com"):
    return f"https://{host}/{config.META_API_VERSION}"


def _check(r):
    data = r.json() if r.content else {}
    if r.status_code >= 400 or (isinstance(data, dict) and "error" in data):
        err = data.get("error", {}) if isinstance(data, dict) else {}
        msg = err.get("message", r.text[:300])
        if err.get("code") in (10, 200, 3) or "pages_manage_posts" in msg:
            msg = ("Le jeton n'a pas le droit de publier sur la Page : ajoute la permission pages_manage_posts "
                   "au jeton de l'utilisateur système (README, étape Facebook). " + msg)
        raise FBError(f"{r.status_code} {msg} (code={err.get('code')})")
    return data


def is_configured():
    return bool(config.IG_ACCESS_TOKEN)


def granted_permissions():
    """Permissions accordées au jeton (None si l'API ne répond pas)."""
    try:
        r = requests.get(f"{_base()}/me/permissions", timeout=60,
                         params={"access_token": config.IG_ACCESS_TOKEN})
        data = _check(r).get("data", [])
        return {d["permission"] for d in data if d.get("status") == "granted"}
    except Exception:
        return None


_PAGE = {}


def page():
    """(page_id, page_token, nom) de la Page reliée au compte Instagram."""
    if _PAGE:
        return _PAGE["id"], _PAGE["token"], _PAGE["name"]
    r = requests.get(f"{_base()}/me/accounts", timeout=60, params={
        "fields": "id,name,access_token,instagram_business_account{id}",
        "access_token": config.IG_ACCESS_TOKEN, "limit": 100})
    pages = _check(r).get("data", [])
    want = os.getenv("FB_PAGE_ID", "").strip()
    chosen = None
    for p in pages:
        if want and p["id"] == want:
            chosen = p
        elif not want and (p.get("instagram_business_account") or {}).get("id") == config.IG_USER_ID:
            chosen = p
    chosen = chosen or (pages[0] if len(pages) == 1 else None)
    if not chosen or not chosen.get("access_token"):
        raise FBError("Page Facebook introuvable pour ce jeton (vérifie que la Page est attribuée à "
                      "l'utilisateur système, ou définis la variable FB_PAGE_ID).")
    _PAGE.update(id=chosen["id"], token=chosen["access_token"], name=chosen.get("name", ""))
    return _PAGE["id"], _PAGE["token"], _PAGE["name"]


def publish_reel(video_path, description):
    pid, token, _ = page()
    start = _check(requests.post(f"{_base()}/{pid}/video_reels", timeout=60,
                                 data={"upload_phase": "start", "access_token": token}))
    vid = start["video_id"]
    url = start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{config.META_API_VERSION}/{vid}"
    size = os.path.getsize(video_path)
    with open(video_path, "rb") as f:
        up = _check(requests.post(url, data=f, timeout=600, headers={
            "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)}))
    if isinstance(up, dict) and up.get("success") is False:
        raise FBError(f"Envoi refusé : {up}")
    _check(requests.post(f"{_base()}/{pid}/video_reels", timeout=120, data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": description[:2200], "access_token": token}))
    _wait(vid, token)
    print(f"   ✓ Facebook : Reel publié (id {vid})")
    return vid


def source_url(vid, tries=10):
    """Adresse de téléchargement de la vidéo hébergée par Facebook (une fois traitée)."""
    import time
    _, token, _ = page()
    for _ in range(tries):
        r = requests.get(f"{_base()}/{vid}", timeout=30, params={"fields": "source,status", "access_token": token})
        src = r.json().get("source") if r.ok else None
        if src:
            return src
        time.sleep(10)
    return None


def publish_video(video_path, title, description):
    """Vidéo longue publiée sur la Page (envoi direct jusqu'à 1 Go)."""
    pid, token, _ = page()
    with open(video_path, "rb") as f:
        res = _check(requests.post(f"{_base('graph-video.facebook.com')}/{pid}/videos", timeout=1800,
                                   data={"title": title[:250], "description": description[:5000],
                                         "published": "true", "access_token": token},
                                   files={"source": (os.path.basename(video_path), f, "video/mp4")}))
    vid = res.get("id")
    print(f"   ✓ Facebook : vidéo publiée (id {vid})")
    return vid


def _wait(vid, token, checks=40, interval=6):
    """Attend la fin du traitement (sans bloquer si l'état n'est pas lisible)."""
    for _ in range(checks):
        try:
            st = requests.get(f"{_base()}/{vid}", timeout=30,
                              params={"fields": "status", "access_token": token}).json().get("status", {})
        except Exception:
            return
        vs = st.get("video_status")
        if vs in ("ready", "published") or (st.get("publishing_phase") or {}).get("status") == "complete":
            return
        if vs == "error":
            raise FBError(f"Traitement Facebook en échec : {st}")
        time.sleep(interval)
