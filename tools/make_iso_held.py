#!/usr/bin/env python3
"""Erzeugt den Helden (Ueberlebender mit Vollbart, Feldjacke, grossem Rucksack und Gewehr) als
isometrische Spielfigur in 8 Richtungen.

    python3 tools/make_iso_held.py                 (im Projektordner ausfuehren, 48 px, stilisiert)
    python3 tools/make_iso_held.py --groesse 96 --stil echt   (gross, natuerliche Proportionen)

Die Figur ist ein kleines 3D-Modell aus konvexen Koerpern (Prismen, Ellipsoide, Rumpf aus Ringen,
Kisten) und wird mit dem Renderer der Haeuser gezeichnet (tools/make_iso_houses.py, Stil "rustikal"):
gleiches Licht von links oben, gleicher Umriss, helle Oberkanten. Damit die Figur auch gross nicht
nach Kloetzen aussieht:
- runde Teile bekommen weiche Normalen (statt flacher Facetten) und 6 Lichtstufen mit
  Schachbrett-Uebergang an den Stufengrenzen
- Kleidung, Haare, Bart, Leder und Holz werden im Modellraum bemalt (Shirt in der offenen Jacke,
  Taschen, Naehte, Reissverschluss, Falten, Schnuersenkel, Haarstraehnen, Maserung ...), die
  Bemalung bewegt sich also mit der Figur
- feine Umrisse auch zwischen eng anliegenden Teilen (Arm vor dem Koerper)

Massstab: das Modell wird in echten Proportionen gebaut (1 Einheit = 10 cm, Figur 1.8 m = 18 Einheiten)
und dann so verzerrt, dass es in der 2:1-Projektion des Spiels stimmt: senkrecht 1 Welteinheit = 1 px,
waagrecht quer zum Blick 2.83 px pro Welteinheit, Hoehen in 2:1-Isometrie um 0.894 verkuerzt.

Richtungen (Zeilen im Sheet), Blick der Figur auf dem Bildschirm:
    so, s, sw, w, nw, n, no, o      (so = rechts unten entlang der Kachelkante, s = gerade nach unten)

Ausgabe (art/figuren_iso/held/):
- ruhe.png       Sheet 8 Zeilen (Richtungen) x N Bilder
- held.json      Bildgroesse, Fusspunkt (anker), Animationen
- vorschau.png   alle Richtungen auf Gras (2x vergroessert)
"""
import argparse
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_iso_houses as iso  # noqa: E402
import held_von_hand  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "art", "figuren_iso", "held")
RICHTUNGEN = ["so", "s", "sw", "w", "nw", "n", "no", "o"]   # Welt-Winkel 0, 45, ... 315 Grad
KOERPERHOEHE = 18.0                                          # Modelleinheiten (1 = 10 cm)
FEIN = 1.0                                                   # Unterteilung runder Teile (groesser = feiner)
PX = 0.2                                                     # ein Bildpixel in Modelleinheiten (wird gesetzt)

# Stilisierung (wie in handgepixelten Spielen): Kopf, Arme/Beine und Gewehr groesser als in echt,
# weniger Stoffkorn, kein Schachbrett-Uebergang. "echt" = natuerliche Proportionen fuer grosse Figuren.
STILE_FIGUR = {
    "stilisiert": dict(kopf=1.2, glieder=1.2, gewehr=1.3, korn=0.0, dither=0.0, aufraeumen=True, grund=0.32),
    "echt": dict(kopf=1.0, glieder=1.0, gewehr=1.0, korn=1.0, dither=0.22, aufraeumen=False, grund=0.12),
}
SF = dict(STILE_FIGUR["stilisiert"])

# Farben nach der Vorlage, je 6 Stufen dunkel -> hell
FARBEN = {
    "haut": [(58, 36, 30), (100, 66, 50), (140, 98, 72), (176, 132, 98), (204, 164, 126), (226, 194, 158)],
    "haar": [(22, 14, 10), (38, 24, 18), (56, 36, 24), (76, 50, 32), (98, 68, 44), (124, 90, 60)],
    "bart": [(18, 12, 10), (32, 20, 16), (48, 30, 22), (66, 42, 28), (86, 58, 38), (110, 78, 52)],
    "jacke": [(22, 32, 20), (36, 52, 30), (52, 74, 40), (72, 98, 52), (96, 126, 66), (130, 156, 88)],
    "shirt": [(58, 54, 50), (84, 80, 72), (112, 106, 94), (140, 132, 116), (166, 158, 138), (190, 182, 160)],
    "hose": [(26, 24, 24), (42, 40, 38), (58, 56, 52), (76, 72, 66), (96, 90, 82), (120, 112, 100)],
    "stiefel": [(30, 18, 12), (52, 32, 20), (78, 50, 30), (104, 70, 42), (132, 94, 58), (158, 118, 76)],
    "sohle": [(16, 12, 12), (26, 20, 18), (36, 28, 26), (48, 38, 34), (62, 50, 44), (78, 64, 56)],
    "leder": [(28, 16, 12), (46, 28, 18), (66, 42, 26), (88, 58, 36), (112, 76, 48), (138, 98, 64)],
    "rucksack": [(32, 36, 22), (50, 56, 34), (70, 78, 46), (92, 98, 60), (116, 120, 76), (142, 144, 96)],
    "isomatte": [(64, 48, 32), (94, 74, 50), (126, 102, 70), (156, 130, 92), (182, 156, 116), (206, 182, 142)],
    "metall": [(18, 18, 22), (30, 30, 34), (46, 46, 50), (66, 66, 70), (92, 92, 96), (128, 126, 126)],
    "schaft": [(40, 20, 14), (68, 38, 22), (98, 58, 32), (128, 80, 44), (154, 104, 60), (180, 130, 80)],
}


