#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
À lancer UNE SEULE FOIS sur ton ordinateur pour autoriser l'upload YouTube.

  1. Place ton fichier OAuth « Application de bureau » dans config/client_secret.json
  2. pip install google-auth-oauthlib
  3. python tools/get_youtube_token.py
     → ton navigateur s'ouvre, connecte-toi avec le compte de la chaîne, accepte.
  4. Le script écrit config/token.json et affiche son contenu :
     copie TOUT le JSON affiché dans le secret GitHub « YT_TOKEN_JSON ».

Ne partage jamais ce JSON : il permet de publier sur ta chaîne.
"""
import os
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRET = os.path.join(ROOT, "config", "client_secret.json")
TOKEN = os.path.join(ROOT, "config", "token.json")
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]

if not os.path.exists(SECRET):
    sys.exit(f"Fichier introuvable : {SECRET}\n(voir README, étape YouTube)")

flow = InstalledAppFlow.from_client_secrets_file(SECRET, SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
if not creds.refresh_token:
    sys.exit("Pas de refresh_token reçu : révoque l'accès de l'app dans ton compte Google "
             "(myaccount.google.com > Sécurité > Applications tierces) puis relance.")
with open(TOKEN, "w", encoding="utf-8") as f:
    f.write(creds.to_json())
print("\n✓ Jeton enregistré dans config/token.json")
print("Copie la ligne ci-dessous dans le secret GitHub YT_TOKEN_JSON :\n")
print(creds.to_json())
