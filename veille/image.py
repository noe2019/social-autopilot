# -*- coding: utf-8 -*-
"""Montage : chaque décor est une boucle de 24 s encodée en 12 blocs de 2 s, copiés tels quels ;
seuls les blocs avec du texte ou un fondu sont recalculés. Une heure s'encode ainsi en quelques minutes."""
import collections
import json
import os
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import decors

W, H = 1920, 1080
N, G = decors.N, 60                       # images par boucle, images par bloc
FS = W * H * 3 // 2
POLICE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "EBGaramond12")
COUL = ["-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
RAW = ["-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", "30"]


def dessiner(nom, spec, trav):
    """Boucle complète d'un décor, en 12 blocs presque sans perte."""
    d = os.path.join(trav, "boucles")
    os.makedirs(d, exist_ok=True)
    if os.path.exists(os.path.join(d, nom + ".ok")):
        return
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "30", "-i", "-",
                          "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "8",
                          "-g", str(G), "-keyint_min", str(G), "-sc_threshold", "0", "-threads", "1",
                          "-f", "segment", "-segment_time", "2", "-reset_timestamps", "1", os.path.join(d, nom + "_%02d.mkv")], stdin=subprocess.PIPE)
    for f in decors.frames(spec):
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait():
        raise RuntimeError(f"décor {nom} : échec de l'encodage")
    open(os.path.join(d, nom + ".ok"), "w").close()


