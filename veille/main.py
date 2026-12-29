# -*- coding: utf-8 -*-
"""« La Quatrième Veille » : une longue prière du soir par jour, publiée à 20 h (Toronto).
  python -m veille.main              fabrique et programme le prochain épisode
  python -m veille.main --dry-run    fabrique seulement
  python -m veille.main --check      vérifie la chaîne, ne fabrique rien
Le robot prend le plus ancien épisode écrit et pas encore publié. S'il n'y en a pas, il ne publie rien."""
import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

from . import episode as ep

RACINE = os.path.dirname(ep.ICI)
SORTIE = os.path.join(RACINE, "output", "veille")
HISTO = os.path.join(ep.ICI, "data", "historique.json")
TZ = ZoneInfo("America/Toronto")
NOM = "La Quatrième Veille"
PLAYLIST = "Les nuits de la Bible"
HEURE = (os.getenv("VEILLE_HEURE") or "20:00").strip()


def historique():
    if os.path.exists(HISTO):
        with open(HISTO, encoding="utf-8") as f:
            return json.load(f)
    return []


def ecrire(h):
    with open(HISTO, "w", encoding="utf-8") as f:
        json.dump(sorted(h, key=lambda x: x["date"]), f, ensure_ascii=False, indent=1)


def resume(lignes):
    t = "\n".join(lignes)
    print("\n" + t)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(t + "\n")


def compte():
    """(prêt, message) : le jeton doit mener à La Quatrième Veille et à aucune autre chaîne."""
    from autopilot import config, youtube
    if not config.YT_TOKEN_JSON:
        return False, "secret YT_TOKEN_JSON_VEILLE absent"
    try:
        _, nom = youtube.channel_of("fr")
        return ep.norm(nom) == ep.norm(NOM), f"chaîne « {nom} »"
    except Exception as e:
        return False, f"jeton refusé : {str(e)[:200]}"


def fabriquer(base):
    from . import image, son, voix
    lignes, m = ep.charger(base)
    trav = os.path.join(SORTIE, m["id"])
    os.makedirs(trav, exist_ok=True)
    t0 = time.time()
    dit = lambda x: print(f"   [{(time.time() - t0) / 60:5.1f} min] {x}", flush=True)
    dv = os.path.join(trav, "voix")
    doutes = voix.narrer(lignes, m, dv)
    dit(f"voix prête, {len(doutes)} phrase(s) à surveiller")
    for i, r, s, h in doutes[:12]:
        print(f"      {i} ({r}) « {s} » → « {h.strip()} »")
    if "voix_utilisee" in m and "gemini" in m["voix_utilisee"]:       # voix payante : on la garde
        voix.archiver(dv, os.path.join(SORTIE, m["id"] + ".voix.tar"))
    D = ep.minutage(lignes, dv)
    if D["T"] < 3630:     # voix plus vive : on allonge les respirations pour tenir une heure
        a, b = D["T"], ep.minutage(lignes, dv, 2.0)["T"]
        D = ep.minutage(lignes, dv, min(1.8, 1 + (3630 - a) / max(1.0, b - a)))
    if D["T"] < 55 * 60:
        raise RuntimeError(f"épisode trop court : {D['T'] / 60:.0f} min")
    son.musique(D["T"], os.path.join(trav, "musique.wav"), int(m.get("graine_musique", 1000 + int(m["id"][:3]))))
    son.mixer(D, dv, trav)
    dit("son mixé")
    noms = list(dict.fromkeys([n for _, n in D["sc"]] + [m["miniature_decor"]]))
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as px:
        def un(n):
            subprocess.run([sys.executable, "-m", "veille.image", n, json.dumps(m["decors"][n]), trav], cwd=RACINE, check=True)
        list(px.map(un, noms))
    dit(f"{len(noms)} décors animés")
    film = image.Film(D, m["decors"], trav)
    mp4 = os.path.join(SORTIE, m["id"] + ".mp4")
    film.assembler(os.path.join(trav, "mix.m4a"), mp4)
    image.miniature(film.b.image(m["miniature_decor"], 300), m["miniature"], mp4[:-4] + ".jpg")
    ep.sous_titres(D, mp4[:-4] + ".srt")
    with open(mp4[:-4] + ".txt", "w", encoding="utf-8") as f:
        f.write(m["titre_youtube"] + "\n\n" + ep.description(m, D) + "\n")
    controler(mp4, D["T"])
    shutil.rmtree(trav)
    dit(f"vidéo prête : {D['T'] / 60:.1f} min, {os.path.getsize(mp4) / 1e6:.0f} Mo")
    return m, D, mp4, doutes


