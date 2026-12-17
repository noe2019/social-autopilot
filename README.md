# Social Autopilot : un Short et un Reel par jour, automatiquement et gratuitement

Chaque matin, vers 6 h 30 (heure de Toronto), GitHub Actions publie selon ce **planning hebdomadaire** :

| Jour | Contenu | Format |
|---|---|---|
| Mardi | **Le guide complet** : une méthode ou un outil de A à Z | Vidéo longue 10-12 min, 16:9, chapitres |
| Jeudi | **L'actu IA de la semaine** : les 3 à 5 nouveautés utiles, lues dans les blogues officiels (`data/feeds.txt`) | Vidéo longue 10-12 min, 16:9, chapitres |
| Dimanche | **Le comparatif** : 3 outils pour un même besoin, verdict par profil | Vidéo longue 10-12 min, 16:9, chapitres |
| Lundi, mercredi, vendredi, samedi | **L'IA en 60 s** : un Short tiré d'un chapitre de la dernière vidéo longue, avec le lien vers la vidéo complète | Short vertical |

Les jours de vidéo longue, Instagram reçoit une **bande-annonce verticale** (le Reel du jour). Les autres jours, il reçoit le Short.
Tant qu'il n'existe pas encore de vidéo longue (ou si un format échoue), le robot publie à la place un Short « actu », « outil » ou « méthode ».

Vidéos longues : une image toutes les 5 à 10 secondes (capture de la source ou du site de l'outil, photo d'illustration, carte de chapitre), animée par un lent panoramique ; promesse dans les 15 premières secondes ; transition à la fin de chaque chapitre ; chapitres et sources dans la description. Pour plus de variété visuelle, copie ta clé gratuite sur https://pixabay.com/api/docs/ (connecté à ton compte) dans le secret `PIXABAY_API_KEY` (facultatif).

Pratiques reprises des chaînes IA sans visage les plus suivies : séries numérotées dans le titre, bandeau de série à l'écran, capture d'écran de la source ou du site de l'outil comme preuve visuelle, sous-titres en courtes phrases, barre de progression, chapitres dans la description de la vidéo longue.

Le reste du pipeline :
1. **Texte** : Gemini (palier gratuit), chaque langue rédigée séparément ; le français est refusé s'il contient de l'anglais. Pour l'actu, l'IA n'utilise que le texte de la source. Si un format est impossible un jour (pas de nouveauté, IA indisponible), le robot publie une méthode du jour.
2. **Voix off** : Microsoft Edge TTS (voix neuronales gratuites), gTTS en secours.
3. **YouTube** : une vidéo par langue. **Instagram** : le Reel français (bande-annonce les jours de vidéo longue). **Facebook** : le même Reel, ou la vidéo longue française sur la Page.
4. **Historique** (`data/history.json`) : évite les répétitions, numérote les épisodes, alimente le récap.

Réglages : variable `FORMAT_PLAN` (7 formats séparés par des virgules, du lundi au dimanche ; défaut `extrait,guide,extrait,hebdo,extrait,extrait,comparatif` ; formats disponibles : guide, hebdo, comparatif, extrait, actu, outil, methode, recap) ; colonne `format` dans `data/calendar.csv` pour imposer un format un jour précis.

| Service | Coût |
|---|---|
| GitHub Actions (dépôt privé) | Gratuit jusqu'à 2 000 min/mois. Un Short prend environ 5 min ; une vidéo longue (2 langues) 20 à 30 min. Environ 400 à 500 min/mois. |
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

### 4 bis. Facebook (Page publique)
Le robot publie aussi sur la Page Facebook reliée à ton compte Instagram : le Reel du jour, et la vidéo longue les mardis, jeudis et dimanches. Il réutilise le jeton Instagram, qui doit inclure la permission **`pages_manage_posts`** :
1. Dans ton app Meta : **Cas d'utilisation** > **Ajouter un cas d'utilisation** > **Gérer tout sur votre Page** (« Manage everything on your Page »), puis ajoute la permission `pages_manage_posts`.
2. Dans business.facebook.com > Utilisateurs système > `autopilot` > **Générer un nouveau jeton** : mêmes autorisations qu'avant **plus** `pages_manage_posts` (et `publish_video` si elle est proposée), expiration **Jamais**.
3. Remplace la valeur du secret `IG_ACCESS_TOKEN` par ce nouveau jeton.
La Page est trouvée automatiquement. Pour couper Facebook : variable `ENABLE_FACEBOOK` = `false`.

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
- **Heure de publication** : variable GitHub `PUBLISH_AT` (heure de Toronto, `07:30` par défaut). Le robot est déclenché plusieurs fois chaque matin, car GitHub peut prendre des heures de retard ; le premier lancement prépare les vidéos puis attend cette heure pour publier, les suivants s'arrêtent tout seuls.
- **Musique de fond** : dépose 8 à 10 morceaux calmes (mp3) dans `assets/music/`. Le robot en choisit un par vidéo, à volume bas, baissé sous la voix (variable `MUSIC_VOLUME`, `0.16` par défaut). Source conseillée : Pixabay Music (usage commercial permis, sans crédit ; garde la page de licence en cas de réclamation Content ID). Sans morceau, les vidéos sortent sans musique.
- **Miniatures** : créées automatiquement pour les vidéos longues. YouTube ne les accepte que si la chaîne est validée par téléphone (YouTube Studio > Paramètres > Chaîne > Fonctionnalités).
- **2e chaîne en anglais** : crée la chaîne, puis `python tools/get_youtube_token.py --lang en` (choisis la chaîne anglaise à l'écran Google) et colle `config/token_en.json` dans le secret `YT_TOKEN_JSON_EN`. Sans ce secret, l'anglais reste sur la chaîne principale.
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
  tts.py         voix off (ElevenLabs si clé, sinon Edge TTS, sinon gTTS) + minutage des mots
  brand.py       identité visuelle : cartes, captures, miniatures (bleu nuit + vert, Montserrat)
  layout.py      quel visuel à quel moment (l'image change toutes les 2 à 4 s)
  captions.py    sous-titres mot à mot
  audio.py       musique de fond + effets aux coupes
  video.py       montage ffmpeg (vertical 1080×1920, horizontal 1920×1080)
  youtube.py     upload YouTube sans interaction
  instagram.py   Reel par upload direct + posts manuels par URL
assets/
  fonts/         police Montserrat (licence OFL)
  music/         tes morceaux de musique de fond (facultatif)
tools/
  get_youtube_token.py   autorisation YouTube (une fois, sur ton ordinateur ; --lang en pour la 2e chaîne)
  check_setup.py         vérification des clés
data/
  history.json   historique (mis à jour par le robot)
  posts.csv      posts Instagram manuels (optionnel)
.github/workflows/daily.yml   planification quotidienne
```
