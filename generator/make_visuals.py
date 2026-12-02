#!/usr/bin/env python3
"""Générateur de visuels Instagram de Pegasus Assurances (1080 x 1350).

Usage : python3 -I make_visuals.py posts.json dossier_de_sortie [clair|nuit]

posts.json : liste d'objets {"file", "tag", "headline", "sub", "cta", "note"}.
Le thème se choisit avec le 3e argument ou la variable PEGASUS_THEME ;
à défaut, DEFAULT_THEME est utilisé.

La mise en page s'adapte toute seule à la longueur des textes : les polices
rétrécissent si besoin, ce qui évite tout débordement.
"""
import json
import math
import os
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1080, 1350
M = 80                      # marge gauche / droite
MW = W - 2 * M              # largeur utile
DEFAULT_THEME = "clair"

# ----------------------------------------------------------------- thèmes
THEMES = {
    # Fond ivoire, titres bleu marine, touches dorées : sobre et lumineux.
    "clair": {
        "bg_top": (252, 249, 243), "bg_bottom": (242, 236, 223),
        "headline": (14, 31, 63), "highlight": (172, 126, 30),
        "sub": (52, 64, 92), "note": (118, 126, 146),
        "pill_fill": (14, 31, 63), "pill_text": (232, 200, 116), "pill_outline": None,
        "bar": (201, 162, 75), "rule": (201, 162, 75),
        "arcs": (201, 162, 75), "arcs_alpha": 70, "glow": None,
        "logo": "seamless",
        "cta_top": (28, 50, 96), "cta_bottom": (11, 24, 52),
        "cta_text": (232, 200, 116), "cta_site": (255, 255, 255), "cta_phone": (232, 200, 116),
        "cta_line": (255, 255, 255), "cta_line_alpha": 60,
        "shadow": (14, 31, 63), "shadow_opacity": 0.30,
    },
    # Fond bleu nuit, titres blancs, encadré doré : plus chaud que le noir.
    "nuit": {
        "bg_top": (8, 18, 40), "bg_bottom": (15, 32, 66),
        "headline": (255, 255, 255), "highlight": (236, 202, 112),
        "sub": (208, 216, 234), "note": (140, 154, 186),
        "pill_fill": (214, 176, 88), "pill_text": (10, 22, 46), "pill_outline": None,
        "bar": (214, 176, 88), "rule": (214, 176, 88),
        "arcs": (214, 176, 88), "arcs_alpha": 80, "glow": ((46, 82, 150), 0.55),
        "logo": "tile",
        "cta_top": (226, 192, 106), "cta_bottom": (188, 146, 58),
        "cta_text": (10, 22, 46), "cta_site": (10, 22, 46), "cta_phone": (10, 22, 46),
        "cta_line": (10, 22, 46), "cta_line_alpha": 90,
        "shadow": (0, 0, 0), "shadow_opacity": 0.45,
    },
}

# ----------------------------------------------------------------- polices
FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/inter",
             "/usr/share/fonts/truetype/dejavu"]


def find_font(*names):
    for name in names:
        for d in FONT_DIRS:
            path = os.path.join(d, name)
            if os.path.exists(path):
                return path
    raise SystemExit("Police introuvable : " + ", ".join(names))


F_DISPLAY = find_font("InterDisplay-ExtraBold.otf", "Inter-ExtraBold.otf", "Inter-Bold.otf", "DejaVuSans-Bold.ttf")
F_BOLD = find_font("Inter-Bold.otf", "DejaVuSans-Bold.ttf")
F_SEMI = find_font("Inter-SemiBold.otf", "Inter-Bold.otf", "DejaVuSans-Bold.ttf")
F_MEDIUM = find_font("Inter-Medium.otf", "Inter-Regular.otf", "DejaVuSans.ttf")
F_REG = find_font("Inter-Regular.otf", "DejaVuSans.ttf")


def font(path, size):
    return ImageFont.truetype(path, size)


# ----------------------------------------------------------------- texte
NBSP = " "
# chiffre + unité, pour mettre en valeur les chiffres clés du titre
HIGHLIGHT = re.compile(r"[+−-]?\d+(?:[.,]\d+)?(?:[  ]*(?:%|€|ans?\b|jours?\b|mois\b))?")


def typo(text):
    """Typographie française : espaces insécables et apostrophe courbe."""
    text = text.replace("'", "’")
    text = re.sub(r" ([?!:;%€»])", NBSP + r"\1", text)
    text = re.sub(r"(«) ", r"\1" + NBSP, text)
    text = re.sub(r"(\d) (ans?|jours?|mois|M€|Md€)\b", r"\1" + NBSP + r"\2", text)
    return text


