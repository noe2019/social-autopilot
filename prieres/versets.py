# -*- coding: utf-8 -*-
"""Versets de la Bible Louis Segond 1910 (domaine public), recopiés mot pour mot
depuis api.getbible.net (ls1910). L'IA ne cite JAMAIS la Bible elle-même : elle reçoit
un verset de cette liste. La numérotation est celle de Segond 1910.
Format : (thème, référence affichée, référence lue à voix haute, texte)."""

V = [
    ("matin", "Psaume 143:8", "Psaume cent quarante-trois, verset huit", "Fais-moi dès le matin entendre ta bonté ! Car je me confie en toi."),
    ("matin", "Psaume 90:14", "Psaume quatre-vingt-dix, verset quatorze", "Rassasie-nous chaque matin de ta bonté, et nous serons toute notre vie dans la joie et l’allégresse."),
    ("matin", "Psaume 118:24", "Psaume cent dix-huit, verset vingt-quatre", "C’est ici la journée que l’Éternel a faite : qu’elle soit pour nous un sujet d’allégresse et de joie !"),
    ("matin", "Lamentations 3:22-23", "Lamentations, chapitre trois, versets vingt-deux et vingt-trois", "Ses compassions ne sont pas à leur terme ; elles se renouvellent chaque matin. Oh ! que ta fidélité est grande !"),
    ("matin", "Psaume 5:3", "Psaume cinq, verset trois", "Sois attentif à mes cris, mon roi et mon Dieu ! C’est à toi que j’adresse ma prière."),
    ("direction", "Psaume 143:10", "Psaume cent quarante-trois, verset dix", "Que ton bon esprit me conduise sur la voie droite !"),
    ("direction", "Psaume 25:4", "Psaume vingt-cinq, verset quatre", "Éternel ! fais-moi connaître tes voies, enseigne-moi tes sentiers."),
    ("direction", "Psaume 32:8", "Psaume trente-deux, verset huit", "Je t’instruirai et te montrerai la voie que tu dois suivre ; je te conseillerai, j’aurai le regard sur toi."),
    ("direction", "Psaume 119:105", "Psaume cent dix-neuf, verset cent cinq", "Ta parole est une lampe à mes pieds, et une lumière sur mon sentier."),
    ("direction", "Proverbes 3:5", "Proverbes, chapitre trois, verset cinq", "Confie-toi en l’Éternel de tout ton cœur, et ne t’appuie pas sur ta sagesse."),
    ("direction", "Psaume 86:11", "Psaume quatre-vingt-six, verset onze", "Enseigne-moi tes voies, ô Éternel ! Je marcherai dans ta fidélité."),
    ("paix", "Philippiens 4:7", "Philippiens, chapitre quatre, verset sept", "Et la paix de Dieu, qui surpasse toute intelligence, gardera vos cœurs et vos pensées en Jésus-Christ."),
    ("paix", "Jean 14:27", "Jean, chapitre quatorze, verset vingt-sept", "Je vous laisse la paix, je vous donne ma paix. Je ne vous donne pas comme le monde donne."),
    ("paix", "Ésaïe 26:3", "Ésaïe, chapitre vingt-six, verset trois", "À celui qui est ferme dans ses sentiments tu assures la paix, la paix, parce qu’il se confie en toi."),
    ("paix", "Psaume 23:2", "Psaume vingt-trois, verset deux", "Il me fait reposer dans de verts pâturages, il me dirige près des eaux paisibles."),
    ("paix", "Psaume 94:19", "Psaume quatre-vingt-quatorze, verset dix-neuf", "Quand les pensées s’agitent en foule au dedans de moi, tes consolations réjouissent mon âme."),
    ("inquietude", "1 Pierre 5:7", "Première lettre de Pierre, chapitre cinq, verset sept", "Déchargez-vous sur lui de tous vos soucis, car lui-même prend soin de vous."),
    ("inquietude", "Matthieu 6:34", "Matthieu, chapitre six, verset trente-quatre", "Ne vous inquiétez donc pas du lendemain ; car le lendemain aura soin de lui-même. À chaque jour suffit sa peine."),
    ("inquietude", "Philippiens 4:6", "Philippiens, chapitre quatre, verset six", "Ne vous inquiétez de rien ; mais en toute chose faites connaître vos besoins à Dieu."),
    ("inquietude", "Psaume 37:5", "Psaume trente-sept, verset cinq", "Recommande ton sort à l’Éternel, mets en lui ta confiance, et il agira."),
    ("force", "Ésaïe 40:29", "Ésaïe, chapitre quarante, verset vingt-neuf", "Il donne de la force à celui qui est fatigué, et il augmente la vigueur de celui qui tombe en défaillance."),
    ("force", "Ésaïe 40:31", "Ésaïe, chapitre quarante, verset trente et un", "Ceux qui se confient en l’Éternel renouvellent leur force. Ils prennent le vol comme les aigles."),
    ("force", "Philippiens 4:13", "Philippiens, chapitre quatre, verset treize", "Je puis tout par celui qui me fortifie."),
    ("force", "2 Corinthiens 12:9", "Deuxième lettre aux Corinthiens, chapitre douze, verset neuf", "Ma grâce te suffit, car ma puissance s’accomplit dans la faiblesse."),
    ("force", "Psaume 28:7", "Psaume vingt-huit, verset sept", "L’Éternel est ma force et mon bouclier ; en lui mon cœur se confie, et je suis secouru."),
    ("force", "Psaume 18:2", "Psaume dix-huit, verset deux", "Je t’aime, ô Éternel, ma force !"),
    ("courage", "Josué 1:9", "Josué, chapitre un, verset neuf", "Ne t’effraie point et ne t’épouvante point, car l’Éternel, ton Dieu, est avec toi dans tout ce que tu entreprendras."),
    ("courage", "Psaume 27:1", "Psaume vingt-sept, verset un", "L’Éternel est ma lumière et mon salut : de qui aurais-je crainte ?"),
    ("courage", "Psaume 27:14", "Psaume vingt-sept, verset quatorze", "Fortifie-toi et que ton cœur s’affermisse ! Espère en l’Éternel !"),
    ("courage", "Ésaïe 41:10", "Ésaïe, chapitre quarante et un, verset dix", "Ne crains rien, car je suis avec toi ; ne promène pas des regards inquiets, car je suis ton Dieu."),
    ("courage", "Psaume 16:8", "Psaume seize, verset huit", "J’ai constamment l’Éternel sous mes yeux ; quand il est à ma droite, je ne chancelle pas."),
    ("famille", "Colossiens 3:13", "Colossiens, chapitre trois, verset treize", "De même que Christ vous a pardonné, pardonnez-vous aussi."),
    ("famille", "Psaume 127:1", "Psaume cent vingt-sept, verset un", "Si l’Éternel ne bâtit la maison, ceux qui la bâtissent travaillent en vain."),
    ("famille", "Jean 13:34", "Jean, chapitre treize, verset trente-quatre", "Comme je vous ai aimés, vous aussi, aimez-vous les uns les autres."),
    ("famille", "Proverbes 15:1", "Proverbes, chapitre quinze, verset un", "Une réponse douce calme la fureur, mais une parole dure excite la colère."),
    ("famille", "Psaume 103:13", "Psaume cent trois, verset treize", "Comme un père a compassion de ses enfants, l’Éternel a compassion de ceux qui le craignent."),
    ("protection", "Psaume 121:7", "Psaume cent vingt et un, verset sept", "L’Éternel te gardera de tout mal, il gardera ton âme."),
    ("protection", "Psaume 121:8", "Psaume cent vingt et un, verset huit", "L’Éternel gardera ton départ et ton arrivée, dès maintenant et à jamais."),
    ("protection", "Psaume 91:2", "Psaume quatre-vingt-onze, verset deux", "Je dis à l’Éternel : mon refuge et ma forteresse, mon Dieu en qui je me confie !"),
    ("protection", "Psaume 23:4", "Psaume vingt-trois, verset quatre", "Je ne crains aucun mal, car tu es avec moi : ta houlette et ton bâton me rassurent."),
    ("protection", "Psaume 139:9-10", "Psaume cent trente-neuf, versets neuf et dix", "Si je prends les ailes de l’aurore, et que j’aille habiter à l’extrémité de la mer, là aussi ta main me conduira."),
    ("gratitude", "Psaume 103:2", "Psaume cent trois, verset deux", "Mon âme, bénis l’Éternel, et n’oublie aucun de ses bienfaits !"),
    ("gratitude", "1 Thessaloniciens 5:18", "Première lettre aux Thessaloniciens, chapitre cinq, verset dix-huit", "Rendez grâces en toutes choses, car c’est à votre égard la volonté de Dieu en Jésus-Christ."),
    ("gratitude", "Psaume 100:4", "Psaume cent, verset quatre", "Entrez dans ses portes avec des louanges, dans ses parvis avec des cantiques !"),
    ("gratitude", "Psaume 23:1", "Psaume vingt-trois, verset un", "L’Éternel est mon berger : je ne manquerai de rien."),
    ("gratitude", "Psaume 16:11", "Psaume seize, verset onze", "Tu me feras connaître le sentier de la vie ; il y a d’abondantes joies devant ta face."),
    ("travail", "Proverbes 16:3", "Proverbes, chapitre seize, verset trois", "Recommande à l’Éternel tes œuvres, et tes projets réussiront."),
    ("travail", "Colossiens 3:23", "Colossiens, chapitre trois, verset vingt-trois", "Tout ce que vous faites, faites-le de bon cœur, comme pour le Seigneur et non pour des hommes."),
    ("travail", "Psaume 90:12", "Psaume quatre-vingt-dix, verset douze", "Enseigne-nous à bien compter nos jours, afin que nous appliquions notre cœur à la sagesse."),
    ("travail", "Jacques 1:5", "Jacques, chapitre un, verset cinq", "Si quelqu’un d’entre vous manque de sagesse, qu’il la demande à Dieu, qui donne à tous simplement et sans reproche."),
    ("consolation", "Matthieu 11:28", "Matthieu, chapitre onze, verset vingt-huit", "Venez à moi, vous tous qui êtes fatigués et chargés, et je vous donnerai du repos."),
    ("consolation", "Psaume 147:3", "Psaume cent quarante-sept, verset trois", "Il guérit ceux qui ont le cœur brisé, et il panse leurs blessures."),
    ("consolation", "Ésaïe 54:10", "Ésaïe, chapitre cinquante-quatre, verset dix", "Mon amour ne s’éloignera point de toi, et mon alliance de paix ne chancellera point."),
    ("consolation", "Ésaïe 43:2", "Ésaïe, chapitre quarante-trois, verset deux", "Si tu traverses les eaux, je serai avec toi ; et les fleuves, ils ne te submergeront point."),
    ("consolation", "Psaume 73:26", "Psaume soixante-treize, verset vingt-six", "Dieu sera toujours le rocher de mon cœur et mon partage."),
    ("esperance", "Romains 5:5", "Romains, chapitre cinq, verset cinq", "L’espérance ne trompe point, parce que l’amour de Dieu est répandu dans nos cœurs par le Saint-Esprit."),
    ("esperance", "Romains 15:13", "Romains, chapitre quinze, verset treize", "Que le Dieu de l’espérance vous remplisse de toute joie et de toute paix dans la foi."),
    ("esperance", "Psaume 130:5", "Psaume cent trente, verset cinq", "J’espère en l’Éternel, mon âme espère, et j’attends sa promesse."),
    ("esperance", "Romains 8:28", "Romains, chapitre huit, verset vingt-huit", "Toutes choses concourent au bien de ceux qui aiment Dieu."),
    ("esperance", "2 Corinthiens 5:17", "Deuxième lettre aux Corinthiens, chapitre cinq, verset dix-sept", "Les choses anciennes sont passées ; voici, toutes choses sont devenues nouvelles."),
    ("coeur", "Psaume 139:23", "Psaume cent trente-neuf, verset vingt-trois", "Sonde-moi, ô Dieu, et connais mon cœur ! Éprouve-moi, et connais mes pensées !"),
    ("coeur", "Matthieu 5:9", "Matthieu, chapitre cinq, verset neuf", "Heureux ceux qui procurent la paix, car ils seront appelés fils de Dieu !"),
    ("coeur", "Matthieu 6:33", "Matthieu, chapitre six, verset trente-trois", "Cherchez premièrement le royaume et la justice de Dieu ; et toutes ces choses vous seront données par-dessus."),
    ("coeur", "Romains 12:12", "Romains, chapitre douze, verset douze", "Réjouissez-vous en espérance. Soyez patients dans l’affliction. Persévérez dans la prière."),
    ("coeur", "Psaume 145:18", "Psaume cent quarante-cinq, verset dix-huit", "L’Éternel est près de tous ceux qui l’invoquent."),
]

