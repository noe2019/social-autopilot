# -*- coding: utf-8 -*-
"""
Publication Instagram (Meta Graph API)
======================================
- Reel automatique : la vidéo générée est envoyée DIRECTEMENT à Meta
  (upload « resumable ») → aucun hébergement de fichiers nécessaire.
- Posts manuels (data/posts.csv) : images / carrousels / reels à partir
  d'URL publiques, comme dans l'outil d'origine.
"""
import csv
import os
import time

import requests

from . import config


class PublishError(Exception):
    pass


def _base():
    return f"https://{config.IG_API_HOST}/{config.META_API_VERSION}"


def is_configured():
    return bool(config.IG_USER_ID and config.IG_ACCESS_TOKEN)


def _check(r):
    data = r.json() if r.content else {}
    if r.status_code >= 400 or (isinstance(data, dict) and "error" in data):
        err = data.get("error", {}) if isinstance(data, dict) else {}
        msg = err.get("message", r.text[:300])
        if err.get("code") == 190:
            msg = ("Jeton Instagram expiré ou invalide — génère-en un nouveau "
                   "(voir README, étape Instagram) et mets à jour le secret IG_ACCESS_TOKEN. " + msg)
        raise PublishError(f"{r.status_code} {msg} (code={err.get('code')})")
    return data


def _post(path, payload):
    r = requests.post(f"{_base()}/{path}",
                      data={**payload, "access_token": config.IG_ACCESS_TOKEN}, timeout=120)
    return _check(r)


def _get(path, params):
    r = requests.get(f"{_base()}/{path}",
                     params={**params, "access_token": config.IG_ACCESS_TOKEN}, timeout=60)
    return _check(r)


def account_name():
    return _get(config.IG_USER_ID, {"fields": "username"}).get("username")


def _wait(creation_id, max_checks=72, interval=5):
    for _ in range(max_checks):
        st = _get(creation_id, {"fields": "status_code,status"})
        code = st.get("status_code")
        if code in ("FINISHED", "PUBLISHED"):
            return
        if code in ("ERROR", "EXPIRED"):
            raise PublishError(f"Traitement Meta en échec : {st.get('status')}")
        time.sleep(interval)
    raise PublishError("Délai dépassé : la vidéo n'est pas prête après 6 min.")


def _publish(creation_id):
    res = _post(f"{config.IG_USER_ID}/media_publish", {"creation_id": creation_id})
    print(f"   ✓ Instagram : publié (media id {res.get('id')})")
    return res.get("id")


def publish_reel_file(video_path, caption, attempts=3):
    """Reel à partir d'un fichier local, avec nouvelles tentatives.

    Meta renvoie parfois « ProcessingFailedError » ou une erreur de traitement
    passagère : on recommence alors avec un nouveau conteneur, après une pause.
    Un jeton invalide (code 190) ou une erreur de permission ne sont pas retentés.
    """
    last = None
    for i in range(1, attempts + 1):
        try:
            return _publish_reel_once(video_path, caption)
        except PublishError as e:
            last = e
            if "code=190" in str(e) or "code=10)" in str(e) or "code=200)" in str(e) or i == attempts:
                break
            pause = 30 * i
            print(f"   … Instagram : échec ({e}) — nouvelle tentative {i + 1}/{attempts} dans {pause} s")
            time.sleep(pause)
    raise last


def _publish_reel_once(video_path, caption):
    """Reel à partir d'un fichier local (upload direct, sans hébergement)."""
    init = _post(f"{config.IG_USER_ID}/media",
                 {"media_type": "REELS", "upload_type": "resumable",
                  "caption": caption, "share_to_feed": "true"})
    cid = init["id"]
    uri = init.get("uri") or \
        f"https://rupload.facebook.com/ig-api-upload/{config.META_API_VERSION}/{cid}"
    with open(video_path, "rb") as f:
        payload = f.read()               # envoi en un seul bloc (plus fiable que le flux)
    time.sleep(3)                         # laisse le conteneur se créer côté Meta
    r = requests.post(uri, data=payload, timeout=600, headers={
        "Authorization": f"OAuth {config.IG_ACCESS_TOKEN}",
        "Content-Type": "application/octet-stream",
        "offset": "0", "file_size": str(len(payload))})
    up = _check(r)
    if isinstance(up, dict) and up.get("success") is False:
        raise PublishError(f"Upload refusé : {up}")
    print("   … vidéo envoyée, traitement Meta en cours")
    _wait(cid)
    return _publish(cid)


