# -*- coding: utf-8 -*-
"""
Preuve visuelle : capture d'écran de la page source ou du site de l'outil
=========================================================================
Utilise Playwright (Chromium sans interface). Si la capture échoue, la vidéo
utilise simplement le fond de couleur : rien ne bloque la publication.
"""
import os

REJECT_WORDS = ["Reject all", "Reject All", "Decline", "Tout refuser", "Refuser tout",
                "Refuser", "Only necessary", "Necessary only", "Continuer sans accepter"]


def screenshot(url, out_path, width=1280, height=900):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("   ⚠ Playwright absent : pas de capture d'écran")
        return None
    try:
        with sync_playwright() as p:
            kw = {"args": ["--no-sandbox"]}
            if os.getenv("PW_CHANNEL"):
                kw["channel"] = os.environ["PW_CHANNEL"]
            browser = p.chromium.launch(**kw)
            page = browser.new_page(viewport={"width": width, "height": height},
                                    device_scale_factor=1, locale="fr-CA")
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2500)
            # bandeau de cookies : on choisit toujours le refus (option la plus discrète)
            for word in REJECT_WORDS:
                try:
                    btn = page.get_by_role("button", name=word, exact=False)
                    if btn.count():
                        btn.first.click(timeout=1500)
                        page.wait_for_timeout(800)
                        break
                except Exception:
                    pass
            page.screenshot(path=out_path, clip={"x": 0, "y": 0, "width": width, "height": height})
            browser.close()
        if os.path.getsize(out_path) < 5000:
            return None
        print(f"   Capture : {url}")
        return out_path
    except Exception as e:
        print(f"   ⚠ capture impossible ({url}) : {str(e)[:100]}")
        return None


def _pixabay(query, out_path, n, orientation):
    import requests
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not key:
        return None
    r = requests.get("https://pixabay.com/api/", timeout=20, params={
        "key": key, "q": query[:100], "image_type": "photo", "safesearch": "true", "per_page": 10,
        "orientation": "horizontal" if orientation == "landscape" else "vertical", "min_width": 1280})
    r.raise_for_status()
    hits = r.json().get("hits", [])
    if not hits:
        return None
    p = hits[n % len(hits)]
    img = requests.get(p.get("largeImageURL") or p["webformatURL"], timeout=30)
    img.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(img.content)
    return out_path, f"Image : {p.get('user', '')} / Pixabay"


def _pexels(query, out_path, n, orientation):
    import requests
    key = os.getenv("PEXELS_API_KEY", "").strip()
    if not key:
        return None
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key}, timeout=20,
                     params={"query": query, "per_page": 6, "orientation": orientation})
    r.raise_for_status()
    photos = r.json().get("photos", [])
    if not photos:
        return None
    p = photos[n % len(photos)]
    img = requests.get(p["src"].get("large2x") or p["src"]["large"], timeout=30)
    img.raise_for_status()
    with open(out_path, "wb") as f:
        f.write(img.content)
    return out_path, f"Photo : {p.get('photographer', '')} / Pexels"


def pexels_photo(query, out_path, n=0, orientation="landscape"):
    """Photo d'illustration libre de droits : Pixabay (PIXABAY_API_KEY) ou Pexels (PEXELS_API_KEY),
    clés gratuites et facultatives. Renvoie (chemin, crédit) ou None."""
    if not query:
        return None
    for name, fn in (("Pixabay", _pixabay), ("Pexels", _pexels)):
        try:
            res = fn(query, out_path, n, orientation)
            if res:
                return res
        except Exception as e:
            print(f"   ⚠ {name} ({query}) : {str(e)[:80]}")
    return None
