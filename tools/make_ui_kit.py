#!/usr/bin/env python3
"""Rustikales Oberflaechen-Set (Holz, Eisen, helle Bretter) passend zur Iso-Welt.

Schreibt art/ui/rustikal/*.png. Pack._ui() nimmt diese Bilder statt der Pack-Grafiken,
sobald sie da sind. Die Bilder haben dieselben Raender (9-Teile-Box) wie die Pack-Vorlagen,
damit hud.gd und ui_stil.gd ihre Abstaende behalten:

  panel        Rand 6 px         grosse Tafel (Shop, Pause, Spielstaende, Ziel)
  button       Rand 5, unten 6   helles Brett mit dunkler Kante
  button_pressed  Rand 5, unten 4
  cell, cell_chosen  Rand 3      Hotbar-Faecher (Eisen / Messing)
  hp_bar 55x12, hp_fill 43x4 bei (10,4)
  stamina_bar 50x13, stamina_fill 37x2 bei (11,6)

Aufruf: python3 tools/make_ui_kit.py
"""
import os
import random

import numpy as np
from PIL import Image

ZIEL = os.path.join(os.path.dirname(__file__), "..", "art", "ui", "rustikal")

UMRISS = (26, 14, 14)
HOLZ = [(38, 17, 19), (60, 30, 24), (78, 42, 30), (112, 66, 38), (152, 98, 58), (190, 134, 80)]
BRETT = [(120, 84, 52), (168, 128, 84), (196, 160, 110), (214, 182, 132), (232, 206, 158)]
EISEN = [(34, 32, 38), (58, 56, 62), (92, 90, 94), (132, 128, 124), (176, 170, 158)]
MESSING = [(92, 60, 24), (150, 104, 40), (204, 154, 62), (236, 200, 112), (252, 234, 170)]


def leer(w, h):
    return np.zeros((h, w, 4), np.uint8)


def px(img, x, y, c):
    img[y, x] = (*c, 255)


def rechteck(img, x0, y0, x1, y1, c):
    img[y0:y1 + 1, x0:x1 + 1] = (*c, 255)


def rahmen(img, x0, y0, x1, y1, c):
    rechteck(img, x0, y0, x1, y0, c)
    rechteck(img, x0, y1, x1, y1, c)
    rechteck(img, x0, y0, x0, y1, c)
    rechteck(img, x1, y0, x1, y1, c)


def maserung(img, x0, y0, x1, y1, grund, hell, dunkel, rng, dichte=0.12):
    """Brettflaeche mit waagrechten Maserstrichen (wiederholbar: Striche laufen ueber die Breite)."""
    rechteck(img, x0, y0, x1, y1, grund)
    for y in range(y0, y1 + 1):
        x = x0
        while x <= x1:
            if rng.random() < dichte:
                lang = rng.randint(2, 7)
                farbe = hell if rng.random() < 0.45 else dunkel
                for i in range(lang):
                    if x + i <= x1:
                        px(img, x + i, y, farbe)
                x += lang + 2
            else:
                x += 1


def speichern(img, name):
    os.makedirs(ZIEL, exist_ok=True)
    Image.fromarray(img, "RGBA").save(os.path.join(ZIEL, name + ".png"))


# ------------------------------------------------------------------ Tafel

