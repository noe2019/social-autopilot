# -*- coding: utf-8 -*-
"""
Actualité IA : lecture des flux RSS / Atom
==========================================
Les sources sont listées dans data/feeds.txt (une URL par ligne, les sources
officielles d'abord). Une source en panne est simplement ignorée.
"""
import datetime as dt
import email.utils
import html
import os
import re
import xml.etree.ElementTree as ET

import requests

from . import config

UA = {"User-Agent": "Mozilla/5.0 (compatible; SocialAutopilot/1.0; +https://github.com)"}
FEEDS_PATH = os.path.join(config.DATA_DIR, "feeds.txt")
DEFAULT_FEEDS = [
    "https://openai.com/news/rss.xml",
    "https://blog.google/technology/ai/rss/",
    "https://blogs.microsoft.com/ai/feed/",
    "https://huggingface.co/blog/feed.xml",
    "https://techcrunch.com/category/artificial-intelligence/feed/",
    "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml",
]


def feeds():
    if os.path.exists(FEEDS_PATH):
        with open(FEEDS_PATH, encoding="utf-8") as f:
            urls = [l.strip() for l in f if l.strip() and not l.startswith("#")]
        if urls:
            return urls
    return DEFAULT_FEEDS


def _text(el, *names):
    for n in names:
        x = el.find(n)
        if x is not None:
            if x.text and x.text.strip():
                return x.text.strip()
            if x.get("href"):
                return x.get("href")
    return ""


def _date(s):
    if not s:
        return None
    try:
        d = email.utils.parsedate_to_datetime(s)
    except Exception:
        try:
            d = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d


def strip_html(s, limit=None):
    s = re.sub(r"(?is)<(script|style|nav|footer|header)[^>]*>.*?</\1>", " ", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit] if limit else s


def parse(xml_text, source):
    """Renvoie [{title, link, summary, published, source}] (RSS 2.0 ou Atom)."""
    xml_text = re.sub(r'\sxmlns(:\w+)?="[^"]+"', "", xml_text, count=0)  # ignore les espaces de noms
    xml_text = re.sub(r"<(/?)(\w+):(\w+)", r"<\1\2_\3", xml_text)
    xml_text = re.sub(r"\s(\w+):(\w+)=", r" \1_\2=", xml_text)
    root = ET.fromstring(xml_text.encode("utf-8"))
    items = root.findall(".//item") or root.findall(".//entry")
    out = []
    for it in items:
        link = _text(it, "link")
        if not link:
            ln = it.find("link")
            link = ln.get("href") if ln is not None else ""
        out.append({
            "title": strip_html(_text(it, "title")),
            "link": link.strip(),
            "summary": strip_html(_text(it, "description", "summary", "content", "content_encoded"), 800),
            "published": _date(_text(it, "pubDate", "published", "updated", "dc_date")),
            "source": source,
        })
    return [o for o in out if o["title"] and o["link"].startswith("http")]


def candidates(used_links, max_age_hours=72, limit=12):
    """Nouvelles récentes, non encore traitées, sources officielles en premier."""
    now = dt.datetime.now(dt.timezone.utc)
    found = []
    for rank, url in enumerate(feeds()):
        try:
            r = requests.get(url, headers=UA, timeout=20)
            r.raise_for_status()
            items = parse(r.text, re.sub(r"^https?://(www\.)?([^/]+).*", r"\2", url))
        except Exception as e:
            print(f"   ⚠ flux ignoré ({url}) : {str(e)[:80]}")
            continue
        for it in items:
            if it["link"] in used_links:
                continue
            if it["published"] and (now - it["published"]).total_seconds() > max_age_hours * 3600:
                continue
            it["rank"] = rank
            found.append(it)
    found.sort(key=lambda i: (i["rank"], -(i["published"].timestamp() if i["published"] else 0)))
    return found[:limit]


def article_text(url, limit=5000):
    """Texte brut de l'article (pour que l'IA s'appuie sur la source, pas sur sa mémoire)."""
    try:
        r = requests.get(url, headers=UA, timeout=25)
        r.raise_for_status()
        body = re.search(r"(?is)<(article|main)[^>]*>(.*?)</\1>", r.text)
        return strip_html(body.group(2) if body else r.text, limit)
    except Exception as e:
        print(f"   ⚠ article illisible : {str(e)[:80]}")
        return ""
