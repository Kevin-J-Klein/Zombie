#!/usr/bin/env python3
"""Erzeugt isometrische Haeuser und Bodenkacheln (Pixel Art, 2:1, Kachel 64x32 px) fuer das Zombie-Spiel.

    python3 tools/make_iso_houses.py                 (im Projektordner ausfuehren, Stil "wald")
    python3 tools/make_iso_houses.py --stil grob     (anderer Stil, siehe STILE)
    python3 tools/make_iso_houses.py --vergleich     (alle Stile nebeneinander)

Die Haeuser werden als kleine 3D-Modelle aus Kisten und Daechern beschrieben und dann
pixelgenau gerendert: jede Pixelmitte schiesst einen Strahl in die Szene. Regeln fuer
isometrische Pixel Art, an die sich das Skript haelt:
- Kanten am Boden laufen exakt 2:1 (2 px zur Seite, 1 px nach unten), senkrechte Kanten senkrecht.
- Kachel 64x32 px (Breite = 2x Hoehe), Rautenecken oben (32,0), rechts (63,15), unten (32,31), links (0,15).
- Licht immer von links oben: Deckflaeche am hellsten, linke Wand mittel, rechte Wand am dunkelsten.
- Jedes Haus steht auf einem ganzen Kachelgrundstueck; Schatten auf dem Boden zeigt, wo es steht.
- Bodenkacheln: 3-4 Varianten mit leichten Farbschwankungen und kleinen Texturspuren,
  aber saubere Raender, damit beim Kacheln keine Naehte entstehen.
- Spielfigur 32 px gross; ihre Fuesse stehen auf Kachelecken (Kreuzungen des Rasters).

Ausgabe (art/haeuser_iso/):
- <name>.png          das Haus mit Schatten auf transparentem Grund
- haeuser.json        Grundstueck in Kacheln, "ursprung" = Pixel der oberen Grundstuecksecke
                      (auf die obere Ecke einer Kachel legen), "anker" = Pixel der vorderen Ecke
- boden.png           Bodenkacheln 64x32 nebeneinander (4x Gras, 2x Erde) fuer ein Godot-TileSet
- boden_uebergang.png Gras-Erde-Uebergaenge, alle 16 Eckkombinationen als 4x4-Raster
                      (Index = oben + 2*rechts + 4*unten + 8*links; 1 = Ecke ist Erde)
- vorschau.png        alles auf dem 64x32-Raster, mit Spielfigur und Zombies (2x vergroessert)

Massstab: nach dem Skalieren (MASSSTAB) ist 1 Einheit = 1 px Hoehe; eine Bodenkachel ist 16x16
Einheiten (= 64x32 px Raute), ein Stockwerk rund 40 px. Tueren sind rund 28 px hoch.
"""
import json
import math
import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "art", "haeuser_iso")
KACHEL = 16  # Einheiten pro Bodenkachel (16x16 Einheiten = 64x32-px-Raute)
MASSSTAB = 1.4  # Modelle werden in Einheiten a 1/1.4 px gebaut, damit Tueren zur 32-px-Figur passen

# Blickrichtung der Kamera (von vorne-oben nach hinten-unten) und Richtung zum Licht
DIR = np.array([-1.0, -1.0, -2.0])
LICHT = np.array([-0.5, 0.3, 1.05])
LICHT /= np.linalg.norm(LICHT)

UMRISS = (34, 24, 40)
SCHATTEN = (22, 16, 32, 105)

# Farbrampen: dunkel -> hell (Index 0..4)
RAMPEN = {
    "holz": [(48, 34, 38), (80, 56, 50), (112, 79, 62), (144, 103, 76), (174, 131, 95)],
    "holz_grau": [(46, 44, 52), (72, 68, 72), (102, 96, 94), (134, 126, 116), (164, 156, 142)],
    "stein": [(50, 50, 60), (76, 76, 86), (106, 104, 110), (136, 132, 132), (168, 164, 158)],
    "ziegel": [(64, 34, 42), (100, 50, 52), (134, 70, 62), (162, 92, 76), (188, 120, 96)],
    "moertel": [(76, 70, 76), (108, 100, 102), (138, 130, 128), (168, 160, 152), (194, 186, 174)],
    "schindel": [(32, 33, 46), (50, 53, 70), (72, 77, 94), (96, 103, 118), (126, 133, 144)],
    "schindel_rot": [(56, 30, 36), (86, 44, 44), (116, 60, 52), (144, 80, 64), (170, 106, 82)],
    "rost": [(54, 34, 34), (90, 52, 42), (126, 76, 54), (158, 104, 70), (186, 138, 96)],
    "blech": [(42, 46, 56), (68, 74, 84), (98, 106, 114), (132, 140, 146), (168, 176, 180)],
    "glas": [(22, 28, 42), (34, 48, 68), (56, 80, 102), (94, 126, 148), (148, 178, 194)],
    "dunkel": [(16, 12, 20), (26, 20, 30), (38, 30, 40), (52, 42, 52), (68, 56, 64)],
    "rahmen": [(82, 78, 86), (118, 112, 112), (158, 150, 140), (194, 186, 170), (220, 212, 194)],
    "moos": [(36, 48, 36), (52, 70, 44), (72, 94, 54), (96, 118, 66), (126, 144, 84)],
    "scheune": [(60, 30, 34), (94, 42, 42), (126, 58, 50), (154, 78, 62), (178, 104, 82)],
    "verkohlt": [(22, 18, 22), (34, 28, 32), (50, 42, 44), (70, 60, 58), (94, 82, 76)],
    "putz": [(78, 80, 90), (110, 112, 120), (148, 148, 150), (182, 178, 170), (210, 204, 190)],
    "gruen": [(38, 54, 52), (54, 76, 68), (74, 102, 86), (98, 128, 104), (128, 154, 124)],
    "dachpappe": [(30, 30, 38), (44, 44, 54), (60, 60, 70), (78, 78, 88), (100, 100, 108)],
    "blut": [(52, 16, 22), (82, 22, 28), (110, 30, 34), (136, 44, 42), (160, 62, 54)],
}


# Kunststile: gleiche Modelle, andere Farben/Umrisse/Details.  python3 tools/make_iso_houses.py --stil <name>
#   saett/hell/kontrast/toenung: Farbumrechnung der Rampen
#   detail: Moos, Flecken, Rost, Farbschwankungen an/aus
#   stufen: Licht-Stufe (0..4) -> Rampen-Index (z.B. nur 3 Toene)
#   umriss: "schwarz", "farbig" (dunklere Eigenfarbe) oder "keine"; innen: auch Kanten zwischen Flaechen
#   koernung: Anteil zufaellig auf-/abgedunkelter Pixel; palette: alles auf feste Farben abbilden
WALD_RAMPEN = {
    # Kuehle, dunkle Waldpalette: Schieferdaecher, verwittertes graues Holz, tiefe Gruentoene, rotbraune Erde
    "schindel": [(17, 18, 24), (29, 30, 40), (42, 45, 60), (56, 60, 76), (74, 79, 94)],
    "holz": [(29, 27, 30), (45, 45, 50), (67, 72, 76), (92, 97, 100), (128, 132, 128)],
    "holz_grau": [(45, 32, 30), (67, 51, 46), (95, 74, 62), (120, 96, 80), (145, 120, 100)],
    "ziegel": [(45, 30, 30), (67, 43, 40), (87, 54, 50), (110, 70, 60), (135, 92, 78)],
    "moertel": [(33, 37, 39), (59, 62, 64), (75, 79, 78), (95, 100, 96), (120, 124, 116)],
    "stein": [(29, 27, 30), (50, 54, 63), (67, 74, 80), (95, 100, 104), (130, 134, 130)],
    "scheune": [(45, 30, 30), (70, 40, 38), (95, 54, 48), (120, 72, 60), (145, 95, 78)],
    "rost": [(40, 27, 26), (58, 38, 34), (80, 50, 42), (100, 66, 50), (120, 84, 62)],
    "blech": [(29, 32, 36), (45, 49, 56), (64, 70, 76), (88, 95, 98), (118, 124, 120)],
    "glas": [(14, 16, 22), (24, 32, 44), (40, 56, 70), (70, 96, 110), (120, 150, 160)],
    "dunkel": [(10, 9, 10), (14, 12, 13), (23, 22, 24), (33, 32, 34), (45, 42, 44)],
    "rahmen": [(45, 45, 50), (75, 79, 78), (110, 108, 100), (150, 150, 138), (171, 176, 162)],
    "moos": [(17, 25, 21), (21, 36, 20), (30, 61, 24), (44, 76, 32), (62, 96, 46)],
    "putz": [(50, 54, 58), (75, 82, 80), (109, 114, 100), (140, 146, 128), (171, 176, 162)],
    "gruen": [(30, 50, 48), (45, 72, 68), (62, 98, 90), (90, 130, 118), (130, 170, 150)],
    "schindel_rot": [(40, 25, 25), (59, 35, 33), (80, 48, 44), (100, 62, 54), (122, 80, 66)],
    "verkohlt": [(10, 9, 10), (20, 18, 20), (32, 30, 32), (48, 44, 44), (66, 60, 58)],
    "blut": [(40, 8, 10), (70, 14, 16), (100, 20, 22), (130, 30, 30), (160, 44, 40)],
    "dachpappe": [(17, 18, 22), (29, 30, 36), (42, 44, 52), (56, 58, 66), (72, 74, 80)],
}
WALD = dict(rampen=WALD_RAMPEN, umriss_farbe=(14, 12, 13), schatten=(8, 14, 8, 120),
            gras=((39, 77, 41), (30, 61, 24), (62, 98, 47), (44, 82, 44)),
            erde=((87, 54, 50), (67, 43, 40), (110, 80, 64), (95, 62, 54)))

