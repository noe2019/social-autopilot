# Ma Minute avec Dieu

Une prière verticale d'environ une minute, publiée chaque matin à 6 h (Toronto) sur YouTube Shorts, Instagram et Facebook. Le module est séparé de Hackia Daily : horaire, historique et comptes distincts.

**Chaque jour** : un verset Louis Segond 1910 (65 versets vérifiés, jamais inventés par l'IA) → une prière écrite par Gemini pour ce verset → une voix française → six clips de nature libres de droits → une musique instrumentale originale accordée au thème → sous-titres.

## Mise en route
1. **YouTube** : dans le dossier du dépôt, `python -m prieres.jeton_youtube`, puis coller le résultat dans le secret `YT_TOKEN_JSON_PRIERE`.
2. **Instagram** : compte professionnel relié à la Page Facebook. Son identifiant va dans le secret `IG_USER_ID_PRIERE`.
3. **Meta Business** : attribuer la nouvelle Page et le nouveau compte Instagram à l'utilisateur système existant. Si le jeton actuel ne les voit pas, en générer un nouveau et le mettre dans `IG_ACCESS_TOKEN_PRIERE`.
4. **Vérifier** : Actions > Prière quotidienne > Run workflow, case « check ».
5. **Simuler** : même écran, « dry_run » coché ; la vidéo est dans les artefacts.
6. **Démarrer** : variable `PRIERE_ACTIF` = `true`.

Une plateforme sans clé est ignorée ; les autres publient quand même. Le robot vérifie le nom de chaque compte avant de publier : une prière ne peut pas partir sur Hackia Daily.

## Réglages (variables GitHub, facultatives)
| Variable | Défaut | Rôle |
|---|---|---|
| `PRIERE_ACTIF` | (vide) | `true` pour publier chaque jour ; autre valeur pour mettre en pause |
| `PRIERE_HEURE` | `06:00` | heure de publication, Toronto |
| `PRIERE_VOIX` | `fr-FR-RemyMultilingualNeural` | voix |
| `PRIERE_DEBIT` | `-12%` | vitesse de la voix |
| `PRIERE_MUSIQUE` | `0.45` | volume de la musique (0 à 1) |
| `PRIERE_AMBIANCE` | (vide) | force une ambiance musicale pour **toutes** les vidéos (`paisible`, `lumineux`, `fort`, `recueilli`, `chaleureux`) ; vide = choix automatique selon le thème |
| `PRIERE_YT_PRIVACY` | comme Hackia | `public`, `unlisted` ou `private` |

Musiques : `prieres/assets/music/`, trois morceaux par ambiance (`paisible`, `lumineux`, `fort`, `recueilli`, `chaleureux`), composés par `tools/make_prayer_music.py` (musique 100 % originale, aucun droit tiers). Pour en ajouter, nommer le fichier `paisible_4.mp3`, etc. L'ambiance `chaleureux` (nappe enveloppante, piano feutré, tempo lent) est faite pour un rendu chaud et apaisant ; l'activer partout via la variable `PRIERE_AMBIANCE=chaleureux`.
