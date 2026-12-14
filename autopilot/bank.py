#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Banque de hacks hors-ligne (repli si l'IA est indisponible)
=========================================================
Thème : « cool day-to-day productivity hacks with AI tools for students & freshers ».

Compose un script structuré à partir d'une banque de hacks, ou d'un thème libre.
Sortie = dict JSON exploitable par la voix off, les sous-titres et l'upload.

Usage en module :
    from generate_script import build_script
    s = build_script(theme="study", lang="en")

Usage en CLI (aperçu) :
    python generate_script.py --theme study --lang en
    python generate_script.py --theme writing --lang fr --json
"""
import argparse
import json
import random
import textwrap

# --------------------------------------------------------------------------- #
#  Banque de hacks : theme -> liste de hacks bilingues
#  Chaque hack : (outil, astuce_en, astuce_fr)
# --------------------------------------------------------------------------- #
HACKS = {
    "study": [
        ("ChatGPT", "Paste your lecture notes and ask for 5 flashcard Q&As to self-test.",
         "Colle tes notes de cours et demande 5 questions-réponses pour t'auto-tester."),
        ("NotebookLM", "Upload your PDFs and get an instant audio summary you can listen to on the bus.",
         "Importe tes PDF et obtiens un résumé audio à écouter dans le bus."),
        ("Claude", "Ask it to explain a hard concept 'like I'm 12' until it finally clicks.",
         "Demande-lui d'expliquer un concept difficile « comme à un enfant » jusqu'à ce que ça clique."),
        ("Quizlet AI", "Turn any chapter into an auto-generated quiz in seconds.",
         "Transforme n'importe quel chapitre en quiz auto-généré en quelques secondes."),
    ],
    "writing": [
        ("ChatGPT", "Drop your messy draft and ask for a clearer, shorter version.",
         "Colle ton brouillon en vrac et demande une version plus claire et plus courte."),
        ("Grammarly", "Let it fix grammar and tone in one pass before you submit.",
         "Laisse-le corriger grammaire et ton en une passe avant de rendre."),
        ("QuillBot", "Paraphrase a paragraph to beat writer's block instantly.",
         "Paraphrase un paragraphe pour vaincre la page blanche instantanément."),
        ("Claude", "Ask for a 3-bullet outline before writing, so you never stare at a blank page.",
         "Demande un plan en 3 points avant d'écrire, fini la page blanche."),
    ],
    "research": [
        ("Perplexity", "Ask any question and get an answer WITH sources you can cite.",
         "Pose ta question et obtiens une réponse AVEC des sources citables."),
        ("Elicit", "Find and summarize real research papers in one search.",
         "Trouve et résume de vrais articles de recherche en une recherche."),
        ("Consensus", "Get evidence-based answers straight from scientific studies.",
         "Obtiens des réponses fondées directement sur des études scientifiques."),
        ("NotebookLM", "Ground answers only in YOUR documents to avoid made-up facts.",
         "Limite les réponses à TES documents pour éviter les infos inventées."),
    ],
    "organization": [
        ("Notion AI", "Turn a brain-dump into a clean, structured to-do list.",
         "Transforme un fouillis d'idées en to-do list claire et structurée."),
        ("Motion", "Let AI auto-schedule your tasks around your classes.",
         "Laisse l'IA planifier tes tâches autour de tes cours."),
        ("Reclaim", "Auto-block focus time in your calendar so it never disappears.",
         "Bloque automatiquement du temps de focus dans ton agenda."),
        ("ChatGPT", "Ask it to turn your week's goals into a daily 1-3-5 plan.",
         "Demande-lui un plan quotidien 1-3-5 à partir de tes objectifs de la semaine."),
    ],
    "coding": [
        ("GitHub Copilot", "Let it autocomplete boilerplate so you focus on logic.",
         "Laisse-le compléter le code répétitif pour te concentrer sur la logique."),
        ("Claude", "Paste an error message and ask for the fix + why it happened.",
         "Colle un message d'erreur et demande le correctif + la cause."),
        ("Cursor", "Describe a feature in plain English and watch it scaffold the code.",
         "Décris une fonctionnalité en langage clair et regarde le code s'écrire."),
        ("ChatGPT", "Ask it to add comments to messy code so you actually understand it.",
         "Demande-lui de commenter du code confus pour enfin le comprendre."),
    ],
    "jobsearch": [
        ("ChatGPT", "Tailor your CV to a job description in 30 seconds.",
         "Adapte ton CV à une offre d'emploi en 30 secondes."),
        ("Teal", "Track applications and auto-match your resume to each role.",
         "Suis tes candidatures et adapte ton CV à chaque poste."),
        ("Claude", "Run a mock interview and get feedback on your answers.",
         "Fais un entretien blanc et reçois un retour sur tes réponses."),
        ("LinkedIn AI", "Rewrite your headline so recruiters actually stop scrolling.",
         "Réécris ton titre LinkedIn pour que les recruteurs s'arrêtent."),
    ],
    "focus": [
        ("Goblin Tools", "Break a scary task into tiny do-able steps with one click.",
         "Découpe une tâche intimidante en micro-étapes en un clic."),
        ("ChatGPT", "Ask for a 25-minute focus plan to start a task you're avoiding.",
         "Demande un plan focus de 25 min pour démarrer une tâche que tu fuis."),
        ("Otter.ai", "Auto-transcribe lectures so you can actually listen, not scribble.",
         "Transcris tes cours automatiquement pour écouter au lieu de gribouiller."),
        ("Saner.ai", "Let an AI inbox surface only what needs your attention today.",
         "Laisse une boîte mail IA ne remonter que l'essentiel du jour."),
    ],
}

# Hooks par langue (rotation)
HOOKS = {
    "en": [
        "Stop wasting hours. These AI tools do it for you.",
        "3 AI hacks every student should steal today.",
        "If you're still doing this by hand, watch this.",
        "Your professors won't tell you these AI shortcuts.",
        "Freshers: these AI tools save you a full hour a day.",
    ],
    "fr": [
        "Arrête de perdre des heures. Ces outils IA le font pour toi.",
        "3 hacks IA que tout étudiant devrait voler aujourd'hui.",
        "Si tu fais encore ça à la main, regarde ça.",
        "Les profs ne te diront pas ces raccourcis IA.",
        "Étudiants : ces outils IA te font gagner 1h par jour.",
    ],
}

CTAS = {
    "en": ["Follow for a new AI hack every day. Which one will you try?",
           "Save this and send it to a friend who's always busy."],
    "fr": ["Abonne-toi pour un hack IA chaque jour. Tu testes lequel ?",
           "Enregistre ça et envoie-le à un ami toujours débordé."],
}

INTRO_HACK = {"en": "Number {i}:", "fr": "Numéro {i} :"}

TAGS = ["productivity", "AI tools", "students", "study tips", "freshers",
        "productivityhacks", "artificialintelligence", "studytok", "shorts",
        "étudiants", "productivité", "intelligenceartificielle"]


def build_script(theme=None, lang="en", n_hacks=3, seed=None):
    """Compose un script structuré pour un Short."""
    if seed is not None:
        random.seed(seed)
    lang = "fr" if lang.lower().startswith("fr") else "en"
    pool_keys = list(HACKS.keys())
    theme = theme if theme in HACKS else random.choice(pool_keys)

    chosen = random.sample(HACKS[theme], min(n_hacks, len(HACKS[theme])))
    idx = 1 if lang == "en" else 2

    hook = random.choice(HOOKS[lang])
    cta = random.choice(CTAS[lang])

    hacks = []
    narration_lines = [hook]
    caption_lines = [hook]
    for i, h in enumerate(chosen, 1):
        tool = h[0]
        tip = h[idx]
        hacks.append({"n": i, "tool": tool, "tip": tip})
        intro = INTRO_HACK[lang].format(i=i)
        narration_lines.append(f"{intro} {tool}. {tip}")
        caption_lines.append(f"{i}. {tool}")
        caption_lines.append(tip)
    narration_lines.append(cta)
    caption_lines.append(cta)

    topic_label = {
        "study": ("Study", "Réviser"), "writing": ("Writing", "Écrire"),
        "research": ("Research", "Recherche"), "organization": ("Organization", "Organisation"),
        "coding": ("Coding", "Code"), "jobsearch": ("Job Search", "Recherche d'emploi"),
        "focus": ("Focus", "Concentration"),
    }[theme][0 if lang == "en" else 1]

    if lang == "en":
        title = f"{len(chosen)} AI Hacks for {topic_label} (Students & Freshers) #Shorts"
        desc = (f"{hook}\n\n" +
                "\n".join(f"{h['n']}. {h['tool']} - {h['tip']}" for h in hacks) +
                f"\n\n{cta}\n\n#Shorts #productivity #AItools #students")
    else:
        title = f"{len(chosen)} hacks IA pour {topic_label} (étudiants & juniors) #Shorts"
        desc = (f"{hook}\n\n" +
                "\n".join(f"{h['n']}. {h['tool']} - {h['tip']}" for h in hacks) +
                f"\n\n{cta}\n\n#Shorts #productivité #IA #étudiants")

    return {
        "theme": theme,
        "lang": lang,
        "title": title,
        "hook": hook,
        "hacks": hacks,
        "cta": cta,
        "description": desc,
        "tags": TAGS,
        "narration": " ".join(narration_lines),
        "narration_lines": narration_lines,
        "caption_lines": caption_lines,
    }


def _cli():
    ap = argparse.ArgumentParser(description="Aperçu d'un script de Short")
    ap.add_argument("--theme", default=None, help="study|writing|research|organization|coding|jobsearch|focus")
    ap.add_argument("--lang", default="en", help="en|fr")
    ap.add_argument("--hacks", type=int, default=3)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--json", action="store_true", help="sortie JSON brute")
    a = ap.parse_args()
    s = build_script(a.theme, a.lang, a.hacks, a.seed)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=2))
        return
    print("=" * 60)
    print("TITRE :", s["title"])
    print("THEME :", s["theme"], "| LANGUE :", s["lang"])
    print("-" * 60)
    print(textwrap.fill(s["narration"], 60))
    print("-" * 60)
    print("DESCRIPTION :\n", s["description"])


if __name__ == "__main__":
    _cli()