def _r(name, st):
    r = np.array(FARBEN[name], np.uint8)
    return r[np.clip(st, 0, 5)]


# ---------------------------------------------------------------- Bemalung (Modellraum)
# Jede Funktion bekommt Punkte im Modellraum (x vorne, y links, z oben), die Lichtstufe 0..5,
# das Schachbrett (0/1) der Bildpixel und Infos zum Teil; sie gibt die Farben zurueck.

def _h(*a):
    return iso._hash(*a)


def _rand(werte, grenze, breite):
    """True nahe einer Grenze (Abstand < breite)."""
    return np.abs(werte - grenze) < breite


def _korn(P, seed, anteil):
    anteil = anteil * SF["korn"]
    return _h(np.floor(P[:, 0] / PX), np.floor(P[:, 1] / PX), np.floor(P[:, 2] / PX), seed) > 1 - anteil


def mal_haut(P, st, chk, info):
    st = st.copy()
    if info.get("kopf") is None:
        return _r("haut", st)
    k = info["kopf"]
    x, y, z = P[:, 0] - k[0], P[:, 1] - k[1], P[:, 2] - k[2]
    vorne = x > 0.55
    ay = np.abs(np.abs(y) - 0.42)
    auge = vorne & (ay < 0.15) & (z > 0.04) & (z < 0.26)
    braue = vorne & (ay < 0.2) & (z >= 0.3) & (z < 0.42)
    st[vorne & (ay < 0.2) & (z > -0.04) & (z <= 0.06)] -= 1      # Augenhoehle
    farbe = _r("haut", st)
    # Haaransatz: oben und hinten ist der Kopf behaart (Stirn bleibt frei)
    haar = (z > 0.5 + 0.12 * np.clip(x, 0, None) - 0.5 * (x < -0.1)) | ((x < -0.35) & (z > -0.3))
    s = _h(np.floor(P[:, 1] / (PX * 1.2)), np.floor(P[:, 2] / (PX * 3)), 3.0)
    farbe[haar] = _r("haar", (st - (s > 0.62) + (s < 0.12))[haar])
    farbe[auge] = (24, 14, 12)
    farbe[braue] = _r("haar", np.clip(st[braue] - 1, 0, 5))
    return farbe


def mal_haar(P, st, chk, info):
    s = _h(np.floor(P[:, 1] / (PX * 1.2)), np.floor(P[:, 2] / (PX * 3)), 3.0)   # Straehnen
    return _r("haar", st - (s > 0.62) + (s < 0.12))


def mal_bart(P, st, chk, info):
    s = _h(np.floor(P[:, 1] / (PX * 1.1)), np.floor(P[:, 2] / (PX * 2.2)), 7.0)
    return _r("bart", st - (s > 0.55) + (s < 0.1))


def mal_jacke(P, st, chk, info):
    """Rumpf: offene Feldjacke, Shirt in der Oeffnung, Reissverschlusskanten, Taschen, Naehte."""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    st = st.copy()
    offen = 0.38 + (z - 9.0) * 0.035
    vorne = x > 0.3
    shirt = vorne & (np.abs(y) < offen) & (z < 14.45) & (z > 9.75)
    kante = vorne & _rand(np.abs(y), offen, PX * 0.9) & (z < 14.5)
    st[kante & ~shirt] -= 2                                     # Jackenkante wirft Schatten aufs Shirt
    st[vorne & _rand(np.abs(y), offen + PX * 1.6, PX * 0.6) & (z < 14.4)] += 1   # Reissverschluss
    st[shirt & (z > 14.0) & (np.abs(y) < 0.3)] -= 1             # Halsausschnitt
    for sy in (-1, 1):
        ty = y * sy
        # Brusttaschen mit Klappe und Knopf
        tasche = vorne & ~shirt & (ty > offen + 0.15) & (ty < offen + 0.95) & (z > 11.9) & (z < 13.35)
        rand = tasche & (_rand(ty, offen + 0.15, PX * 0.8) | _rand(ty, offen + 0.95, PX * 0.8) |
                         _rand(z, 11.9, PX * 0.8))
        st[rand] -= 1
        st[tasche & (z > 12.95)] += 1
        st[tasche & _rand(z, 12.95, PX * 0.7)] -= 2
        st[tasche & _rand(ty, offen + 0.55, PX * 0.8) & _rand(z, 13.1, PX * 0.8)] -= 2
        # Huefttaschen
        ht = vorne & ~shirt & (ty > offen + 0.1) & (ty < 1.45) & (z > 9.2) & (z < 10.6)
        st[ht & _rand(z, 10.6, PX * 0.9)] -= 2
        st[ht & (z > 10.35)] += 1
    st[_rand(np.abs(y), 1.55 + (z - 9) * 0.06, PX * 0.6) & (np.abs(x) < 0.25)] -= 1   # Seitennaht
    st[_rand(z, 9.15, PX * 0.8)] -= 1                            # Saum
    st[_korn(P, 1.0, 0.06) & ~shirt] -= 1
    farbe = _r("jacke", st)
    farbe[shirt] = _r("shirt", st[shirt])
    return farbe


def mal_aermel(P, st, chk, info):
    """Aermel: Falten quer zum Arm, am Unterarm dichter."""
    a, d = info["achse"]
    t = (P - a) @ d
    falte = np.sin(t * (7.5 if info.get("unten") else 5.0) + _h(np.floor(t / (PX * 4)), 1.0) * 2.0)
    st = st - (falte > 0.82) + ((falte < -0.9) & (chk == 1)) - _korn(P, 2.0, 0.05)
    return _r(info.get("rampe", "jacke"), st)


