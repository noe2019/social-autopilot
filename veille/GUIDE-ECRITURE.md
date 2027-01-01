# Écrire un épisode de « La Quatrième Veille »

Une vidéo d'environ une heure pour s'endormir : une nuit de la Bible, une inquiétude d'aujourd'hui, des psaumes, une prière. Le modèle à égaler est `episodes/001-jacob.txt` : le relire en entier avant d'écrire.

## Ce qui fait un bon épisode
- **Une inquiétude précise** (une facture, un couloir d'hôpital, une place vide à table) et **un personnage** dont la nuit y répond.
- Un vrai récit, qui avance d'une veille à l'autre, avec un détail concret par scène. Quand la Bible ne dit pas quelque chose, le dire.
- Une image qui revient et change de sens (la pierre de Jacob : oreiller, puis repère). En trouver une nouvelle à chaque épisode.
- Tutoiement, phrases courtes, faites pour être dites lentement. Mots simples.
- Les prières parlent de choses réelles, sans formules toutes faites. Aucune prière reprise d'un autre épisode.
- Chaque épisode a sa propre construction : ne pas recopier les transitions, l'accueil, l'exercice de respiration ni la bénédiction d'un épisode précédent. Changer aussi l'ordre des éléments dans les veilles.
- L'accueil peut nommer la chaîne en une phrase, mais commence par une situation, jamais par « Bienvenue » ou « Père céleste ».
- Les dernières minutes parlées ralentissent : phrases de plus en plus courtes, silences plus longs.

## Ce qu'on ne fait jamais
- Promettre une guérison, de l'argent, un miracle ou un délai. Demander de s'abonner, de partager ou de payer.
- Faire peur (démons, malédictions, ennemis à détruire), culpabiliser, viser une confession, une religion ou un peuple.
- Donner un conseil médical ou remplacer un soin. Décrire une mort, un suicide ou une violence en détail. Si le passage touche à l'envie de mourir (Élie, Job, Jonas), rester doux, sans s'y attarder, et mettre dans `note` : « Si la nuit est trop lourde, parle à quelqu'un maintenant. Au Canada : 9-8-8, par appel ou texto. En France : 3114. »
- Citer un chant, un livre ou une prière récents. Seuls la Segond 1910 et le texte original sont permis.

## Format
`episodes/NNN-nom.txt`, une ligne = une phrase ou deux dites d'un souffle (330 caractères au plus).

| Début de ligne | Effet |
|---|---|
| `@nom` | change de décor (défini dans le .json) |
| `#1 Titre\|Sous-titre` | carton et chapitre ; exactement six : `#0` seuil, `#1` à `#4` les veilles, `#5 Repos\|Musique seule…` |
| `>Psaume 4` puis `>texte` | bloc de versets : d'abord la référence, puis le texte, **mot pour mot** (`(extraits)` si on saute des versets). Pour les psaumes, écrire « Psaume 46 (extraits) » sans numéros de versets : la numérotation du fichier est décalée d’un verset pour certains |
| `&texte` | prière |
| `~8` | silence de 8 secondes |
| ligne vide | respiration |

- De 3 400 à 6 500 mots (viser 4 000), une vidéo de 55 minutes au moins, au moins 25 lignes de versets, au moins 6 décors. Terminer par `~780` (13 minutes de musique).
- Nombres en toutes lettres, sauf dans les références et les titres.
- Texte biblique : `python -c "from veille.episode import bible; [print(i+1, v) for i, v in enumerate(bible()['Ps'][3])]"` (Psaume 4 ; les livres ont leur nom court anglais : Gen, Exod, 1Kgs, Ps, Isa, Matt, Mark, Luke, John, Acts…). Rétablir les accents des majuscules (Éternel, Ésaïe) et les espaces devant « ; : ! ? ».

`episodes/NNN-nom.json` : copier celui de Jacob et tout adapter.
- `titre_youtube` (100 caractères au plus) : l'inquiétude d'abord, puis la nuit racontée. Varier la forme.
- `accroche` : deux courts paragraphes. `tags` : 8 à 12.
- `miniature` : 1 à 3 lignes de 12 caractères au plus. `miniature_decor` : figures à droite, car le texte est à gauche.
- Éviter les phrases d'un ou deux mots isolées au milieu du récit : la voix les dit sèchement. Les garder pour les moments de lenteur.
- `prononciation` : ne sert qu'à la voix de secours, pour un nom mal dit, par exemple `{"Ésaü": "Éza-u"}`.
- `decors` : `{"ciel": …, "figures": [["arbre", x, taille]], "eau": 1, "graine": NNN}` ; `x` de 0 à 1920, taille de 0.8 à 1.5. **Mettre `graine` = numéro de l'épisode** pour que le relief change.
  - Ciels : soir, couchant, heure_bleue, nuit, voie_lactee, nuit_doree, nuit_lumiere, aube_froide, aurore, nuit_sombre, orage.
  - Figures : dormeur, marcheur, assis, debout, tentes, pierre, arbre, palmier, barque (avec `eau`), colonnes, ville, roseaux, puits, brebis, tombeau, feu, lampe.
  - Le dernier décor (parties parlées finales et repos) reste sombre : `nuit_sombre`. `echelle` est réservé à Jacob.
  - Les figures parlent du passage : pas de temple pour une histoire de désert.

Contrôle : `python -m veille.episode NNN` doit afficher ✓. Il compare chaque verset à la Bible, cherche les répétitions et les promesses interdites.

## Nuits à raconter
Prendre la première qui n'a pas encore d'épisode, sauf raison de changer l'ordre (Noël, Vendredi saint, Pâques).

1. Jacob à Béthel (Genèse 28), demain fait peur ✓
2. Les disciples dans la tempête (Marc 4), quand tout tangue ✓
3. Samuel dans le temple (1 Samuel 3), apprendre à écouter ✓
4. Agar au désert (Genèse 16 et 21), se sentir invisible ✓
5. La veuve de Sarepta (1 Rois 17), quand l'argent manque ✓
6. Joseph dans la citerne et la prison (Genèse 37 à 40), quand on t'a trahi ✓
7. Paul et Silas à minuit (Actes 16), quand on est enfermé
8. Jokébed et le panier (Exode 2), pour un enfant qui inquiète
9. Élie sous le genêt (1 Rois 19), quand on n'en peut plus
10. Pierre près du feu (Luc 22, Jean 21), après un échec
11. Ruth et Noémi (Ruth 1 à 3), loin de chez soi
12. Marie de Magdala avant l'aube (Jean 20), dans le deuil
13. Abraham sous les étoiles (Genèse 15), quand la promesse tarde
14. Nicodème (Jean 3), les questions qu'on n'ose pas poser le jour
15. Les bergers de Bethléem (Luc 2), le travail de nuit
16. Daniel dans la fosse (Daniel 6), attendre un verdict
17. La Pâque en Égypte (Exode 12), la veille d'un départ
18. Jacob au Jabbok (Genèse 32), avant de revoir quelqu'un
19. Anne à Silo (1 Samuel 1), le désir d'enfant
20. David dans la caverne (1 Samuel 24, Psaume 57), la colère
21. Les disciples d'Emmaüs (Luc 24), quand l'espoir est tombé
22. Jésus à Gethsémané (Matthieu 26), quand personne ne veille avec toi
23. Joseph, le songe et la fuite (Matthieu 1 et 2), protéger sa famille
24. Gédéon et la toison (Juges 6 et 7), douter de soi
25. Jonas dans le poisson (Jonas 1 et 2), avoir fui
26. Néhémie inspecte les murs la nuit (Néhémie 2), tout est à refaire
27. Esther, la nuit où le roi ne dort pas (Esther 4 à 6), une conversation à risque
28. Salomon à Gabaon (1 Rois 3), une décision à prendre
29. La pêche sans rien (Luc 5), travailler pour rien
30. Zacharie muet (Luc 1), quand les mots manquent
31. La femme qui perd son sang (Marc 5), la maladie qui dure
32. Le père du fils prodigue (Luc 15), attendre un enfant
33. Moïse et le buisson (Exode 3), se croire incapable
34. Israël au désert et la manne (Exode 16), un jour à la fois
35. Ézéchias tourné vers le mur (Ésaïe 38), un diagnostic
36. Élisée et l'armée autour de la ville (2 Rois 6), se sentir cerné
37. Marthe après le repas (Luc 10), la charge mentale
38. Simon de Cyrène (Marc 15), porter pour un autre
39. Lydie et la rivière (Actes 16), recommencer
40. Paul dans le naufrage (Actes 27), quatorze nuits de tempête

Après la dernière, ajouter ici de nouvelles nuits, jamais racontées, avant d'écrire.