def tw(draw, text, fnt):
    return draw.textlength(text, font=fnt)


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for word in text.split(" "):
        trial = (cur + " " + word).strip()
        if not cur or tw(draw, trial, fnt) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    if cur:
        lines.append(cur)
    return lines


def fits(draw, lines, fnt, max_w):
    return all(tw(draw, line, fnt) <= max_w for line in lines)


def balanced(draw, text, fnt, max_w):
    """Césure équilibrée : même nombre de lignes, mais sans dernière ligne orpheline."""
    base = wrap(draw, text, fnt, max_w)
    if len(base) < 2:
        return base
    lo, hi = int(max_w * 0.55), int(max_w)
    while lo < hi:
        mid = (lo + hi) // 2
        trial = wrap(draw, text, fnt, mid)
        if len(trial) == len(base) and fits(draw, trial, fnt, max_w):
            hi = mid
        else:
            lo = mid + 1
    best = wrap(draw, text, fnt, hi)
    return best if len(best) == len(base) and fits(draw, best, fnt, max_w) else base


def fit_single(draw, text, path, max_w, size_max, size_min):
    for size in range(size_max, size_min - 1, -1):
        f = font(path, size)
        if tw(draw, text, f) <= max_w:
            return f
    return font(path, size_min)


def draw_rich(draw, x, y, line, fnt, color, hl_color):
    """Écrit une ligne en colorant les chiffres clés."""
    pos = 0
    for m in HIGHLIGHT.finditer(line):
        if m.start() > pos:
            seg = line[pos:m.start()]
            draw.text((x, y), seg, font=fnt, fill=color)
            x += tw(draw, seg, fnt)
        seg = m.group(0)
        draw.text((x, y), seg, font=fnt, fill=hl_color)
        x += tw(draw, seg, fnt)
        pos = m.end()
    if pos < len(line):
        draw.text((x, y), line[pos:], font=fnt, fill=color)


def draw_tracked(draw, x, y, text, fnt, fill, tracking):
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + tracking
    return x


def tracked_width(draw, text, fnt, tracking):
    return sum(draw.textlength(ch, font=fnt) for ch in text) + tracking * (len(text) - 1)


# ----------------------------------------------------------------- formes
def rr_mask(size, radius, ss=4):
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=radius * ss, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def rr_ring(size, radius, width, ss=4):
    """Liseré arrondi : masque en anneau de l'épaisseur voulue."""
    w, h = size
    m = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(m)
    d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius=radius * ss, fill=255)
    d.rounded_rectangle([width * ss, width * ss, (w - width) * ss - 1, (h - width) * ss - 1],
                        radius=max(radius - width, 1) * ss, fill=0)
    return m.resize((w, h), Image.LANCZOS)


def vgrad(size, top, bottom):
    w, h = size
    g = Image.linear_gradient("L").resize((w, h), Image.BILINEAR)
    return Image.composite(Image.new("RGB", size, bottom), Image.new("RGB", size, top), g)


def drop_shadow(base, box, radius, blur, offset, color, opacity):
    x0, y0, x1, y1 = box
    pad = blur * 3
    mask = Image.new("L", (x1 - x0 + 2 * pad, y1 - y0 + 2 * pad), 0)
    mask.paste(rr_mask((x1 - x0, y1 - y0), radius), (pad, pad))
    mask = mask.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * opacity))
    base.paste(Image.new("RGB", mask.size, color), (x0 - pad + offset[0], y0 - pad + offset[1]), mask)


def glow(base, center, radius, color, strength):
    """Halo lumineux doux : intensité maximale au centre, nulle au bord du cercle."""
    g = Image.radial_gradient("L").resize((2 * radius, 2 * radius), Image.BICUBIC)
    # radial_gradient atteint 255 dans les coins : on le ramène au cercle inscrit
    g = g.point(lambda v: int(((255 - min(255, v * 1.4143)) ** 2) / 255 * strength))
    base.paste(Image.new("RGB", g.size, color), (center[0] - radius, center[1] - radius), g)