def tafel():
    """Dunkle Bohlen in einem helleren Holzrahmen, Eisenwinkel mit Nieten in den Ecken."""
    rng = random.Random(7)
    w, h, r = 132, 92, 6
    img = leer(w, h)
    # Bohlen (Mitte): je 10 px hoch, Fugen dunkel, Stoesse versetzt
    for i, y0 in enumerate(range(r, h - r, 10)):
        y1 = min(y0 + 9, h - r - 1)
        # ruhige Bohlen: wenig Kontrast, damit Text darauf gut lesbar bleibt
        grund = (66, 36, 28) if i % 2 == 0 else (60, 32, 26)
        maserung(img, r, y0, w - r - 1, y1 - 1, grund, (76, 42, 31), (52, 27, 23), rng, 0.05)
        rechteck(img, r, y1, w - r - 1, y1, (40, 20, 19))
        if i % 3 == 1:                                   # nur selten ein Stoss mit Naegeln
            stoss = r + 30 + (i * 37) % (w - 2 * r - 60)
            rechteck(img, stoss, y0, stoss, y1, (44, 22, 20))
            px(img, stoss - 2, y0 + 4, (104, 92, 86))
            px(img, stoss + 2, y0 + 4, (104, 92, 86))
    # Schatten des Rahmens auf den Bohlen
    rechteck(img, r, r, w - r - 1, r, HOLZ[0])
    rechteck(img, r, r, r, h - r - 1, HOLZ[0])
    # Rahmen: Leisten mit Maserung, oben/links heller
    maserung(img, 1, 1, w - 2, r - 2, HOLZ[4], HOLZ[5], HOLZ[3], rng)
    maserung(img, 1, h - r + 1, w - 2, h - 2, HOLZ[3], HOLZ[4], HOLZ[2], rng)
    for x0 in (1, w - r + 1):
        rechteck(img, x0, r - 1, x0 + r - 3, h - r, HOLZ[4] if x0 == 1 else HOLZ[3])
        for y in range(r, h - r, 3):
            px(img, x0 + rng.randint(0, r - 3), y, HOLZ[5] if x0 == 1 else HOLZ[2])
    rechteck(img, 1, 1, w - 2, 1, HOLZ[5])                       # Lichtkante
    rechteck(img, r - 1, r - 1, w - r, r - 1, HOLZ[1])           # Innenkante
    rechteck(img, r - 1, r - 1, r - 1, h - r, HOLZ[1])
    rechteck(img, r - 1, h - r, w - r, h - r, HOLZ[4])
    rechteck(img, w - r, r - 1, w - r, h - r, HOLZ[4])
    rahmen(img, 0, 0, w - 1, h - 1, UMRISS)
    # Eisenwinkel in den Ecken
    for cx, cy, sx, sy in ((0, 0, 1, 1), (w - 1, 0, -1, 1), (0, h - 1, 1, -1), (w - 1, h - 1, -1, -1)):
        for i in range(6):
            for j in range(6):
                if i < 3 or j < 3:
                    farbe = EISEN[2] if (i == 0 or j == 0) else EISEN[1]
                    px(img, cx + sx * i, cy + sy * j, farbe)
        px(img, cx, cy, UMRISS)
        px(img, cx + sx * 1, cy + sy * 1, EISEN[4])              # Niete
        px(img, cx + sx * 4, cy + sy * 1, EISEN[3])
        px(img, cx + sx * 1, cy + sy * 4, EISEN[3])
    speichern(img, "panel")


# ------------------------------------------------------------------ Knoepfe

def knopf(name, h, lippe):
    """Helles Brett; die untere Kante (lippe px) ist die dunkle Stirnseite."""
    rng = random.Random(11)
    w = 76
    img = leer(w, h)
    unten = h - 1 - lippe
    maserung(img, 1, 1, w - 2, unten, BRETT[3], BRETT[4], BRETT[2], rng, 0.1)
    rechteck(img, 1, 1, w - 2, 1, BRETT[4])
    rechteck(img, 1, unten, w - 2, unten, BRETT[2])
    # Stirnseite mit Maserung
    maserung(img, 1, unten + 1, w - 2, h - 2, HOLZ[3], HOLZ[4], HOLZ[2], rng, 0.15)
    rechteck(img, 1, h - 2, w - 2, h - 2, HOLZ[2])
    # Hirnholz an den Enden
    for x in (1, w - 2):
        rechteck(img, x, 2, x, unten - 1, BRETT[1])
        rechteck(img, x, unten + 1, x, h - 2, HOLZ[2])
    rahmen(img, 0, 0, w - 1, h - 1, UMRISS)
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        img[y, x] = 0
    speichern(img, name)


# ------------------------------------------------------------------ Hotbar-Faecher

