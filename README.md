# Social Autopilot : un Short et un Reel par jour, automatiquement et gratuitement

Chaque matin, vers 6 h 30 (heure de Toronto), GitHub Actions lance le pipeline :

1. **Thème du jour**, pour professionnels et entrepreneurs : rotation email, meetings, writing, research, planning, sales, automation, data. On peut imposer un thème avec `data/calendar.csv`.
2. **Texte** : Gemini (palier gratuit) écrit **un cas concret** par vidéo : un problème de travail, un outil, 3 étapes précises (quoi cliquer, quelle consigne taper) et le résultat. Chaque langue est rédigée séparément, et le français est refusé s'il contient de l'anglais. Le robot évite ce qui a déjà été publié (`data/history.json`). Sans clé ou en cas de panne, la banque hors-ligne prend le relais.
3. **Voix off** : Microsoft Edge TTS, avec des voix neuronales gratuites et sans clé. gTTS sert de secours.
4. **Vidéo** : format 1080×1920, fond aux couleurs du thème, sous-titres calés sur la voix, ton @pseudo en bas.
5. **YouTube Shorts** : une vidéo par langue.
6. **Instagram Reel** : la vidéo française, envoyée directement à Meta, donc aucun hébergement de fichiers n'est nécessaire.
7. **Historique** : le run est enregistré et les vidéos restent téléchargeables 7 jours dans l'onglet *Actions*.

| Service | Coût |
|---|---|
| GitHub Actions (dépôt privé) | Gratuit jusqu'à 2 000 min/mois. Un run prend environ 4 min, soit environ 120 min/mois. |
| Gemini API | Palier gratuit (2 appels par jour) |
| Edge TTS / gTTS | Gratuit, sans clé |
| YouTube Data API | Gratuit (quota par défaut : 100 uploads par jour) |
| Meta Graph API | Gratuit |

---

## Mise en place (environ 45 min, une seule fois)

### 1. GitHub
1. Crée un compte sur github.com, puis un **dépôt privé** (par exemple `social-autopilot`).
2. Envoie tout le contenu de ce dossier dans le dépôt : glisser-déposer dans *Add file > Upload files*, GitHub Desktop, ou `git push`.
   Le fichier `.gitignore` empêche d'envoyer tes secrets (`.env`, `config/`).

### 2. Gemini (texte IA)
1. Va sur https://aistudio.google.com/apikey, puis *Create API key*.
2. Garde la clé pour l'étape 5 (secret `GEMINI_API_KEY`).

### 3. YouTube
1. https://console.cloud.google.com : crée un projet, puis *API et services > Bibliothèque*, et active **YouTube Data API v3**.
2. *Écran de consentement OAuth* : type **Externe**, ajoute ton adresse comme utilisateur test, puis clique sur **« Publier l'application » (En production)**.
   ⚠️ En mode « Test », le jeton expire au bout de 7 jours et la publication s'arrête.
   Google affichera « application non validée » : c'est normal, clique sur *Paramètres avancés > Continuer*.
3. *Identifiants > Créer > ID client OAuth > Application de bureau*. Télécharge le JSON et enregistre-le sous `config/client_secret.json` dans ce dossier, sur ton ordinateur.
4. Sur ton ordinateur :
   Dans Anaconda Prompt, crée un environnement dédié (pour ne pas toucher à tes autres projets) :
   ```
   conda create -n autopilot python=3.12 -y
   conda activate autopilot
   python -m pip install -r requirements.txt
   python tools/get_youtube_token.py
   ```
   Le script affiche un JSON. Copie-le en entier pour le secret `YT_TOKEN_JSON`.
5. ⚠️ **Audit YouTube.** Les vidéos envoyées par un projet API non audité sont **verrouillées en privé**, et on ne peut pas faire appel de ce verrouillage. Pour qu'elles soient publiques, remplis le formulaire gratuit *YouTube API Services – Audit and Quota Extension Form* (https://support.google.com/youtube/contact/yt_api_form) et choisis l'audit de conformité. En attendant, garde `YT_PRIVACY=private` : tu peux tester la chaîne complète sans rien perdre.

### 4. Instagram
Prérequis : un compte Instagram **Professionnel** (Business ou Créateur), une Page Facebook liée et une app Meta. Ton guide `Guide_Auto_Publication_Meta_API.docx` décrit déjà la création de l'app.