def mal_hose(P, st, chk, info):
    a, d = info["achse"]
    t = (P - a) @ d
    st = st.copy()
    if info.get("unten"):
        st -= (np.sin(t * 9.0) > 0.75) & (t < 1.2)               # Falten ueber dem Stiefel
        st -= (np.sin(t * 6.0 + 1.0) > 0.85) & (t > 2.6)         # hinter dem Knie
    else:
        st -= (np.sin(t * 4.0 + P[:, 1] * 3.0) > 0.88)
        if "seite" in info:
            st[_rand(P[:, 1] * info["seite"], info["aussen"], PX * 0.6)] -= 1   # Seitennaht
    return _r("hose", st - _korn(P, 3.0, 0.06))


def mal_tasche(P, st, chk, info):
    """Aufgesetzte Tasche: Rand dunkler, Klappe oben heller mit Schattenkante."""
    x0, x1, y0, y1, z0, z1 = info["box"]
    st = st.copy()
    kl = z1 - (z1 - z0) * 0.3
    st[P[:, 2] > kl] += 1
    st[_rand(P[:, 2], kl, PX * 0.7)] -= 2
    am_rand = (_rand(P[:, 1], y0, PX * 0.8) | _rand(P[:, 1], y1, PX * 0.8) | _rand(P[:, 2], z0, PX * 0.8) |
               _rand(P[:, 0], x0, PX * 0.8) | _rand(P[:, 0], x1, PX * 0.8))
    st[am_rand] -= 1
    return _r(info["rampe"], st)


def mal_rucksack(P, st, chk, info):
    """Rucksack: Gurtbaender quer, Naehte, Stoffkorn."""
    st = st.copy()
    z = P[:, 2]
    for zz in (11.0, 13.6):
        st[_rand(z, zz, PX * 1.4)] -= 1
        st[_rand(z, zz + PX * 1.4, PX * 0.5)] += 1
    st[_rand(np.abs(P[:, 1]), 0.75, PX * 0.6) & (P[:, 0] < -2.6)] -= 1
    return _r("rucksack", st - _korn(P, 5.0, 0.07))


def mal_isomatte(P, st, chk, info):
    """Zusammengerollte Matte: Spirale an den Enden, Streifen entlang."""
    st = st.copy()
    c = info["mitte"]
    ende = np.abs(P[:, 1] - c[1]) > info["halb"] - PX * 0.8
    w = np.hypot(P[:, 0] - c[0], P[:, 2] - c[2])
    st[ende & (np.sin(w * 26.0) > 0.3)] -= 1
    winkel = np.arctan2(P[:, 2] - c[2], P[:, 0] - c[0])
    st[~ende & (np.sin(winkel * 3.0 + P[:, 1] * 0.6) > 0.93)] -= 1
    return _r("isomatte", st)


def mal_stiefel(P, st, chk, info):
    st = st.copy()
    schnuer = (P[:, 0] > 0.25) & (np.abs(P[:, 1] - info["fy"]) < 0.2) & (P[:, 2] > 0.5)
    st[schnuer] -= 1
    st[schnuer & (np.sin(P[:, 2] * 18.0) > 0.4)] += 2
    st[_rand(P[:, 2], 1.4, PX * 0.8)] -= 1                     # Schaftrand
    return _r("stiefel", st)


def mal_holz(P, st, chk, info):
    a, d = info["achse"]
    t = (P - a) @ d
    q = np.linalg.norm((P - a) - np.outer(t, d), axis=1)
    maser = np.sin(t * 1.5 + q * 30.0 + _h(np.floor(t / (PX * 3)), 4.0) * 1.5) > 0.7
    return _r("schaft", st - maser)


def mal_metall(P, st, chk, info):
    st = st.copy()
    st[st >= 4] = 5                                              # Glanz
    return _r("metall", st)


def mal_einfach(name):
    def f(P, st, chk, info):
        return _r(name, st)
    return f


MALER = {
    "haut": mal_haut, "haar": mal_haar, "bart": mal_bart, "jacke": mal_jacke, "aermel": mal_aermel,
    "hose": mal_hose, "tasche": mal_tasche, "rucksack": mal_rucksack, "isomatte": mal_isomatte,
    "stiefel": mal_stiefel, "holz": mal_holz, "metall": mal_metall, "sohle": mal_einfach("sohle"),
    "leder": mal_einfach("leder"), "shirt": mal_einfach("shirt"), "gurt": mal_einfach("rucksack"),
}


# ---------------------------------------------------------------- Modell

HEXA = iso.HEXA_FLAECHEN


