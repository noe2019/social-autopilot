# -*- coding: utf-8 -*-
"""
Identité visuelle Hackia : gabarits d'images (cartes, captures, miniatures)
=========================================================================
Toujours les mêmes couleurs (bleu nuit + vert), la même police (Montserrat,
licence OFL, dans assets/fonts) et la même mise en page, pour que chaque vidéo
soit reconnaissable au premier coup d'œil.

Vertical 1080x1920 (Shorts) :
  haut        bandeau de série
  240-1240    zone de contenu (carte, capture, consigne)
  ~1450       sous-titres mot à mot (gérés par captions.py)
Horizontal 1920x1080 (vidéos longues) : contenu au-dessus de y=860, sous-titres en bas.
"""
import os
import re

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_DIR = os.path.join(ROOT, "assets", "fonts")

NAVY = (11, 16, 32)
PANEL = (22, 30, 54)
DOT = (30, 40, 66)
GREEN = (92, 255, 128)
WHITE = (255, 255, 255)
GREY = (150, 162, 186)
DIM = (92, 104, 130)

SIZES = {"vertical": (1080, 1920), "horizontal": (1920, 1080)}


def font(size, weight="black"):
    name = {"black": "Montserrat-Black.ttf", "bold": "Montserrat-ExtraBold.ttf",
            "semi": "Montserrat-SemiBold.ttf"}[weight]
    p = os.path.join(FONT_DIR, name)
    if os.path.exists(p):
        return ImageFont.truetype(p, size)
    for alt in ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(alt):
            return ImageFont.truetype(alt, size)
    return ImageFont.load_default()