STILE = {
    "standard": dict(name="A  Standard (bisher)"),
    "flach": dict(name="B  Flach / Comic", saett=1.2, hell=1.06, detail=False, stufen=[1, 1, 2, 3, 3],
                  innen=True, schatten=(22, 16, 32, 80)),
    "gemaelde": dict(name="C  Gemalt / weich", saett=0.78, toenung=(0.95, 0.99, 1.07), umriss="farbig",
                     koernung=0.22, schatten=(28, 34, 64, 95)),
    "duester": dict(name="D  Duester / dreckig", saett=0.42, kontrast=1.25, hell=0.9, toenung=(0.96, 1.04, 0.94),
                    koernung=0.12, schatten=(8, 10, 8, 150)),
    "retro": dict(name="E  Retro 16 Farben", detail=False, stufen=[0, 1, 2, 3, 4], palette=[
        (20, 16, 24), (52, 40, 52), (92, 64, 64), (140, 90, 70), (196, 140, 96), (236, 206, 150),
        (60, 72, 60), (92, 116, 76), (150, 170, 96), (52, 60, 88), (84, 104, 140), (140, 164, 184),
        (220, 224, 220), (120, 112, 116), (170, 60, 56), (210, 120, 60), (176, 168, 156)]),
    "wald": dict(name="G  Waldpalette", **WALD),
    "wald_grob": dict(name="H  Waldpalette, grob", grob=True, **WALD),
    "grob": dict(name="F  Grob (doppelte Pixel)", saett=1.1, detail=False, stufen=[1, 1, 2, 3, 3], innen=True,
                 grob=True, schatten=(22, 16, 32, 80)),
}
STIL = {}
RAMPEN_BASIS = {k: list(v) for k, v in RAMPEN.items()}


def umfaerben(rgb, st=None):
    import colorsys
    st = st if st is not None else STIL
    r, g, b = (c / 255 for c in rgb[:3])
    h, sa, v = colorsys.rgb_to_hsv(r, g, b)
    sa = min(1.0, sa * st.get("saett", 1.0))
    v = v * st.get("hell", 1.0)
    v = 0.5 + (v - 0.5) * st.get("kontrast", 1.0)
    r, g, b = colorsys.hsv_to_rgb(h, sa, min(max(v, 0.0), 1.0))
    t = st.get("toenung", (1, 1, 1))
    return tuple(int(min(255, max(0, round(c * k * 255)))) for c, k in zip((r, g, b), t))


def setze_stil(name):
    global UMRISS, SCHATTEN
    STIL.clear()
    STIL.update(STILE[name])
    RAMPEN.clear()
    RAMPEN.update({k: [umfaerben(c) for c in v] for k, v in RAMPEN_BASIS.items()})
    RAMPEN.update(STIL.get("rampen", {}))
    UMRISS = umfaerben((34, 24, 40)) if name != "retro" else (20, 16, 24)
    UMRISS = STIL.get("umriss_farbe", UMRISS)
    SCHATTEN = STIL.get("schatten", (22, 16, 32, 105))


# ---------------------------------------------------------------- Rauschen

def _hash(*xs):
    s = np.zeros_like(np.asarray(xs[0], dtype=np.float64))
    for x, k in zip(xs, (12.9898, 78.233, 37.719, 4.581)):
        s = s + np.asarray(x, dtype=np.float64) * k
    v = np.sin(s) * 43758.5453
    return v - np.floor(v)


def rauschen(x, y, z=0.0, seed=0.0):
    """Weiches Wertrauschen 0..1 (trilinear)."""
    x = np.asarray(x, float) + seed * 17.3
    y = np.asarray(y, float) + seed * 5.1
    z = np.asarray(z, float) * np.ones_like(x)
    ix, iy, iz = np.floor(x), np.floor(y), np.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    fx, fy, fz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
    out = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy) * (fz if dz else 1 - fz)
                out = out + w * _hash(ix + dx, iy + dy, iz + dz)
    return out


# ---------------------------------------------------------------- Geometrie

class Koerper:
    """Konvexer Koerper aus Halbraeumen n*p <= d, jede Flaeche mit eigenem Material."""

    def __init__(self, ebenen, ecken, wirft_schatten=True):
        self.ebenen = ebenen  # Liste (n, d, material)
        self.ecken = np.array(ecken, float)
        self.wirft_schatten = wirft_schatten


def _ebene(pts, innen):
    p0, p1, p2 = (np.array(p, float) for p in pts[:3])
    n = np.cross(p1 - p0, p2 - p0)
    n /= np.linalg.norm(n)
    d = n @ p0
    if n @ innen > d:
        n, d = -n, -d
    return n, d


def flaechen_koerper(ecken, flaechen, mats, wirft_schatten=True):
    ecken = [np.array(e, float) for e in ecken]
    innen = sum(ecken) / len(ecken)
    ebenen = []
    for f, m in zip(flaechen, mats):
        n, d = _ebene([ecken[i] for i in f], innen)
        ebenen.append((n, d, m))
    return Koerper(ebenen, ecken, wirft_schatten)


HEXA_FLAECHEN = [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]]


def hexa(ecken, oben, seite, unten=None, **kw):
    """8 Ecken: unten (x0y0, x1y0, x1y1, x0y1), dann oben in gleicher Reihenfolge."""
    return flaechen_koerper(ecken, HEXA_FLAECHEN, [unten or seite, oben, seite, seite, seite, seite], **kw)


def kiste(x0, y0, z0, x1, y1, z1, mat, oben=None, **kw):
    e = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    return hexa(e, oben or mat, mat, **kw)


# ---------------------------------------------------------------- Szene

