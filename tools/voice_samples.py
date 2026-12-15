#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Écouter les voix gratuites (Microsoft Edge TTS) avant d'en choisir une.

  conda activate autopilot
  python tools/voice_samples.py          # voix françaises
  python tools/voice_samples.py en       # voix anglaises

Les fichiers MP3 sont créés dans output/voix/. Écoute-les, puis mets le nom
de ta préférée dans la variable GitHub TTS_VOICE_FR (ou TTS_VOICE_EN).
"""
import os
import sys

import edge_tts

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output", "voix")

TEXT = {
    "fr": ("Tes réunions finissent sans que personne sache qui fait quoi ? "
           "Étape 1. Relie Otter à ton agenda pour qu'il rejoigne tes appels Zoom ou Teams. "
           "Étape 2. Après l'appel, partage le résumé et la liste des actions avec ton équipe."),
    "en": ("Your meetings end and nobody knows who does what? "
           "Step 1. Link Otter to your calendar so it joins your Zoom or Teams calls. "
           "Step 2. After the call, share the summary and action items with your team."),
}

VOICES = {
    "fr": [
        "fr-FR-VivienneMultilingualNeural",  # défaut actuel
        "fr-FR-RemyMultilingualNeural",
        "fr-FR-DeniseNeural",
        "fr-FR-HenriNeural",
        "fr-FR-EloiseNeural",
        "fr-CA-SylvieNeural",
        "fr-CA-JeanNeural",
        "fr-CA-ThierryNeural",
        "fr-CA-AntoineNeural",
    ],
    "en": [
        "en-US-AndrewMultilingualNeural",  # défaut actuel
        "en-US-AvaMultilingualNeural",
        "en-US-BrianMultilingualNeural",
        "en-US-EmmaMultilingualNeural",
        "en-US-ChristopherNeural",
        "en-GB-RyanNeural",
    ],
}

lang = (sys.argv[1] if len(sys.argv) > 1 else "fr").lower()
os.makedirs(OUT, exist_ok=True)
rate = os.getenv("TTS_RATE", "+5%")
print(f"Échantillons {lang.upper()} (débit {rate}) dans {OUT}\n")
for v in VOICES.get(lang, VOICES["fr"]):
    path = os.path.join(OUT, f"{v}.mp3")
    try:
        edge_tts.Communicate(TEXT[lang], v, rate=rate).save_sync(path)
        print(f"  ✓ {v}")
    except Exception as e:
        print(f"  ✗ {v} : indisponible ({str(e)[:80]})")
print("\nÉcoute les fichiers, puis crée la variable GitHub TTS_VOICE_"
      f"{lang.upper()} avec le nom de ta voix préférée.")
if os.name == "nt":
    os.startfile(OUT)