Le plus simple est un **jeton qui n'expire jamais** (utilisateur système) :
1. https://business.facebook.com > *Paramètres > Utilisateurs > Utilisateurs système* : clique sur *Ajouter* (rôle Admin).
2. *Attribuer des éléments* : ta Page, ton compte Instagram et ton app (contrôle total).
3. *Générer un jeton* : choisis l'app, l'expiration **Jamais** et les autorisations `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management`. Ce jeton servira pour `IG_ACCESS_TOKEN`.
4. Identifiant Instagram : ouvre https://developers.facebook.com/tools/explorer avec ce jeton et appelle
   `me/accounts?fields=instagram_business_account{id,username}`. Le `id` affiché servira pour `IG_USER_ID`.

> Si tu utilises plutôt un jeton « longue durée » (60 jours), il faudra le remplacer tous les 2 mois. Le run t'avertira par un échec quand il aura expiré.

### 5. Ajouter les secrets dans GitHub
Dans le dépôt : *Settings > Secrets and variables > Actions > New repository secret*.

| Secret | Valeur |
|---|---|
| `GEMINI_API_KEY` | la clé de l'étape 2 |
| `YT_TOKEN_JSON` | le JSON de l'étape 3.4 |
| `IG_USER_ID` | l'id de l'étape 4.4 |
| `IG_ACCESS_TOKEN` | le jeton de l'étape 4.3 |

Facultatif, dans l'onglet **Variables** du même écran :

| Variable | Défaut | Rôle |
|---|---|---|
| `BRAND_HANDLE` | (vide) | pseudo affiché sur la vidéo, par exemple `@mon_compte` |
| `YT_PRIVACY` | `public` | mets `private` tant que l'audit YouTube n'est pas accepté |
| `LANGS` | `en,fr` | langues générées (une vidéo par langue sur YouTube) |
| `IG_LANG` | `fr` | langue de la vidéo publiée en Reel |
| `TTS_VOICE_FR` | `fr-FR-VivienneMultilingualNeural` | voix française ; écoute les choix avec `python tools/voice_samples.py` |
| `TTS_VOICE_EN` | `en-US-AndrewMultilingualNeural` | voix anglaise |
| `ENABLE_YOUTUBE` / `ENABLE_INSTAGRAM` | `true` | `false` pour couper une plateforme |
| `IG_AUTO_REEL` | `auto` | `auto` : Reel sauf si un post manuel est prévu ce jour-là dans `data/posts.csv` ; `always` ; `never` |

### 6. Tester, puis laisser tourner
1. Onglet **Actions > Publication quotidienne > Run workflow**. La case « Simulation » est cochée par défaut.
   Ouvre ensuite le run : en bas, l'artefact `videos-…` contient les vidéos et leurs textes.
2. Si le résultat te convient, relance-le avec la case décochée pour publier pour de vrai.
3. Ensuite, c'est automatique chaque matin. GitHub t'envoie un courriel si un run échoue.

---

## Ajustements courants
- **Heure de publication** : ligne `cron` dans `.github/workflows/daily.yml`, en heure UTC. `30 11 * * *` correspond à 6 h 30 l'hiver et 7 h 30 l'été à Toronto.
- **Imposer un thème** : crée `data/calendar.csv` avec les colonnes `date,theme` (par exemple `2027-01-10,jobsearch`).
- **Posts Instagram manuels** (images, carrousels) : `data/posts.csv`, comme dans l'outil d'origine. Seules les lignes avec de vraies URL `https://` publiques sont publiées, les autres sont ignorées.
- **Vérifier la config en local** (après `conda activate autopilot`) : copie `.env.example` en `.env`, remplis-le, puis lance `python tools/check_setup.py`.
- **Choisir une voix** : `python tools/voice_samples.py` (ou `en`) crée des échantillons MP3 dans `output/voix/`.
- **Générer une vidéo en local sans publier** : `python -m autopilot.main --dry-run` (il faut ffmpeg).
- **Pause** : *Actions > Publication quotidienne > ⋯ > Disable workflow*.

## Structure
```
autopilot/
  main.py        orchestrateur (thème → texte → voix → vidéo → publication → historique)
  content.py     génération du texte (Gemini, repli banque)
  bank.py        banque de hacks hors-ligne (reprise de l'outil d'origine)
  tts.py         voix off (ElevenLabs si clé, sinon Edge TTS, sinon gTTS)
  video.py       sous-titres + montage ffmpeg 1080×1920
  youtube.py     upload YouTube sans interaction
  instagram.py   Reel par upload direct + posts manuels par URL
tools/
  get_youtube_token.py   autorisation YouTube (une fois, sur ton ordinateur)
  check_setup.py         vérification des clés
data/
  history.json   historique (mis à jour par le robot)
  posts.csv      posts Instagram manuels (optionnel)
.github/workflows/daily.yml   planification quotidienne
```