def fach(name, h, metall):
    w = 19
    img = leer(w, h)
    rechteck(img, 0, 0, w - 1, h - 1, UMRISS)
    rechteck(img, 1, 1, w - 2, h - 2, metall[2])
    rechteck(img, 1, 1, w - 2, 1, metall[4])
    rechteck(img, 1, 1, 1, h - 2, metall[3])
    rechteck(img, 1, h - 2, w - 2, h - 2, metall[1])
    rechteck(img, w - 2, 2, w - 2, h - 2, metall[1])
    # vertiefter Boden aus dunklem Holz
    rechteck(img, 3, 3, w - 4, h - 4, (48, 26, 24))
    rechteck(img, 3, 3, w - 4, 3, HOLZ[0])
    rechteck(img, 3, 3, 3, h - 4, HOLZ[0])
    rechteck(img, 4, 7, w - 4, 7, (56, 30, 26))
    rechteck(img, 4, 12, w - 4, 12, (56, 30, 26))
    for x, y in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2)):
        px(img, x, y, metall[4] if y == 1 else metall[3])
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        img[y, x] = 0
    speichern(img, name)


# ------------------------------------------------------------------ Leisten

def leiste_rahmen(img, x0, y0, x1, y1):
    """Eisenring um die Rinne x0+2..x1-2 / y0+2..y1-2, die Rinne bleibt durchsichtig."""
    rahmen(img, x0, y0, x1, y1, UMRISS)
    rahmen(img, x0 + 1, y0 + 1, x1 - 1, y1 - 1, EISEN[2])
    rechteck(img, x0 + 1, y0 + 1, x1 - 1, y0 + 1, EISEN[3])
    rechteck(img, x0 + 1, y1 - 1, x1 - 1, y1 - 1, EISEN[1])
    for x in range(x0 + 5, x1 - 2, 7):
        px(img, x, y0 + 1, EISEN[4])
        px(img, x, y1 - 1, EISEN[2])