# --------------------------------------------------------------------------- #
#  Outils de dessin
# --------------------------------------------------------------------------- #
def base(orientation):
    """Fond bleu nuit avec une trame de points discrète."""
    w, h = SIZES[orientation]
    img = Image.new("RGB", (w, h), NAVY)
    d = ImageDraw.Draw(img)
    step = 44
    for y in range(step // 2, h, step):
        for x in range(step // 2, w, step):
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=DOT)
    return img.convert("RGBA")


def wrap(d, text, f, maxw):
    lines, cur = [], ""
    for word in text.split():
        test = f"{cur} {word}".strip()
        if d.textlength(test, font=f) > maxw and cur:
            lines.append(cur)
            cur = word
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def fit(d, text, maxw, maxh, start, weight="black", min_size=40, spacing=1.18, max_lines=None):
    """Plus grande taille de police qui fait tenir le texte dans la boîte."""
    size = start
    while size >= min_size:
        f = font(size, weight)
        lines = wrap(d, text, f, maxw)
        if len(lines) * size * spacing <= maxh and (not max_lines or len(lines) <= max_lines):
            return f, lines, size
        size -= 4
    f = font(min_size, weight)
    return f, wrap(d, text, f, maxw), min_size


def draw_lines(d, lines, f, size, cx, top, fill=WHITE, spacing=1.18, highlight=None, anchor="center"):
    """Lignes centrées (ou alignées à gauche si anchor='left', cx = x de départ).
    highlight : mots (sans ponctuation, minuscules) à écrire en vert."""
    y = top
    hl = {re.sub(r"\W", "", h).lower() for h in (highlight or [])}
    for line in lines:
        words = line.split()
        total = d.textlength(line, font=f)
        x = cx - total / 2 if anchor == "center" else cx
        for i, wd in enumerate(words):
            col = GREEN if re.sub(r"\W", "", wd).lower() in hl else fill
            d.text((x, y), wd, font=f, fill=col)
            x += d.textlength(wd + (" " if i < len(words) - 1 else ""), font=f)
        y += int(size * spacing)
    return y


def pill(d, cx, cy, text, f, fg=GREEN, bg=PANEL, border=GREEN, anchor="center"):
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    w, h = r - l + 56, b - t + 30
    x0 = cx - w // 2 if anchor == "center" else cx
    d.rounded_rectangle([x0, cy - h // 2, x0 + w, cy + h // 2], radius=h // 2, fill=bg, outline=border, width=3)
    d.text((x0 + w // 2, cy), text, font=f, fill=fg, anchor="mm")
    return x0 + w


def header(img, orientation, series):
    d = ImageDraw.Draw(img)
    if not series:
        return
    if orientation == "vertical":
        pill(d, img.width // 2, 130, series.upper(), font(34, "bold"))
    else:
        pill(d, 70, 74, series.upper(), font(28, "bold"), anchor="left")


def paste_card(img, pic, box, radius=26, border=None):
    """Colle une image (capture) dans la boîte (x0, y0, x1, y1), coins arrondis + ombre."""
    x0, y0, x1, y1 = box
    r = min((x1 - x0) / pic.width, (y1 - y0) / pic.height)
    p = pic.resize((max(1, int(pic.width * r)), max(1, int(pic.height * r))), Image.LANCZOS)
    x = x0 + (x1 - x0 - p.width) // 2
    y = y0 + (y1 - y0 - p.height) // 2
    shadow = Image.new("RGBA", (p.width + 60, p.height + 60), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle([30, 34, p.width + 30, p.height + 34], radius, fill=(0, 0, 0, 170))
    img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(18)), (x - 30, y - 30))
    m = Image.new("L", p.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, p.width - 1, p.height - 1], radius, fill=255)
    img.paste(p.convert("RGB"), (x, y), m)
    if border:
        ImageDraw.Draw(img).rounded_rectangle([x - 2, y - 2, x + p.width + 1, y + p.height + 1], radius + 2,
                                              outline=border, width=4)
    return (x, y, x + p.width, y + p.height)


def crop_variant(shot_path, k):
    """Variantes d'une capture pour changer d'image souvent : 0 = entière,
    1 = zoom sur le haut (titre de la page), 2 = zoom sur le centre."""
    im = Image.open(shot_path).convert("RGB")
    W, H = im.size
    if k == 1:
        return im.crop((0, 0, W, int(H * 0.58)))
    if k == 2:
        return im.crop((0, int(H * 0.36), W, H))
    return im


def _save(img, out):
    img.convert("RGB").save(out)
    return out


# --------------------------------------------------------------------------- #
#  Cartes verticales (Shorts)
# --------------------------------------------------------------------------- #
def v_text(out, text, series="", label="", shot=None, credit="", highlight=None, size=96, full=True):
    """Grand texte (accroche, résultat, appel à l'action), capture facultative en dessous.
    full=True : pas de sous-titres sur cette carte, le texte occupe tout l'écran."""
    img = base("vertical")
    header(img, "vertical", series)
    d = ImageDraw.Draw(img)
    top, bottom = (300, 1600) if full else (250, 1250)
    if label:
        pill(d, 540, top + 30, label.upper(), font(36, "bold"), fg=NAVY, bg=GREEN, border=GREEN)
        top += 100
    if shot and os.path.exists(shot):
        f, lines, sz = fit(d, text, 940, 480, min(size, 88))
        y = draw_lines(d, lines, f, sz, 540, top, highlight=highlight)
        paste_card(img, crop_variant(shot, 0), (100, y + 50, 980, bottom), border=GREEN)
        if credit:
            d.text((540, bottom + 40), credit, font=font(28, "semi"), fill=GREY, anchor="mm")
    else:
        f, lines, sz = fit(d, text, 940, bottom - top, size)
        h = len(lines) * int(sz * 1.18)
        draw_lines(d, lines, f, sz, 540, top + (bottom - top - h) // 2, highlight=highlight)
    return _save(img, out)


def v_tool(out, name, what="", series="", shot=None, variant=0, credit="", label="L'OUTIL"):
    """Nom de l'outil en vert + capture de son site (ou description)."""
    img = base("vertical")
    header(img, "vertical", series)
    d = ImageDraw.Draw(img)
    has_shot = bool(shot and os.path.exists(shot))
    f, lines, sz = fit(d, name, 940, 260, 120 if has_shot or what else 150, max_lines=2)
    if has_shot:
        top = 250
    else:                                   # sans capture : bloc centré dans l'écran
        f2, l2, s2 = fit(d, what, 900, 600, 66, weight="semi") if what else (None, [], 0)
        block = len(lines) * int(sz * 1.18) + (60 + len(l2) * int(s2 * 1.18) if what else 0)
        top = max(330, 820 - block // 2)
        pill(d, 540, top - 70, label, font(34, "bold"), fg=NAVY, bg=GREEN)
    y = draw_lines(d, lines, f, sz, 540, top, fill=GREEN)
    if shot and os.path.exists(shot):
        paste_card(img, crop_variant(shot, variant), (100, y + 40, 980, 1240), border=GREEN)
        if credit:
            d.text((540, 1285), credit, font=font(28, "semi"), fill=GREY, anchor="mm")
    elif what:
        draw_lines(d, l2, f2, s2, 540, y + 60, fill=WHITE)
    return _save(img, out)


def v_step(out, num, label, series="", shot=None, variant=1):
    """Étape numérotée : pastille verte + intitulé (+ zoom sur la capture)."""
    img = base("vertical")
    header(img, "vertical", series)
    d = ImageDraw.Draw(img)
    has_shot = bool(shot and os.path.exists(shot))
    cy = 380 if has_shot else 620
    d.ellipse([540 - 95, cy - 95, 540 + 95, cy + 95], fill=GREEN)
    d.text((540, cy + 4), str(num), font=font(120), fill=NAVY, anchor="mm")
    f, lines, sz = fit(d, label, 940, 300, 96, max_lines=3)
    y = draw_lines(d, lines, f, sz, 540, cy + 140)
    if has_shot:
        paste_card(img, crop_variant(shot, variant), (100, y + 40, 980, 1240))
    return _save(img, out)


def v_prompt(out, prompt, lang="fr", series=""):
    """Carte « consigne à copier » : la phrase exacte à taper dans l'IA."""
    img = base("vertical")
    header(img, "vertical", series)
    d = ImageDraw.Draw(img)
    label = "CONSIGNE À COPIER" if lang == "fr" else "PROMPT TO COPY"
    f, lines, sz = fit(d, prompt, 820, 640, 68, weight="bold", min_size=40)
    box_h = len(lines) * int(sz * 1.25) + 220
    y0 = 250 + (1000 - box_h) // 2
    d.rounded_rectangle([70, y0, 1010, y0 + box_h], radius=36, fill=PANEL, outline=GREEN, width=5)
    pill(d, 540, y0, label, font(32, "bold"), fg=NAVY, bg=GREEN, border=GREEN)
    # petite icône « copier »
    ix, iy = 930, y0 + 60
    d.rounded_rectangle([ix - 22, iy - 16, ix + 10, iy + 26], 6, outline=GREY, width=4)
    d.rounded_rectangle([ix - 8, iy - 30, ix + 24, iy + 12], 6, outline=GREY, width=4, fill=PANEL)
    draw_lines(d, lines, f, sz, 540, y0 + 120, spacing=1.25)
    return _save(img, out)


def v_result(out, text, label, series="", tool=""):
    """Exemple de résultat : une bulle de réponse d'IA, pour montrer ce qu'on obtient."""
    img = base("vertical")
    header(img, "vertical", series)
    d = ImageDraw.Draw(img)
    pill(d, 540, 290, label.upper(), font(36, "bold"), fg=NAVY, bg=GREEN)
    f, lines, sz = fit(d, text, 800, 900, 60, weight="semi", min_size=34, spacing=1.3)
    h = len(lines) * int(sz * 1.3) + 150
    y0 = 380 + max(0, (1180 - h) // 2 - 60)
    d.rounded_rectangle([90, y0, 990, y0 + h], radius=40, fill=(245, 247, 250))
    d.ellipse([60, y0 - 30, 140, y0 + 50], fill=GREEN)
    d.text((100, y0 + 10), "IA", font=font(34), fill=NAVY, anchor="mm")
    if tool:
        d.text((170, y0 + 22), tool, font=font(30, "bold"), fill=DIM)
    draw_lines(d, lines, f, sz, 140, y0 + 90, fill=NAVY, spacing=1.3, anchor="left")
    return _save(img, out)


def v_list(out, heading, items, series=""):
    """Titre + liste numérotée (programme d'une vidéo, points clés)."""
    img = base("vertical")
    header(img, "vertical", series)
    d = ImageDraw.Draw(img)
    f, lines, sz = fit(d, heading, 940, 220, 96, max_lines=2)
    y = draw_lines(d, lines, f, sz, 540, 280, fill=GREEN) + 50
    row = min(230, (1600 - y) // max(len(items), 1))
    for i, it in enumerate(items, 1):
        cy = y + (i - 1) * row + row // 2
        d.ellipse([70, cy - 38, 146, cy + 38], fill=GREEN)
        d.text((108, cy + 2), str(i), font=font(44), fill=NAVY, anchor="mm")
        fi, li, si = fit(d, it, 820, row - 20, 64, weight="bold", min_size=36, max_lines=2)
        hh = len(li) * int(si * 1.18)
        draw_lines(d, li, fi, si, 180, cy - hh // 2, anchor="left")
    return _save(img, out)


# --------------------------------------------------------------------------- #
#  Cartes horizontales (vidéos longues)
# --------------------------------------------------------------------------- #
def h_title(out, title, series="", kicker=""):
    img = base("horizontal")
    header(img, "horizontal", series)
    d = ImageDraw.Draw(img)
    top = 250
    if kicker:
        d.text((960, top), kicker.upper(), font=font(40, "bold"), fill=GREEN, anchor="mm")
        top += 70
    f, lines, sz = fit(d, title, 1600, 520, 120)
    h = len(lines) * int(sz * 1.18)
    draw_lines(d, lines, f, sz, 960, top + (560 - h) // 2)
    return _save(img, out)


def h_points(out, heading, points, current, series="", kicker=""):
    """Liste de points révélés au fil de la narration ; le point en cours est en vert."""
    img = base("horizontal")
    header(img, "horizontal", series)
    d = ImageDraw.Draw(img)
    if kicker:
        d.text((120, 170), kicker.upper(), font=font(34, "bold"), fill=GREEN)
    f, lines, sz = fit(d, heading, 1680, 200, 84, max_lines=2)
    y = draw_lines(d, lines, f, sz, 120, 225, anchor="left")
    y += 40
    n = len(points)
    row_h = min(150, (870 - y) // max(n, 1))
    for i, p in enumerate(points[: current + 1]):
        cy = y + i * row_h + row_h // 2
        on = i == current
        r = 34
        d.ellipse([120, cy - r, 120 + 2 * r, cy + r], fill=GREEN if on else PANEL, outline=GREEN, width=4)
        d.text((120 + r, cy + 2), str(i + 1), font=font(38), fill=NAVY if on else GREEN, anchor="mm")
        fp, lp, sp = fit(d, p, 1560, row_h - 16, 68 if on else 58, weight="black" if on else "bold",
                         min_size=34, max_lines=1)
        d.text((230, cy), lp[0] if lp else p, font=fp, fill=WHITE if on else GREY, anchor="lm")
    return _save(img, out)


def h_shot(out, shot, series="", credit="", variant=0, caption=""):
    img = base("horizontal")
    header(img, "horizontal", series)
    d = ImageDraw.Draw(img)
    top = 150
    if caption:
        f, lines, sz = fit(d, caption, 1600, 90, 60, max_lines=1)
        draw_lines(d, lines, f, sz, 960, 140, fill=GREEN)
        top = 240
    paste_card(img, crop_variant(shot, variant), (260, top, 1660, 850), border=GREEN)
    if credit:
        d.text((960, 885), f"Source : {credit}", font=font(26, "semi"), fill=GREY, anchor="mm")
    return _save(img, out)


# --------------------------------------------------------------------------- #
#  Miniature YouTube (1280x720)
# --------------------------------------------------------------------------- #
def thumbnail(out, text, series="", tool="", shot=None):
    """Gros texte de 2 à 5 mots (dernier mot en vert), capture inclinée à droite."""
    w, h = 1280, 720
    img = Image.new("RGB", (w, h), NAVY).convert("RGBA")
    d = ImageDraw.Draw(img)
    for y in range(22, h, 44):
        for x in range(22, w, 44):
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=DOT)
    has_shot = bool(shot and os.path.exists(shot))
    text_w = 600 if has_shot else 1120
    if has_shot:
        pic = crop_variant(shot, 0).convert("RGB")
        pic.thumbnail((540, 420))
        card = Image.new("RGBA", (pic.width + 16, pic.height + 16), GREEN + (255,))
        card.paste(pic, (8, 8))
        card = card.rotate(-6, expand=True, resample=Image.BICUBIC)
        sh = Image.new("RGBA", card.size, (0, 0, 0, 0))
        sh.paste((0, 0, 0, 200), (0, 0) + card.size, card)
        img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(20)), (w - card.width - 10, (h - card.height) // 2 + 24))
        img.alpha_composite(card, (w - card.width - 24, (h - card.height) // 2))
    words = text.split()
    f, lines, sz = fit(d, text.upper(), text_w, 470, 150, min_size=64, spacing=1.06, max_lines=3)
    last = re.sub(r"\W", "", words[-1]).lower() if words else ""
    y0 = (h - len(lines) * int(sz * 1.06)) // 2 - 20
    for i, line in enumerate(lines):
        x = 60
        for j, wd in enumerate(line.split()):
            col = GREEN if (i == len(lines) - 1 and re.sub(r"\W", "", wd).lower() == last) else WHITE
            # contour sombre pour la lisibilité
            d.text((x, y0), wd, font=f, fill=col, stroke_width=6, stroke_fill=NAVY)
            x += d.textlength(wd + " ", font=f)
        y0 += int(sz * 1.06)
    if tool:
        pill(d, 60, h - 70, tool, font(34, "bold"), fg=NAVY, bg=GREEN, anchor="left")
    elif series:
        pill(d, 60, h - 70, series.upper(), font(28, "bold"), anchor="left")
    d.rectangle([0, 0, w - 1, h - 1], outline=GREEN, width=8)
    return _save(img, out)