def controler(mp4, T):
    """Durée, image et son présents avant toute publication."""
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", mp4], capture_output=True, text=True, check=True).stdout)
    for q in ("video", "audio"):
        d = [float(s["duration"]) for s in j["streams"] if s["codec_type"] == q]
        if not d or abs(d[0] - T) > 4:
            raise RuntimeError(f"contrôle : piste {q} incorrecte ({d})")
    v = subprocess.run(["ffmpeg", "-hide_banner", "-ss", "60", "-t", "300", "-i", mp4, "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    if float(v.split("mean_volume:")[1].split("dB")[0]) < -40:
        raise RuntimeError("contrôle : son presque muet")


def deja_en_ligne(titre):
    """Identifiant d'une vidéo récente du même titre : évite un doublon si l'historique n'a pas pu être enregistré."""
    from autopilot import youtube
    yt = youtube._service("fr")
    c = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    try:
        r = yt.playlistItems().list(part="snippet", playlistId=c, maxResults=15).execute()
    except Exception:                              # chaîne encore vide
        return None
    return next((x["snippet"]["resourceId"]["videoId"] for x in r.get("items", []) if ep.norm(x["snippet"]["title"]) == ep.norm(titre)), None)


def playlist_de(episode):
    f = os.path.join(ep.ICI, "episodes", episode)
    return (ep.charger(f)[1].get("playlist") if os.path.exists(f + ".json") else None) or PLAYLIST


def ranger(yt, vid, titre, attentes=(0, 15, 30, 60, 120)):
    """Range la vidéo dans la playlist, une seule fois. YouTube refuse parfois (erreur 409),
    surtout si la playlist vient d'être créée : on regarde si elle y est déjà, sinon on réessaie."""
    from autopilot import config, youtube

    def presente():
        f = os.path.join(config.DATA_DIR, "playlists.json")
        if not os.path.exists(f):
            return False
        with open(f, encoding="utf-8") as g:
            pid = json.load(g).get(f"main|fr|{titre}")
        return bool(pid and yt.playlistItems().list(part="id", playlistId=pid, videoId=vid).execute().get("items"))

    erreur = None
    for a in attentes:
        time.sleep(a)
        try:
            if presente():
                return
            youtube.add_to_playlist(vid, titre, "fr")
            return
        except Exception as e:
            erreur = e
            print(f"   … playlist : {str(e)[:120]}")
    if not presente():
        raise erreur


def publier(m, D, mp4, quand):
    """Envoi en privé, programmé pour devenir public à l'heure dite."""
    from autopilot import config, youtube
    from googleapiclient.http import MediaFileUpload
    yt = youtube._service("fr")
    statut = {"privacyStatus": "private", "selfDeclaredMadeForKids": False}
    if quand:
        statut["publishAt"] = quand.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    else:
        statut["privacyStatus"] = os.getenv("VEILLE_YT_PRIVACY") or "public"
    req = yt.videos().insert(part="snippet,status", notifySubscribers=True, body={
        "snippet": {"title": m["titre_youtube"][:100], "description": ep.description(m, D)[:4900], "tags": m["tags"][:30], "categoryId": "22",
                    "defaultLanguage": "fr", "defaultAudioLanguage": "fr"}, "status": statut},
        media_body=MediaFileUpload(mp4, chunksize=16 * 1024 * 1024, resumable=True, mimetype="video/mp4"))
    rep = None
    while rep is None:
        _, rep = req.next_chunk(num_retries=6)
    vid, notes = rep["id"], []
    print(f"   ✓ YouTube : https://youtu.be/{vid}")

    def essai(nom, f):
        try:
            f()
        except Exception as e:
            notes.append(f"{nom} : {str(e)[:160]}")
    essai("miniature", lambda: yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(mp4[:-4] + ".jpg", mimetype="image/jpeg")).execute())
    essai("sous-titres", lambda: yt.captions().insert(part="snippet", body={"snippet": {"videoId": vid, "language": "fr", "name": ""}},
                                                     media_body=MediaFileUpload(mp4[:-4] + ".srt", mimetype="application/octet-stream")).execute())
    config.DATA_DIR = os.path.join(ep.ICI, "data")
    essai("playlist", lambda: ranger(yt, vid, m.get("playlist") or PLAYLIST))
    for x in historique()[-10:]:                   # rattrape les épisodes récents restés hors playlist
        essai(f"playlist ({x['episode']})", lambda x=x: ranger(yt, x["youtube"], playlist_de(x["episode"]), (0, 20)))
    return vid, notes


def lancer(essai, choix=None, force=False):
    maintenant = dt.datetime.now(TZ)
    jour, h = str(maintenant.date()), historique()
    if not essai and not force and any(x["date"] == jour for x in h):
        print(f"Déjà publié pour {jour}.")
        return True
    pret, msg = compte()
    print(f"=== {NOM}, {jour} === {msg}")
    if not essai and not pret:
        resume([f"## {NOM} : rien n'est publié", f"- {msg}"])
        return True
    faits = {x["episode"] for x in h}
    file = [f for f in ep.fichiers() if (os.path.basename(f).startswith(choix) if choix else os.path.basename(f) not in faits)]
    rejets = []
    base = None
    for f in file:
        e = ep.valider(f)
        if not e:
            base = f
            break
        rejets += [f"- {os.path.basename(f)} refusé : {x}" for x in e]
    if not base:
        resume([f"## {NOM} : aucun épisode prêt, rien n'est publié", *rejets])
        return False
    if not essai:
        meta = ep.charger(base)[1]
        vid = deja_en_ligne(meta["titre_youtube"])
        if vid:
            ecrire(h + [{"date": jour, "episode": meta["id"], "titre": meta["titre_youtube"], "youtube": vid, "publie_a": HEURE, "notes": ["déjà en ligne"]}])
            resume([f"## {NOM} : « {meta['titre_youtube']} » est déjà sur la chaîne", f"- https://youtu.be/{vid}"])
            return True
    m, D, mp4, doutes = fabriquer(base)
    infos = [f"## {NOM}, {jour}", f"- {m['titre_youtube']}", f"- {D['T'] / 60:.0f} min, {len(D['clips'])} phrases, {len(doutes)} à surveiller à l'oreille, voix : {m.get('voix_utilisee', 'enregistrée')}", *rejets]
    if essai:
        resume(infos + ["- simulation : rien n'est publié, la vidéo est dans les artefacts"])
        return True
    hh, mm = map(int, HEURE.split(":"))
    quand = maintenant.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if quand < dt.datetime.now(TZ) + dt.timedelta(minutes=10):
        quand = None                              # l'heure est passée : publication immédiate
    vid, notes = publier(m, D, mp4, quand)
    h = [x for x in h if x["date"] != jour] + [{"date": jour, "episode": m["id"], "titre": m["titre_youtube"], "youtube": vid,
                                               "publie_a": HEURE if quand else "immédiat", "notes": notes}]
    ecrire(h)
    reste = len([f for f in ep.fichiers() if os.path.basename(f) not in {x["episode"] for x in h}])
    resume(infos + [f"- ✓ https://youtu.be/{vid}, public à {HEURE if quand else 'l’instant'}", *(f"- ⚠ {n}" for n in notes), f"- épisodes en réserve : {reste}"])
    return True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--force", action="store_true", help="publier même si un épisode est déjà parti aujourd'hui")
    p.add_argument("--episode", help="numéro à trois chiffres")
    a = p.parse_args()
    os.makedirs(SORTIE, exist_ok=True)
    try:
        if a.check:
            ok, msg = compte()
            resume([f"## Compte de {NOM}", f"- {'✓' if ok else '✗'} {msg}"])
        else:
            ok = lancer(a.dry_run, a.episode, a.force)
    except Exception:
        traceback.print_exc()
        resume([f"## ❌ {NOM} : échec", "Voir le journal du lancement."])
        ok = False
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
