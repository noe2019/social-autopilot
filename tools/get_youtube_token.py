#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
À lancer UNE SEULE FOIS sur ton ordinateur pour autoriser l'upload YouTube.

  Chaîne principale (français) :
    python tools/get_youtube_token.py
    → écrit config/token.json  → secret GitHub YT_TOKEN_JSON

  2e chaîne (anglais) :
    python tools/get_youtube_token.py --lang en
    → à l'écran Google, choisis la chaîne ANGLAISE dans la liste des comptes/chaînes
    → écrit config/token_en.json  → secret GitHub YT_TOKEN_JSON_EN

Pour copier le jeton sans l'afficher (Windows) :
    type config\\token_en.json | clip
puis colle-le dans le secret GitHub. Ne partage jamais ce fichier.
"""
import argparse
import os
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRET = os.path.join(ROOT, "config", "client_secret.json")
# envoi des vidéos + playlists + lecture des statistiques (YouTube Analytics)
SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube",
          "https://www.googleapis.com/auth/yt-analytics.readonly"]

ap = argparse.ArgumentParser()
ap.add_argument("--lang", choices=["main", "en"], default="main",
                help="en = jeton de la 2e chaîne (anglais)")
a = ap.parse_args()
token = os.path.join(ROOT, "config", "token_en.json" if a.lang == "en" else "token.json")
secret_name = "YT_TOKEN_JSON_EN" if a.lang == "en" else "YT_TOKEN_JSON"

if not os.path.exists(SECRET):
    sys.exit(f"Fichier introuvable : {SECRET}\n(voir README, étape YouTube)")

if a.lang == "en":
    print("À l'écran Google : choisis la chaîne ANGLAISE (compte de marque) dans la liste.\n")
flow = InstalledAppFlow.from_client_secrets_file(SECRET, SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent select_account")
if not creds.refresh_token:
    sys.exit("Pas de refresh_token reçu : révoque l'accès de l'app dans ton compte Google "
             "(myaccount.google.com > Sécurité > Applications tierces) puis relance.")
with open(token, "w", encoding="utf-8") as f:
    f.write(creds.to_json())
# vérifie tout de suite sur quelle chaîne ce jeton publiera
try:
    from googleapiclient.discovery import build
    ch = build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(
        part="snippet", mine=True).execute().get("items", [{}])[0]
    name = ch.get("snippet", {}).get("title", "?")
    print(f"\n→ Ce jeton publiera sur la chaîne : « {name} »")
    if a.lang == "en" and "EN" not in name.upper().split():
        print("⚠ Ce n'est pas la chaîne anglaise ! Relance la commande et, à l'écran Google,"
              " clique sur la ligne « Hackia Daily EN » (pas sur ton adresse courriel).")
except Exception as e:
    print(f"(chaîne non vérifiée : {e})")
rel = os.path.relpath(token, ROOT)
print(f"\n✓ Jeton enregistré dans {rel}")
print(f"Copie-le sans l'afficher :  type {rel.replace('/', chr(92))} | clip")
print(f"puis colle-le dans le secret GitHub {secret_name}.")
