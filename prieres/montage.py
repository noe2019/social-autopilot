# -*- coding: utf-8 -*-
"""Montage vertical 1080×1920 : clips de nature en fondu enchaîné, titre, verset, sous-titres, voix, musique."""
import glob
import os
import re
import subprocess

from autopilot import tts

ICI = os.path.dirname(os.path.abspath(__file__))
POLICES = os.path.join(ICI, "assets", "fonts")
MUSIQUES = os.path.join(ICI, "assets", "music")
W, H, FPS, FONDU = 1080, 1920, 30, 1.0
FIN = 1.6                                   # la dernière image reste un instant après « amen »


def _t(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _esc(s):
    """Espaces insécables du français devant ? ! ; : et dans les guillemets."""
    s = s.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\u202f", " ")
    s = re.sub(r"\s*([?!;]|:(?=\s|$))", "\u00a0\\1", s)
    return re.sub(r"\s*»", "\u00a0»", re.sub(r"«\s*", "«\u00a0", s))


def _lignes(texte, large):
    """Coupe en lignes équilibrées d'au plus `large` caractères."""
    mots, n = texte.split(" "), 1
    while True:
        cible = max(len(texte) / n, 1)
        out, cur = [], ""
        for m in mots:
            if cur and (len(cur) + 1 + len(m) > large or (len(cur) + len(m) / 2 > cible and len(out) < n - 1)):
                out.append(cur)
                cur = m
            else:
                cur = f"{cur} {m}".strip()
        out.append(cur)
        if all(len(x) <= large for x in out) and len(out) <= n or n > 12:
            return out
        n += 1


def _groupes(mots, maxi=26):
    """Phrases courtes : on coupe après la ponctuation, ou quand la ligne est pleine."""
    mots = [m for m in mots if re.search(r"\w", m[2])]
    phrases, cur = [], []
    for m in mots:
        cur.append(m)
        if re.search(r"[.!?…;:,]$", m[2]) and len(" ".join(x[2] for x in cur)) >= 12:
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    out = []
    for p in phrases:
        total = len(" ".join(x[2] for x in p))
        n = -(-total // (maxi * 2))          # au plus deux lignes par sous-titre
        part, seuil = [], total / n
        for m in p:
            part.append(m)
            if len(" ".join(x[2] for x in part)) >= seuil and m is not p[-1]:
                out.append(part)
                part = []
        if part:
            out.append(part)
    return out


def sous_titres(d, durees, mots, chemin, signature):
    total = sum(durees) + FIN
    tete = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Titre,Priere Serif Bold,104,&H00FFFFFF,&H00FFFFFF,&H64101820,&H96101820,0,0,0,0,100,100,0,0,1,2,3,5,90,90,0,1
Style: Petit,Priere Serif,48,&H00BFE6FF,&H00FFFFFF,&H64101820,&H96101820,0,0,0,0,100,100,1,0,1,1.5,2,5,90,90,0,1
Style: Verset,Priere Serif Italic,88,&H00FFFFFF,&H00FFFFFF,&H64101820,&H96101820,0,0,0,0,100,100,0,0,1,2,3,5,90,90,0,1
Style: Voix,Priere Serif,82,&H00FFFFFF,&H00FFFFFF,&H50101820,&H96101820,0,0,0,0,100,100,0,0,1,3,3,5,90,90,0,1
Style: Signe,Priere Serif,34,&H30FFFFFF,&H00FFFFFF,&H64101820,&H96101820,0,0,0,0,100,100,1,0,1,1,1,5,90,90,0,1
Style: Dore,Priere Serif,52,&H004CB2E7,&H00FFFFFF,&H64101820,&H96101820,0,0,0,0,100,100,2,0,1,1.5,2,5,90,90,0,1
Style: Filigrane,Priere Serif,32,&H88DEEAF2,&H00FFFFFF,&H50101820,&H00000000,0,0,0,0,100,100,4,0,1,0,0,5,90,90,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []

    def add(a, b, style, y, texte, f=(400, 400)):
        ev.append(f"Dialogue: 0,{_t(a)},{_t(b)},{style},,0,0,0,,{{\\an5\\pos({W // 2},{int(y)})\\fad({f[0]},{f[1]})}}{texte}")

    # titre, dès la première image
    lt = _lignes(_esc(d["titre"]), 17)
    t0 = durees[0]
    haut = 660 - (len(lt) - 1) * 62
    add(0, t0 - 0.1, "Petit", haut - 120, "PRIÈRE DU JOUR", (0, 500))
    for i, l in enumerate(lt):
        add(0, t0 - 0.1, "Titre", haut + i * 124, l, (0, 500))
    # verset, pendant sa lecture
    lv = _lignes(_esc(f"« {d['verset']} »"), 24)
    a, b = t0 + 0.1, t0 + durees[1] - 0.1
    haut = 860 - (len(lv) - 1) * 57
    for i, l in enumerate(lv):
        add(a, b, "Verset", haut + i * 114, l, (600, 500))
    add(a, b, "Dore", haut + len(lv) * 114 + 24, _esc(d["ref"]), (900, 500))
    # sous-titres des autres segments
    debut = 0.0
    for i, (du, ms) in enumerate(zip(durees, mots)):
        if i != 1:
            gs = _groupes(ms)
            for k, g in enumerate(gs):
                fin = gs[k + 1][0][0] if k + 1 < len(gs) else min(g[-1][1] + 0.5, du)
                ls = _lignes(_esc(" ".join(x[2] for x in g)), 27)
                y = 1330 - (len(ls) - 1) * 53
                for j, l in enumerate(ls):
                    add(debut + max(g[0][0] - 0.05, 0), debut + fin, "Voix", y + j * 106, l, (150, 100))
        debut += du
    if signature:
        add(0, total, "Filigrane", 150, _esc(signature), (800, 800))
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(tete + "\n".join(ev) + "\n")


def _voile(chemin):
    """Voile nuit : ciel assombri en haut, cœur plus dense au centre-bas pour la lisibilité du texte blanc."""
    from PIL import Image
    im = Image.new("RGBA", (1, H))
    for y in range(H):
        haut = max(0.0, 1 - y / 760)                 # ciel nocturne : sommet nettement plus sombre
        bas = max(0.0, 1 - abs(y - 1330) / 620)
        milieu = max(0.0, 1 - abs(y - 780) / 700)
        a = 0.30 + 0.20 * haut + 0.24 * bas + 0.18 * milieu
        im.putpixel((0, y), (10, 15, 26, int(255 * min(a, 0.9))))
    im.resize((W, H)).save(chemin)


def plans(n, total):
    """Durée de chaque plan (avant chevauchement des fondus)."""
    return [(total + (n - 1) * FONDU) / n] * n


def musique(ambiance, recentes=()):
    """Morceau instrumental de l'ambiance demandée, celui entendu il y a le plus longtemps."""
    choix = sorted(glob.glob(os.path.join(MUSIQUES, f"{ambiance}_*.mp3"))) or sorted(glob.glob(os.path.join(MUSIQUES, "*.mp3")))
    if not choix:
        raise RuntimeError("aucune musique dans prieres/assets/music")
    vues = list(recentes)
    return min(choix, key=lambda f: max((i for i, n in enumerate(vues) if n == os.path.basename(f)), default=-1))


def assembler(clips, voix, d, durees, mots, sortie, dossier, morceau, signature=""):
    total = sum(durees) + FIN
    ass, voile = os.path.join(dossier, "texte.ass"), os.path.join(dossier, "voile.png")
    sous_titres(d, durees, mots, ass, signature)
    _voile(voile)
    parts = []
    for i, (src, du) in enumerate(zip(clips, plans(len(clips), total))):
        out = os.path.join(dossier, f"plan{i}.mp4")
        # clip trop court : on le ralentit (jusqu'à 2×), et on le boucle en dernier recours
        k = min(max((du + 0.3) / max(tts.duration(src), 0.1), 1.0), 2.0)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", src, "-an", "-vf",
                        f"setpts={k:.4f}*PTS,fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=bicubic,"
                        f"crop={W}:{H},setsar=1,format=yuv420p", "-frames:v", str(int(round(du * FPS)) + 1),
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", out], check=True)
        parts.append((out, du))
    entree, fc, prec, off = [], [], "[0:v]", 0.0
    for p, _ in parts:
        entree += ["-i", p]
    for i in range(1, len(parts)):
        off += parts[i - 1][1] - FONDU
        fc.append(f"{prec}[{i}:v]xfade=transition=fade:duration={FONDU}:offset={off:.3f}[x{i}]")
        prec = f"[x{i}]"
    n = len(parts)
    entree += ["-i", voile, "-i", voix]
    f = ass.replace("\\", "/").replace(":", "\\:")
    fd = POLICES.replace("\\", "/").replace(":", "\\:")
    fc.append(f"{prec}[{n}:v]overlay=0:0,ass='{f}':fontsdir='{fd}',fade=t=out:st={total - 0.8:.2f}:d=0.8,format=yuv420p[v]")
    fc.append(f"[{n + 1}:a]aformat=sample_rates=48000:channel_layouts=stereo,apad=whole_dur={total:.2f},asplit=2[vo][cle]")
    entree += ["-stream_loop", "-1", "-i", morceau]
    vol = float(os.getenv("PRIERE_MUSIQUE") or 0.45)     # la musique s'efface sous la voix, remonte dans les pauses
    fc.append(f"[{n + 2}:a]aformat=sample_rates=48000:channel_layouts=stereo,volume={vol},afade=t=in:d=1.2,"
              f"afade=t=out:st={total - 2.5:.2f}:d=2.5[mu]")
    fc.append("[mu][cle]sidechaincompress=threshold=0.03:ratio=3:attack=40:release=700[md]")
    fc.append("[vo][md]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=11[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", *entree, "-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]",
                    "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-maxrate", "9M",
                    "-bufsize", "14M", "-r", str(FPS), "-g", "60", "-c:a", "aac", "-ar", "48000", "-b:a", "160k",
                    "-movflags", "+faststart", sortie], check=True)
    return total