class Modell:
    """Sammelt konvexe Teile: (Ecken, Flaechen, Maler, Info, weiche Normale oder None) im Modellraum."""

    def __init__(self):
        self.teile = []

    def _neu(self, pts, fl, maler, info, glatt):
        self.teile.append((np.array(pts, float), fl, maler, dict(info or {}), glatt))

    def vergroessere(self, ab, punkt, k):
        """Alle Teile ab Index `ab` um `punkt` mit Faktor k vergroessern. Normalen und Bemalung rechnen
        weiter im unvergroesserten Raum (info["_skala"])."""
        punkt = np.array(punkt, float)
        for i in range(ab, len(self.teile)):
            pts, fl, maler, info, glatt = self.teile[i]
            alt = info.get("_skala")
            if alt is not None:                              # schon vergroessert: verketten
                p0, k0 = alt
                info["_skala"] = (punkt + (p0 - punkt) * k, k0 * k)
            else:
                info["_skala"] = (punkt, k)
            self.teile[i] = (punkt + (pts - punkt) * k, fl, maler, info, glatt)

    def kiste(self, x0, y0, z0, x1, y1, z1, maler, info=None):
        e = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
             (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        self._neu(e, HEXA, maler, info, None)

    def tasche(self, x0, y0, z0, x1, y1, z1, rampe):
        self.kiste(x0, y0, z0, x1, y1, z1, "tasche", {"box": (x0, x1, y0, y1, z0, z1), "rampe": rampe})

    def klotz(self, ecken8, maler, info=None):
        self._neu(ecken8, HEXA, maler, info, None)

    def prisma(self, p0, p1, r0, r1, maler, n=6, info=None):
        """Rundes Glied von p0 nach p1 (Dicke r0 -> r1), weich schattiert."""
        n = max(n, round(n * FEIN))
        p0, p1 = np.array(p0, float), np.array(p1, float)
        d = p1 - p0
        ln = np.linalg.norm(d)
        d = d / ln
        hilf = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
        u = np.cross(d, hilf)
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        pts = []
        for p, r in ((p0, r0), (p1, r1)):
            for i in range(n):
                w = 2 * math.pi * (i + 0.5) / n
                pts.append(p + r * (math.cos(w) * u + math.sin(w) * v))
        fl = [list(range(n)), list(range(n, 2 * n))] + \
             [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        info = dict(info or {})
        info.setdefault("achse", (p0, d))
        neigung = (r0 - r1) / ln

        def glatt(P):
            t = (P - p0) @ d
            rad = (P - p0) - np.outer(t, d)
            rad /= np.maximum(np.linalg.norm(rad, axis=1, keepdims=True), 1e-6)
            return rad + d * neigung
        self._neu(pts, fl, maler, info, glatt)

    def ellipsoid(self, c, r, maler, n_lon=10, n_lat=6, info=None):
        n_lon, n_lat = round(n_lon * FEIN), round(n_lat * FEIN)
        c = np.array(c, float)
        rx, ry, rz = r
        pts = [c + np.array([0, 0, -rz]), c + np.array([0, 0, rz])]
        for j in range(1, n_lat):
            th = -math.pi / 2 + math.pi * j / n_lat
            for i in range(n_lon):
                ph = 2 * math.pi * i / n_lon
                pts.append(c + np.array([rx * math.cos(th) * math.cos(ph), ry * math.cos(th) * math.sin(ph),
                                         rz * math.sin(th)]))
        ring = lambda j, i: 2 + (j - 1) * n_lon + (i % n_lon)  # noqa: E731
        fl = []
        for i in range(n_lon):
            fl.append([0, ring(1, i + 1), ring(1, i)])
            fl.append([1, ring(n_lat - 1, i), ring(n_lat - 1, i + 1)])
        for j in range(1, n_lat - 1):
            for i in range(n_lon):
                fl.append([ring(j, i), ring(j, i + 1), ring(j + 1, i + 1), ring(j + 1, i)])
        rr = np.array([rx, ry, rz]) ** 2
        self._neu(pts, fl, maler, info, lambda P: (P - c) / rr)

    def rumpf(self, ringe, maler, n=12, info=None):
        """Konvexer Koerper aus waagrechten Ellipsen-Ringen [(z, cx, rx, ry), ...] von unten nach oben."""
        n = max(n, round(n * FEIN))
        pts = []
        for z, cx, rx, ry in ringe:
            for i in range(n):
                w = 2 * math.pi * (i + 0.5) / n
                pts.append((cx + rx * math.cos(w), ry * math.sin(w), z))
        k = len(ringe)
        fl = [list(range(n)), list(range((k - 1) * n, k * n))]
        for j in range(k - 1):
            for i in range(n):
                fl.append([j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i])
        zs = np.array([r[0] for r in ringe])
        cxs, rxs, rys = (np.array([r[i] for r in ringe]) for i in (1, 2, 3))
        steig = np.gradient(rys, zs)

        def glatt(P):
            cx = np.interp(P[:, 2], zs, cxs)
            rx = np.interp(P[:, 2], zs, rxs)
            ry = np.interp(P[:, 2], zs, rys)
            nrm = np.stack([(P[:, 0] - cx) / rx ** 2, P[:, 1] / ry ** 2, np.zeros(len(P))], axis=1)
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
            nrm[:, 2] = -np.interp(P[:, 2], zs, steig) * 0.8          # Schulterschraege
            return nrm
        self._neu(pts, fl, maler, info, glatt)


def ik(schulter, ziel, a, b, pol):
    """Zwei-Knochen-IK: Ellbogen so, dass Oberarm (a) und Unterarm (b) die Hand ans Ziel bringen."""
    s, t = np.array(schulter, float), np.array(ziel, float)
    d = t - s
    ln = min(np.linalg.norm(d), a + b - 1e-3)
    u = d / np.linalg.norm(d)
    x = (a * a - b * b + ln * ln) / (2 * ln)
    h = math.sqrt(max(a * a - x * x, 0.0))
    p = np.array(pol, float)
    p = p - (p @ u) * u
    p /= np.linalg.norm(p)
    return s + u * x + p * h, s + u * ln


def _balken(a0, a1, b0, b1, quer, dicke):
    """Flacher Balken: Unterkante a0->a1, Oberkante b0->b1, Dicke quer."""
    q = quer * dicke
    return [a0 - q, a1 - q, a1 + q, a0 + q, b0 - q, b1 - q, b1 + q, b0 + q]


# ---------------------------------------------------------------- Der Held

def held(m, pose):
    atem = pose.get("atem", 0.0) * 0.08
    g = SF["glieder"]
    hoch = np.array([0, 0, 1.0])
    # --- Stiefel und Beine (Cargohose)
    for sy in (-1, 1):
        fy = 1.0 * sy                                  # leicht breitbeinig, damit beide Beine lesbar sind
        m.kiste(-0.62, fy - 0.55, 0.0, 1.38, fy + 0.55, 0.28, "sohle")
        m.klotz([(-0.58, fy - 0.52, 0.28), (1.32, fy - 0.5, 0.28), (1.32, fy + 0.5, 0.28), (-0.58, fy + 0.52, 0.28),
                 (-0.5, fy - 0.5, 1.5), (0.45, fy - 0.48, 1.5), (0.45, fy + 0.48, 1.5),
                 (-0.5, fy + 0.5, 1.5)], "stiefel", {"fy": fy})
        m.prisma((0.6, fy, 0.3), (1.25, fy, 0.3), 0.5, 0.45, "stiefel", n=8, info={"fy": fy})   # Kappe
        knie = np.array([0.14, 0.9 * sy, 4.9])
        m.prisma((0.0, fy, 1.25), knie, 0.68 * g, 0.76 * g, "hose", n=8, info={"unten": True})
        m.ellipsoid(knie, (0.8 * g, 0.78 * g, 0.7), "hose", n_lon=8, n_lat=4, info={"achse": (knie, hoch)})
        m.prisma(knie, (0.0, 0.78 * sy, 9.3), 0.8 * g, 0.98 * g, "hose", n=8, info={"seite": sy, "aussen": 1.62})
        aus = 0.8 * sy
        m.tasche(-0.45, aus + (0.72 if sy > 0 else -1.12), 5.9, 0.5, aus + (1.12 if sy > 0 else -0.72), 7.6, "hose")
    m.rumpf([(8.3, 0.0, 0.95, 1.6), (9.6, 0.0, 1.0, 1.68)], "hose", info={"achse": (np.zeros(3), hoch)})
    # --- Guertel mit Schnalle, Taschen, Messer
    m.rumpf([(9.45, 0.0, 1.06, 1.72), (10.05, 0.0, 1.08, 1.74)], "leder")
    m.kiste(1.0, -0.25, 9.5, 1.14, 0.25, 10.0, "metall")
    m.tasche(0.2, 1.55, 8.75, 0.95, 1.95, 9.95, "leder")
    m.tasche(-0.7, 1.4, 8.9, 0.05, 1.85, 9.95, "leder")
    m.kiste(0.15, -1.92, 7.9, 0.55, -1.7, 9.9, "leder")                     # Messerscheide
    m.kiste(0.25, -1.88, 9.9, 0.45, -1.74, 10.6, "metall")                  # Messergriff
    # --- Oberkoerper: offene Feldjacke ueber dem Shirt, Kragen
    m.rumpf([(9.0, -0.02, 1.02, 1.62), (13.2, 0.02, 1.18 + atem, 2.02), (14.45, -0.05, 1.02, 1.82),
             (14.95, -0.1, 0.7, 1.05)], "jacke", n=14)
    m.rumpf([(14.6, -0.1, 0.78, 1.12), (15.25, -0.2, 0.72, 1.02)], "aermel",
            info={"achse": (np.array([0, 0, 14.6]), hoch)})
    # --- Rucksack mit Taschen, Deckel und Isomatte
    m.klotz([(-1.08, -1.38, 9.8), (-2.95, -1.3, 9.8), (-2.95, 1.3, 9.8), (-1.08, 1.38, 9.8),
             (-1.08, -1.48, 15.6), (-3.1, -1.36, 15.6), (-3.1, 1.36, 15.6), (-1.08, 1.48, 15.6)], "rucksack")
    m.tasche(-3.42, -0.95, 10.3, -2.85, 0.95, 13.1, "rucksack")             # Aussentasche
    for sy in (-1, 1):
        m.tasche(-2.7, 1.25 * sy - 0.32, 10.0, -1.5, 1.25 * sy + 0.32, 12.6, "rucksack")   # Seitentaschen
    m.klotz([(-1.0, -1.2, 14.4), (-3.25, -1.15, 14.2), (-3.25, 1.15, 14.2), (-1.0, 1.2, 14.4),
             (-1.0, -1.2, 16.05), (-3.2, -1.15, 15.8), (-3.2, 1.15, 15.8), (-1.0, 1.2, 16.05)],
            "tasche", {"box": (-3.25, -1.0, -1.2, 1.2, 14.2, 16.05), "rampe": "rucksack"})       # Deckel
    mitte = np.array([-2.25, 0.0, 16.75])
    m.prisma(mitte - (0, 1.75, 0), mitte + (0, 1.75, 0), 0.8, 0.8, "isomatte", n=10,
             info={"halb": 1.75, "mitte": mitte})
    for sy in (-1, 1):
        m.prisma(mitte + (0, 1.15 * sy - 0.1, 0), mitte + (0, 1.15 * sy + 0.1, 0), 0.84, 0.84, "leder", n=10)
        # Schultertraeger: vorne herunter und ueber die Schulter, mit Schnalle
        m.klotz([(1.02, 1.12 * sy - 0.2, 10.8), (1.16, 1.12 * sy - 0.2, 10.8), (1.16, 1.12 * sy + 0.2, 10.8),
                 (1.02, 1.12 * sy + 0.2, 10.8), (0.78, 1.2 * sy - 0.22, 14.75), (1.0, 1.2 * sy - 0.22, 14.75),
                 (1.0, 1.2 * sy + 0.22, 14.75), (0.78, 1.2 * sy + 0.22, 14.75)], "gurt")
        m.kiste(-1.2, 1.2 * sy - 0.22, 14.45, 0.85, 1.2 * sy + 0.22, 14.98, "gurt")
        m.kiste(1.1, 1.12 * sy - 0.16, 12.0, 1.24, 1.12 * sy + 0.16, 12.3, "metall")
    # --- Kopf: Hals, Ohren, Nase, Haare, Vollbart (stilisiert groesser, vom Hals aus)
    kopf_ab = len(m.teile)
    m.prisma((0.05, 0, 14.4), (0.15, 0, 15.7), 0.5, 0.46, "haut", n=8)
    kc = np.array([0.2, 0.0, 16.65])
    m.ellipsoid(kc, (1.16, 1.02, 1.38), "haut", n_lon=12, n_lat=8, info={"kopf": kc})
    for sy in (-1, 1):
        m.ellipsoid(kc + (-0.05, 0.98 * sy, 0.0), (0.2, 0.14, 0.3), "haut", n_lon=6, n_lat=4)   # Ohren
    m.ellipsoid(kc + (-0.24, 0, 0.36), (1.1, 1.05, 1.14), "haar", n_lon=12, n_lat=8)
    m.ellipsoid(kc + (0.16, 0, -0.7), (0.98, 0.96, 0.8), "bart", n_lon=12, n_lat=8)
    m.prisma(kc + (1.05, 0, 0.12), kc + (1.25, 0, -0.08), 0.14, 0.12, "haut", n=6)      # Nase
    m.ellipsoid(kc + (1.08, 0, -0.18), (0.18, 0.42, 0.11), "bart", n_lon=8, n_lat=4)    # Schnurrbart
    m.vergroessere(kopf_ab, (0.1, 0.0, 14.9), SF["kopf"])
    # --- Gewehr (tief gehalten, quer vor dem Koerper), stilisiert groesser um die rechte Hand
    gewehr_ab = len(m.teile)
    kolben = np.array([-0.35, -1.6, 11.25])
    rd = np.array([1.0, 0.42, -0.34])
    rd /= np.linalg.norm(rd)
    lauf_ende = kolben + rd * 8.4
    quer = np.cross(rd, [0, 0, 1.0])
    quer /= np.linalg.norm(quer)
    ob = np.cross(quer, rd)

    def an(t, h=0.0):
        return kolben + rd * t + ob * h
    hz = {"achse": (kolben, rd)}
    m.klotz(_balken(an(0.0, -0.6), an(2.4, -0.18), an(0.0, 0.35), an(2.4, 0.25), quer, 0.3), "holz", hz)
    m.klotz(_balken(an(-0.15, -0.62), an(0.0, -0.62), an(-0.15, 0.37), an(0.0, 0.37), quer, 0.31), "sohle")
    m.klotz(_balken(an(2.4, -0.2), an(2.8, -0.2), an(2.4, 0.25), an(2.8, 0.25), quer, 0.26), "holz", hz)
    m.prisma(an(2.7, -0.2), an(2.5, -0.85), 0.2, 0.18, "holz", n=6, info=hz)
    m.klotz(_balken(an(2.8, -0.28), an(4.5, -0.28), an(2.8, 0.32), an(4.5, 0.32), quer, 0.26), "metall")
    m.prisma(an(3.0, -0.3), an(3.4, -0.55), 0.06, 0.06, "metall", n=4)     # Abzugsbuegel
    m.prisma(an(4.5, 0.08), lauf_ende, 0.17, 0.15, "metall", n=8)
    m.prisma(an(4.6, -0.22), an(7.8, -0.22), 0.11, 0.1, "metall", n=6)     # Roehrenmagazin
    m.klotz(_balken(an(4.8, -0.42), an(6.6, -0.36), an(4.8, 0.0), an(6.6, 0.0), quer, 0.26), "holz", hz)
    m.prisma(an(3.2, 0.48), an(4.3, 0.48), 0.19, 0.19, "metall", n=8)      # Zielfernrohr
    m.prisma(an(3.6, 0.3), an(3.7, 0.3), 0.12, 0.12, "metall", n=4)
    griff = an(2.65, -0.6)
    m.vergroessere(gewehr_ab, griff, SF["gewehr"])
    vorne = griff + (an(5.8, -0.4) - griff) * SF["gewehr"]
    # --- Arme: rechte Hand am Griff, linke am Vorderschaft
    for sy, ziel in ((-1, griff), (1, vorne)):
        schulter = np.array([0.05, 2.0 * sy, 14.1])
        ell, hand = ik(schulter, ziel, 3.0, 2.75, pol=(-0.4, 0.9 * sy, -1.0))
        dr = (hand - ell) / np.linalg.norm(hand - ell)
        m.ellipsoid(schulter + (0, -0.12 * sy, 0.05), (0.7 * g, 0.62 * g, 0.7 * g), "aermel", n_lon=8, n_lat=5,
                    info={"achse": (schulter, hoch)})
        m.prisma(schulter, ell, 0.62 * g, 0.54 * g, "aermel", n=8)
        m.ellipsoid(ell, (0.55 * g, 0.55 * g, 0.55 * g), "aermel", n_lon=8, n_lat=4, info={"achse": (ell, dr)})
        m.prisma(ell, hand - dr * 0.4, 0.54 * g, 0.47 * g, "aermel", n=8, info={"unten": True})
        m.prisma(hand - dr * 0.7, hand - dr * 0.25, 0.5 * g, 0.5 * g, "aermel", n=8, info={"rampe": "rucksack"})
        m.ellipsoid(hand + dr * 0.08, (0.42 * g, 0.36 * g, 0.38 * g), "haut", n_lon=8, n_lat=5)


# ---------------------------------------------------------------- Rendern

def _shader(maler, info, glatt, M_inv):
    """Shader fuer ein Teil: Modellraum-Punkt, weiche Normale, 6 Lichtstufen, Bemalung."""
    def f(P, Nrm, st, lok, seed):
        Pm = P @ M_inv.T
        if "_skala" in info:
            p0, k = info["_skala"]
            Pm = p0 + (Pm - p0) / k
        lam_flach = np.clip(Nrm @ iso.LICHT, 0, None)
        if glatt is not None:
            nw = glatt(Pm) @ M_inv                          # Normale: mit der inversen Transponierten
            nw /= np.maximum(np.linalg.norm(nw, axis=1, keepdims=True), 1e-9)
            lam = np.clip(nw @ iso.LICHT, 0, None)
        else:
            lam = lam_flach
        lam = np.where((lam_flach > 0.03) & (st <= 1), 0.0, lam)   # Schlagschatten aus dem Renderer
        v = (SF["grund"] + (1 - SF["grund"]) * lam) * 5.4
        sx, sy = iso.projiziere(P)
        chk = ((np.floor(sx) + np.floor(sy)) % 2).astype(int)
        stufe = np.clip(np.floor(v + (chk - 0.5) * SF["dither"]), 0, 5).astype(int)
        return MALER[maler](Pm, stufe, chk, info)
    return f


def bild(pose, grad, hoehe_px):
    m = Modell()
    held(m, pose)
    kz = hoehe_px / KOERPERHOEHE
    kh = kz / (0.894 * 2 * math.sqrt(2))
    a = math.radians(grad)
    c, s = math.cos(a), math.sin(a)
    M = np.diag([kh, kh, kz]) @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    M_inv = np.linalg.inv(M)
    h = iso.Haus("held", 8, 8, seed=7.0)
    h.ohne_schatten = True
    for k, (pts, fl, maler, info, glatt) in enumerate(m.teile):
        name = f"held_{k}"
        iso.SHADER[name] = _shader(maler, info, glatt, M_inv)
        h.add(iso.flaechen_koerper(list(pts @ M.T), fl, [name] * len(fl)))
    img, (ox, oy) = iso.rendere(h)
    if SF["aufraeumen"]:
        img = aufraeumen(img)
    # Runder Schatten unter den Fuessen, Figur darueber
    rx, ry = round(hoehe_px * 0.25), round(hoehe_px * 0.1)
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse((ox - rx, oy - ry, ox + rx, oy + ry), fill=iso.SCHATTEN)
    out.alpha_composite(img)
    box = out.getbbox()
    return out.crop(box), (ox - box[0], oy - box[1])


def aufraeumen(img):
    """Wie von Hand nachgepixelt: innere Umrisslinien in einer dunklen Version der Nachbarfarbe
    (nur die Silhouette bleibt dunkelbraun) und einzelne Stoerpixel entfernen."""
    a = np.array(img).astype(int)
    H, W = a.shape[:2]
    voll = a[..., 3] > 0
    um = voll & np.all(a[..., :3] == np.array(iso.UMRISS), axis=2)

    def nb(arr, dy, dx, fuell):
        out = np.full_like(arr, fuell)
        ys, yd = slice(max(dy, 0), H + min(dy, 0)), slice(max(-dy, 0), H + min(-dy, 0))
        xs, xd = slice(max(dx, 0), W + min(dx, 0)), slice(max(-dx, 0), W + min(-dx, 0))
        out[yd, xd] = arr[ys, xs]
        return out
    richt = ((0, 1), (0, -1), (1, 0), (-1, 0))
    nb_voll = [nb(voll, dy, dx, False) for dy, dx in richt]
    nb_um = [nb(um, dy, dx, False) for dy, dx in richt]
    nb_rgb = [nb(a[..., :3], dy, dx, 0) for dy, dx in richt]
    innen = um & np.all(nb_voll, axis=0)
    # dunkelste Nachbarfarbe, die selbst keine Linie ist
    hell = np.full((H, W), 1e9)
    wahl = np.zeros((H, W, 3), int)
    for v, u, c in zip(nb_voll, nb_um, nb_rgb):
        ok = v & ~u
        l = c.sum(axis=2)
        besser = ok & (l < hell)
        hell = np.where(besser, l, hell)
        wahl[besser] = c[besser]
    setz = innen & (hell < 1e9)
    a[setz, :3] = (wahl[setz] * 0.7).astype(int)
    # Stoerpixel: anders als alle 4 Nachbarn, aber mind. 3 Nachbarn gleich -> deren Farbe
    rgb = a[..., :3]
    luma = rgb.sum(axis=2)
    nb_rgb = [nb(rgb, dy, dx, -1) for dy, dx in richt]
    for i in range(4):
        gleich = sum(np.all(nb_rgb[i] == nb_rgb[j], axis=2) for j in range(4))
        einsam = voll & ~um & (luma > 120) & np.all([~np.all(rgb == n, axis=2) for n in nb_rgb], axis=0)
        sel = einsam & (gleich >= 3) & np.all(nb_voll, axis=0)
        rgb[sel] = nb_rgb[i][sel]
    a[..., :3] = rgb
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def sheet(posen, hoehe_px):
    """Rendert alle Richtungen x Posen in gleich grosse Bilder mit gemeinsamem Fusspunkt."""
    roh = [[bild(p, r * 45, hoehe_px) for p in posen] for r in range(8)]
    links = max(o[0] for zeile in roh for _i, o in zeile)
    oben = max(o[1] for zeile in roh for _i, o in zeile)
    rechts = max(i.width - o[0] for zeile in roh for i, o in zeile)
    unten = max(i.height - o[1] for zeile in roh for i, o in zeile)
    bw, bh = links + rechts, oben + unten
    out = Image.new("RGBA", (bw * len(posen), bh * 8), (0, 0, 0, 0))
    for r, zeile in enumerate(roh):
        for i, (img, (ox, oy)) in enumerate(zeile):
            out.alpha_composite(img, (i * bw + links - ox, r * bh + oben - oy))
    return out, (bw, bh), (links, oben)


def von_hand_einsetzen(img, groesse, anker, posen):
    """Ersetzt alle Richtungen durch die von Hand gepixelte Figur (tools/held_von_hand.py)."""
    bw, bh = groesse
    for r, richtung in enumerate(RICHTUNGEN):
        for i, p in enumerate(posen):
            feld = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            rx, ry = 12, 5
            ImageDraw.Draw(feld).ellipse((anker[0] - rx, anker[1] - ry, anker[0] + rx, anker[1] + ry),
                                         fill=iso.SCHATTEN)
            fig = held_von_hand.ruhe(richtung, p.get("atem", 0.0))
            feld.alpha_composite(fig, (anker[0] - 26, anker[1] - 51))
            img.paste(feld, (i * bw, r * bh))


def gehen_sheet(groesse, anker, n=8):
    """Gehen: 8 Zeilen (Richtungen) x n Bilder, von Hand gepixelt mit Bein-Geruest."""
    return hand_sheet(groesse, anker, lambda r, i: held_von_hand.gehen(r, i, n), n)


def hand_sheet(groesse, anker, bild_von, n, schatten_bis=None):
    """Sheet 8 Zeilen (Richtungen) x n Bilder aus einer Funktion (richtung, bild_nr) -> Bild.
    schatten_bis: nur Bilder davor bekommen den runden Fussschatten (die Leiche liegt selbst am Boden)."""
    bw, bh = groesse
    out = Image.new("RGBA", (bw * n, bh * 8), (0, 0, 0, 0))
    for r, richtung in enumerate(RICHTUNGEN):
        for i in range(n):
            feld = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
            if schatten_bis is None or i < schatten_bis:
                ImageDraw.Draw(feld).ellipse((anker[0] - 12, anker[1] - 5, anker[0] + 12, anker[1] + 5),
                                             fill=iso.SCHATTEN)
            fig = bild_von(richtung, i)
            feld.alpha_composite(fig, (anker[0] - 26, anker[1] - 51) if fig.size == (52, 57) else (0, 0))
            out.paste(feld, (i * bw, r * bh))
    return out


def vorschau(sheet_img, groesse):
    bw, bh = groesse
    gras, _ecke = iso.raster_flaeche(bw * 8 + 40, bh + 40)
    for r in range(8):
        gras.alpha_composite(sheet_img.crop((0, r * bh, bw, (r + 1) * bh)), (20 + r * bw, 20))
    return gras.resize((gras.width * 2, gras.height * 2), Image.NEAREST)


def main():
    global FEIN, PX
    ap = argparse.ArgumentParser()
    ap.add_argument("--groesse", type=int, default=48, help="Hoehe der Figur in Pixeln")
    ap.add_argument("--stil", default="stilisiert", choices=sorted(STILE_FIGUR))
    ap.add_argument("--ausgabe", default=OUT)
    args = ap.parse_args()
    SF.update(STILE_FIGUR[args.stil])
    FEIN = max(1.0, args.groesse / 40)
    PX = KOERPERHOEHE / args.groesse
    iso.setze_stil("rustikal")
    iso.STIL["ao"] = False
    iso.STIL["sprung"] = 0.3 * args.groesse / 32            # feine Umrisse auch zwischen anliegenden Teilen
    os.makedirs(args.ausgabe, exist_ok=True)
    posen = [{"atem": 0.5 - 0.5 * math.cos(2 * math.pi * i / 4)} for i in range(4)]
    img, groesse, anker = sheet(posen, args.groesse)
    von_hand = args.stil == "stilisiert" and args.groesse == 48
    animationen = {"ruhe": {"bilder": len(posen), "fps": 4, "schleife": True}}
    if von_hand:
        von_hand_einsetzen(img, groesse, anker, posen)
        geh = gehen_sheet(groesse, anker)
        geh.save(os.path.join(args.ausgabe, "gehen.png"))
        animationen["gehen"] = {"bilder": 8, "fps": 10, "schleife": True}
        hand_sheet(groesse, anker, held_von_hand.schiessen, 3).save(os.path.join(args.ausgabe, "schiessen.png"))
        animationen["schiessen"] = {"bilder": 3, "fps": 12, "schleife": False}
        tw, th = held_von_hand.TOD_BILD
        hand_sheet((tw, th), held_von_hand.TOD_ANKER, held_von_hand.tod, 6, schatten_bis=4).save(os.path.join(args.ausgabe, "tod.png"))
        animationen["tod"] = {"bilder": 6, "fps": 8, "schleife": False, "bild": [tw, th],
                              "anker": list(held_von_hand.TOD_ANKER)}
    img.save(os.path.join(args.ausgabe, "ruhe.png"))
    info = {"bild": list(groesse), "anker": list(anker), "richtungen": RICHTUNGEN, "hoehe_px": args.groesse,
            "animationen": animationen}
    with open(os.path.join(args.ausgabe, "held.json"), "w") as f:
        json.dump(info, f, indent=2)
    vorschau(img, groesse).save(os.path.join(args.ausgabe, "vorschau.png"))
    print("fertig:", groesse, anker)


if __name__ == "__main__":
    main()