class Boucles:
    def __init__(self, trav):
        self.d, self.c = os.path.join(trav, "boucles"), collections.OrderedDict()

    def bloc(self, nom, k):
        if (nom, k) not in self.c:
            while len(self.c) >= 3:
                self.c.popitem(last=False)
            b = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(self.d, f"{nom}_{k:02d}.mkv"), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                               stdout=subprocess.PIPE, check=True).stdout
            a = np.frombuffer(b, np.uint8).reshape(-1, FS)
            if len(a) != G:
                raise RuntimeError(f"bloc {nom} {k} : {len(a)} images")
            self.c[(nom, k)] = a
        self.c.move_to_end((nom, k))
        return self.c[(nom, k)]

    def image(self, nom, i):
        return self.bloc(nom, i // G)[i % G]


def rvb(yuv):
    a = yuv.reshape(H * 3 // 2, W)
    y = 1.1644 * (a[:H].astype(np.float32) - 16)
    g = lambda q: cv2.resize(q.reshape(H // 2, W // 2), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32) - 128
    u, v = g(a[H:H * 5 // 4]), g(a[H * 5 // 4:])
    return Image.fromarray(np.clip(np.stack([y + 1.7927 * v, y - .2132 * u - .5329 * v, y + 2.1124 * u], 2), 0, 255).astype(np.uint8))


class Film:
    def __init__(self, D, specs, trav):
        self.D, self.T, self.sc, self.specs, self.trav = D, D["T"], D["sc"], specs, trav
        self.b, self.cache = Boucles(trav), {}

    def scene(self, t):
        return [n for a, n in self.sc if a <= t + 1e-6][-1]

    def texte(self, o):
        a, b, k, s, r = o
        sp = self.specs[self.scene(max(0, a + 1))]
        cx, larg = sp.get("texte_x", decors.TEXTE[sp["ciel"]]), sp.get("texte_l", 1020)
        im = Image.new("L", (W, H), 0)
        d = ImageDraw.Draw(im)
        F = lambda z, q="Regular": ImageFont.truetype(f"{POLICE}-{q}.otf", z)
        typo = lambda x: x.replace("'", "’").replace(" ;", "\u00a0;").replace(" :", "\u00a0:").replace(" !", "\u00a0!").replace(" ?", "\u00a0?")
        if k == "T":
            d.text((cx, 330), typo(s), 255, F(92), anchor="mm")
            d.text((cx, 425), typo(r), 205, F(46, "Italic"), anchor="mm")
        else:
            f, L = F(54), [""]
            for q in typo(s).split(" "):
                z = (L[-1] + " " + q).strip()
                if d.textlength(z, f) > larg:
                    L.append(q)
                else:
                    L[-1] = z
            y = 340 - (len(L) - 1) * 35
            for l in L:
                d.text((cx, y), l, 240, f, anchor="mm")
                y += 70
            d.text((cx, y + 16), typo(r), 165, F(32, "Italic"), anchor="mm")
        m = np.array(im)
        ys, xs = np.where(m > 0)
        p = lambda v, lo, hi: min(hi, max(lo, int(v) // 2 * 2))
        y0, y1, x0, x1 = p(ys.min() - 60, 0, H), p(ys.max() + 60, 0, H), p(xs.min() - 80, 0, W), p(xs.max() + 80, 0, W)
        m = m[y0:y1, x0:x1].astype(np.float32) / 255
        return y0, y1, x0, x1, m, np.clip(cv2.GaussianBlur(m, (0, 0), 16) * 1.5, 0, .42)

    def image(self, f):
        t, k = f / 30, f % N
        cur = [(a, n) for a, n in self.sc if a <= t + 1e-6]
        i, (a, n) = len(cur) - 1, cur[-1]
        F = self.b.image(n, k)
        if i and t - a < 3:
            q = (t - a) / 3
            q = q * q * (3 - 2 * q)
            F = cv2.addWeighted(self.b.image(self.sc[i - 1][1], k), 1 - q, F, q, 0).reshape(-1)
        else:
            F = np.array(F)
        for j, o in enumerate(self.D["ov"]):
            if o[0] <= t < o[1]:
                if j not in self.cache:
                    if len(self.cache) > 4:
                        self.cache.clear()
                    self.cache[j] = self.texte(o)
                y0, y1, x0, x1, m, sh = self.cache[j]
                fd = 1.4 if o[2] == "T" else .6
                al = min((t - o[0]) / fd, (o[1] - t) / fd, 1)
                al = al * al * (3 - 2 * al)
                Y = F[:W * H].reshape(H, W)[y0:y1, x0:x1]
                z = Y * (1 - sh * al) + 16 * sh * al
                Y[:] = (z * (1 - m * al) + 222 * m * al + .5).astype(np.uint8)
                mh = cv2.resize(m, ((x1 - x0) // 2, (y1 - y0) // 2), interpolation=cv2.INTER_AREA) * al
                for p, cv in ((0, 118), (1, 134)):
                    b = W * H + p * W * H // 4
                    U = F[b:b + W * H // 4].reshape(H // 2, W // 2)[y0 // 2:y1 // 2, x0 // 2:x1 // 2]
                    U[:] = (U * (1 - mh) + cv * mh + .5).astype(np.uint8)
        q = min(1, t / 2, max(0, (self.T - 1 - t) / 19))
        if q < 1:
            F[:W * H] = (16 + (F[:W * H].astype(np.float32) - 16) * q).astype(np.uint8)
            F[W * H:] = (128 + (F[W * H:].astype(np.float32) - 128) * q).astype(np.uint8)
        return F

    def _enc(self, sortie, images):
        p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", *RAW, *COUL, "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                              "-x264-params", "keyint=60:min-keyint=60:scenecut=0:open-gop=0:aq-mode=3:threads=2", *COUL, "-f", "h264", sortie + ".part"],
                             stdin=subprocess.PIPE)
        for x in images:
            p.stdin.write(x.tobytes())
        p.stdin.close()
        if p.wait():
            raise RuntimeError("échec de l'encodage")
        os.rename(sortie + ".part", sortie)

    def assembler(self, mix, mp4):
        seg = os.path.join(self.trav, "seg")
        os.makedirs(seg, exist_ok=True)
        C = int(np.ceil(self.T * 30 / G))
        bouge = lambda c: (c == 0 or (c + 1) * 2 > self.T - 20 or any(o[0] < (c + 1) * 2 and o[1] > c * 2 for o in self.D["ov"])
                           or any(x and x < (c + 1) * 2 and x + 3 > c * 2 for x, _ in self.sc))
        parts, c = [], 0
        while c < C:
            if bouge(c):
                e = c
                while e < C and bouge(e):
                    e += 1
                f = os.path.join(seg, f"d{c:05d}.h264")
                self._enc(f, (self.image(i) for i in range(c * G, e * G)))
                c = e
            else:
                n, k = self.scene(c * 2 + .001), c % 12
                f = os.path.join(seg, f"l_{n}_{k}.h264")
                if not os.path.exists(f):
                    self._enc(f, self.b.bloc(n, k))
                c += 1
            parts.append(f)
        tout = os.path.join(self.trav, "tout.h264")
        with open(tout, "wb") as o:
            for q in parts:
                with open(q, "rb") as i:
                    o.write(i.read())
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-r", "30", "-f", "h264", "-i", tout, "-i", mix, "-map", "0:v", "-map", "1:a",
                        "-c", "copy", "-movflags", "+faststart", mp4], check=True)
        os.remove(tout)


def miniature(yuv, lignes, jpg):
    from PIL import ImageFilter
    a = np.clip(np.asarray(rvb(yuv).resize((1280, 720), Image.LANCZOS)).astype(np.float32) * 1.28 + 6, 0, 255)
    im = Image.fromarray(a.astype(np.uint8))
    d = ImageDraw.Draw(im)
    z = 150
    while max(d.textlength(l, ImageFont.truetype(POLICE + "-Bold.otf", z)) for l in lignes) > 700:
        z -= 4
    f = ImageFont.truetype(POLICE + "-Bold.otf", z)
    y = 330 - (len(lignes) - 1) * z * .49 - (40 if len(lignes) == 3 else 60)
    om = Image.new("L", im.size, 0)
    for i, l in enumerate(lignes):
        ImageDraw.Draw(om).text((60, y + i * z * .98), l, 255, f, anchor="lm")
    im.paste((4, 6, 16), (0, 0), om.filter(ImageFilter.GaussianBlur(16)))
    for i, l in enumerate(lignes):
        ImageDraw.Draw(im).text((60, y + i * z * .98), l, (255, 246, 226), f, anchor="lm")
    im.save(jpg, quality=92)


if __name__ == "__main__":            # python -m veille.image nom spec.json dossier
    dessiner(sys.argv[1], json.loads(sys.argv[2]), sys.argv[3])