THEMES = {
    "matin": "commencer sa journée avec Dieu",
    "direction": "demander à Dieu de guider ses choix",
    "paix": "retrouver la paix intérieure",
    "inquietude": "déposer ses soucis et ses inquiétudes",
    "force": "recevoir de la force quand on est fatigué",
    "courage": "avancer avec courage malgré la peur",
    "famille": "confier sa famille et ses relations",
    "protection": "se placer sous la garde de Dieu",
    "gratitude": "dire merci à Dieu",
    "travail": "confier son travail et ses projets",
    "consolation": "être consolé quand le cœur est lourd",
    "esperance": "garder l'espérance dans l'attente",
    "coeur": "laisser Dieu façonner son cœur",
}

# Musique instrumentale accordée au thème (fichiers prieres/assets/music/<ambiance>_*.mp3)
AMBIANCES = {
    "paix": "paisible", "inquietude": "paisible", "consolation": "paisible",
    "matin": "lumineux", "gratitude": "lumineux", "esperance": "lumineux",
    "force": "fort", "courage": "fort", "protection": "fort", "travail": "fort",
    "direction": "recueilli", "coeur": "recueilli", "famille": "recueilli",
}

# Un accent par jour de la semaine (lundi = 0), pour que les vidéos ne se ressemblent pas.
SEMAINE = [
    ["travail", "courage", "matin"], ["paix", "inquietude"], ["famille", "coeur"],
    ["force", "direction"], ["gratitude", "protection"], ["consolation", "esperance"],
    ["matin", "gratitude", "esperance"],
]


def choisir(date, historique):
    """(thème, référence, référence lue, texte) : l'accent du jour, le verset utilisé il y a le plus longtemps."""
    vus = {h.get("verset"): h.get("date", "") for h in historique}
    themes = SEMAINE[date.weekday()]
    debut = date.isocalendar()[1] % len(themes)
    ordre = themes[debut:] + themes[:debut]
    cand = [v for v in V if v[0] in themes]
    cand.sort(key=lambda v: (vus.get(v[1], ""), ordre.index(v[0]), V.index(v)))
    return cand[0]