def arcs(base, center, radii, color, alpha, ss=3):
    """Cercles fins concentriques (halo derrière le logo)."""
    layer = Image.new("L", (W * ss, H * ss), 0)
    d = ImageDraw.Draw(layer)
    cx, cy = center
    for i, r in enumerate(radii):
        a = int(alpha * (1 - 0.22 * i))
        d.ellipse([(cx - r) * ss, (cy - r) * ss, (cx + r) * ss, (cy + r) * ss], outline=a, width=2 * ss)
    layer = layer.resize((W, H), Image.LANCZOS)
    base.paste(Image.new("RGB", (W, H), color), (0, 0), layer)


def swoosh(base, p0, p1, p2, p3, wmax, color, alpha, ss=3, n=200):
    """Trait doré effilé (courbe de Bézier), clin d'oeil au logo."""
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t ** 2 * p2[0] + t ** 3 * p3[0]
        y = (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t ** 2 * p2[1] + t ** 3 * p3[1]
        pts.append((x, y))
    left, right = [], []
    for i, (x, y) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, n)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln, dx / ln
        wd = wmax * (math.sin(math.pi * i / n) ** 0.9) / 2
        left.append(((x + nx * wd) * ss, (y + ny * wd) * ss))
        right.append(((x - nx * wd) * ss, (y - ny * wd) * ss))
    layer = Image.new("L", (W * ss, H * ss), 0)
    ImageDraw.Draw(layer).polygon(left + right[::-1], fill=alpha)
    layer = layer.resize((W, H), Image.LANCZOS)
    base.paste(Image.new("RGB", (W, H), color), (0, 0), layer)


# ----------------------------------------------------------------- logo
def load_logo():
    clean = os.path.join(HERE, "logo_clean.png")
    path = clean if os.path.exists(clean) else os.path.join(HERE, "logo.png")
    return Image.open(path).convert("RGB"), os.path.exists(clean)


def place_logo(img, mode, T, top_y, lh):
    logo, is_clean = load_logo()
    lw = int(logo.width * lh / logo.height)
    logo = logo.resize((lw, lh), Image.LANCZOS)
    if mode == "seamless" and is_clean:
        x = W - M - lw + 26                      # marges internes du fichier logo
        region = img.crop((x, top_y, x + lw, top_y + lh))
        img.paste(ImageChops.multiply(region, logo), (x, top_y))
        return x
    # pastille blanche aux coins arrondis, fin liseré doré
    x = W - M - lw
    mask = rr_mask((lw, lh), 26)
    drop_shadow(img, (x, top_y, x + lw, top_y + lh), 26, 14, (0, 8), T["shadow"], T["shadow_opacity"])
    img.paste(logo, (x, top_y), mask)
    img.paste(Image.new("RGB", (lw, lh), T["bar"]), (x, top_y), rr_ring((lw, lh), 26, 3))
    return x