class Haus:
    def __init__(self, name, breite, tiefe, seed=1.0):
        self.name = name
        self.breite, self.tiefe = breite, tiefe  # Grundflaeche in Einheiten (x, y)
        self.koerper = []
        self.dekor = []  # (x0,y0,z0,x1,y1,z1, material) - faerbt Flaechen in diesem Bereich um
        self.seed = seed

    def add(self, k):
        self.koerper.append(k)
        return k

    def box(self, *a, **kw):
        return self.add(kiste(*a, **kw))

    def deko(self, x0, y0, z0, x1, y1, z1, mat):
        self.dekor.append((min(x0, x1), min(y0, y1), min(z0, z1), max(x0, x1), max(y0, y1), max(z0, z1), mat))

    # --- Daecher ---
    def satteldach(self, x0, y0, x1, y1, z, hoehe, mat, wand, ueber=3.0, dicke=2.0, kante="holz", first="x"):
        """Satteldach aus zwei Platten + Giebeldreiecke in Wandmaterial. first = Richtung des Firsts."""
        if first == "x":
            yc = (y0 + y1) / 2
            half = (y1 - y0) / 2
            k = hoehe / half
            xa, xb = x0 - ueber, x1 + ueber
            for s in (-1, 1):
                ye = yc + s * (half + ueber)
                ze = z - ueber * k
                e = [(xa, yc, z + hoehe), (xb, yc, z + hoehe), (xb, ye, ze), (xa, ye, ze)]
                if s < 0:
                    e = [e[3], e[2], e[1], e[0]]
                    e = [(p[0], p[1], p[2]) for p in e]
                bot = [e[0], e[1], e[2], e[3]]
                top = [(p[0], p[1], p[2] + dicke) for p in bot]
                self.add(hexa(bot + top, mat, kante))
            # Giebel als Prisma unter dem Dach
            e = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (x0, yc, z + hoehe), (x1, yc, z + hoehe)]
            self.add(flaechen_koerper(e, [[0, 1, 2, 3], [0, 1, 5, 4], [3, 2, 5, 4], [0, 3, 4], [1, 2, 5]],
                                      [wand, wand, wand, wand, wand]))
        else:
            xc = (x0 + x1) / 2
            half = (x1 - x0) / 2
            k = hoehe / half
            ya, yb = y0 - ueber, y1 + ueber
            for s in (-1, 1):
                xe = xc + s * (half + ueber)
                ze = z - ueber * k
                bot = [(xc, ya, z + hoehe), (xe, ya, ze), (xe, yb, ze), (xc, yb, z + hoehe)]
                top = [(p[0], p[1], p[2] + dicke) for p in bot]
                self.add(hexa(bot + top, mat, kante))
            e = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z), (xc, y0, z + hoehe), (xc, y1, z + hoehe)]
            self.add(flaechen_koerper(e, [[0, 1, 2, 3], [0, 3, 5, 4], [1, 2, 5, 4], [0, 1, 4], [3, 2, 5]],
                                      [wand] * 5))

    def walmdach(self, x0, y0, x1, y1, z, neigung, mat, ueber=3.0, traufe=2.0):
        """Walmdach (alle vier Seiten geneigt) als ein konvexer Koerper."""
        xa, ya, xb, yb = x0 - ueber, y0 - ueber, x1 + ueber, y1 + ueber
        zb = z - ueber * neigung * 0.5
        ebenen = [(np.array([0, 0, -1.0]), -zb, mat)]
        for n, kante in (((1, 0), xb), ((-1, 0), -xa), ((0, 1), yb), ((0, -1), -ya)):
            v = np.array([n[0] * neigung, n[1] * neigung, 1.0])
            ln = np.linalg.norm(v)
            ebenen.append((v / ln, (zb + traufe + neigung * kante) / ln, mat))
        hmax = min(xb - xa, yb - ya) / 2 * neigung + traufe
        ecken = [(xa, ya, zb), (xb, ya, zb), (xb, yb, zb), (xa, yb, zb),
                 ((xa + xb) / 2, (ya + yb) / 2, zb + hmax)]
        self.add(Koerper(ebenen, ecken))

    def pultdach(self, x0, y0, x1, y1, z_hinten, z_vorne, mat, kante="holz", dicke=1.5):
        """Pultdach, faellt von y0 (hinten) nach y1 (vorne)."""
        bot = [(x0, y0, z_hinten), (x1, y0, z_hinten), (x1, y1, z_vorne), (x0, y1, z_vorne)]
        top = [(p[0], p[1], p[2] + dicke) for p in bot]
        self.add(hexa(bot + top, mat, kante))

    # --- Fenster und Tueren ---
    def fenster(self, wand, pos, u, z, b, h, art="glas", rahmen="rahmen"):
        """Fenster in einer Wand. wand='y' -> Wand bei y=pos (Blick nach +y), 'x' -> bei x=pos."""
        r = 1.5
        if wand == "y":
            self.deko(u, pos - 0.6, z, u + b, pos + 0.6, z + h, art)
            self.box(u - r, pos - 0.5, z - r, u + b + r, pos + 1.0, z, rahmen)          # Bank
            self.box(u - r, pos - 0.5, z + h, u + b + r, pos + 0.8, z + h + r, rahmen)  # Sturz
            self.box(u - r, pos - 0.5, z, u, pos + 0.6, z + h, rahmen)
            self.box(u + b, pos - 0.5, z, u + b + r, pos + 0.6, z + h, rahmen)
        else:
            self.deko(pos - 0.6, u, z, pos + 0.6, u + b, z + h, art)
            self.box(pos - 0.5, u - r, z - r, pos + 1.0, u + b + r, z, rahmen)
            self.box(pos - 0.5, u - r, z + h, pos + 0.8, u + b + r, z + h + r, rahmen)
            self.box(pos - 0.5, u - r, z, pos + 0.6, u, z + h, rahmen)
            self.box(pos - 0.5, u + b, z, pos + 0.6, u + b + r, z + h, rahmen)

    def tuer(self, wand, pos, u, z, b, h, art="tuer", rahmen="holz"):
        r = 1.5
        if wand == "y":
            self.deko(u, pos - 0.6, z, u + b, pos + 0.6, z + h, art)
            self.box(u - r, pos - 0.5, z + h, u + b + r, pos + 0.8, z + h + r, rahmen)
            self.box(u - r, pos - 0.5, z, u, pos + 0.6, z + h, rahmen)
            self.box(u + b, pos - 0.5, z, u + b + r, pos + 0.6, z + h, rahmen)
        else:
            self.deko(pos - 0.6, u, z, pos + 0.6, u + b, z + h, art)
            self.box(pos - 0.5, u - r, z + h, pos + 0.8, u + b + r, z + h + r, rahmen)
            self.box(pos - 0.5, u - r, z, pos + 0.6, u, z + h, rahmen)
            self.box(pos - 0.5, u + b, z, pos + 0.6, u + b + r, z + h, rahmen)


# ---------------------------------------------------------------- Raytracing

def schneide(koerper, O, Dv, eps=1e-6):
    """Strahlen O + t*Dv gegen einen konvexen Koerper. Gibt (t_ein, t_aus, flaechen_index)."""
    n_str = O.shape[0]
    tn = np.full(n_str, -np.inf)
    tf = np.full(n_str, np.inf)
    fi = np.full(n_str, -1)
    for i, (n, d, _m) in enumerate(koerper.ebenen):
        den = n @ Dv
        num = d - O @ n
        if abs(den) < eps:
            aus = num < 0
            tn[aus] = np.inf
            continue
        t = num / den
        if den < 0:
            upd = t > tn
            tn = np.where(upd, t, tn)
            fi = np.where(upd, i, fi)
        else:
            tf = np.minimum(tf, t)
    return tn, tf, fi


def projiziere(p):
    p = np.asarray(p, float)
    return 2 * (p[..., 0] - p[..., 1]), (p[..., 0] + p[..., 1]) - p[..., 2]


def skaliere(haus, f):
    for k in haus.koerper:
        k.ebenen = [(n, d * f, m) for (n, d, m) in k.ebenen]
        k.ecken = k.ecken * f
    haus.dekor = [tuple(v * f for v in d[:6]) + (d[6],) for d in haus.dekor]
    haus.breite *= f
    haus.tiefe *= f