def _safe_copy(video_path):
    """Réencode selon les recommandations Reels : H.264 High 4.1, 30 i/s, GOP fermé de 2 s,
    débit plafonné, AAC 48 kHz 128 kb/s."""
    import subprocess
    out = video_path.replace(".mp4", "_ig.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", video_path, "-c:v", "libx264", "-profile:v", "high",
                    "-level", "4.1", "-pix_fmt", "yuv420p", "-r", "30", "-g", "60", "-keyint_min", "60",
                    "-sc_threshold", "0", "-b:v", "6M", "-maxrate", "8M", "-bufsize", "12M",
                    "-c:a", "aac", "-ar", "48000", "-ac", "2", "-b:a", "128k", "-movflags", "+faststart", out],
                   check=True)
    return out


def publish_reel_url(url, caption):
    """Reel à partir d'une adresse publique de la vidéo (Meta la télécharge lui-même)."""
    c = _post(f"{config.IG_USER_ID}/media", {"media_type": "REELS", "video_url": url,
                                             "caption": caption, "share_to_feed": "true"})
    _wait(c["id"])
    return _publish(c["id"])


def publish_reel_fallback(video_path, caption, fb_video_id=None):
    """Secours si l'envoi direct échoue : 1) la même vidéo, hébergée par Facebook ;
    2) envoi direct d'une copie réencodée au format Reels le plus strict."""
    errs = []
    if fb_video_id:
        try:
            from . import facebook
            url = facebook.source_url(fb_video_id)
            if url:
                mid = publish_reel_url(url, caption)
                print(f"   ✓ Instagram : publié via la vidéo Facebook (media id {mid})")
                return mid
        except Exception as e:
            errs.append(f"via Facebook : {str(e)[:160]}")
            print(f"   ⚠ Instagram via Facebook : {e}")
    try:
        safe = _safe_copy(video_path)
        mid = publish_reel_file(safe, caption, attempts=2)
        print(f"   ✓ Instagram : publié après réencodage (media id {mid})")
        return mid
    except Exception as e:
        errs.append(f"réencodé : {str(e)[:160]}")
    raise PublishError(" ; ".join(errs))


# ---- posts manuels à partir d'URL publiques (data/posts.csv) -------------- #
def _publish_from_urls(fmt, urls, caption):
    if fmt in ("image", "photo", "citation"):
        c = _post(f"{config.IG_USER_ID}/media", {"image_url": urls[0], "caption": caption})
    elif fmt in ("carousel", "carrousel"):
        if not 2 <= len(urls) <= 10:
            raise PublishError("Un carrousel demande 2 à 10 médias.")
        kids = [_post(f"{config.IG_USER_ID}/media",
                      {"image_url": u, "is_carousel_item": "true"})["id"] for u in urls]
        c = _post(f"{config.IG_USER_ID}/media",
                  {"media_type": "CAROUSEL", "children": ",".join(kids), "caption": caption})
    elif fmt in ("reel", "reels", "video", "vidéo"):
        c = _post(f"{config.IG_USER_ID}/media",
                  {"media_type": "REELS", "video_url": urls[0], "caption": caption,
                   "share_to_feed": "true"})
    else:
        raise PublishError(f"Format inconnu : {fmt}")
    _wait(c["id"])
    return _publish(c["id"])


def manual_posts_for(date_iso):
    """Lignes de data/posts.csv prévues ce jour-là, avec de vraies URL publiques."""
    if not os.path.exists(config.POSTS_PATH):
        return [], []
    with open(config.POSTS_PATH, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    todo = []
    for r in rows:
        urls = [u.strip() for u in (r.get("media_urls") or "").split(",") if u.strip()]
        if ((r.get("date") or "").strip() == date_iso
                and (r.get("status") or "").strip().lower() != "published"
                and urls and all(u.startswith("https://") for u in urls)
                and not any("ton-hebergement.com" in u for u in urls)):
            todo.append(r)
    return rows, todo


def publish_manual(row):
    caption = (row.get("caption") or "").replace("\\n", "\n").strip()
    tags = (row.get("hashtags") or "").strip()
    urls = [u.strip() for u in row["media_urls"].split(",") if u.strip()]
    return _publish_from_urls((row.get("format") or "").strip().lower(), urls,
                              f"{caption}\n\n{tags}".strip())


def save_posts(rows):
    if rows:
        with open(config.POSTS_PATH, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
