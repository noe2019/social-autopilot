#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Supprime définitivement des vidéos de la chaîne principale, après vérification.

  python tools/delete_videos.py ID1,ID2,... --channel UC...

Chaque vidéo n'est supprimée que si elle appartient bien à la chaîne indiquée.
Utilisé une fois pour retirer les vidéos anglaises publiées par erreur sur la chaîne française.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from autopilot import youtube  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("ids")
ap.add_argument("--channel", required=True, help="identifiant de la chaîne qui doit posséder les vidéos")
a = ap.parse_args()
ids = [x.strip() for x in a.ids.split(",") if x.strip()]
yt = youtube._service("fr")
cid, name = youtube.channel_of("fr")
if cid != a.channel:
    sys.exit(f"Le jeton principal publie sur « {name} » ({cid}), pas sur {a.channel} : arrêt.")
found = {it["id"]: it for it in yt.videos().list(part="snippet", id=",".join(ids), maxResults=50).execute()
         .get("items", [])}
ok = 0
for vid in ids:
    it = found.get(vid)
    if not it:
        print(f"– {vid} : introuvable (déjà supprimée ?)")
        continue
    sn = it["snippet"]
    if sn.get("channelId") != a.channel:
        print(f"✗ {vid} : appartient à une autre chaîne ({sn.get('channelTitle')}), non supprimée")
        continue
    yt.videos().delete(id=vid).execute()
    ok += 1
    print(f"✓ supprimée : {sn.get('title')} ({vid})")
print(f"\n{ok} vidéo(s) supprimée(s) sur « {name} ».")