def rendere(haus):
    alle = np.concatenate([k.ecken for k in haus.koerper])
    # Schatten der Ecken auf dem Boden zaehlen fuer die Bildgroesse mit
    boden = alle - LICHT[None, :] * (alle[:, 2:3] / LICHT[2])
    pts = np.concatenate([alle, boden])
    sx, sy = projiziere(pts)
    x0, x1 = math.floor(sx.min()) - 2, math.ceil(sx.max()) + 2
    y0, y1 = math.floor(sy.min()) - 2, math.ceil(sy.max()) + 2
    W, H = x1 - x0, y1 - y0
    px, py = np.meshgrid(np.arange(W), np.arange(H))
    A = (px.ravel() + 0.5 + x0) / 2.0
    B = py.ravel() + 0.5 + y0
    Z = 2000.0
    O = np.stack([(A + B + Z) / 2, (B + Z - A) / 2, np.full_like(A, Z)], axis=1)

    N = O.shape[0]
    tief = np.full(N, np.inf)
    kid = np.full(N, -1)
    fid = np.full(N, -1)
    for i, k in enumerate(haus.koerper):
        tn, tf, fi = schneide(k, O, DIR)
        hit = (tn <= tf) & (tn > 0) & (tn < tief)
        tief = np.where(hit, tn, tief)
        kid = np.where(hit, i, kid)
        fid = np.where(hit, fi, fid)
    getroffen = kid >= 0

    # Trefferpunkte und Normalen
    P = O + DIR[None, :] * np.where(getroffen, tief, 0)[:, None]
    Nrm = np.zeros((N, 3))
    mat = np.empty(N, dtype=object)
    for i, k in enumerate(haus.koerper):
        for j, (n, _d, m) in enumerate(k.ebenen):
            sel = (kid == i) & (fid == j)
            Nrm[sel] = n
            mat[sel] = m

    # Bodenpunkte (z=0) fuer Schlagschatten auf dem Gras
    tb = O[:, 2] / 2.0
    Pb = O + DIR[None, :] * tb[:, None]
    ziel = np.where(getroffen[:, None], P + Nrm * 0.05, Pb + np.array([0, 0, 0.05]))

    im_schatten = np.zeros(N, bool)
    for k in haus.koerper:
        if not k.wirft_schatten:
            continue
        tn, tf, _ = schneide(k, ziel, LICHT)
        im_schatten |= (tn <= tf) & (tf > 0.05)

    # Dekor: Bereichsmaterialien (Fenster, Tueren ...)
    lokal = np.zeros((N, 4))  # u, v, breite, hoehe innerhalb des Dekors
    for (a0, b0, c0, a1, b1, c1, m) in haus.dekor:
        t = 0.02
        sel = getroffen & (P[:, 0] >= a0 - t) & (P[:, 0] <= a1 + t) & (P[:, 1] >= b0 - t) & \
            (P[:, 1] <= b1 + t) & (P[:, 2] >= c0 - t) & (P[:, 2] <= c1 + t)
        mat[sel] = m
        breit_x = (a1 - a0) > (b1 - b0)
        lokal[sel, 0] = (P[sel, 0] - a0) if breit_x else (P[sel, 1] - b0)
        lokal[sel, 1] = P[sel, 2] - c0
        lokal[sel, 2] = (a1 - a0) if breit_x else (b1 - b0)
        lokal[sel, 3] = c1 - c0

    # Licht -> Grund-Helligkeitsstufe
    lam = np.clip(Nrm @ LICHT, 0, None) * (~im_schatten)
    s = 0.22 + 0.78 * lam
    stufe = np.clip(np.rint(s * 4.2), 0, 4).astype(int)
    if STIL.get("stufen"):
        stufe = np.array(STIL["stufen"])[stufe]

    farbe = np.zeros((N, 4), np.uint8)
    for m in set(mat[getroffen]):
        sel = getroffen & (mat == m)
        farbe[sel, :3] = SHADER[m](P[sel], Nrm[sel], stufe[sel], lokal[sel], haus.seed)
        farbe[sel, 3] = 255

    k = STIL.get("koernung", 0)
    if k:
        z = _hash(np.arange(N) * 0.618, np.full(N, haus.seed))
        hell = getroffen & (z < k / 2)
        dunk = getroffen & (z > 1 - k / 2)
        farbe[hell, :3] = np.clip(farbe[hell, :3] * 1.09, 0, 255).astype(np.uint8)
        farbe[dunk, :3] = (farbe[dunk, :3] * 0.9).astype(np.uint8)

    # Schlagschatten auf dem Boden
    bs = (~getroffen) & im_schatten
    farbe[bs] = SCHATTEN

    bild = farbe.reshape(H, W, 4)
    g = getroffen.reshape(H, W)
    tief2 = tief.reshape(H, W)
    teil = (kid * 16 + fid).reshape(H, W)
    nrm2 = Nrm.reshape(H, W, 3)

    # Umrisse: Silhouette und Tiefenspruenge (auf der weiter hinten liegenden Seite)
    umriss = np.zeros((H, W), bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nb_g = np.zeros_like(g)
        nb_t = np.full_like(tief2, np.inf)
        nb_teil = np.full_like(teil, -2)
        ys = slice(max(dy, 0), H + min(dy, 0))
        yd = slice(max(-dy, 0), H + min(-dy, 0))
        xs = slice(max(dx, 0), W + min(dx, 0))
        xd = slice(max(-dx, 0), W + min(-dx, 0))
        nb_g[yd, xd] = g[ys, xs]
        nb_t[yd, xd] = tief2[ys, xs]
        nb_teil[yd, xd] = teil[ys, xs]
        nb_n = np.zeros_like(nrm2)
        nb_n[yd, xd] = nrm2[ys, xs]
        umriss |= g & ~nb_g
        sprung = np.nan_to_num(tief2 - nb_t, nan=0.0, posinf=0.0, neginf=0.0) > 2.2
        umriss |= g & nb_g & (nb_teil != teil) & sprung
        if STIL.get("innen"):
            knick = (nrm2 * nb_n).sum(axis=2) < 0.9
            umriss |= g & nb_g & knick & (dy + dx > 0)
    art = STIL.get("umriss", "schwarz")
    if art == "schwarz":
        bild[umriss] = (*UMRISS, 255)
    elif art == "farbig":
        bild[umriss, :3] = (bild[umriss, :3] * 0.55).astype(np.uint8)
    if STIL.get("palette"):
        pal = np.array(STIL["palette"], float)
        rgb = bild[..., :3].reshape(-1, 3).astype(float)
        idx = ((rgb[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2).argmin(axis=1)
        neu = pal[idx].reshape(H, W, 3).astype(np.uint8)
        voll = bild[..., 3] == 255
        bild[voll, :3] = neu[voll]
    return Image.fromarray(bild, "RGBA"), (-x0, -y0)


# ---------------------------------------------------------------- Shader

def _rampe(name, idx):
    r = np.array(RAMPEN[name], np.uint8)
    return r[np.clip(idx, 0, len(r) - 1)]


def _uv(P, Nrm):
    """u entlang der Flaeche (waagrecht), v = Hoehe. Fuer Deckflaechen: x/y."""
    wand_y = np.abs(Nrm[:, 1]) >= np.abs(Nrm[:, 0])
    u = np.where(wand_y, P[:, 0], P[:, 1])
    v = np.where(np.abs(Nrm[:, 2]) > 0.95, np.where(wand_y, P[:, 1], P[:, 0]), P[:, 2])
    return u, v


def _modo(a, m):
    return a - np.floor(a / m) * m


def _r(*a, **kw):
    """Rauschen fuer Verschmutzung - im Stil ohne Details immer 0."""
    return rauschen(*a, **kw) if STIL.get("detail", True) else np.zeros_like(np.asarray(a[0], float))


def _h(*a):
    """Zufallsschwankung - im Stil ohne Details immer 0.5 (= neutral)."""
    return _hash(*a) if STIL.get("detail", True) else np.full_like(np.asarray(a[0], float), 0.5)


def sh_bretter(rampe):
    def f(P, Nrm, st, lok, seed):
        u, v = _uv(P, Nrm)
        reihe = np.floor(v / 4)
        idx = st.copy()
        idx -= (_modo(v, 4) < 1).astype(int)
        h = _h(reihe, np.floor((u + _h(reihe, seed) * 23) / 22), seed)
        idx -= (h > 0.78).astype(int)
        idx += (h < 0.1).astype(int)
        fleck = _r(u / 9, v / 7, seed=seed) * (1.0 - np.clip(v / 40, 0, 1))
        idx -= (fleck > 0.55).astype(int)
        oben = np.abs(Nrm[:, 2]) > 0.95
        idx = np.where(oben, st - (_modo(u, 5) < 1).astype(int), idx)
        return _rampe(rampe, idx)
    return f


def sh_senkrecht(rampe):
    def f(P, Nrm, st, lok, seed):
        u, v = _uv(P, Nrm)
        brett = np.floor(u / 4)
        idx = st - (_modo(u, 4) < 1).astype(int)
        h = _h(brett, seed)
        idx += np.where(h > 0.8, 1, np.where(h < 0.15, -1, 0))
        fleck = _r(u / 8, v / 10, seed=seed + 3)
        idx -= (fleck > 0.62).astype(int)
        farbe = _rampe(rampe, idx)
        ab = _r(u / 4, v / 4, seed=seed + 9) > 0.8  # abgeblaetterte Farbe
        farbe[ab] = _rampe("holz_grau", idx[ab])
        return farbe
    return f


def sh_schindel(rampe):
    def f(P, Nrm, st, lok, seed):
        u, v = _uv(P, Nrm)
        reihe = np.floor(v / 3)
        idx = st.copy()
        idx -= (_modo(v, 3) < 1).astype(int)
        idx -= (_modo(u + reihe * 2.5, 6) < 1).astype(int)
        h = _h(reihe, np.floor((u + reihe * 2.5) / 6), seed)
        idx += (h > 0.88).astype(int)
        farbe = _rampe(rampe, idx)
        moos = _r(u / 8, v / 5, seed=seed) > 0.74
        farbe[moos] = _rampe("moos", idx[moos])
        loch = (h < 0.015)
        farbe[loch] = _rampe("dunkel", np.ones(loch.sum(), int))
        return farbe
    return f


def sh_ziegel(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    reihe = np.floor(v / 3)
    off = _modo(reihe, 2) * 3
    fuge = (_modo(v, 3) < 1) | (_modo(u + off, 6) < 1)
    h = _h(reihe, np.floor((u + off) / 6), seed)
    idx = st + np.where(h > 0.8, 1, np.where(h < 0.2, -1, 0))
    fleck = _r(u / 10, v / 8, seed=seed + 1) > 0.6
    idx -= fleck.astype(int)
    farbe = _rampe("ziegel", idx)
    farbe[fuge] = _rampe("moertel", st[fuge] - 1)
    return farbe


def sh_stein(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    reihe = np.floor(v / 4)
    off = _h(reihe, seed) * 7
    fuge = (_modo(v, 4) < 1) | (_modo(u + off, 7) < 1)
    h = _h(reihe, np.floor((u + off) / 7), seed)
    idx = st + np.where(h > 0.7, 1, np.where(h < 0.25, -1, 0)) - fuge.astype(int) * 2
    farbe = _rampe("stein", idx)
    moos = (_r(u / 6, v / 4, seed=seed + 5) > 0.66) & (P[:, 2] < 8)
    farbe[moos] = _rampe("moos", idx[moos])
    return farbe


def sh_wellblech(P, Nrm, st, lok, seed):
    u, _v = _uv(P, Nrm)
    v = P[:, 2]
    idx = st - (_modo(u, 3) < 1).astype(int) + (_modo(u, 3) >= 2).astype(int)
    tafel = _modo(u, 24) < 1
    idx -= tafel.astype(int)
    rost = _r(u / 3, v / 14, seed=seed + 2) + _r(u / 9, v / 6, seed=seed + 5) * 0.6 > 0.62
    farbe = _rampe("blech", idx)
    farbe[rost] = _rampe("rost", idx[rost])
    return farbe


def sh_glas(P, Nrm, st, lok, seed):
    lu, lv, b, h = lok.T
    idx = np.clip(st - 1, 0, 2)
    glanz = _modo(lu + lv * 1.0, 12) < 2.5
    idx = idx + glanz.astype(int) * 2
    farbe = _rampe("glas", idx)
    sprosse = (np.abs(lu - b / 2) < 0.6) | (np.abs(lv - h / 2) < 0.5)
    farbe[sprosse] = _rampe("rahmen", st[sprosse] - 1)
    return farbe


def sh_glas_kaputt(P, Nrm, st, lok, seed):
    farbe = sh_glas(P, Nrm, st, lok, seed)
    lu, lv, b, h = lok.T
    # Loch mit zackigem Rand: Abstand zur Mitte plus Rauschen
    d = np.hypot((lu - b * 0.45) / b, (lv - h * 0.4) / h) + rauschen(lu / 1.5, lv / 1.5, seed=seed) * 0.25
    loch = d < 0.42
    farbe[loch] = _rampe("dunkel", np.ones(loch.sum(), int))
    return farbe


def sh_brettervernagelt(P, Nrm, st, lok, seed):
    lu, lv, b, h = lok.T
    farbe = _rampe("dunkel", np.ones(len(lu), int))
    brett = np.floor(lv / 5)
    spalt = _modo(lv, 5) >= 4
    hh = _hash(brett, seed)
    idx = st + np.where(hh > 0.6, 0, -1)
    holz = ~spalt
    farbe[holz] = _rampe("holz_grau", idx[holz])
    # Ein schraeges Brett quer drueber
    quer = np.abs(lv - (lu * h / max(b.max(), 1) * 0.9 + h * 0.05)) < 2.2
    farbe[quer] = _rampe("holz", (st + 0)[quer])
    nagel = (np.abs(_modo(lu, b.max() - 1.5) - 1) < 0.6) & (_modo(lv, 5) > 1.5) & (_modo(lv, 5) < 2.5) & holz
    farbe[nagel] = _rampe("blech", np.full(nagel.sum(), 3))
    return farbe


def sh_tuer(P, Nrm, st, lok, seed):
    lu, lv, b, h = lok.T
    idx = st - 1 - (_modo(lu, 3) < 1).astype(int)
    farbe = _rampe("holz", idx)
    griff = (np.abs(lu - b * 0.8) < 1) & (np.abs(lv - h * 0.45) < 1)
    farbe[griff] = _rampe("blech", np.full(griff.sum(), 3))
    blut = (rauschen(lu / 2, lv / 3, seed=seed + 7) > 0.72) & (lv < h * 0.7) & (lv > h * 0.2)
    farbe[blut] = _rampe("blut", st[blut])
    return farbe


def sh_offen(P, Nrm, st, lok, seed):
    lu, lv, b, h = lok.T
    idx = np.ones(len(lu), int) + (lv < 2).astype(int)
    return _rampe("dunkel", idx)


def sh_einfach(rampe, versatz=0):
    def f(P, Nrm, st, lok, seed):
        return _rampe(rampe, st + versatz)
    return f


def sh_verkohlt(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    idx = st - 1 - (_modo(v, 4) < 1).astype(int)
    farbe = _rampe("verkohlt", idx)
    glut = _r(u / 4, v / 3, seed=seed + 4) > 0.8
    farbe[glut] = _rampe("holz_grau", idx[glut])
    return farbe


def sh_ziegel_russ(P, Nrm, st, lok, seed):
    farbe = sh_ziegel(P, Nrm, st, lok, seed)
    u, v = _uv(P, Nrm)
    russ = _r(u / 8, v / 6, seed=seed + 6) + v / 90 > 0.75
    farbe[russ] = _rampe("verkohlt", st[russ])
    return farbe


def sh_lattenwand(rampe):
    """Waagrechte Stuelpschalung (Vorstadthaus)."""
    def f(P, Nrm, st, lok, seed):
        u, v = _uv(P, Nrm)
        idx = st - (_modo(v, 3) < 1).astype(int)
        schmutz = _r(u / 7, v / 5, seed=seed + 8) * (1 - np.clip(v / 30, 0, 1)) > 0.45
        idx -= schmutz.astype(int)
        farbe = _rampe(rampe, idx)
        ab = _r(u / 4, v / 4, seed=seed + 2) > 0.74
        farbe[ab] = _rampe("holz_grau", idx[ab])
        return farbe
    return f


def sh_dachpappe(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    idx = st - 1 - (_modo(v, 9) < 1).astype(int)
    pfuetze = _r(u / 7, v / 5, seed=seed + 3) > 0.68
    idx -= pfuetze.astype(int)
    return _rampe("dachpappe", idx)


SHADER = {
    "holz": sh_bretter("holz"),
    "holz_grau": sh_bretter("holz_grau"),
    "scheune": sh_senkrecht("scheune"),
    "schindel": sh_schindel("schindel"),
    "schindel_rot": sh_schindel("schindel_rot"),
    "ziegel": sh_ziegel,
    "ziegel_russ": sh_ziegel_russ,
    "stein": sh_stein,
    "wellblech": sh_wellblech,
    "glas": sh_glas,
    "glas_kaputt": sh_glas_kaputt,
    "vernagelt": sh_brettervernagelt,
    "tuer": sh_tuer,
    "offen": sh_offen,
    "rahmen": sh_einfach("rahmen"),
    "rahmen_dunkel": sh_einfach("holz", -1),
    "blech": sh_einfach("blech"),
    "dunkel": sh_einfach("dunkel"),
    "verkohlt": sh_verkohlt,
    "putz": sh_lattenwand("putz"),
    "gruen": sh_lattenwand("gruen"),
    "moertel": sh_einfach("moertel"),
    "dachpappe": sh_dachpappe,
}


# ---------------------------------------------------------------- Die Haeuser

def holzhuette():
    """Kleine Blockhuette mit Veranda, Steinsockel und Kamin."""
    h = Haus("holzhuette", 48, 32, seed=1.3)
    W, T, WH = 48, 32, 30
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")                      # Sockel
    h.box(0, 0, 3, W, T, WH, "holz")
    for x, y in ((0, 0), (W - 2, 0), (W - 2, T - 2), (0, T - 2)):   # Eckbalken
        h.box(x - 0.5, y - 0.5, 3, x + 2.5, y + 2.5, WH, "holz", oben="holz")
    h.satteldach(0, 0, W, T, WH, 16, "schindel", "holz", ueber=3, first="x")
    h.box(4, 8, 20, 11, 15, 56, "stein")                            # Kamin
    h.box(3.5, 7.5, 55, 11.5, 15.5, 57, "stein")
    # Veranda vorne (+y)
    h.box(8, T, 0, 40, T + 12, 3, "holz_grau", oben="holz_grau")
    for x in (8, 17.5, 30.5, 38.5):                                 # Gelaenderpfosten
        h.box(x, T + 10, 3, x + 1.5, T + 11.5, 12, "holz")
    h.box(8, T + 10, 10.5, 19, T + 11.5, 12, "holz")                # Gelaender (Luecke vor der Tuer)
    h.box(30.5, T + 10, 10.5, 40, T + 11.5, 12, "holz")
    h.tuer("y", T, 21, 3, 9, 19, art="tuer")
    h.fenster("y", T, 33, 11, 8, 8, art="vernagelt")
    h.fenster("y", T, 7, 11, 8, 8, art="glas")
    h.fenster("x", W, 12, 11, 8, 8, art="glas_kaputt")
    # Brennholz an der rechten Seite
    for i in range(3):
        h.box(W + 1, 20 + i * 0.3, 3 + i * 3, W + 6, 30 - i * 0.3, 6 + i * 3, "holz_grau", oben="holz")
    return h


def backsteinhaus():
    """Zweistoeckiges Backsteinhaus mit Walmdach, teils verbarrikadiert."""
    h = Haus("backsteinhaus", 48, 40, seed=2.7)
    W, T, WH = 48, 40, 62
    h.box(-1, -1, 0, W + 1, T + 1, 4, "stein")
    h.box(0, 0, 4, W, T, WH, "ziegel")
    h.box(-0.6, -0.6, 32, W + 0.6, T + 0.6, 34, "rahmen")           # Gesims
    h.box(-1, -1, WH - 2, W + 1, T + 1, WH, "rahmen")
    h.walmdach(0, 0, W, T, WH, 0.75, "schindel", ueber=3)
    h.box(34, 6, 50, 41, 13, 88, "ziegel")                          # Kamin
    h.box(33.5, 5.5, 87, 41.5, 13.5, 89, "stein")
    # Tuer mit Treppe vorne (+y)
    h.tuer("y", T, 20, 7, 9, 20, art="tuer", rahmen="rahmen")
    h.box(17, T, 0, 32, T + 7, 2, "stein")
    h.box(18, T, 2, 31, T + 4, 4, "stein")
    h.box(16, T, 27.5, 33, T + 4, 29.5, "rahmen")                  # Vordach
    # Fenster
    h.fenster("y", T, 6, 13, 8, 12, art="vernagelt")
    h.fenster("y", T, 36, 13, 8, 12, art="glas_kaputt")
    for u, art in ((6, "glas"), (20, "glas"), (36, "vernagelt")):
        h.fenster("y", T, u, 40, 8, 12, art=art)
    for u, art in ((7, "glas"), (26, "vernagelt")):
        h.fenster("x", W, u, 13, 8, 12, art=art)
        h.fenster("x", W, u, 40, 8, 12, art="glas" if art == "vernagelt" else "glas_kaputt")
    # Muelltonnen / Sandsaecke rechts
    h.box(W + 2, 30, 0, W + 8, 36, 9, "blech", oben="blech")
    h.box(W + 2, 22, 0, W + 8, 28, 9, "gruen", oben="gruen")
    return h


def scheune():
    """Scheune / Werkstatt mit Wellblechdach und grossem Tor."""
    h = Haus("scheune", 64, 40, seed=4.1)
    W, T, WH = 64, 40, 34
    h.box(-1, -1, 0, W + 1, T + 1, 2, "stein")
    h.box(0, 0, 2, W, T, WH, "scheune")
    h.satteldach(0, 0, W, T, WH, 20, "wellblech", "scheune", ueber=3, first="x")
    # Grosses Tor vorne, halb offen
    h.tuer("y", T, 22, 2, 20, 28, art="offen", rahmen="rahmen")
    h.box(10, T + 0.5, 2, 24, T + 2, 30, "scheune")                 # zur Seite geschobene Torhaelfte
    h.box(8, T + 0.5, 30, 46, T + 2.5, 31.5, "blech")               # Laufschiene
    h.fenster("y", T, 50, 16, 8, 8, art="glas_kaputt", rahmen="rahmen")
    h.fenster("x", W, 16, 16, 8, 8, art="vernagelt", rahmen="rahmen")
    # Heuluke im Giebel
    h.tuer("x", W, 17, 38, 6, 8, art="offen", rahmen="rahmen")
    # Fass und Kisten
    h.box(W + 2, 6, 0, W + 9, 13, 10, "blech", oben="rost" if False else "blech")
    h.box(48, T + 3, 0, 56, T + 11, 7, "holz_grau", oben="holz_grau")
    h.box(50, T + 4, 7, 55, T + 9, 12, "holz", oben="holz")
    return h


def vorstadthaus():
    """Kleines Vorstadthaus mit Holzverkleidung, Vordach und Anbau."""
    h = Haus("vorstadthaus", 56, 36, seed=3.4)
    W, T, WH = 40, 36, 32
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    h.box(0, 0, 3, W, T, WH, "putz")
    h.satteldach(0, 0, W, T, WH, 18, "schindel_rot", "putz", ueber=3, first="y")
    # Anbau (Garage) rechts mit Flachdach
    h.box(W, 6, 0, W + 18, T, 24, "gruen")
    h.box(W - 0.5, 5, 24, W + 19.5, T + 1.5, 26, "rahmen", oben="dachpappe")
    h.tuer("y", T, W + 3, 0, 13, 18, art="vernagelt", rahmen="rahmen")
    h.tuer("x", W + 18, 14, 0, 8, 18, art="tuer", rahmen="rahmen")
    # Vorne: Tuer, Fenster, Vordach
    h.tuer("y", T, 6, 3, 9, 19, art="tuer", rahmen="rahmen")
    h.pultdach(3, T + 0.5, 19, T + 8, 25, 22.5, "schindel_rot", kante="rahmen")
    for x in (4, 16):
        h.box(x, T + 6, 3, x + 1.5, T + 7.5, 22.5, "rahmen")
    h.fenster("y", T, 24, 11, 10, 10, art="glas_kaputt")
    h.fenster("x", W, 13, 11, 10, 10, art="glas")
    return h


def ruine():
    """Ausgebranntes Haus: Mauerreste unterschiedlicher Hoehe, verkohlte Balken, Schutt."""
    h = Haus("ruine", 48, 40, seed=7.7)
    W, T = 48, 40
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    rnd = np.random.default_rng(7)
    # Hinterwaende hoch, vordere Waende niedrig und zerbrochen
    stuecke = [
        # (x0, y0, x1, y1, hoehe)
        (0, 0, 14, 3, 46), (14, 0, 30, 3, 38), (30, 0, 48, 3, 50),
        (0, 3, 3, 14, 44), (0, 14, 3, 26, 30), (0, 26, 3, 40, 20),
        (45, 3, 48, 12, 42), (45, 12, 48, 22, 26), (45, 22, 48, 31, 14), (45, 31, 48, 40, 9),
        (3, 37, 12, 40, 12), (12, 37, 20, 40, 6), (30, 37, 38, 40, 16), (38, 37, 45, 40, 8),
    ]
    for x0, y0, x1, y1, z in stuecke:
        # Zackige Oberkante: in Streifen mit leicht unterschiedlicher Hoehe
        lang = max(x1 - x0, y1 - y0)
        n = max(1, int(lang // 4))
        for i in range(n):
            a = i / n
            b = (i + 1) / n
            zz = z + int(rnd.integers(-4, 3))
            if x1 - x0 >= y1 - y0:
                h.box(x0 + (x1 - x0) * a, y0, 3, x0 + (x1 - x0) * b, y1, zz, "ziegel_russ")
            else:
                h.box(x0, y0 + (y1 - y0) * a, 3, x1, y0 + (y1 - y0) * b, zz, "ziegel_russ")
    # Fensteroeffnungen in den Mauerresten
    h.deko(6, -0.6, 22, 12, 3.6, 34, "offen")
    h.deko(35, -0.6, 24, 41, 3.6, 36, "offen")
    h.deko(44.4, 5, 20, 48.6, 10, 32, "offen")
    # Verkohlte Balken (eingestuerztes Dach)
    h.box(2, 18, 30, 46, 21, 33, "verkohlt")
    h.add(hexa([(4, 6, 3), (7, 6, 3), (7, 9, 3), (4, 9, 3),
                (24, 6, 40), (27, 6, 40), (27, 9, 40), (24, 9, 40)], "verkohlt", "verkohlt"))
    h.add(hexa([(30, 26, 3), (33, 26, 3), (33, 29, 3), (30, 29, 3),
                (40, 14, 24), (43, 14, 24), (43, 17, 24), (40, 17, 24)], "verkohlt", "verkohlt"))
    # Schutt innen und vor der Tuer
    for _ in range(14):
        x = rnd.uniform(5, 42)
        y = rnd.uniform(6, 38)
        s = rnd.uniform(2, 5)
        hz = rnd.uniform(2, 6)
        m = ["ziegel_russ", "verkohlt", "stein"][int(rnd.integers(0, 3))]
        h.box(x, y, 3, x + s, y + s * rnd.uniform(0.6, 1.4), 3 + hz, m)
    for _ in range(6):
        x = rnd.uniform(12, 32)
        y = rnd.uniform(41, 47)
        s = rnd.uniform(2, 4)
        h.box(x, y, 0, x + s, y + s, rnd.uniform(1.5, 4), "ziegel_russ")
    return h


HAEUSER = [holzhuette, backsteinhaus, scheune, vorstadthaus, ruine]


# ---------------------------------------------------------------- Vorschau

def _in_raute(x, y, rand=0.0):
    """Pixel (x, y) liegt in der 64x32-Raute. rand > 0: Abstand zum Rand in Kachel-Pixeln (senkrecht)."""
    return abs(x - 31.5) / 32 + abs(y - 15.5) / 16 < 1.0 - rand / 16


def boden_kachel(art="gras", variante=0):
    """Eine 64x32-Bodenkachel. Pixelmitten liegen nie genau auf der Rautenkante, daher
    passen die Kacheln im Raster (Schritt 32/16 px) lueckenlos ohne Ueberlappung."""
    if art == "gras":
        farben = STIL.get("gras") or tuple(umfaerben(c) for c in ((74, 102, 62), (64, 90, 56), (98, 124, 72), (68, 96, 58)))
    else:
        farben = STIL.get("erde") or tuple(umfaerben(c) for c in ((112, 84, 62), (92, 68, 52), (136, 106, 80), (104, 78, 58)))
    basis, dunkel, hell, mitte = farben
    img = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    px = img.load()
    seed = variante * 3.7 + (0 if art == "gras" else 50)
    for y in range(32):
        for x in range(64):
            if not _in_raute(x, y):
                continue
            c = basis
            # leichte Farbflecken, nur im Inneren (Raender bleiben gleich -> keine Naehte)
            if _in_raute(x, y, 3) and rauschen(x / 7, y / 4, seed=seed).item() > 0.7:
                c = mitte
            px[x, y] = c + (255,)
    rnd = np.random.default_rng(int(seed * 10) + 1)
    for _ in range(16 if art == "gras" else 10):
        x, y = int(rnd.integers(4, 60)), int(rnd.integers(4, 29))
        if not _in_raute(x, y, 3):
            continue
        if art == "gras":      # Grashalm: dunkler Fuss, heller Spitz
            px[x, y] = dunkel + (255,)
            px[x, y - 1] = hell + (255,)
            if rnd.random() < 0.4 and _in_raute(x + 1, y, 3):
                px[x + 1, y] = dunkel + (255,)
        else:                  # Kiesel: heller Punkt mit dunklem Schatten rechts unten
            px[x, y] = hell + (255,)
            if _in_raute(x + 1, y + 1, 2):
                px[x + 1, y] = dunkel + (255,)
    return img


BODEN = [("gras", 0), ("gras", 1), ("gras", 2), ("gras", 3), ("erde", 0), ("erde", 1)]


def boden_bild():
    bild = Image.new("RGBA", (64 * len(BODEN), 32), (0, 0, 0, 0))
    for i, (art, v) in enumerate(BODEN):
        bild.alpha_composite(boden_kachel(art, v), (i * 64, 0))
    return bild


def uebergang_kachel(n, o, su, w, variante=0):
    """Gras-Erde-Uebergang nach Ecken (Wang-Ecken): n/o/su/w = 1 wenn die Ecke oben/rechts/unten/links Erde ist.

    Ueber der Raute laufen zwei Achsen u (oben->rechts) und v (oben->links). Der Erdanteil wird
    zwischen den vier Ecken gemischt, das Rauschen macht den Rand unregelmaessig. Zum Kachelrand hin
    wird das Rauschen ausgeblendet: Auf einer Kante bestimmen dann nur die zwei Ecken dieser Kante den
    Verlauf, deshalb passt jede Kachel an jede Nachbarkachel mit gleichen Ecken (keine Naehte)."""
    gras = np.array(boden_kachel("gras", variante))
    erde = np.array(boden_kachel("erde", variante % 2))
    gf = STIL.get("gras") or tuple(umfaerben(c) for c in ((74, 102, 62), (64, 90, 56), (98, 124, 72), (68, 96, 58)))
    ef = STIL.get("erde") or tuple(umfaerben(c) for c in ((112, 84, 62), (92, 68, 52), (136, 106, 80), (104, 78, 58)))
    ys, xs = np.mgrid[0:32, 0:64]
    dx = (xs + 0.5 - 32) / 32
    dy = (ys + 0.5) / 16
    u, v = (dy + dx) / 2, (dy - dx) / 2
    anteil = n * (1 - u) * (1 - v) + o * u * (1 - v) + su * u * v + w * (1 - u) * v
    rand = np.clip(np.minimum.reduce([u, 1 - u, v, 1 - v]) * 5, 0, 1)
    wert = anteil + (rauschen(u * 5, v * 5, seed=n + 2 * o + 4 * su + 8 * w + variante * 16) - 0.5) * 0.7 * rand
    ist_erde = wert > 0.5
    out = np.where(ist_erde[..., None], erde, gras)
    # Kante: dunkler Erdrand unter der Grasnarbe, darueber helle Grasspitzen
    erdrand = ist_erde & (wert < 0.57)
    grasrand = ~ist_erde & (wert > 0.45)
    out[erdrand, :3] = ef[1]
    out[grasrand, :3] = gf[2]
    out[..., 3] = gras[..., 3]
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def uebergang_bild():
    """Alle 16 Eckkombinationen als 4x4-Raster (256x128). Index = oben + 2*rechts + 4*unten + 8*links."""
    bild = Image.new("RGBA", (256, 128), (0, 0, 0, 0))
    for i in range(16):
        bild.alpha_composite(uebergang_kachel(i & 1, (i >> 1) & 1, (i >> 2) & 1, (i >> 3) & 1),
                             ((i % 4) * 64, (i // 4) * 32))
    return bild


def raster_flaeche(breite, hoehe, erde_ecken=(), seed=3, ursprung=None):
    """Isometrische Wiese. `erde_ecken`: Rasterecken (x, y), die Erde sind. Kacheln mit vier Erd-Ecken
    werden Erde, mit gemischten Ecken ein Uebergang, sonst eine zufaellige Grasvariante.
    Gibt das Bild und eine Funktion zurueck, die Kachelecke (tx, ty) -> Pixel liefert."""
    kacheln = {k: boden_kachel(*k) for k in BODEN}
    uebergaenge = {}
    bild = Image.new("RGBA", (breite, hoehe), (20, 22, 24, 255))
    rnd = np.random.default_rng(seed)
    x0, y0 = ursprung if ursprung else (breite // 2, 0)
    erde_ecken = set(erde_ecken)

    def ecke(tx, ty):
        return x0 + (tx - ty) * 32, y0 + (tx + ty) * 16

    n = (breite // 32 + hoehe // 16) + 2
    for summe in range(-n, 2 * n):          # hinten nach vorne zeichnen
        for tx in range(-n, 2 * n):
            ty = summe - tx
            x, y = ecke(tx, ty)
            if not (-64 < x - 32 < breite and -32 < y < hoehe):
                continue
            c = tuple(int(e in erde_ecken) for e in ((tx, ty), (tx + 1, ty), (tx + 1, ty + 1), (tx, ty + 1)))
            if sum(c) == 4:
                k = kacheln[("erde", int(rnd.integers(0, 2)))]
            elif sum(c) == 0:
                k = kacheln[("gras", int(rnd.integers(0, 4)))]
            else:
                if c not in uebergaenge:
                    uebergaenge[c] = uebergang_kachel(*c)
                k = uebergaenge[c]
            bild.alpha_composite(k, (x - 32, y))
    return bild, ecke


def vorschau(bilder, infos):
    """Haeuser auf ihren Grundstuecken im 64x32-Raster, zwei Reihen mit Erdweg dazwischen."""
    reihe1, reihe2 = bilder[:3], bilder[3:]
    tiefe1 = max(infos[n]["kacheln"][1] for n, _ in reihe1)
    plaetze, tx = {}, 0
    for n, _ in reihe1:
        plaetze[n] = (tx, tiefe1 - infos[n]["kacheln"][1])
        tx += infos[n]["kacheln"][0] + 1
    weg_ty = tiefe1 + 1
    tx = 2
    for n, _ in reihe2:
        plaetze[n] = (tx, weg_ty + 2)
        tx += infos[n]["kacheln"][0] + 2
    # Erdweg ueber Rasterecken, mit zufaelligen Ausbuchtungen an beiden Raendern
    rnd = np.random.default_rng(11)
    wege = {(x, y) for x in range(-6, 40) for y in (weg_ty, weg_ty + 1, weg_ty + 2)}
    for x in range(-6, 40):
        if rnd.random() < 0.35:
            wege.add((x, weg_ty - 1))
        if rnd.random() < 0.35:
            wege.add((x, weg_ty + 3))
        if rnd.random() < 0.15:
            wege.discard((x, weg_ty))
    # Bildgroesse aus den Grundstuecken
    xs, ys = [], []
    for n, img in bilder:
        tx, ty = plaetze[n]
        ox, oy = infos[n]["ursprung"]
        x, y = (tx - ty) * 32 - ox, (tx + ty) * 16 - oy
        xs += [x, x + img.width]
        ys += [y, y + img.height]
    rand = 24
    W, H = max(xs) - min(xs) + 2 * rand, max(ys) - min(ys) + 2 * rand
    bild, ecke2 = raster_flaeche(W, H, wege, ursprung=(-min(xs) + rand, -min(ys) + rand))

    # Figuren auf dem Weg, Fuesse genau auf Kachelecken
    figuren = [(3 + 4 * i, weg_ty + 1 + (i % 2)) for i in range(5)]
    pfade = [os.path.join(ROOT, "art", "test_aufloesung", "32", n) for n in ("spieler.png", "zombie.png")]
    # Alles nach Tiefe sortiert zeichnen: Haus nach seiner vorderen Ecke, Figur nach ihren Fuessen
    objekte = []
    for n, img in bilder:
        tx, ty = plaetze[n]
        kx, ky = infos[n]["kacheln"]
        objekte.append((tx + kx + ty + ky, 0, n, img))
    for i, (fx, fy) in enumerate(figuren):
        objekte.append((fx + fy, 1, (fx, fy), pfade[i % 2]))
    for _t, art, n, img in sorted(objekte, key=lambda o: (o[0], o[1])):
        if art == 0:
            tx, ty = plaetze[n]
            x, y = ecke2(tx, ty)
            ox, oy = infos[n]["ursprung"]
            bild.alpha_composite(img, (x - ox, y - oy))
        elif os.path.exists(img):
            s = Image.open(img).convert("RGBA")
            x, y = ecke2(*n)
            bild.alpha_composite(s, (x - s.width // 2, y - s.height))
    return bild.resize((W * 2, H * 2), Image.NEAREST)


def verschiebe(haus, t):
    t = np.asarray(t, float)
    for k in haus.koerper:
        k.ebenen = [(n, d + n @ t, m) for (n, d, m) in k.ebenen]
        k.ecken = k.ecken + t
    haus.dekor = [(d[0] + t[0], d[1] + t[1], d[2] + t[2], d[3] + t[0], d[4] + t[1], d[5] + t[2], d[6])
                  for d in haus.dekor]


def rendere_im_stil(bau):
    """Baut und rendert ein Haus im aktuellen Stil. Stil 'grob' rendert halb so gross und verdoppelt die Pixel."""
    haus = bau()
    f = 0.5 if STIL.get("grob") else 1.0
    skaliere(haus, MASSSTAB * f)
    # Auf ganze Kacheln einrasten: alles, was den Boden beruehrt (Waende, Veranda, Kisten), bestimmt das Grundstueck
    kach = KACHEL * f
    boden = np.concatenate([k.ecken[k.ecken[:, 2] < 0.5] for k in haus.koerper if (k.ecken[:, 2] < 0.5).any()])
    lo, hi = boden[:, :2].min(axis=0), boden[:, :2].max(axis=0)
    n = np.ceil((hi - lo) / kach - 1e-6).astype(int)
    t = np.round(-lo + (n * kach - (hi - lo)) / 2)
    verschiebe(haus, (t[0], t[1], 0.0))
    haus.breite, haus.tiefe = n[0] * kach, n[1] * kach
    img, (ox, oy) = rendere(haus)
    if f != 1.0:
        k = int(round(1 / f))
        img = img.resize((img.width * k, img.height * k), Image.NEAREST)
        ox, oy = ox * k, oy * k
        haus.breite *= k
        haus.tiefe *= k
    return haus, img, (ox, oy)


def vergleich():
    """Stilvergleich: Holzhuette und Backsteinhaus in jedem Stil, eine Zeile pro Stil."""
    from PIL import ImageDraw
    import sys
    nur = [a for a in sys.argv[2:] if a in STILE]
    zeilen = []
    for name in (nur or STILE):
        setze_stil(name)
        bilder = []
        for bau in (holzhuette, backsteinhaus, scheune):
            bilder.append(rendere_im_stil(bau)[1])
        W = sum(b.width for b in bilder) + 40
        H = max(b.height for b in bilder) + 24
        z = raster_flaeche(W, H)[0]
        x = 10
        for b in bilder:
            z.alpha_composite(b, (x, H - b.height - 4))
            x += b.width + 10
        d = ImageDraw.Draw(z)
        d.rectangle((0, 0, 150, 14), fill=(20, 16, 24, 255))
        d.text((4, 2), STILE[name]["name"], fill=(240, 236, 220, 255))
        zeilen.append(z)
    W = max(z.width for z in zeilen)
    bild = Image.new("RGBA", (W, sum(z.height for z in zeilen)), (20, 16, 24, 255))
    y = 0
    for z in zeilen:
        bild.alpha_composite(z, (0, y))
        y += z.height
    pfad = os.path.join(OUT, "stilvergleich.png" if not nur else "stil_" + "_".join(nur) + ".png")
    bild.resize((W * 2, bild.height * 2), Image.NEAREST).save(pfad)
    print("gespeichert:", pfad)


def main():
    import sys
    os.makedirs(OUT, exist_ok=True)
    if "--vergleich" in sys.argv:
        vergleich()
        return
    stil = sys.argv[sys.argv.index("--stil") + 1] if "--stil" in sys.argv else "wald"
    setze_stil(stil)
    infos, bilder = {}, []
    for bau in HAEUSER:
        haus, img, (ox, oy) = rendere_im_stil(bau)
        img.save(os.path.join(OUT, haus.name + ".png"))
        # Anker = vordere Bodenecke der Grundflaeche (x=breite, y=tiefe, z=0)
        sx, sy = projiziere(np.array([haus.breite, haus.tiefe, 0.0]))
        infos[haus.name] = {
            "kacheln": [int(round(haus.breite / KACHEL)), int(round(haus.tiefe / KACHEL))],
            "anker": [int(round(sx + ox)), int(round(sy + oy))],
            "ursprung": [int(round(ox)), int(round(oy))],
            "groesse": [img.width, img.height],
        }
        bilder.append((haus.name, img))
        print(f"{haus.name}: {img.width}x{img.height}")
    with open(os.path.join(OUT, "haeuser.json"), "w") as f:
        json.dump(infos, f, indent=2)
    boden_bild().save(os.path.join(OUT, "boden.png"))
    uebergang_bild().save(os.path.join(OUT, "boden_uebergang.png"))
    vorschau(bilder, infos).save(os.path.join(OUT, "vorschau.png"))


if __name__ == "__main__":
    main()
