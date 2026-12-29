# La Quatrième Veille

Une longue prière du soir par jour (environ une heure), publique à 20 h (Toronto) sur la chaîne YouTube. Module séparé des autres robots : horaire, historique et jeton distincts.

**Chaque jour** : une tâche programmée de Claude écrit l'épisode du lendemain (`episodes/`) → ce robot contrôle le texte, fabrique la voix, la musique, les décors, les sous-titres et la miniature → il envoie la vidéo, programmée pour 20 h. Sans épisode valable, il ne publie rien.

## Mise en route
1. Dans le dossier du dépôt : `git pull`, puis `python -m veille.jeton_youtube` ; choisir « La Quatrième Veille ».
2. `type config\token_veille.json | clip`, puis coller dans le secret GitHub `YT_TOKEN_JSON_VEILLE`.
3. Valider le téléphone de la chaîne sur youtube.com/verify : obligatoire pour plus de 15 minutes et pour les miniatures.
4. Vérifier : Actions > La Quatrième Veille > Run workflow, case « check ».

Tant que le secret est absent, rien n'est publié.

## Réglages (variables GitHub, facultatives)
| Variable | Défaut | Rôle |
|---|---|---|
| `VEILLE_ACTIF` | (vide) | `false` pour mettre en pause |
| `VEILLE_HEURE` | `20:00` | heure de publication, Toronto |
| `VEILLE_VOIX` | `edge:fr-FR-VivienneMultilingualNeural` | voix. Homme : `edge:fr-FR-RemyMultilingualNeural`. La plus expressive : `gemini:Sulafat` (aussi `Achernar`, `Vindemiatrix`, `Algieba`), avec une clé Gemini facturée. Ancienne voix : `9` |

## Corriger ou retirer un épisode
Chaque texte est dans `episodes/` au moins un jour avant sa publication : le modifier sur GitHub, ou supprimer ses fichiers. Pour utiliser une voix enregistrée, déposer `episodes/NNN-nom.voix.tar` contenant `000.ogg`, `001.ogg`… (une prise par phrase).

Voix : Microsoft Edge (Vivienne), secours Supertonic (modèle OpenRAIL-M). Police : EB Garamond (OFL). Bible : Segond 1910, domaine public. Images et musique : dessinées et composées par le code.
