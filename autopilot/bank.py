# -*- coding: utf-8 -*-
"""
Banque hors-ligne (repli si Gemini est indisponible)
====================================================
Un cas concret par thème, pour professionnels et entrepreneurs :
un outil, trois étapes précises, un résultat. Chaque langue est rédigée
séparément (pas de traduction mot à mot).
"""
import random

CTAS = {
    "en": ["Follow for one ready-to-use AI workflow every day.",
           "Save this and try it on your next workday."],
    "fr": ["Abonne-toi pour une méthode IA concrète chaque jour.",
           "Enregistre cette vidéo et teste-la dès demain matin."],
}

WORKFLOWS = {
    "email": [{
        "tool": "Claude",
        "en": {"title": "Answer repeat emails in two clicks",
               "hook": "Still typing the same email replies every single week?",
               "steps": [("List your top questions", "Write down the five questions clients ask you most often."),
                         ("Draft the replies", "Ask Claude: \"Write a short, friendly reply to each question, signed with my name.\""),
                         ("Save them as templates", "In Gmail, turn on Templates in advanced settings and save each reply.")],
               "result": "Your recurring emails now take two clicks instead of ten minutes."},
        "fr": {"title": "Répondre aux courriels récurrents en deux clics",
               "hook": "Tu tapes encore les mêmes réponses à tes clients chaque semaine ?",
               "steps": [("Liste tes questions types", "Note les cinq questions que tes clients te posent le plus souvent."),
                         ("Fais rédiger les réponses", "Demande à Claude : « Rédige une réponse courte et cordiale à chaque question, signée de mon nom. »"),
                         ("Enregistre des modèles", "Dans Gmail, active les modèles dans les paramètres avancés et enregistre chaque réponse.")],
               "result": "Tes réponses récurrentes partent maintenant en deux clics."},
    }],
    "meetings": [{
        "tool": "Otter.ai",
        "en": {"title": "Never take meeting notes again",
               "hook": "You lead the meeting and take notes at the same time?",
               "steps": [("Connect your calendar", "Link Otter to your Google or Outlook calendar so its assistant joins your video calls."),
                         ("Let it transcribe", "During the call, Otter writes the live transcript while you stay focused on people."),
                         ("Share the summary", "After the call, open the summary and action items and share them with attendees.")],
               "result": "Everyone leaves with the same notes and clear next steps."},
        "fr": {"title": "Ne prends plus jamais de notes en réunion",
               "hook": "Tu animes la réunion et tu prends les notes en même temps ?",
               "steps": [("Connecte ton agenda", "Relie Otter à ton agenda Google ou Outlook pour que son assistant rejoigne tes visioconférences."),
                         ("Laisse-le transcrire", "Pendant l'appel, Otter rédige la transcription en direct et tu restes concentré sur les échanges."),
                         ("Partage le résumé", "Après l'appel, ouvre le résumé et la liste des actions, puis envoie-les aux participants.")],
               "result": "Tout le monde repart avec les mêmes notes et les prochaines étapes."},
    }],
    "writing": [{
        "tool": "ChatGPT",
        "en": {"title": "Write LinkedIn posts in your own voice",
               "hook": "Your LinkedIn posts take an hour and still sound generic?",
               "steps": [("Teach it your style", "Paste three of your best posts and ask: \"Describe my writing style in five points.\""),
                         ("Give your raw idea", "Then ask: \"Write a 120-word post in that style about this idea,\" and paste your notes."),
                         ("Pick the best hook", "Ask for three different opening lines and keep the one you would actually say.")],
               "result": "A ready-to-post draft in ten minutes that still sounds like you."},
        "fr": {"title": "Écrire tes posts LinkedIn avec ton propre style",
               "hook": "Tes posts LinkedIn te prennent une heure et sonnent quand même creux ?",
               "steps": [("Apprends-lui ton style", "Colle trois de tes meilleurs posts et demande : « Décris mon style d'écriture en cinq points. »"),
                         ("Donne ton idée brute", "Puis demande : « Écris un post de 120 mots dans ce style sur cette idée », et colle tes notes."),
                         ("Choisis la meilleure accroche", "Demande trois premières phrases différentes et garde celle que tu dirais vraiment.")],
               "result": "Un brouillon prêt à publier en dix minutes, qui te ressemble."},
    }],
    "research": [{
        "tool": "Perplexity",
        "en": {"title": "A 10-minute market watch with sources",
               "hook": "No time to follow what is changing in your market?",
               "steps": [("Ask with a time frame", "Ask Perplexity: \"What changed in my industry in the last 30 days? Cite your sources.\""),
                         ("Check two sources", "Open two of the cited links to confirm the key facts before you use them."),
                         ("Save it in a Space", "Create a Space for your market so every follow-up question keeps the same context.")],
               "result": "A sourced market update every Monday, ready to share with your team."},
        "fr": {"title": "Une veille de marché sourcée en dix minutes",
               "hook": "Pas le temps de suivre ce qui bouge dans ton secteur ?",
               "steps": [("Pose une question datée", "Demande à Perplexity : « Qu'est-ce qui a changé dans mon secteur ces 30 derniers jours ? Cite tes sources. »"),
                         ("Vérifie deux sources", "Ouvre deux des liens cités pour confirmer les faits importants avant de t'en servir."),
                         ("Range-la dans un espace", "Crée un espace dédié à ton marché pour garder le contexte à chaque nouvelle question.")],
               "result": "Une veille sourcée chaque lundi, prête à partager avec ton équipe."},
    }],
    "planning": [{
        "tool": "Claude",
        "en": {"title": "Plan your whole week in 10 minutes",
               "hook": "Monday morning, forty tasks, and no idea where to start?",
               "steps": [("Dump everything", "Paste every task on your mind into Claude, in any order."),
                         ("Sort and estimate", "Ask: \"Sort these by urgency and importance, and estimate how long each one takes.\""),
                         ("Block your top three", "Put the three most important tasks in your calendar before checking email.")],
               "result": "A realistic week plan, with your priorities protected in your calendar."},
        "fr": {"title": "Planifier toute ta semaine en dix minutes",
               "hook": "Lundi matin, quarante tâches, et aucune idée par où commencer ?",
               "steps": [("Vide ta tête", "Colle dans Claude toutes les tâches qui te viennent, dans le désordre."),
                         ("Trie et estime", "Demande : « Classe ces tâches par urgence et importance, et estime la durée de chacune. »"),
                         ("Bloque tes trois priorités", "Place les trois tâches les plus importantes dans ton agenda avant d'ouvrir tes courriels.")],
               "result": "Une semaine réaliste, avec tes priorités protégées dans ton agenda."},
    }],
    "sales": [{
        "tool": "ChatGPT",
        "en": {"title": "Personal prospect messages in 2 minutes",
               "hook": "Your cold messages get ignored because they all look the same?",
               "steps": [("Collect two facts", "Copy the prospect's profile summary and one line about their company."),
                         ("Write a short message", "Ask: \"Write an 80-word message linking their situation to my offer, no jargon.\""),
                         ("Prepare the follow-up", "Ask for a polite follow-up to send three days later if there is no reply.")],
               "result": "Every prospect gets a personal message and a planned follow-up."},
        "fr": {"title": "Des messages de prospection personnalisés en deux minutes",
               "hook": "Tes messages de prospection restent sans réponse parce qu'ils se ressemblent tous ?",
               "steps": [("Récupère deux faits", "Copie le résumé du profil de ton prospect et une phrase sur son entreprise."),
                         ("Rédige un message court", "Demande : « Écris un message de 80 mots qui relie sa situation à mon offre, sans jargon. »"),
                         ("Prépare la relance", "Demande une relance polie à envoyer trois jours plus tard en l'absence de réponse.")],
               "result": "Chaque prospect reçoit un message personnel et une relance déjà prête."},
    }],
    "automation": [{
        "tool": "Zapier",
        "en": {"title": "File every invoice automatically",
               "hook": "Still downloading invoices from your inbox one by one?",
               "steps": [("Pick the trigger", "In Zapier, create a Zap with Gmail, New Attachment, and search for the word invoice."),
                         ("Add the action", "Add Google Drive, Upload File, and choose your Invoices folder."),
                         ("Test and turn it on", "Send yourself a test invoice, check the file in Drive, then publish the Zap.")],
               "result": "Every invoice lands in the right folder without you touching it."},
        "fr": {"title": "Classer chaque facture automatiquement",
               "hook": "Tu télécharges encore tes factures une par une depuis ta boîte de réception ?",
               "steps": [("Choisis le déclencheur", "Dans Zapier, crée un Zap avec Gmail, nouvelle pièce jointe, filtré sur le mot facture."),
                         ("Ajoute l'action", "Ajoute Google Drive, téléversement de fichier, et choisis ton dossier Factures."),
                         ("Teste et active", "Envoie-toi une facture test, vérifie le fichier dans Drive, puis active le Zap.")],
               "result": "Chaque facture arrive dans le bon dossier sans que tu y touches."},
    }],
    "data": [{
        "tool": "ChatGPT",
        "en": {"title": "Find your best clients from a spreadsheet",
               "hook": "Your sales spreadsheet is full of numbers but tells you nothing?",
               "steps": [("Upload the file", "Export your sales as a CSV file and upload it to ChatGPT."),
                         ("Ask a business question", "Ask: \"Which five clients bring the most revenue, and how does it change month to month?\""),
                         ("Get a chart", "Ask for a simple bar chart you can paste straight into your next report.")],
               "result": "You know where your revenue comes from, with a chart ready to share."},
        "fr": {"title": "Trouver tes meilleurs clients dans un tableur",
               "hook": "Ton tableau de ventes est plein de chiffres mais ne te dit rien ?",
               "steps": [("Importe le fichier", "Exporte tes ventes au format CSV et importe le fichier dans ChatGPT."),
                         ("Pose une question d'affaires", "Demande : « Quels cinq clients rapportent le plus, et comment ça évolue chaque mois ? »"),
                         ("Obtiens un graphique", "Demande un graphique en barres simple, à coller directement dans ton prochain rapport.")],
               "result": "Tu sais d'où vient ton chiffre d'affaires, graphique prêt à partager."},
    }],
}

TAGS = {
    "en": ["productivity", "AI tools", "entrepreneur", "small business", "workflow",
           "ChatGPT", "automation", "business tips", "shorts"],
    "fr": ["productivité", "outils IA", "entrepreneur", "PME", "intelligence artificielle",
           "ChatGPT", "automatisation", "astuces pro", "shorts"],
}


def build(theme, lang, seed=None):
    """Renvoie un script prêt (même structure que celle produite par Gemini)."""
    rnd = random.Random(seed)
    pool = WORKFLOWS.get(theme) or WORKFLOWS[rnd.choice(list(WORKFLOWS))]
    wf = rnd.choice(pool)
    d = wf[lang]
    return {
        "title": d["title"], "hook": d["hook"], "tool": wf["tool"],
        "steps": [{"n": i + 1, "label": lab, "say": say} for i, (lab, say) in enumerate(d["steps"])],
        "result": d["result"], "cta": rnd.choice(CTAS[lang]),
        "ig_caption": "",
        "hashtags": (["#productivité", "#entrepreneur", "#IA", "#outilsIA"] if lang == "fr"
                     else ["#productivity", "#entrepreneur", "#AItools", "#smallbusiness"]),
    }