def herz(img, ox, oy):
    form = [".##.##.",
            "#######",
            "#######",
            ".#####.",
            "..###..",
            "...#..."]
    rot = [(130, 28, 34), (190, 48, 44), (232, 96, 80), (250, 170, 150)]
    rechteck(img, ox, oy, ox + 8, oy + 7, UMRISS)
    for y, zeile in enumerate(form):
        for x, c in enumerate(zeile):
            if c == "#":
                farbe = rot[1]
                if y >= 3 or x >= 5:
                    farbe = rot[0] if y >= 4 or x >= 6 else rot[1]
                px(img, ox + 1 + x, oy + 1 + y, farbe)
    px(img, ox + 2, oy + 2, rot[3])
    px(img, ox + 2, oy + 3, rot[2])
    px(img, ox + 3, oy + 2, rot[2])
    # Umriss nur dort, wo das Herz aufhoert
    for y in range(oy, oy + 8):
        for x in range(ox, ox + 9):
            if tuple(img[y, x, :3]) == UMRISS:
                nachbar = any(0 <= y + dy < img.shape[0] and 0 <= x + dx < img.shape[1]
                              and img[y + dy, x + dx, 3] and tuple(img[y + dy, x + dx, :3]) != UMRISS
                              for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if not nachbar:
                    img[y, x] = 0


def blitz(img, ox, oy):
    form = ["...###",
            "..###.",
            ".###..",
            "######",
            "..###.",
            ".###..",
            ".##...",
            "##...."]
    gelb = [(160, 110, 30), (232, 186, 60), (252, 236, 150)]
    for y, zeile in enumerate(form):
        for x, c in enumerate(zeile):
            if c == "#":
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    xx, yy = ox + x + dx, oy + y + dy
                    if not img[yy, xx, 3]:
                        px(img, xx, yy, UMRISS)
    for y, zeile in enumerate(form):
        for x, c in enumerate(zeile):
            if c == "#":
                farbe = gelb[1] if x + y < 7 else gelb[0]
                px(img, ox + x, oy + y, farbe)
    px(img, ox + 4, oy + 1, gelb[2])
    px(img, ox + 3, oy + 2, gelb[2])


def leisten():
    img = leer(55, 12)
    leiste_rahmen(img, 8, 2, 54, 9)          # Rinne x 10..52, y 4..7
    herz(img, 0, 2)
    speichern(img, "hp_bar")
    fill = leer(43, 4)
    for y, c in enumerate([(232, 96, 80), (196, 52, 46), (176, 40, 40), (128, 26, 34)]):
        rechteck(fill, 0, y, 42, y, c)
    speichern(fill, "hp_fill")

    img = leer(50, 13)
    leiste_rahmen(img, 9, 4, 49, 9)          # Rinne x 11..47, y 6..7
    blitz(img, 2, 2)
    speichern(img, "stamina_bar")
    fill = leer(37, 2)
    rechteck(fill, 0, 0, 36, 0, (196, 220, 110))
    rechteck(fill, 0, 1, 36, 1, (110, 160, 64))
    speichern(fill, "stamina_fill")


# ------------------------------------------------------------------ Namensschilder

def schild(name, kante):
    """Kleines helles Brettchen fuer Namensschilder, Rand 4 px; kante = Farbe des Randes
    (Holz = Figur/Ort, Messing = kaufen, Rot = Auftraege). Zwei Naegel oben."""
    rng = random.Random(23)
    w, h = 26, 13
    img = leer(w, h)
    maserung(img, 1, 1, w - 2, h - 3, BRETT[3], BRETT[4], BRETT[2], rng, 0.1)
    rechteck(img, 1, h - 3, w - 2, h - 2, kante[1])
    rechteck(img, 1, h - 3, w - 2, h - 3, kante[2])
    rechteck(img, 1, 1, w - 2, 1, BRETT[4])
    rechteck(img, 1, 1, 2, h - 4, kante[2])
    rechteck(img, w - 3, 1, w - 2, h - 4, kante[1])
    rahmen(img, 0, 0, w - 1, h - 1, UMRISS)
    for x in (3, w - 4):
        px(img, x, 2, EISEN[3])
        px(img, x, 3, EISEN[1])
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        img[y, x] = 0
    speichern(img, name)


def taste_e():
    """Eiserne Tastenkappe mit eingepraegtem E (zeigt: hier kann man E druecken)."""
    w, h = 11, 12
    img = leer(w, h)
    rechteck(img, 0, 0, w - 1, h - 1, UMRISS)
    rechteck(img, 1, 1, w - 2, h - 2, EISEN[1])
    rechteck(img, 1, 1, w - 2, h - 4, EISEN[3])
    rechteck(img, 1, 1, w - 2, 1, EISEN[4])
    rechteck(img, 2, h - 3, w - 3, h - 2, EISEN[1])
    e = ["####", "#...", "###.", "#...", "####"]
    for y, zeile in enumerate(e):
        for x, c in enumerate(zeile):
            if c == "#":
                px(img, 3 + x, 2 + y, (250, 236, 200))
    for x, y in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        img[y, x] = 0
    speichern(img, "taste_e")


# ------------------------------------------------------------------ Titel-Schild

SCHRIFTEN = os.path.join(os.path.dirname(__file__), "fonts")


def _text_maske(text, datei, groesse):
    """Text als 0/1-Maske (ohne Kantenglaettung), knapp zugeschnitten."""
    from PIL import ImageDraw, ImageFont
    schrift = ImageFont.truetype(os.path.join(SCHRIFTEN, datei), groesse)
    box = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), text, font=schrift)
    bild = Image.new("L", (box[2] + 4, box[3] + 4), 0)
    zeichner = ImageDraw.Draw(bild)
    zeichner.fontmode = "1"
    zeichner.text((2, 2), text, font=schrift, fill=255)
    m = np.array(bild) > 0
    ys, xs = np.nonzero(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _wachsen(m, n=1):
    for _ in range(n):
        g = m.copy()
        g[1:] |= m[:-1]
        g[:-1] |= m[1:]
        g[:, 1:] |= m[:, :-1]
        g[:, :-1] |= m[:, 1:]
        m = g
    return m


def _einbrennen(img, maske, ox, oy, rng):
    """Brandschrift: schwarze Buchstaben, darum angekohltes Holz."""
    h, w = maske.shape
    rand1 = _wachsen(maske, 1) & ~maske
    rand2 = _wachsen(maske, 2) & ~_wachsen(maske, 1)
    for y in range(h):
        for x in range(w):
            if maske[y, x]:
                px(img, ox + x, oy + y, (30, 14, 12) if rng.random() < 0.85 else (48, 22, 16))
            elif rand1[y, x] and (y + 1 >= h or not maske[y + 1, x]) and rng.random() < 0.7:
                px(img, ox + x, oy + y, (96, 54, 34))
            elif rand2[y, x] and rng.random() < 0.25:
                px(img, ox + x, oy + y, (118, 74, 46))


def titel():
    rng = random.Random(5)
    w, h = 140, 92
    img = leer(w, h)
    oben, unten = 22, 59                                  # Bretter von y 10 bis 47
    # Ketten von oben
    for kx in (18, w - 19):
        for y in range(0, oben + 1):
            if y % 3 == 0:
                rahmen(img, kx - 1, y, kx + 1, y + 2, EISEN[2])
                px(img, kx - 1, y, EISEN[3])
            elif y % 3 == 1:
                px(img, kx, y, EISEN[1])
    # zwei verwitterte Bretter
    for i, (y0, y1) in enumerate(((oben, oben + 18), (oben + 19, unten))):
        grund = (150, 100, 62) if i == 0 else (138, 92, 58)
        maserung(img, 2, y0, w - 3, y1, grund, (162, 112, 70), (122, 80, 50), rng, 0.06)
        rechteck(img, 2, y0, w - 3, y0, (184, 136, 90))
        rechteck(img, 2, y1, w - 3, y1, (82, 48, 32))
    # unregelmaessige Enden (abgesaegt/abgebrochen)
    for y in range(oben, unten + 1):
        for x in range(0, rng.randint(0, 2) + 2):
            img[y, x] = 0
        for x in range(w - rng.randint(0, 2) - 2, w):
            img[y, x] = 0
    # Umriss um alles Deckende
    deck = img[:, :, 3] > 0
    for y, x in zip(*np.nonzero(_wachsen(deck, 1) & ~deck)):
        if oben - 1 <= y <= unten + 1:
            px(img, x, y, UMRISS)
    # Querleiste hinten sichtbar? -> Naegel an den Ketten
    for kx in (18, w - 19):
        px(img, kx, oben + 2, EISEN[4])
        px(img, kx, oben + 3, EISEN[1])
    # Brandschrift
    m = _text_maske("Funkstille", "Jacquard12.ttf", 24)
    _einbrennen(img, m, (w - m.shape[1]) // 2, oben + (unten - oben - m.shape[0]) // 2 - 1, rng)
    # Kratzspuren (drei Krallen) rechts oben
    for k in range(3):
        x, y = 106 + k * 3, oben + 3
        for j in range(11):
            xx, yy = x + j // 2, y + j
            if yy < unten - 2 and img[yy, xx, 3]:
                px(img, xx, yy, (226, 196, 146))
                if img[yy, xx + 1, 3]:
                    px(img, xx + 1, yy, (70, 38, 26))
    # Nagel mit Stofffetzen links unten
    px(img, 9, unten - 5, EISEN[4])
    px(img, 10, unten - 5, EISEN[2])
    for j, breite in enumerate((3, 3, 4, 3, 3, 2, 2, 1)):
        for i in range(breite):
            px(img, 8 + i + j // 3, unten - 4 + j, (150, 34, 30) if i else (100, 20, 22))
    # kleiner Funkmast auf dem Schild
    mx = 58
    for y in range(oben - 9, oben):
        px(img, mx, y, EISEN[3])
        px(img, mx + 2, y, EISEN[1])
        if y % 2:
            px(img, mx + 1, y, EISEN[2])
    rechteck(img, mx - 1, oben - 1, mx + 3, oben - 1, EISEN[1])
    px(img, mx + 1, oben - 10, EISEN[2])
    # unteres Brettchen "Zombie Game" an zwei Schnueren
    by0, by1, bx0, bx1 = unten + 8, unten + 22, 26, w - 27
    for sx in (bx0 + 6, bx1 - 6):
        for y in range(unten + 1, by0):
            px(img, sx, y, (120, 100, 70))
    maserung(img, bx0, by0, bx1, by1, BRETT[2], BRETT[3], BRETT[1], rng, 0.1)
    rechteck(img, bx0, by1, bx1, by1, HOLZ[3])
    rahmen(img, bx0 - 1, by0 - 1, bx1 + 1, by1 + 1, UMRISS)
    m2 = _text_maske("ZOMBIE GAME", "Jersey10_original.ttf", 16)
    tx, ty = bx0 + (bx1 - bx0 + 1 - m2.shape[1]) // 2, by0 + (by1 - by0 - m2.shape[0]) // 2 + 1
    for y, x in zip(*np.nonzero(m2)):
        px(img, tx + x, ty + y, (120, 24, 22))
    speichern(img, "titel")
    # Lampe am Mast als eigenes Bild (gleiche Groesse), damit sie blinken kann
    licht = leer(w, h)
    for dx, dy, c in ((0, 0, (255, 120, 100)), (-1, 0, (210, 40, 36)), (1, 0, (210, 40, 36)),
                      (0, -1, (210, 40, 36)), (0, 1, (170, 30, 30))):
        px(licht, mx + 1 + dx, oben - 11 + dy, c)
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        licht[oben - 11 + dy, mx + 1 + dx] = (255, 70, 60, 110)
    speichern(licht, "titel_licht")


# ------------------------------------------------------------------ Tagebuch-Zettel

def zettel():
    """Liniertes Papier fuer die Spielstaende (Rand 4 px, Mitte kachelbar) und eine Stecknadel."""
    rng = random.Random(31)
    w, h = 40, 36
    img = leer(w, h)
    papier = [(196, 178, 140), (218, 202, 164), (232, 220, 186), (242, 234, 206)]
    rechteck(img, 0, 0, w - 1, h - 1, papier[2])
    for y in range(h):
        for x in range(w):
            if rng.random() < 0.08:
                px(img, x, y, papier[1] if rng.random() < 0.7 else papier[3])
    for y in range(7, h - 3, 6):                          # Linien (laufen bis in den Rand, damit sie anschliessen)
        rechteck(img, 0, y, w - 1, y, (176, 184, 196))
    rechteck(img, 3, 0, 3, h - 1, (200, 132, 120))         # Randlinie im linken Rand: kommt nur einmal vor
    # Rand: unten und rechts etwas dunkler (gewellt), links/oben hell
    rechteck(img, 0, h - 2, w - 1, h - 1, papier[0])
    rechteck(img, w - 2, 0, w - 1, h - 1, papier[1])
    for x in range(0, w, 3):                              # unten ausgefranst
        img[h - 1, x] = 0
    speichern(img, "zettel")
    nadel = leer(7, 8)
    for x, y, c in ((2, 0, (232, 96, 80)), (3, 0, (232, 96, 80)), (1, 1, (196, 52, 46)), (2, 1, (250, 170, 150)),
                    (3, 1, (196, 52, 46)), (4, 1, (196, 52, 46)), (1, 2, (150, 30, 34)), (2, 2, (196, 52, 46)),
                    (3, 2, (196, 52, 46)), (4, 2, (150, 30, 34)), (2, 3, (120, 24, 28)), (3, 3, (120, 24, 28)),
                    (3, 4, EISEN[3]), (3, 5, EISEN[2]), (4, 6, (0, 0, 0))):
        nadel[y, x] = (*c, 255) if c != (0, 0, 0) else (40, 30, 20, 90)
    speichern(nadel, "nadel")


def vorschau():
    """Alle Teile 3x vergroessert auf einer Tafel (nur zum Anschauen)."""
    teile = ["panel", "button", "button_pressed", "cell", "cell_chosen", "hp_bar", "stamina_bar",
             "schild", "schild_messing", "schild_rot", "taste_e", "zettel", "nadel"]
    bilder = [Image.open(os.path.join(ZIEL, t + ".png")) for t in teile]
    s = 3
    breite = sum(b.width * s + 20 for b in bilder) + 20
    hoehe = max(b.height for b in bilder) * s + 40
    bild = Image.new("RGBA", (breite, hoehe), (30, 40, 30, 255))
    x = 20
    for b in bilder:
        bild.alpha_composite(b.resize((b.width * s, b.height * s), Image.NEAREST), (x, 20))
        x += b.width * s + 20
    bild.save(os.path.join(ZIEL, "..", "..", "haeuser_iso", "vorschau_ui.png"))


if __name__ == "__main__":
    tafel()
    knopf("button", 21, 5)
    knopf("button_pressed", 19, 3)
    fach("cell", 20, EISEN)
    fach("cell_chosen", 19, MESSING)
    leisten()
    schild("schild", HOLZ[2:])
    schild("schild_messing", MESSING)
    schild("schild_rot", [(70, 20, 22), (122, 30, 30), (176, 52, 44)])
    taste_e()
    titel()
    zettel()
    vorschau()
    print("UI-Set geschrieben nach", os.path.normpath(ZIEL))
