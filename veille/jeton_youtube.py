#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""À lancer UNE fois sur ton ordinateur, dans le dossier du dépôt :
    python -m veille.jeton_youtube
À l'écran Google, choisis la chaîne « La Quatrième Veille ». Le jeton est enregistré dans
config/token_veille.json (jamais envoyé sur GitHub) ; copie-le dans le secret YT_TOKEN_JSON_VEILLE :
    type config\\token_veille.json | clip"""
import os
import sys

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRET = os.path.join(RACINE, "config", "client_secret.json")
JETON = os.path.join(RACINE, "config", "token_veille.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube",
          "https://www.googleapis.com/auth/youtube.force-ssl"]          # force-ssl : envoi des sous-titres


def main():
    if not os.path.exists(SECRET):
        sys.exit(f"Fichier introuvable : {SECRET} (le même que pour Ma Minute avec Dieu)")
    creds = InstalledAppFlow.from_client_secrets_file(SECRET, SCOPES).run_local_server(
        port=0, access_type="offline", prompt="consent select_account")
    if not creds.refresh_token:
        sys.exit("Google n'a pas donné de jeton durable : relance la commande.")
    ch = (build("youtube", "v3", credentials=creds, cache_discovery=False).channels().list(part="snippet", mine=True).execute().get("items") or [{}])[0]
    nom = ch.get("snippet", {}).get("title", "?")
    if "quatri" not in nom.lower() or "veille" not in nom.lower():
        sys.exit(f"Tu as choisi « {nom} ». Relance et choisis « La Quatrième Veille ». Rien n'a été enregistré.")
    with open(JETON, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
    print(f"✓ Jeton de « {nom} » enregistré dans config/token_veille.json")
    print("Copie-le :  type config\\token_veille.json | clip   puis colle-le dans le secret YT_TOKEN_JSON_VEILLE")


if __name__ == "__main__":
    main()
