"""Symboles de tableau de bord (clignotants, phares, moteur, frein à main…) dessinés avec Pillow.

Même dessin que le widget Omarchy vinz.vocore-jeu (23/12/2026), en 28x28 « logiques »,
tracé 4 fois plus grand puis réduit (bords lisses).
"""
import math

from PIL import Image, ImageDraw, ImageFont

VERT, BLEU, AMBRE, ROUGE, JAUNE, GRIS = "#00dc5a", "#2f7bff", "#ffb000", "#ff2d2d", "#ffc800", "#3a3a42"
SUR = 4


def couleur(genre, allume):
    if not allume:
        return GRIS
    return {"H": BLEU, "R": AMBRE, "L": AMBRE, "M": ROUGE, "F": ROUGE}.get(genre, VERT)


def symbole(genre, allume, taille, interieur=False, police=None):
    """Image RGBA carrée `taille` px du témoin `genre` (G D C H P B R M F L)."""
    k = taille * SUR / 28
    img = Image.new("RGBA", (taille * SUR, taille * SUR), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = couleur(genre, allume)
    lw = max(1, round(2.2 * k))

    def P(x, y):
        return (x * k, y * k)

    def ligne(*pts):
        d.line([P(*p) for p in pts], fill=c, width=lw, joint="curve")
        for p in (pts[0], pts[-1]):
            x, y = P(*p)
            d.ellipse([x - lw / 2, y - lw / 2, x + lw / 2, y + lw / 2], fill=c)

    def bezier(p0, p1, p2, p3, n=16):
        return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * cc + t ** 3 * dd
                      for a, b, cc, dd in zip(p0, p1, p2, p3)) for t in (i / n for i in range(n + 1))]

    def phare(x, inverse):
        s = -1 if inverse else 1
        pts = bezier((x, 6), (x + 12 * s, 6), (x + 12 * s, 22), (x, 22)) + [(x, 6)]
        ligne(*pts)

    def rayons(x0, x1, pente):
        for i in range(4):
            y = 8 + i * 4
            ligne((x0, y), (x1, y + pente))

    def vague(x):
        ligne(*(bezier((x, 4), (x - 3, 9), (x + 3, 14), (x, 19)) + bezier((x, 19), (x - 3, 22), (x + 2, 24), (x, 25))[1:]))

    if genre in ("G", "D"):
        pts = [(2, 14), (13, 4), (13, 10), (25, 10), (25, 18), (13, 18), (13, 24)]
        if genre == "D":
            pts = [(28 - x, y) for x, y in pts]
        d.polygon([P(*p) for p in pts], fill=c)
    elif genre == "C":
        phare(14, False); rayons(11, 2, 4)
    elif genre == "H":
        phare(14, False); rayons(11, 2, 0)
    elif genre == "B":
        phare(15, False); rayons(12, 2, 4); vague(7)
    elif genre == "R":
        phare(13, True); rayons(16, 26, 0); vague(21)
    elif genre == "P":
        ligne(*(bezier((11, 9), (5, 9), (5, 19), (11, 19)) + [(11, 9)]))
        ligne(*(bezier((17, 9), (23, 9), (23, 19), (17, 19)) + [(17, 9)]))
        for i in range(3):
            y = 10 + i * 4
            ligne((4, y), (1, y)); ligne((24, y), (27, y))
    elif genre == "M":
        bloc = [(6, 11), (10, 11), (10, 8), (17, 8), (17, 11), (21, 11), (23, 13), (26, 13),
                (26, 21), (23, 21), (21, 23), (9, 23), (6, 20), (6, 11)]
        if interieur:
            d.polygon([P(*p) for p in bloc], fill=JAUNE)
        ligne(*bloc)
        ligne((2, 13), (2, 21)); ligne((2, 17), (6, 17))
        ligne((11, 5), (16, 5)); ligne((13.5, 5), (13.5, 8))
    elif genre == "F":
        lw2 = max(1, round(2 * k))
        cx, cy = P(14, 14)
        r = 7.5 * k
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=c, width=lw2)
        R = 12 * k
        boite = [cx - R, cy - R, cx + R, cy + R]
        d.arc(boite, 180 - 50, 180 + 50, fill=c, width=lw2)
        d.arc(boite, -50, 50, fill=c, width=lw2)
        if police:
            f = ImageFont.truetype(police, round(10 * k))
            d.text((cx, cy + 0.5 * k), "P", font=f, fill=c, anchor="mm")
    elif genre == "L":
        # limiteur des stands : « PIT » dans un cadre arrondi
        d.rounded_rectangle([*P(2, 6), *P(26, 22)], radius=4 * k, outline=c, width=max(1, round(2 * k)))
        if police:
            f = ImageFont.truetype(police, round(10 * k))
            d.text(P(14, 14.5), "PIT", font=f, fill=c, anchor="mm")
    return img.resize((taille, taille), Image.LANCZOS)