# ----------------------------------------------------------------- visuel
def make(post, theme, out_dir):
    T = THEMES[theme]
    img = vgrad((W, H), T["bg_top"], T["bg_bottom"])
    if T["glow"]:
        glow(img, (W - 120, 120), 700, T["glow"][0], T["glow"][1])

    top_y, lh = 46, 256
    # halo discret derrière le logo
    arcs(img, (W - M - 130, top_y + lh // 2 - 8), [165, 225, 285, 345], T["arcs"], T["arcs_alpha"])
    # trait doré effilé tout en bas, sous la mention
    swoosh(img, (-60, 1336), (300, 1296), (720, 1352), (1140, 1300), 6, T["arcs"], T["arcs_alpha"] + 30)

    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 14], fill=T["bar"])

    # logo
    logo_x = place_logo(img, T["logo"], T, top_y, lh)
    d = ImageDraw.Draw(img)

    # étiquette de la cible
    tag = typo(post["tag"]).upper()
    tracking = 2
    size = 36
    tf = font(F_SEMI, size)
    pad_x, pill_h = 34, 76
    max_pill_w = logo_x - M - 40
    while tracked_width(d, tag, tf, tracking) + 2 * pad_x > max_pill_w and size > 24:
        size -= 1
        tf = font(F_SEMI, size)
    pill_w = int(tracked_width(d, tag, tf, tracking)) + 2 * pad_x
    pill_y = top_y + lh // 2 - pill_h // 2
    pmask = rr_mask((pill_w, pill_h), pill_h // 2)
    img.paste(Image.new("RGB", (pill_w, pill_h), T["pill_fill"]), (M, pill_y), pmask)
    d = ImageDraw.Draw(img)
    bb = tf.getbbox(tag)
    ty = pill_y + (pill_h - (bb[3] - bb[1])) // 2 - bb[1]
    draw_tracked(d, M + pad_x, ty, tag, tf, T["pill_text"], tracking)

    # --- titre + sous-titre : tailles ajustées à la place disponible
    # Tailles de départ : 3 lignes de titre + 3 lignes de sous-titre tiennent sans rétrécir,
    # donc tous les visuels gardent la même typographie dans les cas courants.
    head_top, content_bottom = 352, 918
    gap_before, rule_h, gap_after = 34, 8, 46
    headline, sub = typo(post["headline"]), typo(post["sub"])
    chosen = None
    for hs in range(86, 55, -2):
        hf = font(F_DISPLAY, hs)
        hl = wrap(d, headline, hf, MW)
        if len(hl) > (3 if hs >= 70 else 4) or not fits(d, hl, hf, MW):
            continue
        hl = balanced(d, headline, hf, MW)
        hh = int(len(hl) * hs * 1.08)
        for ss in range(44, 35, -2):
            sf = font(F_MEDIUM, ss)
            sl = wrap(d, sub, sf, MW) if sub else []
            if len(sl) > 4 or not fits(d, sl, sf, MW):
                continue
            sl = balanced(d, sub, sf, MW) if sub else []
            sh = int(len(sl) * ss * 1.3)
            if head_top + hh + gap_before + rule_h + gap_after + sh <= content_bottom:
                chosen = (hf, hl, sf, sl)
                break
        if chosen:
            break
    if not chosen:  # cas extrême : plus petites tailles
        hf, sf = font(F_DISPLAY, 56), font(F_MEDIUM, 36)
        chosen = (hf, wrap(d, headline, hf, MW), sf, wrap(d, sub, sf, MW) if sub else [])
    hf, hl, sf, sl = chosen

    y = head_top
    for line in hl:
        draw_rich(d, M, y, line, hf, T["headline"], T["highlight"])
        y += int(hf.size * 1.08)
    y += gap_before
    d.rounded_rectangle([M, y, M + 140, y + rule_h], radius=4, fill=T["rule"])
    y += rule_h + gap_after
    for line in sl:
        d.text((M, y), line, font=sf, fill=T["sub"])
        y += int(sf.size * 1.3)

    # --- encadré d'appel à l'action
    box_h = 250
    box_top = H - 150 - box_h
    box = (M, box_top, W - M, box_top + box_h)
    drop_shadow(img, box, 30, 20, (0, 14), T["shadow"], T["shadow_opacity"])
    gradient = vgrad((MW, box_h), T["cta_top"], T["cta_bottom"])
    img.paste(gradient, (M, box_top), rr_mask((MW, box_h), 30))
    d = ImageDraw.Draw(img)
    inner = MW - 96
    cf = fit_single(d, typo(post["cta"]), F_BOLD, inner, 50, 34)
    d.text((M + 48, box_top + 36), typo(post["cta"]), font=cf, fill=T["cta_text"])
    line_y = box_top + 132
    line_layer = Image.new("L", (inner, 3), T["cta_line_alpha"])
    img.paste(Image.new("RGB", (inner, 3), T["cta_line"]), (M + 48, line_y), line_layer)
    d = ImageDraw.Draw(img)
    sf2 = font(F_SEMI, 40)
    pf = font(F_BOLD, 44)
    d.text((M + 48, line_y + 32), "pegasus-groupe.fr", font=sf2, fill=T["cta_site"])
    phone = "01 84 80 87 66"
    d.text((W - M - 48 - tw(d, phone, pf), line_y + 30), phone, font=pf, fill=T["cta_phone"])

    # --- mention (source, prudence)
    note = typo(post["note"])
    nf = fit_single(d, note, F_REG, MW, 26, 20)
    d.text((M, H - 98), note, font=nf, fill=T["note"])

    img.save(os.path.join(out_dir, post["file"]), "PNG", optimize=True)


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    posts_file, out_dir = sys.argv[1], sys.argv[2]
    theme = (sys.argv[3] if len(sys.argv) > 3 else os.environ.get("PEGASUS_THEME") or DEFAULT_THEME).lower()
    if theme not in THEMES:
        raise SystemExit("Thème inconnu : %s (choix : %s)" % (theme, ", ".join(THEMES)))
    os.makedirs(out_dir, exist_ok=True)
    with open(posts_file, encoding="utf-8") as fh:
        for post in json.load(fh):
            make(post, theme, out_dir)
    print("ok")


if __name__ == "__main__":
    main()
