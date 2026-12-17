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
- boden.png           Bodenkacheln 64x32 nebeneinander (4x Gras, 2x Erde, 2x Wasser, 2x Asphalt) fuer ein Godot-TileSet
- boden_ufer.png      Gras-Wasser-Uferkacheln, gleich aufgebaut (1 = Ecke ist Wasser)
- boden_asphaltrand.png Gras-Asphalt-Kanten, gleich aufgebaut (1 = Ecke ist Asphalt)
- boden_uebergang.png Gras-Erde-Uebergaenge, alle 16 Eckkombinationen als 4x4-Raster
                      (Index = oben + 2*rechts + 4*unten + 8*links; 1 = Ecke ist Erde)
- vorschau.png        alles auf dem 64x32-Raster, mit Spielfigur und Zombies (2x vergroessert)
- begehbar/           begehbare Haeuser in Ebenen (innen, vorne, vorne_tief, dach); in haeuser.json
                      steht unter <name>_begehbar der Innenraum und die Tuer als Anteil des Grundstuecks
- spiel/              Spielobjekte: Wandstuecke, kaufbare Tueren (zu/offen), Barrikaden-Fenster mit
                      0..5 Brettern, Pickups (Funkteil, Munition, Sofort-Kill, Doppelte Punkte, Bombe)
                      und schatten_pickup.png; je in _x und _y (Wandrichtung), eine Kachel lang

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
    "licht": [(112, 62, 30), (170, 104, 40), (222, 152, 58), (246, 198, 96), (255, 232, 160)],
    "papier": [(104, 98, 86), (140, 132, 112), (184, 174, 148), (214, 206, 180), (236, 230, 206)],
    "fass_blau": [(22, 30, 48), (32, 46, 72), (46, 66, 100), (64, 90, 128), (90, 118, 150)],
    "brett": [(50, 33, 37), (92, 60, 44), (130, 88, 58), (164, 116, 76), (196, 150, 100)],
    "stoff_rot": [(60, 18, 18), (100, 28, 24), (145, 42, 32), (180, 64, 44), (210, 98, 70)],
    "leinen": [(86, 74, 64), (128, 112, 92), (170, 150, 120), (204, 184, 148), (228, 212, 176)],
    "nadeln": [(22, 30, 24), (32, 48, 34), (46, 66, 44), (66, 88, 56), (94, 114, 70)],
    "laub": [(34, 40, 22), (54, 62, 30), (80, 86, 40), (112, 112, 52), (146, 140, 70)],
    "laub_herbst": [(58, 26, 16), (98, 46, 22), (144, 74, 30), (186, 112, 44), (220, 156, 70)],
    "rinde": [(30, 20, 20), (52, 34, 28), (76, 52, 38), (102, 72, 50), (128, 96, 66)],
    "stroh": [(54, 40, 24), (88, 66, 36), (124, 96, 52), (156, 124, 70), (184, 152, 92)],
    "schilf": [(52, 56, 26), (82, 90, 36), (116, 120, 50), (150, 148, 66), (180, 172, 90)],
    "pilz": [(70, 20, 18), (118, 36, 26), (162, 58, 38), (198, 90, 58), (226, 150, 110)],
    "lack_schwarz": [(14, 14, 18), (24, 24, 30), (38, 38, 46), (58, 58, 66), (86, 86, 92)],
    "lack_oliv": [(30, 34, 22), (48, 54, 32), (70, 76, 44), (94, 98, 58), (120, 122, 76)],
    "blaulicht": [(20, 30, 80), (30, 60, 150), (60, 110, 220), (120, 170, 250), (190, 220, 255)],
    "lack_blau": [(20, 28, 44), (32, 46, 70), (48, 68, 98), (72, 94, 124), (104, 124, 148)],
    "lack_weiss": [(80, 78, 76), (124, 120, 114), (168, 162, 152), (204, 198, 186), (228, 224, 212)],
    "gruen_licht": [(30, 80, 40), (50, 140, 60), (90, 200, 90), (150, 234, 140), (210, 250, 200)],
    "container": [(24, 40, 34), (36, 62, 50), (52, 86, 68), (72, 110, 86), (98, 136, 108)],
    "laub_dunkel": [(20, 30, 20), (30, 46, 28), (44, 64, 36), (62, 86, 46), (86, 110, 58)],
    "beere": [(60, 10, 30), (110, 20, 50), (160, 40, 70), (200, 80, 100), (230, 140, 150)],
    "gras_trocken": [(84, 66, 34), (124, 100, 50), (162, 134, 68), (194, 166, 92), (220, 196, 124)],
    "farn": [(24, 48, 26), (36, 72, 34), (54, 100, 44), (78, 128, 58), (110, 156, 78)],
    "gelb_warn": [(110, 84, 20), (170, 130, 30), (214, 170, 44), (238, 204, 80), (250, 226, 130)],
    "gold": [(90, 60, 16), (150, 104, 28), (204, 152, 46), (236, 196, 90), (252, 230, 150)],
    "fass_rot": [(60, 16, 14), (104, 28, 22), (150, 44, 32), (186, 70, 46), (214, 106, 70)],
    "platine": [(18, 40, 26), (28, 64, 40), (40, 92, 56), (64, 124, 76), (104, 160, 104)],
    "heu": [(92, 70, 30), (140, 108, 46), (182, 146, 64), (214, 180, 90), (236, 210, 128)],
    "erde_haufen": [(46, 28, 22), (74, 46, 32), (104, 68, 46), (132, 90, 60), (156, 112, 76)],
    "plane": [(34, 38, 26), (54, 60, 38), (78, 84, 50), (102, 106, 64), (128, 130, 82)],
    "wasser": [(14, 22, 30), (22, 36, 48), (34, 54, 68), (60, 86, 98), (110, 140, 146)],
    "brett_neu": [(88, 60, 40), (138, 98, 62), (184, 140, 92), (214, 174, 122), (236, 206, 156)],
    "laub_birke": [(40, 52, 26), (66, 86, 34), (100, 120, 46), (140, 156, 62), (182, 190, 90)],
    "birke": [(60, 56, 56), (120, 116, 108), (176, 170, 156), (212, 206, 190), (236, 232, 218)],
    "plastik": [(14, 14, 18), (24, 24, 30), (38, 38, 46), (60, 60, 70), (96, 96, 104)],
    "gummi": [(16, 14, 16), (26, 22, 24), (38, 34, 36), (54, 48, 50), (72, 66, 66)],
    "lack_rot": [(52, 20, 16), (88, 32, 24), (124, 48, 32), (156, 70, 44), (186, 100, 64)],
    "sand": [(70, 58, 42), (104, 88, 62), (138, 118, 82), (166, 146, 104), (190, 172, 128)],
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

RUSTIKAL_RAMPEN = {
    # Warm und handgemacht: Fachwerk, warmes Holz, heller Putz, Schiefer, oranges Licht
    "holz": [(38, 17, 19), (72, 34, 26), (112, 66, 38), (152, 98, 58), (190, 134, 80)],
    "holz_grau": [(46, 30, 30), (78, 54, 42), (108, 78, 56), (138, 104, 74), (166, 132, 96)],
    "brett": [(46, 28, 26), (80, 48, 34), (114, 72, 46), (146, 98, 62), (176, 128, 84)],
    "putz": [(62, 48, 46), (98, 80, 72), (140, 118, 100), (176, 152, 124), (208, 184, 150)],
    "schindel": [(28, 20, 26), (44, 42, 50), (68, 68, 80), (98, 94, 102), (138, 126, 118)],
    "schindel_rot": [(42, 18, 18), (74, 34, 28), (110, 52, 36), (142, 76, 50), (172, 106, 70)],
    "stein": [(38, 30, 32), (68, 58, 58), (102, 90, 84), (138, 120, 104), (176, 154, 126)],
    "ziegel": [(50, 22, 16), (90, 46, 34), (130, 70, 44), (166, 98, 60), (200, 136, 88)],
    "moertel": [(60, 50, 50), (96, 84, 78), (132, 116, 100), (164, 146, 122), (194, 176, 146)],
    "scheune": [(48, 18, 16), (82, 32, 24), (118, 50, 34), (150, 72, 46), (180, 100, 64)],
    "rost": [(44, 22, 18), (76, 40, 28), (112, 62, 38), (146, 88, 52), (178, 120, 70)],
    "blech": [(30, 26, 30), (54, 50, 54), (84, 78, 80), (118, 108, 104), (160, 146, 130)],
    "glas": [(20, 22, 30), (34, 42, 52), (58, 72, 80), (94, 112, 112), (150, 166, 150)],
    "dunkel": [(23, 16, 17), (34, 22, 22), (48, 32, 32), (62, 42, 40), (78, 56, 50)],
    "rahmen": [(56, 40, 38), (92, 70, 58), (136, 110, 86), (176, 150, 116), (212, 190, 150)],
    "moos": [(35, 40, 26), (56, 62, 34), (84, 86, 44), (116, 110, 56), (150, 138, 72)],
    "gruen": [(34, 44, 34), (52, 66, 46), (74, 90, 58), (100, 116, 72), (132, 144, 90)],
    "licht": [(133, 52, 31), (192, 98, 40), (232, 152, 66), (248, 198, 108), (255, 234, 170)],
    "papier": [(96, 78, 62), (138, 116, 90), (182, 158, 122), (214, 192, 152), (236, 220, 182)],
    "fass_blau": [(26, 30, 38), (40, 50, 60), (58, 72, 80), (82, 98, 100), (112, 126, 120)],
    "verkohlt": [(20, 12, 12), (32, 22, 20), (48, 34, 30), (66, 48, 40), (88, 66, 52)],
    "leinen": [(70, 58, 50), (104, 88, 72), (140, 120, 96), (170, 150, 118), (196, 176, 140)],
    "stoff_rot": [(56, 18, 18), (92, 28, 24), (132, 42, 32), (164, 62, 42), (192, 92, 62)],
    "dachpappe": [(26, 20, 22), (40, 32, 34), (56, 46, 46), (72, 60, 58), (92, 78, 72)],
}
RUSTIKAL = dict(rampen=RUSTIKAL_RAMPEN, umriss_farbe=(38, 17, 19), schatten=(38, 17, 19, 115),
                gras=((86, 82, 48), (66, 66, 40), (120, 112, 62), (96, 92, 54)),
                erde=((117, 77, 54), (92, 58, 42), (150, 102, 66), (130, 86, 58)),
                wasser=((34, 70, 76), (24, 50, 58), (110, 150, 140), (40, 80, 86)),
                asphalt=((66, 60, 60), (44, 40, 42), (104, 96, 88), (74, 68, 66)),
                kantenlicht=True, ao=True, schindel_gross=True)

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
    "rustikal": dict(name="I  Rustikal / warm", **RUSTIKAL),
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


class Kugel:
    """Kugel (fuer Blattbueschel). Hat keine Ebenen; Schnitt und Normale werden direkt gerechnet."""

    def __init__(self, c, r, mat, wirft_schatten=True):
        self.c = np.array(c, float)
        self.r = float(r)
        self.mat = mat
        self.wirft_schatten = wirft_schatten
        self.ebenen = []
        self._ecken()

    def _ecken(self):
        r = self.r
        self.ecken = np.array([self.c + np.array([dx, dy, dz]) * r
                               for dx in (-1, 1) for dy in (-1, 1) for dz in (-1, 1)])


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
        self.akt_ebene = "alle"   # begehbare Haeuser: in welche Bild-Ebene neue Teile kommen

    def ebene(self, name):
        """Ab jetzt hinzugefuegte Teile gehoeren zu dieser Ebene (innen / vorne / vorne_tief / dach)."""
        self.akt_ebene = name

    def add(self, k):
        k.ebene = self.akt_ebene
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
    if isinstance(koerper, Kugel):
        oc = O - koerper.c
        a = Dv @ Dv
        b = oc @ Dv
        cc = (oc * oc).sum(axis=1) - koerper.r ** 2
        disc = b * b - a * cc
        w = np.sqrt(np.maximum(disc, 0))
        tn = np.where(disc > 0, (-b - w) / a, np.inf)
        tf = np.where(disc > 0, (-b + w) / a, -np.inf)
        return tn, tf, np.full(n_str, -2)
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
        if isinstance(k, Kugel):
            k.c, k.r = k.c * f, k.r * f
            k._ecken()
            continue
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
        if isinstance(k, Kugel):
            # nur die Pixel im Bildausschnitt der Kugel pruefen (schneller bei hunderten Blattbuescheln)
            ksx, ksy = projiziere(k.ecken)
            c0, c1 = max(0, int(ksx.min() - x0) - 1), min(W, int(ksx.max() - x0) + 2)
            r0, r1 = max(0, int(ksy.min() - y0) - 1), min(H, int(ksy.max() - y0) + 2)
            if c0 >= c1 or r0 >= r1:
                continue
            idx = (np.arange(r0, r1)[:, None] * W + np.arange(c0, c1)[None, :]).ravel()
            tn, tf, _ = schneide(k, O[idx], DIR)
            hit = (tn <= tf) & (tn > 0) & (tn < tief[idx])
            sel = idx[hit]
            tief[sel] = tn[hit]
            kid[sel] = i
            fid[sel] = -2
            continue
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
        if isinstance(k, Kugel):
            sel = kid == i
            Nrm[sel] = (P[sel] - k.c) / k.r
            mat[sel] = k.mat
            continue
        for j, (n, _d, m) in enumerate(k.ebenen):
            sel = (kid == i) & (fid == j)
            Nrm[sel] = n
            mat[sel] = m

    # Bodenpunkte (z=0) fuer Schlagschatten auf dem Gras
    tb = O[:, 2] / 2.0
    Pb = O + DIR[None, :] * tb[:, None]
    ziel = np.where(getroffen[:, None], P + Nrm * 0.05, Pb + np.array([0, 0, 0.05]))

    im_schatten = np.zeros(N, bool)
    relevant = getroffen | (np.abs(Pb[:, 0]) < 1e5)
    for k in haus.koerper:
        if not k.wirft_schatten:
            continue
        if isinstance(k, Kugel):
            # Abstand jedes Zielpunkts zur Lichtlinie durch die Kugelmitte: nur nahe Punkte rechnen
            v = ziel - k.c
            quer = v - np.outer(v @ LICHT, LICHT)
            nah = np.where(((quer * quer).sum(axis=1) < k.r ** 2) & ((v @ LICHT) < k.r))[0]
            if len(nah):
                tn, tf, _ = schneide(k, ziel[nah], LICHT)
                im_schatten[nah] |= (tn <= tf) & (tf > 0.05)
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
    if STIL.get("ao"):
        # Kontaktschatten: Waende werden zum Boden hin dunkler (wirkt gemalt statt gerendert)
        wand = np.abs(Nrm[:, 2]) < 0.5
        lam = np.where(wand & (P[:, 2] < 7), lam * 0.45, lam)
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
    if not getattr(haus, "ohne_schatten", False):
        farbe[bs] = SCHATTEN

    bild = farbe.reshape(H, W, 4)
    g = getroffen.reshape(H, W)
    tief2 = tief.reshape(H, W)
    teil = (kid * 16 + fid).reshape(H, W)
    nrm2 = Nrm.reshape(H, W, 3)

    # Umrisse: Silhouette und Tiefenspruenge (auf der weiter hinten liegenden Seite)
    umriss = np.zeros((H, W), bool)
    laub = np.isin(mat, list(LAUB)).reshape(H, W)
    laub_innen = np.zeros((H, W), bool)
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
        sprung = np.nan_to_num(tief2 - nb_t, nan=0.0, posinf=0.0, neginf=0.0) > STIL.get("sprung", 2.2)
        innen = g & nb_g & (nb_teil != teil) & sprung
        laub_innen |= innen & laub                   # zwischen Blattbuescheln: nur abdunkeln, keine Linie
        umriss |= innen & ~laub
        if STIL.get("innen"):
            knick = (nrm2 * nb_n).sum(axis=2) < 0.9
            umriss |= g & nb_g & knick & (dy + dx > 0)
    if STIL.get("kantenlicht"):
        # Helle Oberkante: Pixel direkt unter einer Silhouette oder einem Tiefensprung werden aufgehellt
        oben_g = np.zeros_like(g)
        oben_g[1:] = g[:-1]
        oben_t = np.full_like(tief2, np.inf)
        oben_t[1:] = tief2[:-1]
        oben_teil = np.full_like(teil, -2)
        oben_teil[1:] = teil[:-1]
        kante = g & ~umriss & (~oben_g | ((oben_teil != teil) & (np.nan_to_num(oben_t - tief2, posinf=9) > STIL.get("sprung", 2.2))))
        unter = np.zeros_like(kante)
        unter[1:] = kante[:-1]
        hell = kante & ~unter
        bild[hell, :3] = np.clip(bild[hell, :3].astype(int) * 125 // 100 + 8, 0, 255).astype(np.uint8)
    bild[laub_innen & ~umriss, :3] = (bild[laub_innen & ~umriss, :3].astype(int) * 70 // 100).astype(np.uint8)
    # Blattwerk bekommt als Umriss den dunkelsten Ton seiner eigenen Farbe statt Schwarz
    laub_rand = umriss & laub
    mat2 = mat.reshape(H, W)
    for m in LAUB:
        sel = laub_rand & (mat2 == m)
        if sel.any():
            bild[sel, :3] = RAMPEN[m][0]
    umriss &= ~laub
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

LAUB = {"laub", "laub_herbst", "nadeln", "laub_birke", "laub_dunkel"}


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
        if STIL.get("schindel_gross"):
            # Grosse, handgemalte Schieferplatten: dunkle Unterkante, helle Oberkante, jede Platte etwas anders
            reihe = np.floor(v / 4)
            platte = np.floor((u + reihe * 3.5) / 7)
            h = _h(reihe, platte, seed)
            idx = st + np.where(h > 0.75, 1, np.where(h < 0.2, -1, 0))
            idx -= (_modo(v, 4) < 1).astype(int) * 2
            idx += (_modo(v, 4) >= 3).astype(int)
            idx -= (_modo(u + reihe * 3.5, 7) < 1).astype(int)
            farbe = _rampe(rampe, idx)
            moos = _r(u / 9, v / 6, seed=seed) > 0.8
            farbe[moos] = _rampe("moos", idx[moos])
            return farbe
        reihe = np.floor(v / 3)
        idx = st.copy()
        idx -= (_modo(v, 3) < 1).astype(int)
        idx -= (_modo(u + reihe * 2.5, 6) < 1).astype(int)
        h = _h(reihe, np.floor((u + reihe * 2.5) / 6), seed)
        idx += (h > 0.88).astype(int)
        farbe = _rampe(rampe, idx)
        moos = _r(u / 8, v / 5, seed=seed) > 0.74
        farbe[moos] = _rampe("moos", idx[moos])
        loch = (h < 0.006)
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


def sh_licht(P, Nrm, st, lok, seed):
    """Leuchtet selbst: unabhaengig vom Licht hell, oben am hellsten."""
    oben = np.abs(Nrm[:, 2]) > 0.9
    return _rampe("licht", np.where(oben, 4, 3))


def sh_fenster_licht(P, Nrm, st, lok, seed):
    """Beleuchtetes Fenster: warmes Licht, unten heller, Fensterkreuz im Rahmenton."""
    lu, lv, b, h = lok.T
    idx = np.where(lv < h * 0.45, 3, 2)
    idx = idx + (_modo(lu + lv, 11) < 2).astype(int)
    farbe = _rampe("licht", idx)
    sprosse = (np.abs(lu - b / 2) < 0.6) | (np.abs(lv - h / 2) < 0.5)
    farbe[sprosse] = _rampe("holz", np.ones(sprosse.sum(), int))
    return farbe


def sh_zettel(P, Nrm, st, lok, seed):
    """Anschlagbrett: Holzgrund mit Zetteln (Textzeilen, rote Pinnnadel), in einem lockeren Raster."""
    lu, lv, b, h = lok.T
    farbe = _rampe("holz_grau", st - 1 - (_modo(lv, 4) < 1).astype(int))
    cw, ch = 6.5, 7.5
    cx, cy = np.floor(lu / cw), np.floor(lv / ch)
    hz = _hash(cx, cy, 3.3)
    ox = (_hash(cx, cy, 7.1) - 0.5) * 1.2
    mu, mv = _modo(lu + ox, cw), _modo(lv, ch)
    zettel = (hz > 0.12) & (mu > 0.9) & (mu < cw - 0.9) & (mv > 0.8) & (mv < ch - 0.5)
    gelb = hz > 0.82
    idx = st + 1 - ((_modo(mv, 2) < 0.6) & (mv < ch - 2.2) & (mu > 1.8) & (mu < cw - 1.8)).astype(int)
    farbe[zettel] = _rampe("papier", idx[zettel])
    gz = zettel & gelb
    farbe[gz] = _rampe("licht", np.clip(idx[gz] - 2, 0, 2))
    nadel = zettel & (np.abs(mu - cw / 2) < 0.7) & (mv > ch - 1.9)
    farbe[nadel] = _rampe("blut", np.full(nadel.sum(), 3))
    return farbe


def sh_schild(P, Nrm, st, lok, seed):
    """Ladenschild ohne Schrift: dunkles Brett, links ein Gewehr-Umriss, rechts ein rotes Kreuz."""
    lu, lv, b, h = lok.T
    farbe = _rampe("holz", st - 2 + (_modo(lv, 3) < 1).astype(int) * 0)
    gewehr = ((lv > h * 0.42) & (lv < h * 0.62) & (lu > b * 0.08) & (lu < b * 0.5)) | \
             ((lv > h * 0.2) & (lv < h * 0.5) & (lu > b * 0.1) & (lu < b * 0.2))
    farbe[gewehr] = _rampe("papier", np.full(gewehr.sum(), 3))
    mx, my = b * 0.75, h * 0.5
    kreuz = ((np.abs(lu - mx) < b * 0.035) & (np.abs(lv - my) < h * 0.32)) | \
            ((np.abs(lu - mx) < b * 0.1) & (np.abs(lv - my) < h * 0.11))
    farbe[kreuz] = _rampe("blut", np.full(kreuz.sum(), 4))
    return farbe


def sh_verputz(P, Nrm, st, lok, seed):
    """Heller Kalkputz: wolkige Toene, ein paar Risse, unten Spritzdreck, stellenweise Steine sichtbar."""
    u, v = _uv(P, Nrm)
    n = rauschen(u / 6, v / 5, seed=seed)
    idx = st + np.where(n > 0.66, 1, np.where(n < 0.3, -1, 0))
    farbe = _rampe("putz", idx)
    riss = (np.abs(_modo(u * 0.7 + v * 1.3, 23) - 11) < 0.5) & (rauschen(u / 3, v / 3, seed=seed + 4) > 0.62)
    farbe[riss] = _rampe("putz", st[riss] - 2)
    reihe = np.floor(v / 4)
    stein = rauschen(u / 7, v / 6, seed=seed + 9) > 0.86
    fuge = stein & ((_modo(v, 4) < 1) | (_modo(u + _modo(reihe, 2) * 3.5, 7) < 1))
    farbe[stein] = _rampe("stein", st[stein])
    farbe[fuge] = _rampe("stein", st[fuge] - 2)
    dreck = (P[:, 2] < 12) & (rauschen(u / 3, v / 2, seed=seed + 2) > 0.55 + P[:, 2] / 40)
    farbe[dreck] = _rampe("putz", st[dreck] - 1)
    return farbe


def sh_banner(P, Nrm, st, lok, seed):
    """Rotes Banner mit hellem Wappen (Rautenkreuz) und dunklen Fransen."""
    lu, lv, b, h = lok.T
    falte = (_modo(lu, 4) < 1).astype(int)
    farbe = _rampe("stoff_rot", st + 1 - falte)
    cx, cy = b / 2, h * 0.58
    d = np.abs(lu - cx) / b + np.abs(lv - cy) / h
    kreuz = ((np.abs(lu - cx) < b * 0.07) & (np.abs(lv - cy) < h * 0.3)) | \
            ((np.abs(lv - cy) < h * 0.05) & (np.abs(lu - cx) < b * 0.3))
    raute = (d < 0.28) & (d > 0.2)
    farbe[kreuz | raute] = _rampe("leinen", np.full((kreuz | raute).sum(), 4))
    franse = (lv < 1.3) & (_modo(lu, 2) < 1)
    farbe[franse] = _rampe("stoff_rot", np.ones(franse.sum(), int))
    return farbe


def sh_markise(P, Nrm, st, lok, seed):
    """Gestreifte Stoffplane (rot / leinen), Streifen quer zum Gefaelle."""
    u, v = _uv(P, Nrm)
    streifen = _modo(u, 10) < 5
    farbe = _rampe("leinen", st)
    farbe[streifen] = _rampe("stoff_rot", st[streifen] + 1)
    flick = rauschen(u / 5, v / 4, seed=seed + 1) > 0.72
    farbe[flick] = (farbe[flick].astype(int) * 82 // 100).astype(np.uint8)
    return farbe


def sh_flamme(P, Nrm, st, lok, seed):
    """Feuer: unten hell und gelb, oben orange und dunkler, flackernd."""
    z = P[:, 2]
    n = _hash(np.floor(P[:, 0]), np.floor(P[:, 1]), np.floor(z / 2))
    idx = np.where(z < 5, 4, np.where(z < 9, 3, 2)) - (n > 0.7).astype(int)
    return _rampe("licht", idx)


def sh_laub(rampe):
    """Blattwerk: 3D-Rauschen fuer Blattbueschel, ein paar helle Tupfer, unten dunkler."""
    def f(P, Nrm, st, lok, seed):
        n = rauschen(P[:, 0] / 4.5 + P[:, 2] / 9, P[:, 1] / 4.5, P[:, 2] / 4.5, seed=seed)
        idx = st + np.where(n > 0.62, 1, np.where(n < 0.36, -1, 0))
        tupf = _hash(np.floor(P[:, 0] / 1.5), np.floor(P[:, 1] / 1.5), np.floor(P[:, 2] / 1.5)) > 0.9
        idx = idx + tupf.astype(int)
        idx -= (Nrm[:, 2] < -0.2).astype(int)
        return _rampe(rampe, idx)
    return f


def sh_blatt(rampe):
    """Blattwerk aus Kugeln: Licht macht die runden Bueschel, dazu feine Tupfer und grobe Farbinseln."""
    def f(P, Nrm, st, lok, seed):
        n = rauschen(P[:, 0] / 6, P[:, 1] / 6, P[:, 2] / 6, seed=seed)
        fein = _hash(np.floor(P[:, 0] * 0.9), np.floor(P[:, 1] * 0.9), np.floor(P[:, 2] * 0.9))
        idx = st + (n > 0.66).astype(int) - (n < 0.3).astype(int)
        idx += (fein > 0.8).astype(int) - (fein < 0.16).astype(int)
        idx -= (Nrm[:, 2] < -0.35).astype(int)
        return _rampe(rampe, idx)
    return f


def sh_birke(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    farbe = _rampe("birke", st)
    fleck = _hash(np.floor(v / 2.2), np.floor(u / 1.6), seed) > 0.78
    farbe[fleck] = _rampe("dunkel", np.ones(fleck.sum(), int))
    return farbe


def sh_rinde(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    idx = st - (_modo(u + _hash(np.floor(v / 5), seed) * 2, 2.5) < 0.9).astype(int)
    oben = Nrm[:, 2] > 0.9
    farbe = _rampe("rinde", idx)
    farbe[oben] = _rampe("brett", st[oben] - (_modo(np.hypot(P[oben, 0], P[oben, 1]), 2) < 0.8).astype(int))
    return farbe


def sh_plastik(P, Nrm, st, lok, seed):
    """Muellsack: fast schwarz, glaenzende Lichtkanten."""
    idx = st - 1
    glanz = (st >= 3) & (_hash(np.floor(P[:, 0]), np.floor(P[:, 1]), np.floor(P[:, 2])) > 0.55)
    return _rampe("plastik", idx + glanz.astype(int) * 2)


def sh_gummi(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    return _rampe("gummi", st - (_modo(u + v, 2) < 0.7).astype(int))


def sh_lack(P, Nrm, st, lok, seed, rampe="lack_rot", rost_ab=0.58):
    """Alter Autolack mit Rostflecken und Dellen."""
    u, v = _uv(P, Nrm)
    farbe = _rampe(rampe, st - (rauschen(u / 3, v / 3, seed=seed) > 0.7).astype(int))
    rost = rauschen(u / 2.5, v / 2.5, seed=seed + 5) > rost_ab
    farbe[rost] = _rampe("rost", st[rost])
    return farbe


def sh_sandsack(P, Nrm, st, lok, seed):
    u, v = _uv(P, Nrm)
    return _rampe("sand", st - (_modo(u, 7) < 1).astype(int) - (_modo(v, 4) < 0.8).astype(int))


def sh_halm(P, Nrm, st, lok, seed):
    return _rampe("laub", np.minimum(st, 3) + (P[:, 2] > 4).astype(int) - 1)


def sh_laden_innen(P, Nrm, st, lok, seed):
    """Blick durch die Verkaufsluke: dunkler Raum, Regalbretter, bunte Waren."""
    lu, lv, b, h = lok.T
    farbe = _rampe("dunkel", np.where(lv > h * 0.5, 2, 1))
    brett = _modo(lv, 6.5) < 1
    farbe[brett] = _rampe("brett", np.ones(brett.sum(), int))
    zelle = np.floor(lu / 3), np.floor(lv / 6.5)
    hz = _hash(zelle[0], zelle[1], 4.4)
    ware = ~brett & (_modo(lv, 6.5) < 4.5) & (_modo(lu, 3) > 0.6) & (hz > 0.35)
    for i, (rampe, a, b2) in enumerate((("blut", 0.35, 0.55), ("moos", 0.55, 0.72), ("leinen", 0.72, 0.86),
                                         ("fass_blau", 0.86, 1.01))):
        m = ware & (hz >= a) & (hz < b2)
        farbe[m] = _rampe(rampe, np.full(m.sum(), 2))
    return farbe


def sh_heu(P, Nrm, st, lok, seed):
    """Heuballen: viele helle/dunkle Halmstriche, zwei dunkle Schnuere."""
    u, v = _uv(P, Nrm)
    h = _hash(np.floor(u / 0.8), np.floor(v / 2.5), seed)
    idx = st + (h > 0.7).astype(int) - (h < 0.25).astype(int)
    farbe = _rampe("heu", idx)
    schnur = (np.abs(_modo(u, 9) - 2.5) < 0.5) & (np.abs(Nrm[:, 2]) < 0.9)
    farbe[schnur] = _rampe("erde_haufen", st[schnur] - 1)
    return farbe


def sh_wasser(P, Nrm, st, lok, seed):
    h = _hash(np.floor(P[:, 0]), np.floor(P[:, 1]), seed)
    return _rampe("wasser", 1 + (h > 0.85).astype(int) * 2)


def sh_beet(P, Nrm, st, lok, seed):
    """Beeterde mit Furchen."""
    u, v = _uv(P, Nrm)
    return _rampe("erde_haufen", st - 1 - (_modo(P[:, 1], 4) < 1.3).astype(int))


def sh_kreuz(P, Nrm, st, lok, seed):
    """Rotes Kreuz auf hellem Grund (Sanitaetszelt)."""
    lu, lv, b, h = lok.T
    farbe = _rampe("leinen", st + 1)
    kreuz = ((np.abs(lu - b / 2) < b * 0.13) & (np.abs(lv - h / 2) < h * 0.42)) | \
            ((np.abs(lv - h / 2) < h * 0.13) & (np.abs(lu - b / 2) < b * 0.42))
    farbe[kreuz] = _rampe("blut", np.full(kreuz.sum(), 3))
    return farbe


def sh_plane(rampe):
    def f(P, Nrm, st, lok, seed):
        u, v = _uv(P, Nrm)
        idx = st - (_modo(u + v * 0.6, 7) < 1.2).astype(int)
        flick = rauschen(u / 5, v / 5, seed=seed + 2) > 0.75
        idx -= flick.astype(int)
        return _rampe(rampe, idx)
    return f


def sh_fels(P, Nrm, st, lok, seed):
    """Fels ohne Fugen: grosse helle/dunkle Flaechen, feine Risse, Moos auf nach oben zeigenden Flaechen."""
    n = rauschen(P[:, 0] / 5, P[:, 1] / 5, P[:, 2] / 4, seed=seed)
    f = rauschen(P[:, 0] / 1.6, P[:, 1] / 1.6, P[:, 2] / 1.2, seed=seed + 4)
    idx = st + (n > 0.62).astype(int) - (n < 0.32).astype(int) - (np.abs(f - 0.5) < 0.04).astype(int) * 2
    farbe = _rampe("stein", idx)
    moos = (Nrm[:, 2] > 0.55) & (rauschen(P[:, 0] / 3, P[:, 1] / 3, seed=seed + 8) > 0.45)
    farbe[moos] = _rampe("moos", idx[moos])
    return farbe


def sh_feldstein(P, Nrm, st, lok, seed):
    """Trockenmauer: unregelmaessige Steine ohne Moertel, dunkle Fugen."""
    u, v = _uv(P, Nrm)
    reihe = np.floor(v / 2.6)
    off = _hash(reihe, seed) * 4
    b = 2.6 + _hash(reihe, np.floor((u + off) / 3.2), seed) * 1.2
    fuge = (_modo(v, 2.6) < 0.7) | (_modo(u + off, 3.2) < 0.7)
    h = _hash(reihe, np.floor((u + off) / 3.2), seed + 1)
    idx = st + (h > 0.7).astype(int) - (h < 0.25).astype(int) - fuge.astype(int) * 2
    farbe = _rampe("stein", idx)
    moos = ~fuge & (rauschen(u / 4, v / 3, seed=seed + 5) > 0.68)
    farbe[moos] = _rampe("moos", idx[moos])
    return farbe


def sh_stroh(P, Nrm, st, lok, seed):
    """Strohdach: dichte Halmstriche in Gefaellerichtung, Lagen mit dunklen Kanten, etwas Moos."""
    u, v = _uv(P, Nrm)
    reihe = np.floor(v / 3.5)
    strich = _hash(np.floor(u / 0.9), reihe, seed)
    idx = st + (strich > 0.72).astype(int) - (strich < 0.22).astype(int)
    idx -= (_modo(v, 3.5) < 0.9).astype(int)
    farbe = _rampe("stroh", idx)
    moos = rauschen(u / 7, v / 5, seed=seed + 3) > 0.74
    farbe[moos] = _rampe("moos", idx[moos])
    return farbe


def sh_warnstreifen(P, Nrm, st, lok, seed):
    """Gelb-schwarze Warnstreifen (schraeg)."""
    u, v = _uv(P, Nrm)
    streifen = _modo(u + v, 3) < 1.5
    farbe = _rampe("gelb_warn", st)
    farbe[streifen] = _rampe("dunkel", np.full(streifen.sum(), 1))
    return farbe


def sh_tuerbretter(P, Nrm, st, lok, seed):
    """Tuerblatt aus senkrechten Brettern."""
    u, v = _uv(P, Nrm)
    idx = st - (_modo(u, 2.2) < 0.6).astype(int)
    h = _hash(np.floor(u / 2.2), seed)
    idx += (h > 0.7).astype(int) - (h < 0.2).astype(int)
    return _rampe("brett", idx)


_FRAGE = ["01110", "10001", "00001", "00110", "00100", "00000", "00100"]


def sh_fragezeichen(P, Nrm, st, lok, seed):
    """Mystery-Box: dunkles Holz mit leuchtendem Fragezeichen (5x7-Raster ueber die Flaeche)."""
    lu, lv, b, h = lok.T
    lu = np.where(Nrm[:, 0] > 0.5, b - lu, lu)        # auf der rechten Seite laeuft u nach links -> spiegeln
    farbe = _rampe("holz", np.clip(st - 1, 0, 4))
    gx = np.floor(lu / np.maximum(b, 1e-6) * 5).astype(int).clip(0, 4)
    gy = (6 - np.floor(lv / np.maximum(h, 1e-6) * 7).astype(int)).clip(0, 6)
    an = np.array([[_FRAGE[y][x] == "1" for x in range(5)] for y in range(7)])
    glyph = an[gy, gx]
    farbe[glyph] = _rampe("licht", np.full(glyph.sum(), 4))
    return farbe


def sh_kreide(P, Nrm, st, lok, seed):
    """Wandkauf: Bretter mit Kreide-Umriss einer Waffe und Preisstrichen."""
    lu, lv, b, h = lok.T
    u, v = _uv(P, Nrm)
    farbe = _rampe("brett", st - (_modo(v, 3) < 0.8).astype(int))
    rahmen = (lu < 0.7) | (lu > b - 0.7) | (lv < 0.7) | (lv > h - 0.7)
    farbe[rahmen] = _rampe("leinen", np.full(rahmen.sum(), 4))
    preis = (lv < h * 0.22) & (lv > h * 0.1) & (_modo(lu, 1.6) < 0.8) & (lu > b * 0.55) & (lu < b * 0.9)
    farbe[preis] = _rampe("leinen", np.full(preis.sum(), 4))
    return farbe


def sh_autoglas(P, Nrm, st, lok, seed):
    """Autoscheibe: dunkel spiegelnd, schraege helle Reflexstreifen."""
    idx = np.clip(st - 1, 0, 2)
    glanz = _modo(P[:, 0] + P[:, 2] * 1.3 + P[:, 1] * 0.3, 9) < 1.6
    return _rampe("glas", idx + glanz.astype(int) * 2)


def sh_reifen(P, Nrm, st, lok, seed):
    """Reifen: dunkles Gummi mit Profil auf der Lauffläche."""
    seite = np.abs(Nrm[:, 1]) > 0.8
    profil = _modo(P[:, 0] * 2 + P[:, 2] * 2, 2) < 0.8
    idx = st - 1 - (profil & ~seite).astype(int)
    return _rampe("gummi", idx)


def sh_fass(rampe):
    def f(P, Nrm, st, lok, seed):
        u, v = _uv(P, Nrm)
        oben = np.abs(Nrm[:, 2]) > 0.9
        idx = st - (_modo(u, 3) < 1).astype(int)
        farbe = _rampe(rampe, idx)
        band = (_modo(P[:, 2] + 2, 9) < 1.4) & ~oben
        farbe[band] = _rampe("blech", st[band] - 1)
        farbe[oben] = _rampe(rampe, st[oben] - 1)
        return farbe
    return f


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
    "licht": sh_licht,
    "fenster_licht": sh_fenster_licht,
    "zettel": sh_zettel,
    "nadeln": sh_blatt("nadeln"),
    "laub": sh_blatt("laub"),
    "laub_herbst": sh_blatt("laub_herbst"),
    "laub_birke": sh_blatt("laub_birke"),
    "birke": sh_birke,
    "rinde": sh_rinde,
    "plastik": sh_plastik,
    "gummi": sh_gummi,
    "loch": sh_einfach("dunkel", -3),
    "lack": sh_lack,
    "lack_s": lambda P, N, st, lok, seed: sh_lack(P, N, st, lok, seed, "lack_schwarz", 0.85),
    "lack_o": lambda P, N, st, lok, seed: sh_lack(P, N, st, lok, seed, "lack_oliv", 0.8),
    "autoglas": sh_autoglas,
    "reifen": sh_reifen,
    "blaulicht": sh_einfach("blaulicht", 1),
    "lack_b": lambda P, N, st, lok, seed: sh_lack(P, N, st, lok, seed, "lack_blau"),
    "lack_w": lambda P, N, st, lok, seed: sh_lack(P, N, st, lok, seed, "lack_weiss", 0.82),
    "sandsack": sh_sandsack,
    "halm": sh_halm,
    "laden_innen": sh_laden_innen,
    "bretter_senk": sh_senkrecht("brett"),
    "gelb": sh_einfach("licht", -1),
    "fass_rost": sh_fass("rost"),
    "verputz": sh_verputz,
    "banner": sh_banner,
    "markise": sh_markise,
    "flamme": sh_flamme,
    "brett": sh_bretter("brett"),
    "brett_neu": sh_bretter("brett_neu"),
    "heu": sh_heu,
    "laub_dunkel": sh_blatt("laub_dunkel"),
    "beere": sh_einfach("beere", 1),
    "gras_trocken": sh_einfach("gras_trocken"),
    "farn": sh_einfach("farn"),
    "lack_blau": sh_einfach("lack_blau"),
    "lack_weiss": sh_einfach("lack_weiss"),
    "gruen_licht": sh_einfach("gruen_licht", 2),
    "container": sh_plane("container"),
    "fragezeichen": sh_fragezeichen,
    "kreide": sh_kreide,
    "gold": sh_einfach("gold"),
    "fass_rot_band": sh_fass("fass_rot"),
    "platine": sh_einfach("platine"),
    "warnstreifen": sh_warnstreifen,
    "tuerbretter": sh_tuerbretter,
    "stroh": sh_stroh,
    "fels": sh_fels,
    "feldstein": sh_feldstein,
    "moos": sh_plane("moos"),
    "schilf": sh_einfach("schilf"),
    "pilz": sh_einfach("pilz"),
    "wasser": sh_wasser,
    "beet": sh_beet,
    "kreuz_rot": sh_kreuz,
    "plane": sh_plane("plane"),
    "zeltstoff": sh_plane("leinen"),
    "erde_haufen": sh_einfach("erde_haufen"),
    "stoff_rot": sh_einfach("stoff_rot"),
    "leinen": sh_einfach("leinen"),
    "schild": sh_schild,
    "fass": sh_fass("holz_grau"),
    "fass_blau": sh_fass("fass_blau"),
    "waffe": sh_einfach("dunkel", 2),
    "rot": sh_einfach("blut"),
    "munition": sh_einfach("moos"),
    "papier": sh_einfach("papier"),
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


# ---------------------------------------------------------------- Die Basis (Hub)

def huelle(punkte, mat, wirft_schatten=True):
    """Konvexe Huelle beliebiger Punkte als Koerper (fuer Baumkronen, Steine, Muellsaecke ...)."""
    P = np.array(punkte, float)
    n = len(P)
    ebenen, gesehen = [], set()
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                nv = np.cross(P[j] - P[i], P[k] - P[i])
                ln = np.linalg.norm(nv)
                if ln < 1e-9:
                    continue
                nv /= ln
                d = nv @ P[i]
                w = P @ nv - d
                if (w <= 1e-6).all():
                    pass
                elif (w >= -1e-6).all():
                    nv, d = -nv, -d
                else:
                    continue
                key = (round(nv[0], 4), round(nv[1], 4), round(nv[2], 4), round(d, 3))
                if key not in gesehen:
                    gesehen.add(key)
                    ebenen.append((nv, d, mat))
    return Koerper(ebenen, P, wirft_schatten)


def klumpen(h, cx, cy, cz, rx, ry, rz, mat, n=22, seed=0, boden=None, **kw):
    """Unregelmaessige Kugel (Fibonacci-Punkte mit Zufallsversatz) -> Huelle. boden: unten abschneiden."""
    rnd = np.random.default_rng(seed)
    pts = []
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(max(0.0, 1 - y * y))
        a = i * 2.399963
        f = 1 + rnd.uniform(-0.14, 0.14)
        z = cz + y * rz * f
        if boden is not None:
            z = max(z, boden)
        pts.append((cx + math.cos(a) * r * rx * f, cy + math.sin(a) * r * ry * f, z))
    return h.add(huelle(pts, mat, **kw))


def zylinder(h, cx, cy, r, z0, z1, mat, oben=None, n=8, spitze=None):
    """Senkrechtes n-Eck-Prisma; spitze = Hoehe einer Spitze obendrauf (Palisade)."""
    pts = []
    for z in (z0, z1):
        for i in range(n):
            a = math.radians(360 / n * i + 180 / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
    if spitze:
        pts.append((cx, cy, z1 + spitze))
        return h.add(huelle(pts, mat))
    flaechen = [list(range(n)), list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    return h.add(flaechen_koerper(pts, flaechen, [mat, oben or mat] + [mat] * n))


def rad(h, cx, cy, cz, r, breite, mat="gummi", achse="y"):
    """Liegendes Rad (Achse entlang y oder x)."""
    pts = []
    for s in (-breite / 2, breite / 2):
        for i in range(8):
            a = math.radians(45 * i + 22.5)
            if achse == "y":
                pts.append((cx + r * math.cos(a), cy + s, cz + r * math.sin(a)))
            else:
                pts.append((cx + s, cy + r * math.cos(a), cz + r * math.sin(a)))
    h.add(huelle(pts, mat))


def spiegel_xy(haus):
    """Vertauscht x und y (Zaun entlang x -> Zaun entlang y)."""
    for k in haus.koerper:
        if isinstance(k, Kugel):
            k.c = k.c[[1, 0, 2]]
            k._ecken()
            continue
        k.ebenen = [(np.array([n[1], n[0], n[2]]), d, m) for (n, d, m) in k.ebenen]
        k.ecken = k.ecken[:, [1, 0, 2]]
    haus.dekor = [(d[1], d[0], d[2], d[4], d[3], d[5], d[6]) for d in haus.dekor]
    haus.breite, haus.tiefe = haus.tiefe, haus.breite
    return haus


def fass(h, cx, cy, r=3.2, hoehe=9.0, mat="fass"):
    """Achteckiges Fass."""
    unten, oben = [], []
    for i in range(8):
        a = math.radians(22.5 + 45 * i)
        unten.append((cx + r * math.cos(a), cy + r * math.sin(a), 0.0))
        oben.append((cx + r * math.cos(a), cy + r * math.sin(a), hoehe))
    flaechen = [list(range(8)), list(range(8, 16))] + [[i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i] for i in range(8)]
    h.add(flaechen_koerper(unten + oben, flaechen, [mat] * 10))


def holzkiste(h, x, y, b=6, t=6, hoehe=6, z=0, mat="holz_grau"):
    h.box(x, y, z, x + b, y + t, z + hoehe, mat, oben="holz")


def gelaender(h, x0, x1, y, z, hoehe=9.0, abstand=4.0, mat="holz"):
    """Holzgelaender entlang x: Handlauf, Fussleiste, Staebe."""
    h.box(x0, y, z + hoehe - 1.5, x1, y + 1.5, z + hoehe, mat)
    h.box(x0, y, z, x1, y + 1.2, z + 1.2, mat)
    x = x0
    while x <= x1 - 1:
        h.box(x, y + 0.2, z, x + 1.2, y + 1.3, z + hoehe - 1.5, mat)
        x += abstand


def sack(h, x, y, b=5, t=4, hoehe=4):
    h.box(x, y, 0, x + b, y + t, hoehe, "leinen")
    h.box(x + 1, y + 0.8, hoehe, x + b - 1, y + t - 0.8, hoehe + 1, "leinen")


def holzstapel(h, x, y, laenge=12, lagen=3):
    """Brennholz: gestapelte Scheite (Stirnseiten zeigen nach vorne)."""
    for l in range(lagen):
        for i in range(4 - l):
            xx = x + i * 3 + l * 1.5
            h.box(xx, y, l * 2.6, xx + 2.6, y + laenge, l * 2.6 + 2.6, "holz", oben="brett")


def heldenhaus():
    """Haus des Helden: zweistoeckiges Fachwerkhaus (Putz + dunkle Balken), Schieferdach, Kamin,
    erhoehte Holzveranda mit Gelaender und Treppe, Banner, warme Fenster, viel Kram drumherum."""
    h = Haus("heldenhaus", 46, 34, seed=8.2)
    W, T = 46, 34
    h.box(-1, -1, 0, W + 1, T + 1, 5, "stein")
    h.box(0, 0, 5, W, T, 64, "verputz")
    # Fachwerk: Eckpfosten, Mittelpfosten, Geschossbalken, Rahmen oben
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.5, y - 1.5, 5, x + 1.5, y + 1.5, 64, "holz", oben="holz")
    h.box(W / 2 - 1.2, T - 0.6, 5, W / 2 + 1.2, T + 0.8, 64, "holz")
    h.box(W - 0.6, T / 2 - 1.2, 5, W + 0.8, T / 2 + 1.2, 64, "holz")
    h.box(-0.8, -0.8, 34, W + 0.8, T + 0.8, 37, "holz")
    h.box(-0.8, -0.8, 61.5, W + 0.8, T + 0.8, 64, "holz")
    h.satteldach(0, 0, W, T, 64, 24, "schindel", "verputz", ueber=4, dicke=2.5, kante="holz", first="y")
    h.box(30, 7, 56, 37, 14, 100, "ziegel")                         # Kamin
    h.box(29.3, 6.3, 100, 37.7, 14.7, 102, "stein")
    # Vorderseite (+y)
    h.tuer("y", T, 6, 6, 10, 23, art="tuer", rahmen="holz")
    h.fenster("y", T, 30, 14, 9, 11, art="fenster_licht", rahmen="holz")
    for x in (27.6, 39.4):                                          # Fensterlaeden
        h.box(x, T, 13, x + 2.2, T + 1, 26, "brett")
    h.fenster("y", T, 6, 42, 8, 10, art="fenster_licht", rahmen="holz")
    h.fenster("y", T, 32, 42, 8, 10, art="fenster_licht", rahmen="holz")
    h.box(18.5, T + 0.2, 37, 27.5, T + 1, 58, "stoff_rot")          # Banner am Balken
    h.deko(18.5, T + 0.6, 37.5, 27.5, T + 1.4, 58, "banner")
    h.box(17.5, T, 57.5, 28.5, T + 2, 59, "holz")
    h.fenster("y", T, 19.5, 72, 6, 7, art="fenster_licht", rahmen="holz")   # Giebelfenster
    # Rechte Seite (+x)
    h.fenster("x", W, 7, 14, 9, 11, art="fenster_licht", rahmen="holz")
    h.fenster("x", W, 21, 42, 8, 10, art="fenster_licht", rahmen="holz")
    # Erhoehte Veranda vorne mit Gelaender, Pfosten, Vordach ueber der Tuer, Treppe
    h.box(-2, T + 1, 0, W + 2, T + 12, 6, "brett", oben="brett")
    for x in (-2, W):
        h.box(x, T + 10, 6, x + 2, T + 12, 32, "holz")
    gelaender(h, -2, 3, T + 10.5, 6)
    gelaender(h, 18, W + 2, T + 10.5, 6)
    h.box(3, T + 12, 0, 17, T + 15, 4, "brett", oben="brett")
    h.box(3, T + 15, 0, 17, T + 18, 2, "brett", oben="brett")
    h.pultdach(3, T + 0.5, 20, T + 7, 31, 27.5, "schindel", kante="holz", dicke=1.5)
    h.box(19.5, T + 0.5, 22, 22, T + 3, 26.5, "licht")              # Laterne an der Tuer
    h.box(19, T + 0.3, 26.5, 22.5, T + 3.3, 27.8, "dunkel")
    # Kram: Faesser, Kisten, Saecke, Brennholz
    fass(h, W + 6, T + 2)
    fass(h, W + 6, T + 9, mat="fass_blau")
    holzkiste(h, 24, T + 3, b=6, t=6, hoehe=6, z=6)
    holzkiste(h, 31, T + 4, b=5, t=5, hoehe=5, z=6)
    sack(h, 38, T + 4)
    sack(h, 25, T + 19, b=5, t=4)
    holzstapel(h, W + 3, 4, laenge=14)
    holzkiste(h, -10, T - 10)
    holzkiste(h, -10, T - 3, b=6, t=5, hoehe=5)
    holzkiste(h, -9.5, T - 9.5, b=5, t=5, hoehe=5, z=6)
    return h


def laden():
    """Handelsposten: kleine Holzhuette (senkrechte Bretter), Giebel nach vorne. Vorne eine grosse
    Verkaufsluke mit kleinem Vordach und Theke davor; Waren, Waffenstaender,
    Faesser und Kisten stehen draussen auf den sichtbaren Seiten. Schild am Ausleger, Laterne."""
    h = Haus("laden", 40, 28, seed=9.4)
    W, T = 40, 28
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    h.box(0, 0, 3, W, T, 32, "bretter_senk")
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.5, y - 1.5, 3, x + 1.5, y + 1.5, 32, "holz", oben="holz")
    h.box(-0.8, -0.8, 30, W + 0.8, T + 0.8, 32.5, "holz")
    h.satteldach(0, 0, W, T, 32, 18, "schindel", "bretter_senk", ueber=2.5, dicke=2.2, kante="holz", first="y")
    h.box(28, 6, 34, 33, 11, 54, "stein")                           # kleiner Kamin
    h.fenster("y", T, 16, 36, 8, 6, art="fenster_licht", rahmen="holz")      # Giebelfenster
    # Verkaufsluke vorne (+y) mit Blick ins Innere, Rahmen, Theke, hochgeklappte Klappe
    h.deko(6, T - 0.6, 13, 30, T + 0.6, 27, "laden_innen")
    h.box(4.5, T - 0.5, 27, 31.5, T + 1, 28.5, "holz")
    h.box(4.5, T - 0.5, 11.5, 6, T + 1, 27, "holz")
    h.box(30, T - 0.5, 11.5, 31.5, T + 1, 27, "holz")
    h.box(4, T, 11, 32, T + 6, 13, "brett", oben="brett")          # Theke
    h.box(5, T + 4.5, 3, 7, T + 6, 11, "holz")
    h.box(29, T + 4.5, 3, 31, T + 6, 11, "holz")
    h.pultdach(3.5, T + 0.3, 32.5, T + 6, 31.5, 29.2, "schindel", kante="holz", dicke=1.5)   # kleines Vordach
    # Waren auf der Theke
    h.box(8, T + 1, 13, 13, T + 4.5, 16.5, "rot")
    h.box(14.5, T + 1, 13, 19.5, T + 4.5, 16, "munition")
    for i in range(3):
        zylinder(h, 22 + i * 2.6, T + 3, 1, 13, 16.5, "blech")
    h.box(26, T + 1.5, 13, 30, T + 3.5, 14.2, "waffe")
    # Tuer rechts (+x)
    h.tuer("x", W, 15, 3, 9, 21, art="tuer", rahmen="holz")
    h.box(W, 13, 0, W + 5, 26, 2, "brett", oben="brett")
    # Waffenstaender vorne rechts: Gestell mit drei angelehnten Gewehren
    h.box(35, T + 3, 0, 36.5, T + 11, 15, "holz")
    h.box(44, T + 3, 0, 45.5, T + 11, 15, "holz")
    h.box(35, T + 6, 13, 45.5, T + 8, 14.5, "holz")
    for i, x in enumerate((37.5, 40, 42.5)):
        h.add(hexa([(x, T + 3, 0), (x + 1.2, T + 3, 0), (x + 1.2, T + 4.2, 0), (x, T + 4.2, 0),
                    (x, T + 7, 19), (x + 1.2, T + 7, 19), (x + 1.2, T + 8.2, 19), (x, T + 8.2, 19)],
                   "waffe", "waffe"))
        h.box(x - 0.3, T + 2.6, 0, x + 1.5, T + 5, 5, "holz", oben="holz")
    # Schild am Ausleger vorne links (zeigt nach rechts), Laterne darunter
    h.box(-1.5, T - 1.5, 30, 0.5, T + 10, 32, "holz")
    h.box(-1.2, T + 3, 19, 0, T + 9.5, 29, "brett")
    h.deko(-0.6, T + 3.3, 20, 0.6, T + 9.2, 28.5, "schild")
    h.box(-2, T + 7.5, 14, 1, T + 10.5, 18.5, "licht")
    h.box(-2.4, T + 7.1, 18.5, 1.4, T + 10.9, 19.8, "dunkel")
    # Vorraete
    fass(h, -6, T - 2)
    fass(h, -6, T + 5, mat="fass_blau")
    holzkiste(h, W - 2, T + 14, b=6, t=6, hoehe=6)
    holzkiste(h, W - 1.5, T + 14.5, b=5, t=5, hoehe=5, z=6)
    sack(h, 14, T + 8)
    sack(h, 19, T + 9, b=4, t=4, hoehe=3.5)
    return h


def grundflaeche(bau):
    """Bodenumriss (x0, y0, x1, y1) eines Modells in Modell-Einheiten, wie rendere_im_stil ihn findet."""
    alle = np.concatenate([k.ecken for k in bau().koerper])
    boden = alle[alle[:, 2] < alle[:, 2].min() + 0.5]
    return (*boden[:, :2].min(axis=0), *boden[:, :2].max(axis=0))


def laden_kaputt():
    """Der Handelsposten als Ruine (Ausbaustufe 0): gleiche Grundflaeche wie laden(), damit beim Ausbau
    das neue Bild genau an derselben Stelle steht. Waende eingebrochen, Dach eingestuerzt (nur noch
    Sparren), Schindeln und Bretter liegen herum, Theke umgekippt, Gras waechst hinein.
    Daneben liegt schon Baumaterial (neue Bretter, Saegebock) als Hinweis, dass man hier aufbauen kann."""
    h = Haus("laden_kaputt", 40, 28, seed=19.5)
    h.grund = grundflaeche(laden)
    W, T = 40, 28
    rnd = np.random.default_rng(195)
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    h.box(0, 0, 3, W, T, 3.6, "brett", oben="brett")                 # alter Bretterboden

    def wand(x0, y0, x1, y1, hmin, hmax, luecken=()):
        """Bretterwand in Stuecken mit zackiger Oberkante; luecken = Indizes, die ganz fehlen."""
        laenge = max(x1 - x0, y1 - y0)
        n = max(1, int(laenge // 3.5))
        for i in range(n):
            if i in luecken:
                continue
            a, b = i / n, (i + 1) / n
            z = 3 + rnd.uniform(hmin, hmax)
            if x1 - x0 >= y1 - y0:
                h.box(x0 + (x1 - x0) * a, y0, 3, x0 + (x1 - x0) * b, y1, z, "bretter_senk")
            else:
                h.box(x0, y0 + (y1 - y0) * a, 3, x1, y0 + (y1 - y0) * b, z, "bretter_senk")

    wand(0, 0, W, 2, 16, 28)                                        # Rueckwand steht noch am meisten
    wand(0, 2, 2, T, 6, 22, luecken=(5,))                           # linke Wand
    wand(2, T - 2, W - 2, T, 1, 9, luecken=(2, 3, 4, 5))            # Vorderwand fast weg
    wand(W - 2, 2, W, T, 4, 18, luecken=(3, 4))                     # rechte Wand, Tuer weg
    # Eckpfosten: hinten stehen sie, vorne links abgebrochen, vorne rechts schief
    for x, y, z in ((0, 0, 32), (W, 0, 30), (0, T, 17)):
        h.box(x - 1.5, y - 1.5, 3, x + 1.5, y + 1.5, z, "holz", oben="holz")
    balken(h, (W, T, 3), (W - 6, T - 3, 27), 1.5, 1.3, "holz")
    # Dach: nur noch Firstbalken-Rest und ein paar Sparren, ein Stueck Schindeldach ist eingesackt
    balken(h, (W / 2, -2, 48), (W / 2, 12, 46), 1.4, 1.2, "holz")
    for y in (1, 8):
        balken(h, (1, y, 32), (W / 2, y, 48), 1.1, 1.0, "holz")
        balken(h, (W - 1, y, 31), (W / 2, y, 48), 1.1, 1.0, "holz")
    balken(h, (3, 15, 31), (17, 17, 25), 1.0, 0.9, "holz")          # abgeknickter Sparren
    h.add(hexa([(4, 4, 4), (22, 4, 4), (22, 16, 15), (4, 16, 15),
                (4, 4, 6), (22, 4, 6), (22, 16, 17), (4, 16, 17)], "schindel", "holz"))
    h.add(hexa([(23, 10, 4), (36, 10, 4), (36, 20, 9), (23, 20, 9),
                (23, 10, 5.5), (36, 10, 5.5), (36, 20, 10.5), (23, 20, 10.5)], "schindel", "holz"))
    h.box(28, 6, 3, 33, 11, 24, "stein")                            # Kamin, oben abgebrochen
    h.box(28.5, 6.5, 24, 31, 9, 27, "stein")
    # Umgekippte Theke, herumliegende Bretter und Schindeln, Steine
    h.add(hexa([(6, T + 1, 0), (30, T + 1, 0), (30, T + 7, 0), (6, T + 7, 0),
                (6, T + 1, 2.5), (30, T + 1, 2.5), (30, T + 7, 5), (6, T + 7, 5)], "brett", "holz"))
    for i in range(10):
        x, y = rnd.uniform(-4, W + 2), rnd.uniform(-2, T + 10)
        b, t = rnd.uniform(4, 9), rnd.uniform(0.8, 1.5)
        dz = rnd.uniform(0, 2.5)
        m = "brett" if i % 3 else "schindel"
        if rnd.random() < 0.5:
            h.add(hexa([(x, y, 0), (x + b, y, dz), (x + b, y + t, dz), (x, y + t, 0),
                        (x, y, 0.7), (x + b, y, dz + 0.7), (x + b, y + t, dz + 0.7), (x, y + t, 0.7)], m, m))
        else:
            h.add(hexa([(x, y, 0), (x + t, y, 0), (x + t, y + b, dz), (x, y + b, dz),
                        (x, y, 0.7), (x + t, y, 0.7), (x + t, y + b, dz + 0.7), (x, y + b, dz + 0.7)], m, m))
    for i in range(6):
        klumpen(h, rnd.uniform(5, W - 5), rnd.uniform(4, T - 4), 4.5, rnd.uniform(1.5, 2.5),
                rnd.uniform(1.5, 2.5), 1.3, "stein", n=10, seed=60 + i, boden=3.5)
    rad(h, -5, T - 1, 3.2, 3.2, 9, mat="fass_rost", achse="x")      # umgekipptes Fass
    # Ueberwuchert: Grasbueschel und ein kleiner Busch in der Ecke
    for i in range(5):
        x, y = rnd.uniform(2, W - 4), rnd.uniform(3, T - 3)
        for _ in range(6):
            dx, dy = rnd.uniform(-2, 2), rnd.uniform(-2, 2)
            hz = rnd.uniform(4, 8)
            h.add(hexa([(x + dx, y + dy, 3.6), (x + dx + 0.8, y + dy, 3.6), (x + dx + 0.8, y + dy + 0.8, 3.6),
                        (x + dx, y + dy + 0.8, 3.6), (x + dx * 1.4, y + dy * 1.4, 3.6 + hz),
                        (x + dx * 1.4 + 0.6, y + dy * 1.4, 3.6 + hz), (x + dx * 1.4 + 0.6, y + dy * 1.4 + 0.6, 3.6 + hz),
                        (x + dx * 1.4, y + dy * 1.4 + 0.6, 3.6 + hz)], "halm", "halm", wirft_schatten=False))
    blattbuschel(h, (W - 5, 5, 8), 5, "laub", rnd, n=26, rmin=1.4, rmax=2.2, flach=0.7)
    # Baumaterial fuer den Wiederaufbau: Stapel neuer Bretter und ein Saegebock
    for lage in range(4):
        h.box(W - 3, T + 9 + lage * 0.2, lage * 1.3, W + 9, T + 13.5 + lage * 0.2, lage * 1.3 + 1.3, "brett_neu",
              oben="brett_neu")
    for x in (W - 14, W - 6):
        balken(h, (x, T + 9, 0), (x + 1.5, T + 11, 7), 0.6, 0.6, "holz")
        balken(h, (x, T + 13, 0), (x + 1.5, T + 11, 7), 0.6, 0.6, "holz")
    h.box(W - 15, T + 10.3, 7, W - 3, T + 11.7, 8.4, "holz")
    h.box(W - 12, T + 10, 8.4, W - 7, T + 12, 9.3, "brett_neu")
    return h


def auftragsbrett():
    """Anschlagbrett: zwei Rundpfosten mit Querstreben, Bretterwand voller Zettel, Schindeldach, Laterne."""
    h = Haus("auftragsbrett", 36, 10, seed=10.6)
    for x in (2, 31):
        h.box(x, 4, 0, x + 3, 7, 36, "holz", oben="holz")
    h.add(hexa([(5, 5, 2), (8, 5, 2), (8, 6.5, 2), (5, 6.5, 2),
                (12, 5, 9), (15, 5, 9), (15, 6.5, 9), (12, 6.5, 9)], "holz", "holz"))
    h.add(hexa([(28, 5, 2), (31, 5, 2), (31, 6.5, 2), (28, 6.5, 2),
                (21, 5, 9), (24, 5, 9), (24, 6.5, 9), (21, 6.5, 9)], "holz", "holz"))
    h.box(4, 5, 9, 32, 7, 32, "brett")
    h.box(3, 4.5, 32, 33, 7.8, 33.5, "holz")
    h.box(3, 4.5, 7.5, 33, 7.8, 9, "holz")
    h.deko(5, 6.4, 10, 31, 7.6, 31, "zettel")
    h.satteldach(1, 2.5, 35, 9.5, 35.5, 5, "schindel", "brett", ueber=1.5, dicke=1.8, first="x")
    h.box(33.5, 8, 26, 36, 10.5, 31, "licht")                       # Laterne an der Ecke
    h.box(33, 7.5, 31, 36.5, 11, 32.2, "dunkel")
    holzkiste(h, 37, 4, b=6, t=6, hoehe=6)
    sack(h, -6, 5)
    return h


def laterne():
    """Holzpfosten mit Ausleger und haengender Laterne."""
    h = Haus("laterne", 6, 6, seed=11.1)
    h.box(-3, -3, 0, 3, 3, 2, "stein")
    h.box(-1.2, -1.2, 2, 1.2, 1.2, 40, "holz", oben="holz")
    h.box(-1, -1, 37, 1, 7, 39, "holz")                             # Ausleger nach vorne
    h.add(hexa([(-0.8, 0.5, 28), (0.8, 0.5, 28), (0.8, 2, 28), (-0.8, 2, 28),
                (-0.8, 0.5, 37), (0.8, 0.5, 37), (0.8, 2, 37), (-0.8, 2, 37)], "holz", "holz"))
    h.box(-0.3, 5.7, 33.5, 0.3, 6.3, 37, "dunkel")                  # Kette
    h.box(-2, 4, 26, 2, 8, 32, "licht")
    h.box(-2.6, 3.4, 32, 2.6, 8.6, 33.5, "dunkel")
    h.box(-2.6, 3.4, 25, 2.6, 8.6, 26, "dunkel")
    return h


def lagerfeuer():
    """Lagerfeuer im Steinkreis mit zwei Baumstamm-Baenken."""
    h = Haus("lagerfeuer", 30, 30, seed=12.3)
    cx, cy = 15, 15
    for i in range(9):
        a = math.radians(i * 40)
        x, y = cx + 7 * math.cos(a), cy + 7 * math.sin(a)
        h.box(x - 2, y - 2, 0, x + 2, y + 2, 3 + (i % 3) * 0.6, "stein")
    h.add(hexa([(cx - 5, cy - 1, 0), (cx + 5, cy - 1, 0), (cx + 5, cy + 1.5, 0), (cx - 5, cy + 1.5, 0),
                (cx - 5, cy - 1, 2.5), (cx + 5, cy - 1, 2.5), (cx + 5, cy + 1.5, 2.5), (cx - 5, cy + 1.5, 2.5)],
               "verkohlt", "verkohlt"))
    h.add(hexa([(cx - 1, cy - 5, 0), (cx + 1.5, cy - 5, 0), (cx + 1.5, cy + 5, 0), (cx - 1, cy + 5, 0),
                (cx - 1, cy - 5, 2.5), (cx + 1.5, cy - 5, 2.5), (cx + 1.5, cy + 5, 2.5), (cx - 1, cy + 5, 2.5)],
               "verkohlt", "verkohlt"))
    rnd = np.random.default_rng(3)
    for _ in range(9):
        x, y = cx + rnd.uniform(-3, 2.5), cy + rnd.uniform(-3, 2.5)
        b = rnd.uniform(1.0, 2.0)
        h.box(x, y, 2, x + b, y + b, 2 + rnd.uniform(6, 17), "flamme", wirft_schatten=False)
    h.box(-2, 2, 0, 2, 26, 4, "holz", oben="brett")                  # Baenke
    h.box(4, 28, 0, 26, 32, 4, "holz", oben="brett")
    return h


BASIS = [heldenhaus, laden, laden_kaputt, auftragsbrett, laterne, lagerfeuer]


# ---------------------------------------------------------------- Deko: Natur, Zaeune, Muell
# Alles kleine Zeug zum Verteilen. Zaeune sind genau eine Kachel lang (16 Einheiten nach dem
# Skalieren) und laufen durch die Kachelmitte, darum schliessen Stuecke nahtlos aneinander an.

ZAUN_L = KACHEL / MASSSTAB


def balken(h, p0, p1, r0, r1, mat="rinde", **kw):
    """Vierkant-Ast von p0 nach p1, Dicke laeuft von r0 auf r1 aus."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = p1 - p0
    d /= np.linalg.norm(d)
    hilf = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(d, hilf)
    u /= np.linalg.norm(u)
    v = np.cross(d, u)
    ecken = [p0 + r0 * (a * u + b * v) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + \
            [p1 + r1 * (a * u + b * v) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    h.add(hexa([tuple(e) for e in ecken], mat, mat, **kw))


def verzweige(h, p, d, laenge, r, tiefe, rnd, spitzen, mat="rinde", hoch=0.35):
    """Ast wachsen lassen und rekursiv aufteilen; Astspitzen landen in `spitzen`."""
    d = np.array(d, float)
    d /= np.linalg.norm(d)
    ende = np.array(p, float) + d * laenge
    balken(h, p, ende, r, r * 0.7, mat)
    if tiefe == 0:
        spitzen.append(ende)
        return
    for _ in range(int(rnd.integers(2, 4))):
        quer = rnd.normal(size=3)
        quer -= quer @ d * d
        nd = d + quer / (np.linalg.norm(quer) + 1e-9) * rnd.uniform(0.5, 0.9) + np.array([0, 0, hoch])
        verzweige(h, ende, nd, laenge * rnd.uniform(0.6, 0.78), r * 0.62, tiefe - 1, rnd, spitzen, mat, hoch)


def blattbuschel(h, c, R, mat, rnd, n=24, rmin=2.0, rmax=3.3, flach=0.75, oben=0.25):
    """Blattbueschel aus kleinen Kugeln in einem flachen Ellipsoid, oben dichter als unten."""
    c = np.array(c, float)
    for _ in range(n):
        v = rnd.normal(size=3)
        v /= np.linalg.norm(v)
        v[2] = v[2] * flach + oben
        rr = R * (0.45 + 0.55 * math.sqrt(rnd.random()))
        h.add(Kugel(c + v * rr, rnd.uniform(rmin, rmax), mat))


def laubbaum(name="laubbaum", mat="laub", seed=2, hoehe=1.0):
    """Laubbaum: Stamm, der sich in Aeste und Zweige teilt; an jeder Zweigspitze ein Blattbueschel.
    Zwischen den Bueescheln bleiben Luecken, durch die man Aeste sieht."""
    h = Haus(name, 8, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    st = 32 * hoehe
    balken(h, (0, 0, 0), (0.6, 0.3, st), 2.0 * hoehe, 1.3 * hoehe)
    for wurzel in range(3):                                         # Wurzelansatz
        a = wurzel * 2.1 + 0.4
        balken(h, (math.cos(a) * 4, math.sin(a) * 4, 0), (0, 0, 5), 1.2, 1.6)
    spitzen = []
    for i in range(4):
        a = i * 1.57 + rnd.uniform(-0.4, 0.4)
        start = (0.5, 0.25, st * rnd.uniform(0.6, 0.92))
        verzweige(h, start, (math.cos(a), math.sin(a), 1.7), 9 * hoehe, 1.5 * hoehe, 2, rnd, spitzen, hoch=0.55)
    for sp in spitzen:
        blattbuschel(h, sp + np.array([0, 0, 2.5]), 6.5 * hoehe, mat, rnd, n=34, rmin=1.6, rmax=2.6, flach=1.2,
                     oben=0.1)
    blattbuschel(h, (0.5, 0.2, st + 19 * hoehe), 11 * hoehe, mat, rnd, n=70, rmin=1.7, rmax=2.8, flach=1.15,
                 oben=0.1)
    return h


def kiefer(name="kiefer", hoehe=1.0, breite=1.0, seed=1):
    """Nadelbaum: gerader Stamm, Nadelbueschel in Etagen, die nach unten breiter werden und leicht haengen."""
    h = Haus(name, 8, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    H = 150 * hoehe
    balken(h, (0, 0, 0), (0, 0, H * 0.8), 2.2 * breite, 0.8)
    rmax = 12.5 * breite
    etagen = int(H / 7)
    for e in range(etagen):
        z = H * 0.16 + (H * 0.8) * e / etagen
        frac = (z - H * 0.16) / (H * 0.84)
        R = rmax * (1 - frac) ** 0.85 + 2
        for _ in range(int(8 + R * 1.8)):
            a = rnd.uniform(0, 2 * math.pi)
            rad = R * math.sqrt(rnd.uniform(0.2, 1))
            zz = z + rnd.uniform(-2.5, 2.5) - rad * 0.32                # aussen haengen die Zweige
            h.add(Kugel((math.cos(a) * rad, math.sin(a) * rad, zz), rnd.uniform(1.5, 2.4), "nadeln"))
    h.add(Kugel((0, 0, H * 0.97), 1.8, "nadeln"))
    return h


def birke(name="birke", seed=31, hoehe=1.0):
    """Birke: schlanker weisser Stamm mit dunklen Flecken, lichte Krone aus kleinen hellgruenen Bueescheln."""
    h = Haus(name, 8, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    H = 84 * hoehe
    balken(h, (0, 0, 0), (1.2, 0.5, H), 1.6, 0.8, "birke")
    spitzen = []
    for i in range(6):
        z = H * rnd.uniform(0.45, 0.85)
        a = i * 1.05 + rnd.uniform(-0.3, 0.3)
        verzweige(h, (z / H * 1.2, z / H * 0.5, z), (math.cos(a), math.sin(a), 1.6), 7, 0.8, 1, rnd, spitzen,
                  "birke", hoch=0.6)
    for sp in spitzen:
        blattbuschel(h, sp, 5, "laub_birke", rnd, n=16, rmin=1.4, rmax=2.2, flach=1.2, oben=0.1)
    blattbuschel(h, (1.2, 0.5, H + 2), 6, "laub_birke", rnd, n=22, rmin=1.4, rmax=2.3)
    return h


def baum_kahl(name="baum_kahl", seed=41):
    """Abgestorbener, kahler Baum: knorriger Stamm, verzweigte Aeste, ein paar letzte Blaetter."""
    h = Haus(name, 8, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    balken(h, (0, 0, 0), (1.5, -0.5, 24), 3, 2.2)
    for wurzel in range(3):
        a = wurzel * 2.1
        balken(h, (math.cos(a) * 5, math.sin(a) * 5, 0), (0, 0, 6), 1.3, 1.8)
    spitzen = []
    for i in range(4):
        a = i * 1.6 + rnd.uniform(-0.3, 0.3)
        verzweige(h, (1.2, -0.4, rnd.uniform(16, 23)), (math.cos(a), math.sin(a), 1.0), 11, 1.6, 3, rnd, spitzen,
                  hoch=0.3)
    for sp in spitzen[::4]:
        h.add(Kugel(sp, 1.3, "laub_herbst"))
    return h


def busch(name="busch", mat="laub", seed=3):
    """Busch aus vielen kleinen Blattkugeln."""
    h = Haus(name, 8, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    balken(h, (0, 0, 0), (0.5, 0.5, 3), 0.8, 0.5)
    blattbuschel(h, (0, 0, 5.5), 7.5, mat, rnd, n=70, rmin=1.4, rmax=2.3, flach=0.6, oben=0.15)
    return h


def fels(name="fels", seed=4, gross=1.0):
    h = Haus(name, 8, 8, seed=seed)
    klumpen(h, 0, 0, 2, 7 * gross, 5.5 * gross, 6 * gross, "fels", n=14, seed=seed, boden=0)
    if gross > 1:
        klumpen(h, 7, 3, 1, 4, 3.5, 3.5, "fels", n=12, seed=seed + 1, boden=0)
    return h


def baumstumpf():
    h = Haus("baumstumpf", 8, 8, seed=5)
    zylinder(h, 0, 0, 3.5, 0, 5, "rinde")
    for a in (0.3, 2.4, 4.4):                                       # Wurzeln
        x, y = 4.5 * math.cos(a), 4.5 * math.sin(a)
        h.add(hexa([(x - 1, y - 1, 0), (x + 1, y - 1, 0), (x + 1, y + 1, 0), (x - 1, y + 1, 0),
                    (x * 0.5 - 1, y * 0.5 - 1, 2.5), (x * 0.5 + 1, y * 0.5 - 1, 2.5),
                    (x * 0.5 + 1, y * 0.5 + 1, 2.5), (x * 0.5 - 1, y * 0.5 + 1, 2.5)], "rinde", "rinde"))
    return h


def totholz():
    """Umgestuerzter Baumstamm."""
    h = Haus("totholz", 20, 6, seed=6)
    pts = []
    for x in (0, 22):
        for i in range(8):
            a = math.radians(45 * i + 22.5)
            pts.append((x, 2.6 * math.cos(a), 2.6 + 2.6 * math.sin(a)))
    h.add(huelle(pts, "rinde"))
    h.box(14, -1, 5, 15.5, 1, 10, "rinde")
    return h


def grasbueschel(name="grasbueschel", seed=7, blumen=None):
    h = Haus(name, 6, 6, seed=seed)
    rnd = np.random.default_rng(seed)
    for i in range(18):
        x, y = rnd.uniform(-5, 5), rnd.uniform(-4, 4)
        hz = rnd.uniform(5, 11)
        dx, dy = rnd.uniform(-2.5, 2.5), rnd.uniform(-2.5, 2.5)
        h.add(hexa([(x, y, 0), (x + 1, y, 0), (x + 1, y + 1, 0), (x, y + 1, 0),
                    (x + dx, y + dy, hz), (x + dx + 0.7, y + dy, hz), (x + dx + 0.7, y + dy + 0.7, hz),
                    (x + dx, y + dy + 0.7, hz)], "halm", "halm", wirft_schatten=False))
    if blumen:
        for i in range(7):
            x, y = rnd.uniform(-5, 5), rnd.uniform(-4, 4)
            hz = rnd.uniform(6, 9)
            h.box(x, y, 0, x + 0.7, y + 0.7, hz, "halm", wirft_schatten=False)
            h.box(x - 0.9, y - 0.9, hz, x + 1.6, y + 1.6, hz + 1.6, blumen, wirft_schatten=False)
    return h


def zaun(name="zaun", kaputt=False):
    """Holzzaun mit zwei Querlatten; Pfosten am Anfang. kaputt: obere Latte haengt, eine fehlt."""
    h = Haus(name, ZAUN_L, 2, seed=8)
    L = ZAUN_L
    h.box(-0.9, -0.9, 0, 0.9, 0.9, 16, "holz", oben="holz")
    h.box(0, -0.4, 5, L, 0.4, 6.6, "brett")
    if kaputt:
        h.add(hexa([(0, -0.4, 11), (L * 0.7, -0.4, 4), (L * 0.7, 0.4, 4), (0, 0.4, 11),
                    (0, -0.4, 12.6), (L * 0.7, -0.4, 5.6), (L * 0.7, 0.4, 5.6), (0, 0.4, 12.6)], "brett", "brett"))
    else:
        h.box(0, -0.4, 11, L, 0.4, 12.6, "brett")
    return h


def palisade(name="palisade", seed=9):
    """Palisade aus angespitzten Stammen."""
    h = Haus(name, ZAUN_L, 3, seed=seed)
    rnd = np.random.default_rng(seed)
    n = 4
    for i in range(n):
        x = ZAUN_L * (i + 0.5) / n
        zylinder(h, x, 0, ZAUN_L / n / 2, 0, rnd.uniform(25, 29), "rinde", spitze=4)
    h.box(0, -2.2, 18, ZAUN_L, -1.2, 19.5, "brett")
    return h


def sandsaecke():
    h = Haus("sandsaecke", 16, 6, seed=10)
    for lage, (x0, n) in enumerate(((0, 3), (2.5, 2))):
        for i in range(n):
            x = x0 + i * 5.2
            klumpen(h, x + 2.4, 0, 1.8 + lage * 3.2, 2.8, 2.2, 1.9, "sandsack", n=14, seed=lage * 5 + i,
                    boden=lage * 3.2)
    return h


def muellsaecke():
    h = Haus("muellsaecke", 10, 8, seed=11)
    for i, (x, y, r) in enumerate(((0, 0, 5.2), (8, 2.5, 4.6), (3, 7.5, 4.2), (9, 8, 3.6))):
        klumpen(h, x, y, r * 0.9, r, r * 0.9, r * 1.05, "plastik", n=16, seed=20 + i, boden=0)
        h.box(x - 0.5, y - 0.5, r * 1.9, x + 0.5, y + 0.5, r * 1.9 + 1.2, "plastik")
    return h


def reifenstapel():
    h = Haus("reifenstapel", 8, 8, seed=12)
    for i in range(3):
        zylinder(h, 0.4 * (i % 2), 0, 4, i * 2.6, i * 2.6 + 2.6, "gummi")
    zylinder(h, 0.4 * 0, 0, 1.8, 7.8, 7.85, "loch")
    zylinder(h, 7, 3, 4, 0, 2.6, "gummi")
    zylinder(h, 7, 3, 1.8, 2.6, 2.65, "loch")
    return h


def rostfass(name="rostfass", liegend=False):
    h = Haus(name, 8, 8, seed=13)
    if liegend:
        rad(h, 0, 0, 3.2, 3.2, 9, mat="fass_rost", achse="x")
    else:
        fass(h, 0, 0, mat="fass_rost")
        fass(h, 6.5, 1.5, mat="fass_rost", hoehe=8.5)
    return h


def schrotthaufen():
    """Schrott: verbogene Bleche, Bretter, ein Rad, Kisten durcheinander."""
    h = Haus("schrotthaufen", 16, 12, seed=14)
    rnd = np.random.default_rng(14)
    klumpen(h, 7, 5, 1.5, 8, 6, 3.5, "erde_haufen" if False else "stein", n=14, seed=3, boden=0)
    for i in range(7):
        x, y = rnd.uniform(0, 12), rnd.uniform(0, 9)
        b, t = rnd.uniform(3, 8), rnd.uniform(0.6, 3)
        z0 = rnd.uniform(0, 3)
        dz = rnd.uniform(-2, 5)
        m = ["blech", "brett", "rost", "lack"][i % 4]
        m = "fass_rost" if m == "rost" else m
        h.add(hexa([(x, y, z0), (x + b, y, z0 + dz), (x + b, y + t, z0 + dz), (x, y + t, z0),
                    (x, y, z0 + 1), (x + b, y, z0 + dz + 1), (x + b, y + t, z0 + dz + 1), (x, y + t, z0 + 1)], m, m))
    rad(h, 13, 9, 3, 3, 2, achse="x")
    return h


def kaputte_kiste():
    h = Haus("kaputte_kiste", 8, 8, seed=15)
    h.box(0, 0, 0, 6, 6, 1, "brett", oben="brett")
    h.box(0, 0, 1, 1, 6, 6, "brett")
    h.box(0, 5, 1, 6, 6, 4.5, "brett")
    h.add(hexa([(2, -1, 0), (8, -1, 0), (8, 0, 0), (2, 0, 0),
                (2, -1, 0.8), (8, -1, 2.5), (8, 0, 2.5), (2, 0, 0.8)], "brett", "brett"))
    return h


def papiermuell():
    h = Haus("papiermuell", 10, 8, seed=16)
    rnd = np.random.default_rng(16)
    for i in range(6):
        x, y = rnd.uniform(0, 8), rnd.uniform(0, 6)
        h.box(x, y, 0, x + rnd.uniform(1.5, 3), y + rnd.uniform(1, 2.5), 0.25, "papier", wirft_schatten=False)
    zylinder(h, 5, 2, 0.9, 0, 0.9, "blech")
    return h


def wegweiser():
    h = Haus("wegweiser", 6, 6, seed=17)
    h.box(-1, -1, 0, 1, 1, 30, "holz", oben="holz")
    h.add(hexa([(-0.5, -1, 22), (12, -1, 22), (12, 1, 22), (-0.5, 1, 22),
                (-0.5, -1, 26), (12, -1, 26), (12, 1, 26), (-0.5, 1, 26)], "brett", "brett"))
    h.add(hexa([(-1, -0.5, 16), (-1, 9, 16), (1, 9, 16), (1, -0.5, 16),
                (-1, -0.5, 20), (-1, 9, 20), (1, 9, 20), (1, -0.5, 20)], "brett", "brett"))
    return h


# ---------------------------------------------------------------- Fahrzeuge
# Alle Fahrzeuge schauen nach +x (Front rechts unten im Bild). Baukasten: gefaste Karosserie,
# Glaskabine mit Dach und Saeulen, Raeder in den Radkaesten, Lichter, Stossstangen, Spiegel.

def fase_kiste(h, x0, x1, y0, y1, z0, z1, f, mat, vorne_tiefer=0.0, hinten_tiefer=0.0):
    """Kiste mit abgeschraegten oberen Kanten (wirkt gerundet). vorne/hinten_tiefer: Oberkante faellt ab."""
    pts = []
    for x, dz in ((x0, hinten_tiefer), (x1, vorne_tiefer)):
        for y in (y0, y1):
            pts.append((x, y, z0))
            pts.append((x, y, z1 - f - dz))
    for x, dz in ((x0 + f, hinten_tiefer), (x1 - f, vorne_tiefer)):
        for y in (y0 + f, y1 - f):
            pts.append((x, y, z1 - dz))
    h.add(huelle(pts, mat))


def kabine(h, x0, x1, y0, y1, z0, z1, mat, vorne=4.0, hinten=1.0, seite=1.0, kaputt=False):
    """Glaskabine (Scheiben rundum), darauf das Dach und an den Ecken die Saeulen in Wagenfarbe.
    vorne/hinten = wie weit die Scheiben oben nach innen geneigt sind."""
    oben = [(x0 + hinten, y0 + seite), (x1 - vorne, y0 + seite), (x1 - vorne, y1 - seite), (x0 + hinten, y1 - seite)]
    unten = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    h.add(huelle([(x, y, z0) for x, y in unten] + [(x, y, z1) for x, y in oben], "autoglas"))
    fase_kiste(h, x0 + hinten - 0.3, x1 - vorne + 0.3, y0 + seite - 0.3, y1 - seite + 0.3, z1, z1 + 1.0, 0.4, mat)
    for (ux, uy), (ox, oy) in zip(unten, oben):                       # Saeulen
        balken(h, (ux, uy, z0), (ox, oy, z1 + 0.3), 0.55, 0.5, mat)
    mx = (x0 + x1) / 2
    for y, oy in ((y0, y0 + seite), (y1, y1 - seite)):              # B-Saeule
        balken(h, (mx, y, z0), (mx - 0.2, oy, z1 + 0.3), 0.5, 0.45, mat)
    if kaputt:                                                         # Loch in der Frontscheibe
        h.deko(x1 - vorne - 0.6, y0 + 3, z0 + 1.5, x1 + 0.6, y0 + 7, z1 - 1, "glas_kaputt")


def raeder(h, xs, y0, y1, r=3.6, breite=2.6, platt=()):
    """Raeder an beiden Seiten, leicht unter die Karosserie gesetzt; platt = Indizes mit plattem Reifen."""
    for i, x in enumerate(xs):
        for y in (y0 + breite / 2 - 0.6, y1 - breite / 2 + 0.6):
            rr = r * (0.88 if i in platt else 1.0)
            rad(h, x, y, rr, rr, breite, mat="reifen")
            aussen = y0 - 0.65 if y < (y0 + y1) / 2 else y1 + 0.65
            rad(h, x, aussen, rr * 0.45, rr * 0.45, 0.4, mat="blech")


def lichter(h, x_front, x_heck, y0, y1, z, front="gelb"):
    for y in (y0 + 1.0, y1 - 3.0):
        h.box(x_front - 0.3, y, z, x_front + 0.5, y + 2.0, z + 1.6, front)
        h.box(x_heck - 0.5, y, z, x_heck + 0.3, y + 2.0, z + 1.4, "rot")


def stossstangen(h, x_front, x_heck, y0, y1, z0=3.0, z1=5.2, mat="blech"):
    h.box(x_front - 0.5, y0 + 0.3, z0, x_front + 1.2, y1 - 0.3, z1, mat)
    h.box(x_heck - 1.2, y0 + 0.3, z0, x_heck + 0.5, y1 - 0.3, z1, mat)
    h.box(x_front + 1.2, (y0 + y1) / 2 - 2.2, z0 + 0.4, x_front + 1.4, (y0 + y1) / 2 + 2.2, z1 - 0.3, "leinen")   # Kennzeichen


def spiegel(h, x, y0, y1, z, mat):
    for y, d in ((y0, -1.6), (y1, 1.6)):
        h.box(x - 0.8, y + min(0, d), z, x + 0.4, y + max(0, d), z + 1.4, mat)


def autowrack():
    """Rostiger Pickup: kantige Kabine, lange Motorhaube mit Kuehlergrill, Ladeflaeche mit Kiste,
    Reserverad und Kanister, heruntergeklappte Heckklappe, ein platter Reifen."""
    h = Haus("autowrack", 44, 18, seed=18)
    h.skala = 1.3                                      # Fahrzeuge im Verhaeltnis zur 32-px-Figur
    L, B = 44, 17
    fase_kiste(h, 16, L, 0, B, 3, 11, 1.3, "lack", vorne_tiefer=0.8)                 # Front + Motorhaube
    fase_kiste(h, 0, 16.5, 0, B, 3, 8, 0.6, "lack")                                  # Ladeflaeche (Boden)
    for y in (0, B - 1.2):                                                        # Bordwaende
        fase_kiste(h, 0, 16.5, y, y + 1.2, 8, 12.5, 0.3, "lack")
    h.box(15.5, 0, 8, 16.6, B, 12.5, "lack")
    h.add(hexa([(-0.8, 0.6, 7.5), (0.2, 0.6, 7.5), (0.2, B - 0.6, 7.5), (-0.8, B - 0.6, 7.5),
                (-5.0, 0.6, 4.5), (-4.0, 0.6, 4.5), (-4.0, B - 0.6, 4.5), (-5.0, B - 0.6, 4.5)], "lack", "lack"))  # Heckklappe offen
    kabine(h, 16.6, 30, 0.6, B - 0.6, 11, 17.5, "lack", vorne=3.5, hinten=0.5, kaputt=True)
    h.box(L - 0.2, 2.5, 5.2, L + 0.5, B - 2.5, 9.8, "dunkel")                    # Kuehlergrill
    for z in (6.4, 7.8):
        h.box(L + 0.4, 2.8, z, L + 0.6, B - 2.8, z + 0.3, "blech")
    lichter(h, L, 0, 0, B, 8.2)
    stossstangen(h, L, -0.2, 0, B)
    spiegel(h, 29, 0, B, 13, "blech")
    raeder(h, (8, 35), 0, B, r=3.8, platt=(1,))
    holzkiste(h, 2, 3, b=6, t=6, hoehe=5, z=8)
    rad(h, 11.5, 12.5, 9.0, 3.0, 2.0, mat="reifen", achse="x")                    # Reserverad
    h.box(9, 3, 8, 12, 5, 12, "rot")                                              # Kanister
    return h


def auto(name="limousine", lack="lack_b"):
    """Limousine-Wrack: niedrige Karosserie, Motorhaube und Kofferraum leicht abfallend, Glaskabine mit
    geneigter Front- und Heckscheibe, eine Tuer steht offen, Frontscheibe eingeschlagen, platter Reifen."""
    h = Haus(name, 40, 16, seed=147)
    h.skala = 1.3                                      # Fahrzeuge im Verhaeltnis zur 32-px-Figur
    L, B = 40, 16
    fase_kiste(h, 0, L, 0, B, 3, 9.5, 1.4, lack, vorne_tiefer=1.0, hinten_tiefer=0.6)
    kabine(h, 10, 28, 0.4, B - 0.4, 9.5, 15.5, lack, vorne=4.5, hinten=3.5, seite=1.2, kaputt=True)
    h.add(hexa([(23.5, B, 4.0), (24.3, B, 4.0), (19.5, B + 6.5, 4.0), (18.7, B + 6.5, 4.0),
                (23.5, B, 12.5), (24.3, B, 12.5), (19.5, B + 6.5, 12.5), (18.7, B + 6.5, 12.5)], lack, lack))  # offene Tuer
    h.box(L - 0.2, 4, 5, L + 0.4, B - 4, 7.5, "dunkel")
    lichter(h, L, 0, 0, B, 6.8)
    stossstangen(h, L, 0, 0, B, 3.0, 4.8)
    spiegel(h, 26.5, 0, B, 10.5, lack)
    raeder(h, (8, 32), 0, B, r=3.4, platt=(0,))
    return h


def polizeiauto():
    """Polizeiwagen: schwarz-weiss, Lichtbalken mit Rot und Blau auf dem Dach, Front eingedrueckt."""
    h = Haus("polizeiauto", 40, 16, seed=150)
    h.skala = 1.3                                      # Fahrzeuge im Verhaeltnis zur 32-px-Figur
    L, B = 40, 16
    fase_kiste(h, 0, L, 0, B, 3, 9.5, 1.4, "lack_s", vorne_tiefer=1.0, hinten_tiefer=0.6)
    for y, d in ((-0.15, 0.5), (B - 0.35, 0.5)):                                   # weisse Tuerfelder
        h.box(11, y, 4.2, 27, y + d, 9.0, "lack_w")
    kabine(h, 10, 28, 0.4, B - 0.4, 9.5, 15.5, "lack_w", vorne=4.5, hinten=3.5, seite=1.2)
    h.box(17, 4, 16.5, 21, 12, 17.3, "dunkel")                                     # Lichtbalken
    h.box(17.3, 4.3, 17.3, 20.7, 8, 18.6, "rot")
    h.box(17.3, 8, 17.3, 20.7, 11.7, 18.6, "blaulicht")
    h.box(L - 0.2, 4, 5, L + 0.4, B - 4, 7.5, "dunkel")
    lichter(h, L, 0, 0, B, 6.8)
    stossstangen(h, L, 0, 0, B, 3.0, 4.8, mat="dunkel")
    h.box(L + 1.0, 2, 3.0, L + 2.4, B - 2, 7.5, "dunkel")                         # Rammschutz
    spiegel(h, 26.5, 0, B, 10.5, "lack_s")
    raeder(h, (8, 32), 0, B, r=3.4)
    return h


def lieferwagen():
    """Lieferwagen: hoher Kastenaufbau mit Dachtraeger, kurze Haube, geneigte Frontscheibe,
    Schiebetuer offen (dunkler Laderaum), Hecktuer aufgeklappt, rote Firmenbeschriftung."""
    h = Haus("lieferwagen", 46, 18, seed=148)
    h.skala = 1.3                                      # Fahrzeuge im Verhaeltnis zur 32-px-Figur
    L, B = 46, 18
    fase_kiste(h, 0, 34, 0, B, 3, 26, 1.6, "lack_w")                                  # Kastenaufbau
    fase_kiste(h, 33, L, 0, B, 3, 12, 1.4, "lack_w", vorne_tiefer=1.2)                 # Front
    kabine(h, 33.5, 41.5, 0.5, B - 0.5, 12, 23.5, "lack_w", vorne=4.5, hinten=0.0, seite=0.8, kaputt=True)
    h.deko(18, B - 0.6, 4, 30, B + 0.6, 23, "offen")                              # Schiebetuer offen
    h.box(8, B, 4.5, 18.5, B + 0.6, 23, "lack_w")                                 # zurueckgeschobenes Tuerblatt
    h.box(3, B - 0.3, 14, 16, B + 0.2, 17, "rot")                                 # Schriftzug-Streifen
    h.box(20, -0.2, 14, 31, 0.3, 17, "rot")
    h.add(hexa([(-0.5, B - 1, 4), (0.5, B - 1, 4), (0.5, B + 7, 4), (-0.5, B + 7, 4),
                (-0.5, B - 1, 24), (0.5, B - 1, 24), (0.5, B + 7, 24), (-0.5, B + 7, 24)], "lack_w", "lack_w"))  # Hecktuer
    h.deko(-0.6, 1, 4, 0.6, B - 1, 24, "offen")
    for y in (2, B - 2):                                                          # Dachtraeger
        h.box(2, y - 0.4, 26, 32, y + 0.4, 27, "blech")
    for x in (4, 12, 20, 28):
        h.box(x, 1.6, 26, x + 0.8, B - 1.6, 26.8, "blech")
    h.box(L - 0.2, 3.5, 5, L + 0.4, B - 3.5, 9.5, "dunkel")
    lichter(h, L, 0, 0, B, 8.5)
    stossstangen(h, L, 0, 0, B)
    spiegel(h, 40, 0, B, 17, "dunkel")
    raeder(h, (7, 38), 0, B, r=3.8)
    return h


def militaerlaster():
    """Militaerlaster: olivgruen, kantige Kabine, drei Achsen mit grossen Raedern, Ladeflaeche mit
    gewoelbter Plane auf Spriegeln, Ersatzkanister, Seilwinde vorne."""
    h = Haus("militaerlaster", 58, 20, seed=151)
    h.skala = 1.3                                      # Fahrzeuge im Verhaeltnis zur 32-px-Figur
    L, B = 58, 20
    h.box(0, 1, 5, L, B - 1, 7, "dunkel")                                          # Rahmen
    fase_kiste(h, 44, L, 0, B, 5, 15, 1.0, "lack_o", vorne_tiefer=1.5)            # Motor
    kabine(h, 44, 52, 0.4, B - 0.4, 15, 24, "lack_o", vorne=1.5, hinten=0.0, seite=0.5)
    h.box(0, 0, 7, 42, B, 9, "lack_o", oben="brett")                               # Ladeflaeche
    for y in (0, B - 1):
        h.box(0, y, 9, 42, y + 1, 13, "lack_o")
    pts = []
    for x in (0.2, 41.8):                                                          # Plane (Bogen)
        for a in np.linspace(0, math.pi, 9):
            pts.append((x, B / 2 + math.cos(a) * (B / 2 - 0.2), 13 + math.sin(a) * 9))
        pts += [(x, 0.2, 9), (x, B - 0.2, 9)]
    h.add(huelle(pts, "plane"))
    h.box(L - 0.4, 3, 6, L + 0.6, B - 3, 12, "dunkel")
    h.box(L + 0.6, 6, 6, L + 2.2, B - 6, 8.5, "blech")                             # Seilwinde
    lichter(h, L, 0, 0, B, 11)
    h.box(-0.8, 1, 5, 0.2, B - 1, 7.5, "dunkel")
    for y in (1.5, B - 4.5):                                                       # Kanister am Heck
        h.box(-2.5, y, 8, -0.4, y + 3, 13, "lack_o")
    raeder(h, (8, 17, 48), 0, B, r=4.6, breite=3.0)
    return h


DEKO = [
    (lambda: kiefer(), True), (lambda: kiefer("kiefer_klein", hoehe=0.62, breite=0.72, seed=21), True),
    (lambda: laubbaum(hoehe=1.3), True), (lambda: laubbaum("laubbaum_herbst", "laub_herbst", seed=5, hoehe=1.2), True),
    (lambda: birke(), True), (lambda: birke("birke_klein", seed=33, hoehe=0.7), True), (lambda: baum_kahl(), True),
    (lambda: busch(), False), (lambda: busch("busch_herbst", "laub_herbst", seed=8), False),
    (lambda: fels(), True), (lambda: fels("fels_gross", seed=6, gross=1.5), True),
    (baumstumpf, True), (totholz, True),
    (lambda: grasbueschel(), False), (lambda: grasbueschel("blumen", seed=9, blumen="gelb"), False),
    (lambda: grasbueschel("blumen_rot", seed=12, blumen="stoff_rot"), False),
    (lambda: zaun("zaun_x"), True), (lambda: spiegel_xy(zaun("zaun_y")), True),
    (lambda: zaun("zaun_kaputt_x", kaputt=True), True), (lambda: spiegel_xy(zaun("zaun_kaputt_y", kaputt=True)), True),
    (lambda: palisade("palisade_x"), True), (lambda: spiegel_xy(palisade("palisade_y")), True),
    (sandsaecke, True), (muellsaecke, True), (reifenstapel, True),
    (lambda: rostfass(), True), (lambda: rostfass("rostfass_liegend", liegend=True), True),
    (schrotthaufen, True), (kaputte_kiste, True), (papiermuell, False), (wegweiser, True), (autowrack, True),
]


# ---------------------------------------------------------------- Deko, Teil 2: Lagerleben und Verteidigung

def ring(h, cx, cy, r, z0, z1, mat, n=10, dicke=1.8):
    """Ring aus kurzen Balken (z.B. Brunnenrand), innen offen."""
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p0 = (cx + r * math.cos(a0), cy + r * math.sin(a0), (z0 + z1) / 2)
        p1 = (cx + r * math.cos(a1), cy + r * math.sin(a1), (z0 + z1) / 2)
        mitte = np.array(p0) * 0.5 + np.array(p1) * 0.5
        d = np.array(p1) - np.array(p0)
        d /= np.linalg.norm(d)
        q = np.array([-d[1], d[0], 0])
        e = []
        for z in (z0, z1):
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                pp = mitte + d * a * (np.linalg.norm(np.array(p1) - np.array(p0)) / 2 + 0.3) + q * b * dicke / 2
                e.append((pp[0], pp[1], z))
        h.add(hexa(e, mat, mat))


def brunnen():
    """Steinbrunnen mit Holzgestell, kleinem Schindeldach, Seilwinde und Eimer."""
    h = Haus("brunnen", 20, 16, seed=51)
    zylinder(h, 0, 0, 5.2, 0, 6, "wasser", n=10)
    ring(h, 0, 0, 6.2, 0, 9, "stein", n=10, dicke=2.2)
    for x in (-8, 8):
        h.box(x - 1, -1, 0, x + 1, 1, 27, "holz", oben="holz")
    balken(h, (-9, 0, 22), (9, 0, 22), 1.0, 1.0, "holz")             # Seilwinde
    h.box(-0.2, -0.2, 14, 0.2, 0.2, 22, "dunkel")                    # Seil
    zylinder(h, 0, 0, 1.6, 11.5, 14.5, "fass", n=8)                   # Eimer
    h.satteldach(-10, -5, 10, 5, 27, 6, "schindel", "brett", ueber=1.5, dicke=1.6, first="x")
    zylinder(h, 9, 6, 1.6, 0, 3, "fass", n=8)
    return h


def wasserturm():
    """Holz-Wasserturm: vier Beine mit Kreuzstreben, Plattform, Fass-Tank mit Kegeldach, Leiter."""
    h = Haus("wasserturm", 22, 22, seed=52)
    for sx in (-1, 1):
        for sy in (-1, 1):
            balken(h, (sx * 8, sy * 8, 0), (sx * 6, sy * 6, 42), 1.4, 1.1, "holz")
    for z0, z1 in ((4, 22), (22, 40)):                                # Kreuzstreben vorne und rechts
        balken(h, (-7.6, 7.6, z0), (6.4, 6.6, z1), 0.6, 0.6, "holz")
        balken(h, (7.6, -7.6, z0), (6.6, 6.4, z1), 0.6, 0.6, "holz")
    h.box(-9, -9, 42, 9, 9, 44, "brett", oben="brett")
    zylinder(h, 0, 0, 8, 44, 64, "fass", n=12)
    pts = [(9.5 * math.cos(a), 9.5 * math.sin(a), 64) for a in np.linspace(0, 2 * math.pi, 12, endpoint=False)]
    h.add(huelle(pts + [(0, 0, 73)], "schindel"))
    for x in (-2.5, 2.5):                                             # Leiter vorne
        balken(h, (x, 13, 0), (x, 9.5, 44), 0.5, 0.5, "holz")
    for z in range(4, 42, 5):
        y = 13 - 3.5 * z / 44
        h.box(-2.5, y - 0.3, z, 2.5, y + 0.3, z + 0.6, "holz")
    return h


def wachturm():
    """Wachturm: Beine mit Streben, Plattform mit Gelaender, Spitzdach, Leiter, Laterne."""
    h = Haus("wachturm", 20, 20, seed=53)
    for sx in (-1, 1):
        for sy in (-1, 1):
            balken(h, (sx * 8, sy * 8, 0), (sx * 7, sy * 7, 46), 1.5, 1.2, "holz")
    for z0, z1 in ((4, 24), (24, 44)):
        balken(h, (-7.8, 7.8, z0), (7.2, 7.2, z1), 0.6, 0.6, "holz")
        balken(h, (7.8, -7.8, z0), (7.2, 7.2, z1), 0.6, 0.6, "holz")
    h.box(-9, -9, 44, 9, 9, 46, "brett", oben="brett")
    gelaender(h, -9, 9, 7.5, 46, hoehe=8, abstand=3)
    for x in (-9, 7.5):                                               # Gelaender links/rechts als Bretter
        h.box(x, -9, 46, x + 1.5, 9, 47.2, "holz")
        h.box(x, -9, 52.5, x + 1.5, 9, 54, "holz")
    h.box(-9, -9, 52.5, 9, -7.5, 54, "holz")
    for sx in (-1, 1):
        for sy in (-1, 1):
            h.box(sx * 8 - 0.8, sy * 8 - 0.8, 46, sx * 8 + 0.8, sy * 8 + 0.8, 62, "holz")
    pts = [(-11, -11, 62), (11, -11, 62), (11, 11, 62), (-11, 11, 62)]
    h.add(huelle(pts + [(0, 0, 72)], "schindel"))
    for x in (-2.5, 2.5):
        balken(h, (x, 14, 0), (x, 9, 46), 0.5, 0.5, "holz")
    for z in range(4, 44, 5):
        y = 14 - 5 * z / 46
        h.box(-2.5, y - 0.3, z, 2.5, y + 0.3, z + 0.6, "holz")
    h.box(6, 8.5, 55, 8.5, 11, 59, "licht")
    return h


def zelt_sanitaet():
    """Sanitaetszelt: Stoffzelt mit rotem Kreuz am Eingang, Abspannseile, Kisten davor."""
    h = Haus("zelt_sanitaet", 22, 26, seed=54)
    e = [(-11, -12, 0), (11, -12, 0), (11, 12, 0), (-11, 12, 0), (0, -12, 19), (0, 12, 19)]
    h.add(flaechen_koerper(e, [[0, 1, 2, 3], [0, 3, 5, 4], [1, 2, 5, 4], [0, 1, 4], [3, 2, 5]],
                           ["zeltstoff"] * 5))
    h.deko(-3.8, 11.4, 0, 3.8, 12.6, 9.5, "offen")                    # Eingang
    h.deko(-2.8, 11.4, 10.5, 2.8, 12.6, 15.5, "kreuz_rot")
    h.box(-0.6, 12, 0, 0.6, 13, 21, "holz")                           # Zeltstange vorne
    for y in (-12, 12):
        balken(h, (0, y, 19), (0, y + (6 if y > 0 else -6), 0), 0.25, 0.25, "dunkel")
    for x in (-11, 11):
        balken(h, (x, 0, 2), (x + (5 if x > 0 else -5), 0, 0), 0.25, 0.25, "dunkel")
    holzkiste(h, 6, 14, b=5, t=5, hoehe=4, mat="leinen")
    h.box(7.5, 15.5, 4, 9.5, 17.5, 4.6, "rot")
    holzkiste(h, -10, 14, b=5, t=4, hoehe=5)
    return h


def werkbank():
    """Werkbank: Holzplatte mit Schraubstock, Saege, Werkzeug, Unterboden mit Kram, Kanister daneben."""
    h = Haus("werkbank", 18, 8, seed=55)
    for x in (0.5, 15.5):
        for y in (0.5, 5.5):
            h.box(x, y, 0, x + 1.5, y + 1.5, 10, "holz")
    h.box(0, 0, 10, 17, 7.5, 11.5, "brett", oben="brett")
    h.box(0.5, 0.5, 3, 16.5, 7, 4, "brett", oben="brett")
    h.box(2, 2, 11.5, 5, 5, 13.5, "blech")                            # Schraubstock
    h.box(3, 1, 12.5, 4, 2, 14.5, "blech")
    h.box(7, 2, 11.5, 14, 3, 11.9, "blech")                           # Saege
    h.box(13, 1.6, 11.5, 15, 3.4, 12.5, "holz")
    h.box(9, 4.5, 11.5, 12, 5.2, 12.1, "holz")                        # Hammer
    h.box(11.5, 4.2, 11.5, 12.5, 5.5, 12.6, "blech")
    holzkiste(h, 2, 1.5, b=4, t=4, hoehe=3, z=4)
    h.box(19, 1, 0, 22.5, 4, 6.5, "rot")                              # Kanister
    h.box(20, 2, 6.5, 21.5, 3, 7.5, "dunkel")
    return h


def heuballen():
    h = Haus("heuballen", 20, 10, seed=56)
    for x in (0, 10.5):
        h.box(x, 0, 0, x + 10, 6, 6, "heu")
    h.box(5, 0.5, 6, 15, 6.5, 12, "heu")
    h.box(-1, 8, 0, 9, 14, 6, "heu")
    for i in range(10):                                               # lose Halme
        x, y = 4 + i * 1.4, 7 + (i % 3)
        h.box(x, y, 0, x + 1.2, y + 0.3, 0.3, "heu", wirft_schatten=False)
    return h


def karren():
    """Handkarren mit zwei Holzraedern, beladen mit Saecken und einer Kiste."""
    h = Haus("karren", 24, 14, seed=57)
    h.box(0, 0, 6, 18, 11, 7.5, "brett", oben="brett")
    h.box(0, 0, 7.5, 18, 1, 10, "brett")
    h.box(0, 10, 7.5, 18, 11, 10, "brett")
    h.box(0, 0, 7.5, 1, 11, 10, "brett")
    for y in (-0.8, 11.8):
        rad(h, 8, y, 5.5, 5.5, 1.5, mat="holz")
    for y in (1.5, 9.5):                                              # Deichsel
        balken(h, (17, y, 7), (27, y, 2), 0.7, 0.5, "holz")
    h.box(5.5, -1, 5, 10.5, 12, 6, "holz")
    sack(h, 2, 2, b=6, t=4, hoehe=4)
    h.box(2, 2, 7.5, 8, 6, 11, "leinen")
    holzkiste(h, 10, 3, b=6, t=6, hoehe=5, z=7.5)
    return h


def gemuesebeet():
    """Gemuesebeet: Bretterrahmen, Erde mit Furchen, Reihen von Pflanzen und ein paar Kuerbisse."""
    h = Haus("gemuesebeet", 24, 14, seed=58)
    h.box(0, 0, 0, 24, 14, 2.5, "beet", oben="beet")
    for (a, b, c, d) in ((-0.8, -0.8, 24.8, 0.4), (-0.8, 13.6, 24.8, 14.8), (-0.8, 0, 0.4, 14), (23.6, 0, 24.8, 14)):
        h.box(a, b, 0, c, d, 3.5, "brett")
    rnd = np.random.default_rng(58)
    for reihe, y in enumerate((2.5, 6.5, 10.5)):
        for x in np.arange(2.5, 22, 3.2):
            if reihe == 2 and rnd.random() < 0.5:
                h.add(Kugel((x, y, 3.8), 1.8, "laub_herbst"))         # Kuerbis
                continue
            blattbuschel(h, (x, y, 4.2), 1.6, "laub", rnd, n=6, rmin=0.9, rmax=1.4, flach=0.8, oben=0.2)
    h.box(25.5, 4, 0, 26.5, 5, 13, "holz")                            # Schild-Stock
    return h


def waescheleine():
    """Waescheleine zwischen zwei T-Pfosten, bunte Waesche haengt daran."""
    h = Haus("waescheleine", 26, 4, seed=59)
    for x in (0, 24):
        h.box(x - 0.8, -0.8, 0, x + 0.8, 0.8, 22, "holz", oben="holz")
        h.box(x - 0.6, -2.5, 20, x + 0.6, 2.5, 21.2, "holz")
    h.box(0, 1.6, 19.6, 24, 1.9, 19.9, "dunkel")
    h.box(0, -1.9, 19.6, 24, -1.6, 19.9, "dunkel")
    x = 2.5
    for m, b, l in (("leinen", 4, 7), ("stoff_rot", 3, 9), ("fass_blau", 5, 6), ("leinen", 3, 8), ("plane", 4, 7)):
        h.box(x, 1.3, 19.8 - l, x + b, 1.9, 19.8, m)
        x += b + 1
    return h


def brennfass():
    """Brennendes Oelfass als Feuerstelle."""
    h = Haus("brennfass", 8, 8, seed=60)
    fass(h, 0, 0, r=3.4, hoehe=9.5, mat="fass_rost")
    rnd = np.random.default_rng(60)
    for _ in range(7):
        x, y = rnd.uniform(-2.2, 1.5), rnd.uniform(-2.2, 1.5)
        b = rnd.uniform(0.9, 1.6)
        h.box(x, y, 9.5, x + b, y + b, 9.5 + rnd.uniform(4, 10), "flamme", wirft_schatten=False)
    holzstapel(h, 5, -3, laenge=6, lagen=2)
    return h


def barrikade():
    """Spanischer Reiter: liegender Stamm, durch den angespitzte Pfaehle kreuzweise gesteckt sind."""
    h = Haus("barrikade", 22, 12, seed=61)
    balken(h, (0, 0, 6), (22, 0, 6), 1.6, 1.6, "rinde")
    for x in (2.5, 11, 19.5):
        balken(h, (x, -7, 0), (x, 7, 13), 1.0, 0.25, "holz")
        balken(h, (x + 1.2, 7, 0), (x + 1.2, -7, 13), 1.0, 0.25, "holz")
    return h


def graeber():
    """Drei Graeber: Erdhuegel mit Holzkreuzen, auf einem liegen Blumen."""
    h = Haus("graeber", 24, 14, seed=62)
    rnd = np.random.default_rng(62)
    for i, x in enumerate((0, 9, 18)):
        klumpen(h, x + 3, 6, 0.5, 3.5, 6.5, 2.2, "erde_haufen", n=14, seed=70 + i, boden=0)
        hoehe = 14 + rnd.uniform(-2, 2)
        schief = rnd.uniform(-1.2, 1.2)
        balken(h, (x + 3, -0.5, 0), (x + 3 + schief, -0.5, hoehe), 0.7, 0.6, "holz")
        h.box(x + 0.5 + schief * 0.7, -1.2, hoehe - 5, x + 5.5 + schief * 0.7, 0.2, hoehe - 3.8, "holz")
    for j in range(4):
        h.box(11 + j * 0.8, 4 + j * 0.5, 2.2, 11.8 + j * 0.8, 4.8 + j * 0.5, 3, "gelb" if j % 2 else "stoff_rot")
    return h


def plumpsklo():
    """Plumpsklo: schmale Bretterbude mit Pultdach und Tuer."""
    h = Haus("plumpsklo", 10, 10, seed=63)
    h.box(0, 0, 0, 10, 10, 1, "brett", oben="brett")
    h.box(0, 0, 1, 10, 10, 25, "bretter_senk")
    h.tuer("y", 10, 2, 1, 6, 19, art="tuer", rahmen="holz")
    h.pultdach(-1.5, -1.5, 11.5, 12.5, 29, 25, "schindel", kante="holz")
    h.box(4, 9.4, 16, 6, 10.6, 18, "dunkel")                         # Guckloch
    return h


def kistenstapel():
    """Gestapelte Kisten und Faesser, halb mit einer Plane abgedeckt."""
    h = Haus("kistenstapel", 18, 14, seed=64)
    holzkiste(h, 0, 0, b=7, t=7, hoehe=7)
    holzkiste(h, 7.5, 0, b=7, t=7, hoehe=7)
    holzkiste(h, 3.5, 0.5, b=7, t=6, hoehe=6, z=7)
    holzkiste(h, 0, 8, b=6, t=5, hoehe=5, mat="holz")
    fass(h, 12, 11, mat="fass_blau")
    h.add(hexa([(-1, -1, 13.2), (11.5, -1, 13.2), (11.5, 7.5, 13.2), (-1, 7.5, 13.2),
                (-1, -1, 14), (11.5, -1, 14), (11.5, 7.5, 14), (-1, 7.5, 14)], "plane", "plane"))
    h.add(hexa([(-1, 7.5, 13.2), (11.5, 7.5, 13.2), (11.5, 9, 2), (-1, 9, 2),
                (-1, 7.5, 14), (11.5, 7.5, 14), (11.5, 9.8, 2), (-1, 9.8, 2)], "plane", "plane"))
    return h


def generator():
    """Alter Notstrom-Generator im Rohrrahmen, Auspuff, Kabel, Benzinkanister."""
    h = Haus("generator", 16, 10, seed=65)
    h.box(0, 0, 0, 14, 9, 1.5, "blech")
    h.box(1, 1, 1.5, 13, 8, 10, "lack")
    h.deko(2, 7.4, 3, 7, 8.6, 8, "offen")                             # Lueftungsgitter
    h.box(8.5, 7.6, 4, 12, 8.4, 8, "blech")
    for x in (0, 13):
        for y in (0, 8):
            h.box(x, y, 1.5, x + 1, y + 1, 12, "dunkel")
    h.box(0, 0, 11, 14, 1, 12, "dunkel")
    h.box(0, 8, 11, 14, 9, 12, "dunkel")
    zylinder(h, 3, 4.5, 0.8, 10, 16, "dunkel", n=6)                    # Auspuff
    h.box(16, 2, 0, 19.5, 5, 6.5, "rot")
    balken(h, (14, 6, 2), (22, 9, 0.3), 0.3, 0.3, "dunkel")           # Kabel
    return h


DEKO2 = [(brunnen, True), (wasserturm, True), (wachturm, True), (zelt_sanitaet, True), (werkbank, True),
         (heuballen, True), (karren, True), (gemuesebeet, True), (waescheleine, True), (brennfass, True),
         (barrikade, True), (graeber, True), (plumpsklo, True), (kistenstapel, True), (generator, True)]


# ---------------------------------------------------------------- Rustikale Haeuser fuer den Weiler

def bauernhaus():
    """Bauernhaus mit dickem Strohdach (tief heruntergezogen), Fachwerk, Kamin, kleinen hellen Fenstern,
    Bank und Blumenkaesten vor dem Haus."""
    h = Haus("bauernhaus", 44, 30, seed=81)
    W, T = 44, 30
    h.box(-1, -1, 0, W + 1, T + 1, 4, "stein")
    h.box(0, 0, 4, W, T, 30, "verputz")
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.3, y - 1.3, 4, x + 1.3, y + 1.3, 30, "holz", oben="holz")
    for x in (14, 30):
        h.box(x - 1, T - 0.6, 4, x + 1, T + 0.8, 30, "holz")
    h.box(-0.8, -0.8, 28, W + 0.8, T + 0.8, 30.5, "holz")
    h.satteldach(0, 0, W, T, 30, 24, "stroh", "verputz", ueber=4, dicke=3.5, kante="stroh", first="y")
    h.box(30, 8, 44, 36, 14, 64, "stein")
    h.box(29.5, 7.5, 64, 36.5, 14.5, 65.5, "stein")
    h.fenster("y", T, 19, 38, 6, 6, art="fenster_licht", rahmen="holz")
    h.tuer("y", T, 18, 4, 9, 20, art="tuer", rahmen="holz")
    for u in (5, 33):
        h.fenster("y", T, u, 13, 7, 8, art="fenster_licht", rahmen="holz")
        h.box(u - 0.5, T, 10.5, u + 7.5, T + 3, 12.5, "brett")        # Blumenkasten
        for i in range(4):
            h.add(Kugel((u + 0.8 + i * 1.9, T + 1.5, 13.4), 1.1, "stoff_rot" if i % 2 else "gelb"))
    h.fenster("x", W, 11, 13, 7, 8, art="fenster_licht", rahmen="holz")
    h.box(16, T + 2, 0, 28, T + 5, 4.5, "holz", oben="brett")        # Bank
    h.box(17, T + 2, 0, 18, T + 5, 4, "holz")
    fass(h, W + 4, T + 2, mat="fass")
    holzstapel(h, -9, 4, laenge=18, lagen=3)
    return h


def scheune_holz():
    """Grosse Holzscheune: senkrechte Bretter, hohes Schindeldach, offenes Tor mit Heu drinnen, Heuluke."""
    h = Haus("scheune_holz", 54, 34, seed=82)
    W, T = 54, 34
    h.box(-1, -1, 0, W + 1, T + 1, 2, "stein")
    h.box(0, 0, 2, W, T, 30, "bretter_senk")
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.4, y - 1.4, 2, x + 1.4, y + 1.4, 30, "holz", oben="holz")
    h.satteldach(0, 0, W, T, 30, 22, "schindel", "bretter_senk", ueber=3, dicke=2.4, kante="holz", first="x")
    h.deko(18, T - 0.6, 2, 36, T + 0.6, 26, "offen")                 # Tor offen
    h.box(16.5, T - 0.5, 26, 37.5, T + 1, 27.5, "holz")
    h.box(16.5, T - 0.5, 2, 18, T + 1, 26, "holz")
    h.box(36, T - 0.5, 2, 37.5, T + 1, 26, "holz")
    for x in (19, 26):                                               # Heu im Tor
        h.box(x, T - 6, 2, x + 6, T - 1, 7, "heu")
    h.box(8, T + 0.5, 2, 17, T + 2, 26, "bretter_senk")              # aufgeschobenes Torblatt
    h.add(hexa([(8.5, T + 0.6, 4), (16.5, T + 0.6, 24), (16.5, T + 1.6, 24), (8.5, T + 1.6, 4),
                (8.5, T + 0.6, 5.5), (16.5, T + 0.6, 25.5), (16.5, T + 1.6, 25.5), (8.5, T + 1.6, 5.5)], "holz", "holz"))
    h.tuer("x", W, 13, 34, 8, 9, art="offen", rahmen="holz")         # Heuluke im Giebel
    for x in (W + 2, W + 9):
        h.box(x, 4, 0, x + 6, 10, 6, "heu")
    h.box(W + 5, 5, 6, W + 11, 11, 12, "heu")
    karren_klein = [(W + 3, T + 6)]
    for x, y in karren_klein:
        h.box(x, y, 3, x + 10, y + 6, 4.5, "brett", oben="brett")
        rad(h, x + 5, y - 0.5, 3, 3, 1, mat="holz")
        rad(h, x + 5, y + 6.5, 3, 3, 1, mat="holz")
    return h


def kapelle():
    """Kleine Steinkapelle: Giebel nach vorne, steiles Schindeldach, Glockentuermchen, Rundfenster,
    Holztuer, Kreuz auf dem Turm. Ein paar Grabkreuze daneben."""
    h = Haus("kapelle", 26, 40, seed=83)
    W, T = 26, 40
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    h.box(0, 0, 3, W, T, 34, "stein")
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.5, y - 1.5, 3, x + 1.5, y + 1.5, 34, "stein", oben="stein")
    h.satteldach(0, 0, W, T, 34, 22, "schindel", "stein", ueber=2.5, dicke=2.2, kante="holz", first="y")
    # Glockenturm auf dem vorderen Giebel
    h.box(9, T - 8, 50, 17, T, 64, "bretter_senk")
    h.deko(10.5, T - 0.6, 55, 15.5, T + 0.6, 62, "offen")
    h.box(12, T - 1.5, 57, 14, T, 59, "fass_rost")                    # Glocke
    h.add(huelle([(8, T - 9, 64), (18, T - 9, 64), (18, T + 1, 64), (8, T + 1, 64), (13, T - 4, 76)], "schindel"))
    h.box(12.5, T - 4.5, 76, 13.5, T - 3.5, 84, "holz")
    h.box(10.5, T - 4.5, 80, 15.5, T - 3.5, 81, "holz")
    h.tuer("y", T, 9, 3, 8, 20, art="tuer", rahmen="holz")
    h.fenster("y", T, 10.5, 27, 5, 6, art="fenster_licht", rahmen="stein")
    for z in (9, 22):
        h.fenster("x", W, 8, z, 4, 8, art="fenster_licht", rahmen="stein")
        h.fenster("x", W, 26, z, 4, 8, art="fenster_licht", rahmen="stein")
    h.box(6, T, 0, 20, T + 5, 2, "stein", oben="stein")
    for i, y in enumerate((6, 16, 26)):
        balken(h, (W + 7, y, 0), (W + 7, y, 12 + i), 0.6, 0.5, "holz")
        h.box(W + 4.5, y - 0.5, 8 + i, W + 9.5, y + 0.5, 9 + i, "holz")
        klumpen(h, W + 7, y + 4, 0.4, 2.5, 4.5, 1.6, "erde_haufen", n=12, seed=90 + i, boden=0)
    return h


def jagdhuette():
    """Jagdhuette aus Rundholz: liegende Staemme, Moosdach, kleine Veranda, Geweih ueber der Tuer, Brennholz."""
    h = Haus("jagdhuette", 30, 24, seed=84)
    W, T = 30, 24
    for i in range(10):                                              # liegende Staemme, abwechselnd
        z = 1 + i * 2.6
        balken(h, (-2, 0, z), (W + 2, 0, z), 1.4, 1.4, "rinde")
        balken(h, (-2, T, z), (W + 2, T, z), 1.4, 1.4, "rinde")
        balken(h, (0, -2, z + 1.3), (0, T + 2, z + 1.3), 1.4, 1.4, "rinde")
        balken(h, (W, -2, z + 1.3), (W, T + 2, z + 1.3), 1.4, 1.4, "rinde")
    h.box(0.5, 0.5, 0, W - 0.5, T - 0.5, 27, "holz")                  # Fuellung innen
    h.satteldach(0, 0, W, T, 27, 14, "dachpappe", "holz", ueber=3, dicke=2, kante="rinde", first="x")
    h.box(20, 7, 30, 24, 11, 48, "stein")
    h.tuer("y", T + 1.4, 11, 1, 8, 18, art="tuer", rahmen="holz")
    h.fenster("y", T + 1.4, 22, 9, 5, 5, art="fenster_licht", rahmen="holz")
    h.box(4, T + 1.4, 0, 26, T + 8, 1.5, "brett", oben="brett")
    for x in (13.5, 16.5):                                           # Geweih
        balken(h, (15, T + 1.6, 21), (x + (x - 15) * 2, T + 2.5, 25), 0.4, 0.3, "leinen")
    holzstapel(h, W + 3, 3, laenge=16, lagen=3)
    h.box(W + 3, T + 2, 0, W + 7, T + 6, 4, "rinde", oben="brett")    # Hackklotz
    balken(h, (W + 5, T + 4, 4), (W + 7, T + 5, 9), 0.4, 0.4, "holz")
    return h


HAEUSER_RUSTIKAL = [bauernhaus, scheune_holz, kapelle, jagdhuette]


# ---------------------------------------------------------------- Deko, Teil 3: Landschaft

def feldmauer(name="feldmauer"):
    """Trockenmauer aus Feldsteinen, eine Kachel lang (entlang x): Mauerkern plus unregelmaessige Decksteine."""
    h = Haus(name, ZAUN_L, 4, seed=91)
    rnd = np.random.default_rng(91)
    h.box(0, -1.8, 0, ZAUN_L, 1.8, 7.5, "feldstein", oben="feldstein")
    x = 0.4
    while x < ZAUN_L - 1:
        b = rnd.uniform(2.2, 3.2)
        klumpen(h, x + b / 2, rnd.uniform(-0.3, 0.3), 7.6, b / 2 + 0.2, 1.9, 1.3, "fels", n=10,
                seed=int(x * 10) + 7)
        x += b
    return h


def felswand(name="felswand", seed=92):
    """Felswand: hohe, zerklueftete Felsen, eine Kachel breit, mit Moos und Gras oben."""
    h = Haus(name, ZAUN_L, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    for i in range(4):
        x = ZAUN_L * (i + 0.5) / 4 + rnd.uniform(-1, 1)
        hz = rnd.uniform(22, 34)
        pts = []
        for z in (0, hz * 0.5, hz):
            breite = (5.5 if z == 0 else 4.2 if z < hz else 2.6) * rnd.uniform(0.85, 1.15)
            for k in range(6):
                a = math.radians(60 * k + rnd.uniform(-15, 15))
                pts.append((x + breite * 0.75 * math.cos(a), 1.2 * breite * math.sin(a) * 0.8,
                            z + (rnd.uniform(-2, 2) if z > 0 else 0)))
        h.add(huelle(pts, "fels"))
        blattbuschel(h, (x, 0, hz + 0.5), 2.5, "laub", rnd, n=5, rmin=0.8, rmax=1.4, flach=0.4)
    return h


def felsbrocken():
    """Gruppe grosser Felsbrocken."""
    h = Haus("felsbrocken", 24, 20, seed=93)
    for i, (x, y, r, hz) in enumerate(((0, 0, 9, 11), (12, 4, 7, 8), (5, 11, 5.5, 6), (16, -4, 4, 4))):
        klumpen(h, x, y, hz * 0.45, r, r * 0.8, hz * 0.6, "fels", n=16, seed=200 + i, boden=0)
    return h


def schilf():
    """Schilf mit braunen Rohrkolben (am Ufer, auch im flachen Wasser)."""
    h = Haus("schilf", 10, 10, seed=94)
    rnd = np.random.default_rng(94)
    for i in range(22):
        x, y = rnd.uniform(-5, 5), rnd.uniform(-5, 5)
        hz = rnd.uniform(10, 20)
        dx, dy = rnd.uniform(-2, 2), rnd.uniform(-2, 2)
        balken(h, (x, y, 0), (x + dx, y + dy, hz), 0.45, 0.25, "schilf", wirft_schatten=False)
        if i % 4 == 0:
            balken(h, (x + dx * 0.95, y + dy * 0.95, hz - 3.5), (x + dx, y + dy, hz - 0.5), 0.8, 0.8, "rinde",
                   wirft_schatten=False)
    return h


def seerosen():
    """Seerosenblaetter mit zwei Blueten (liegt auf dem Wasser)."""
    h = Haus("seerosen", 12, 12, seed=95)
    rnd = np.random.default_rng(95)
    for i in range(6):
        x, y = rnd.uniform(-5, 5), rnd.uniform(-5, 5)
        zylinder(h, x, y, rnd.uniform(1.8, 2.8), 0, 0.3, "laub", n=8)
    for x, y in ((1, 1), (-3, -2)):
        h.add(Kugel((x, y, 0.9), 0.9, "leinen"))
        h.add(Kugel((x, y, 1.3), 0.45, "gelb"))
    return h


def steg():
    """Holzsteg: Bretter auf Pfaehlen, zwei Kacheln lang (entlang x), ins Wasser hinaus."""
    h = Haus("steg", 2 * ZAUN_L, 8, seed=96)
    L = 2 * ZAUN_L
    h.box(0, -4, 2.5, L, 4, 3.6, "brett", oben="brett")
    for x in (1, L / 2, L - 1):
        for y in (-3.5, 3.5):
            zylinder(h, x, y, 0.8, -2, 5 if x == L - 1 else 2.6, "rinde", n=6)
    holzkiste(h, L - 6, -3, b=4, t=4, hoehe=3.5, z=3.6)
    return h


def ruderboot():
    """Kleines Ruderboot (liegt im Wasser am Steg)."""
    h = Haus("ruderboot", 20, 9, seed=97)
    pts = []
    for x, b in ((0, 1.2), (4, 3.6), (10, 4.4), (16, 3.8), (20, 0.8)):
        for y in (-b, b):
            pts.append((x, y, 4.5 if x in (0, 20) else 3.5))
        pts.append((x, 0, 0.3))
    h.add(huelle(pts, "brett"))
    h.box(3, -3, 3.4, 17, 3, 3.6, "dunkel")                          # Innenraum (Schatten)
    for x in (6, 13):
        h.box(x, -3.4, 3.6, x + 2, 3.4, 4.3, "holz")
    balken(h, (8, 2, 4.5), (17, 6, 3.5), 0.4, 0.4, "holz")           # Ruder
    return h


def bruecke():
    """Holzbruecke fuer den Weg ueber den Bach: 4 Kacheln lang (entlang x), 3 breit, mit Gelaender."""
    L, B = 4 * ZAUN_L, 3 * ZAUN_L
    h = Haus("bruecke", L, B, seed=98)
    h.box(0, 0, 2.5, L, B, 4, "brett", oben="brett")
    for y in (1, B - 1):
        balken(h, (0, y, 1.5), (L, y, 1.5), 1.2, 1.2, "rinde")
    for y in (0.5, B - 2):
        for x in np.arange(1, L, L / 4):
            h.box(x, y, 4, x + 1.5, y + 1.5, 12, "holz", oben="holz")
        h.box(0, y, 10.5, L, y + 1.5, 12, "holz")
    return h


def vogelscheuche():
    h = Haus("vogelscheuche", 8, 8, seed=99)
    balken(h, (0, 0, 0), (0, 0, 24), 0.7, 0.6, "holz")
    balken(h, (-7, 0, 17), (7, 0, 17), 0.6, 0.6, "holz")
    h.box(-3, -1.8, 9, 3, 1.8, 18, "stoff_rot")                       # Hemd
    h.box(-7, -1.2, 15.5, -3, 1.2, 18, "stoff_rot")
    h.box(3, -1.2, 15.5, 7, 1.2, 18, "stoff_rot")
    h.add(Kugel((0, 0, 21), 2.3, "leinen"))                           # Kopf (Sack)
    zylinder(h, 0, 0, 4, 22.8, 23.6, "stroh", n=10)                    # Hut
    zylinder(h, 0, 0, 2.2, 23.6, 26, "stroh", n=8)
    for x in (-7.5, 7.5):
        h.box(x - 0.6, -0.6, 14, x + 0.6, 0.6, 15.5, "heu")
    return h


def bienenstoecke():
    h = Haus("bienenstoecke", 16, 8, seed=100)
    for i, x in enumerate((0, 8)):
        h.box(x, 0, 0, x + 6, 6, 3, "holz")
        h.box(x + 0.4, 0.4, 3, x + 5.6, 5.6, 10 - i, "brett_neu" if i else "brett")
        h.box(x - 0.3, -0.3, 10 - i, x + 6.3, 6.3, 11.2 - i, "schindel")
        h.box(x + 2, 5.6, 4, x + 4, 6.2, 4.8, "dunkel")
    return h


def huehnerstall():
    h = Haus("huehnerstall", 16, 12, seed=101)
    for x in (0, 10):
        for y in (0, 8):
            h.box(x, y, 0, x + 1.2, y + 1.2, 6, "holz")
    h.box(0, 0, 6, 11.2, 9.2, 14, "bretter_senk")
    h.pultdach(-1, -1, 12.2, 10.5, 17, 14, "schindel", kante="holz")
    h.deko(4, 9.0, 7, 7, 9.4, 10, "offen")
    h.add(hexa([(4, 9.2, 6), (7, 9.2, 6), (7, 14, 0), (4, 14, 0),
                (4, 9.2, 6.6), (7, 9.2, 6.6), (7, 14, 0.6), (4, 14, 0.6)], "brett", "brett"))
    rnd = np.random.default_rng(101)
    for i in range(3):                                               # Huehner
        x, y = 13 + rnd.uniform(-2, 3), 4 + i * 3
        h.add(Kugel((x, y, 2.2), 1.8, "leinen"))
        h.add(Kugel((x + 1.4, y, 4), 1.0, "leinen"))
        h.add(Kugel((x + 2.2, y, 4.1), 0.4, "gelb"))
        h.add(Kugel((x + 1.5, y, 5), 0.45, "rot"))
    return h


def pilze():
    h = Haus("pilze", 6, 6, seed=102)
    rnd = np.random.default_rng(102)
    for i in range(6):
        x, y = rnd.uniform(-3, 3), rnd.uniform(-3, 3)
        hz = rnd.uniform(1.5, 3)
        zylinder(h, x, y, 0.4, 0, hz, "leinen", n=6)
        h.add(Kugel((x, y, hz + 0.2), rnd.uniform(0.8, 1.4), "pilz"))
    return h


def laubhaufen():
    h = Haus("laubhaufen", 10, 8, seed=103)
    rnd = np.random.default_rng(103)
    blattbuschel(h, (0, 0, 0.5), 5, "laub_herbst", rnd, n=40, rmin=0.9, rmax=1.5, flach=0.35, oben=0.15)
    return h


def wegkreuz():
    """Wegkreuz / Bildstock: Holzkreuz mit kleinem Dach, Kerzen und Blumen davor."""
    h = Haus("wegkreuz", 8, 8, seed=104)
    h.box(-2.5, -2.5, 0, 2.5, 2.5, 3, "stein", oben="stein")
    balken(h, (0, 0, 3), (0, 0, 28), 0.8, 0.7, "holz")
    h.box(-5, -0.6, 20, 5, 0.6, 21.5, "holz")
    h.add(hexa([(-4, -2, 28), (4, -2, 28), (4, 2, 28), (-4, 2, 28),
                (-4, -2, 29), (4, -2, 29), (4, 2, 29), (-4, 2, 29)], "schindel", "holz"))
    for x in (-1.5, 1.5):
        zylinder(h, x, 2.2, 0.5, 3, 5, "leinen", n=6)
        h.box(x - 0.2, 2, 5, x + 0.2, 2.4, 5.8, "licht")
    h.add(Kugel((0, 3.5, 3.5), 0.8, "stoff_rot"))
    return h


def holzhaufen():
    h = Haus("holzhaufen", 18, 10, seed=105)
    for lage in range(3):
        for i in range(5 - lage):
            y = i * 3.2 + lage * 1.6
            balken(h, (0, y + 1.5, 1.5 + lage * 2.8), (16, y + 1.5, 1.5 + lage * 2.8), 1.5, 1.5, "rinde")
    return h


def steinhaufen():
    h = Haus("steinhaufen", 10, 10, seed=106)
    rnd = np.random.default_rng(106)
    for i in range(9):
        klumpen(h, rnd.uniform(-4, 4), rnd.uniform(-4, 4), rnd.uniform(1, 3), rnd.uniform(1.5, 2.8),
                rnd.uniform(1.5, 2.5), 1.6, "stein", n=10, seed=300 + i, boden=0)
    return h


DEKO3 = [(lambda: feldmauer("feldmauer_x"), True), (lambda: spiegel_xy(feldmauer("feldmauer_y")), True),
         (lambda: felswand("felswand_x"), True), (lambda: spiegel_xy(felswand("felswand_y", seed=97)), True),
         (felsbrocken, True), (schilf, False), (seerosen, False), (steg, False), (ruderboot, False),
         (bruecke, False), (vogelscheuche, True), (bienenstoecke, True), (huehnerstall, True),
         (pilze, False), (laubhaufen, False), (wegkreuz, True), (holzhaufen, True), (steinhaufen, True)]


# ---------------------------------------------------------------- Spielobjekte: Waende, Tueren, Barrikaden, Pickups
# Waende/Tueren/Fenster sind eine Kachel lang (entlang x, Variante _y gespiegelt) und passen aneinander.
# Alles liegt in art/haeuser_iso/spiel/.

WAND_H = 24.0                    # Wandhoehe (Modell-Einheiten, x1.4 = ~34 px)


def _wandstueck(h, x0, x1, z0=0.0, z1=WAND_H, mat="bretter_senk"):
    h.box(x0, -1.2, z0, x1, 1.2, z1, mat)


def _wandrahmen(h):
    """Pfosten am Anfang und Rahmenbalken oben (gemeinsam fuer Wand, Tuer, Fenster)."""
    L = ZAUN_L
    h.box(-0.9, -1.5, 0, 0.9, 1.5, WAND_H + 0.6, "holz", oben="holz")
    h.box(-0.2, -1.6, WAND_H - 1.5, L + 0.2, 1.6, WAND_H + 0.5, "holz")
    h.box(-0.2, -1.6, 0, L + 0.2, 1.6, 1.2, "stein", oben="stein")


def wand(name="wand"):
    """Gerade Bretterwand, eine Kachel."""
    h = Haus(name, ZAUN_L, 3, seed=110)
    _wandstueck(h, 0, ZAUN_L, 1.2, WAND_H - 1.5)
    _wandrahmen(h)
    return h


def tuer(name="tuer", offen=False):
    """Kaufbare Tuer in der Wand: Bretter-Tuerblatt mit Z-Strebe, Kette und Vorhaengeschloss.
    offen=True: das Blatt ist nach vorne aufgeschwungen, der Durchgang ist frei."""
    h = Haus(name, ZAUN_L, 3, seed=111)
    L = ZAUN_L
    t0, t1, th = 1.6, L - 1.4, 18.5
    _wandstueck(h, 0, t0, 1.2, WAND_H - 1.5)
    _wandstueck(h, t1, L, 1.2, WAND_H - 1.5)
    _wandstueck(h, t0, t1, th + 1.2, WAND_H - 1.5)
    _wandrahmen(h)
    h.box(t0 - 0.6, -1.5, 1.2, t0, 1.5, th + 1.2, "holz")             # Zarge
    h.box(t1, -1.5, 1.2, t1 + 0.6, 1.5, th + 1.2, "holz")
    h.box(t0 - 0.6, -1.5, th + 1.2, t1 + 0.6, 1.5, th + 2.2, "holz")
    if not offen:
        h.box(t0, -0.5, 1.2, t1, 0.5, th + 1.2, "tuerbretter")
        for z in (4, th - 2.5):                                        # Querriegel vorne
            h.box(t0 + 0.3, 0.5, z, t1 - 0.3, 1.1, z + 1.4, "holz")
        h.add(hexa([(t0 + 0.6, 0.5, 5.4), (t0 + 2.0, 0.5, 5.4), (t1 - 0.4, 0.5, th - 2.5), (t1 - 1.8, 0.5, th - 2.5),
                    (t0 + 0.6, 1.1, 5.4), (t0 + 2.0, 1.1, 5.4), (t1 - 0.4, 1.1, th - 2.5), (t1 - 1.8, 1.1, th - 2.5)],
                   "holz", "holz"))
        mx = (t0 + t1) / 2
        for i in range(5):                                             # Kette quer ueber die Tuer
            x = t0 + 0.6 + i * (t1 - t0 - 1.2) / 4
            h.add(Kugel((x, 1.4, 11 - abs(x - mx) * 0.25), 0.45, "blech"))
        h.box(mx - 0.9, 1.1, 8.6, mx + 0.9, 1.9, 10.6, "gold")         # Vorhaengeschloss
    else:
        # Blatt um die linke Angel nach vorne (+y) gedreht
        h.box(t0, 0.4, 1.2, t0 + 1.0, 0.4 + (t1 - t0), th + 1.2, "tuerbretter")
        for z in (4, th - 2.5):
            h.box(t0 + 1.0, 0.7, z, t0 + 1.6, 0.4 + (t1 - t0) - 0.3, z + 1.4, "holz")
        h.box(t0 + 1.6, 4.5, 0, t0 + 2.2, 5.1, 0.5, "blech")            # Kette liegt am Boden
    return h


# Bretter einer Barrikade: (Mitte x, Hoehe z, Neigung) - in der Reihenfolge, in der sie angenagelt werden
BRETTER = [(5.7, 7.5, 0.0), (5.7, 14.5, 0.08), (5.7, 11.0, -0.35), (5.7, 9.5, 0.4), (5.7, 16.5, -0.12)]


def fenster(name="fenster", bretter=5):
    """Fenster in der Wand (Barrikade): dunkle Oeffnung im Rahmen, 0..5 Bretter quer davor genagelt."""
    h = Haus(name, ZAUN_L, 3, seed=112)
    L = ZAUN_L
    f0, f1, fz0, fz1 = 2.0, L - 1.8, 6.0, 18.0
    _wandstueck(h, 0, L, 1.2, WAND_H - 1.5)
    _wandrahmen(h)
    h.deko(f0, -1.4, fz0, f1, 1.4, fz1, "offen")
    h.box(f0 - 0.8, -1.5, fz0 - 1.0, f1 + 0.8, 1.9, fz0, "holz")       # Fensterbank
    h.box(f0 - 0.8, -1.5, fz1, f1 + 0.8, 1.6, fz1 + 0.9, "holz")
    h.box(f0 - 0.8, -1.5, fz0, f0, 1.6, fz1, "holz")
    h.box(f1, -1.5, fz0, f1 + 0.8, 1.6, fz1, "holz")
    for i, (mx, z, neig) in enumerate(BRETTER[:bretter]):
        halb = (f1 - f0) / 2 + 1.6
        dz = math.tan(neig) * halb
        y0 = 1.6 + i * 0.15
        e = [(mx - halb, y0, z - dz - 1.1), (mx + halb, y0, z + dz - 1.1), (mx + halb, y0 + 0.8, z + dz - 1.1),
             (mx - halb, y0 + 0.8, z - dz - 1.1), (mx - halb, y0, z - dz + 1.1), (mx + halb, y0, z + dz + 1.1),
             (mx + halb, y0 + 0.8, z + dz + 1.1), (mx - halb, y0 + 0.8, z - dz + 1.1)]
        h.add(hexa(e, "brett" if i % 2 else "brett_neu", "brett"))
        for sx in (-1, 1):                                             # Naegel
            h.box(mx + sx * (halb - 0.9) - 0.25, y0 + 0.8, z + sx * dz * 0.85 - 0.25,
                  mx + sx * (halb - 0.9) + 0.25, y0 + 1.0, z + sx * dz * 0.85 + 0.25, "blech")
    if bretter < 5:                                                    # abgerissene Bretter liegen am Boden
        rnd = np.random.default_rng(112)
        for j in range(5 - bretter):
            x, y = rnd.uniform(0.5, L - 5.5), rnd.uniform(3, 7)
            a = rnd.uniform(-0.9, 0.9)
            dx, dy = math.cos(a) * 5.5, math.sin(a) * 5.5
            qx, qy = -math.sin(a) * 0.8, math.cos(a) * 0.8
            z = 0.7 * (j % 2)
            e = [(x, y, z), (x + dx, y + dy, z), (x + dx + qx, y + dy + qy, z), (x + qx, y + qy, z)]
            h.add(hexa(e + [(p[0], p[1], p[2] + 0.7) for p in e], "brett", "brett"))
    return h


def _pickup(name, seed):
    h = Haus(name, 6, 6, seed=seed)
    h.ohne_schatten = True                     # schwebt - der Schatten kommt im Spiel als eigenes Oval darunter
    h.skala = 1.7                              # gut lesbar, etwa so gross wie eine halbe Figur
    return h


def pickup_funkteil():
    """Quest-Teil: altes Funkgeraet mit Antenne, Drehknoepfen und gruenem Licht."""
    h = _pickup("pickup_funkteil", 120)
    h.box(-3, -2, 0, 3, 2, 4.5, "blech")
    h.box(-2.6, 1.9, 0.8, 0.6, 2.2, 3.8, "platine")
    for z in (1.6, 3.0):
        h.add(Kugel((1.9, 2.2, z), 0.55, "dunkel"))
    h.box(1.4, 1.9, 0.6, 2.4, 2.3, 1.0, "licht")
    balken(h, (-2, 0, 4.5), (-2.6, -0.4, 11), 0.3, 0.2, "dunkel")
    h.add(Kugel((-2.6, -0.4, 11.2), 0.5, "rot"))
    return h


def pickup_munition():
    """Max. Munition: gruene Munitionskiste mit Warnstreifen, Patronen obendrauf."""
    h = _pickup("pickup_munition", 121)
    h.box(-3.5, -2.2, 0, 3.5, 2.2, 4.5, "munition")
    h.box(-3.6, -2.3, 3.4, 3.6, 2.3, 4.0, "warnstreifen")
    h.box(-1.2, -0.5, 4.5, 1.2, 0.5, 5.2, "dunkel")
    for i in range(4):
        zylinder(h, -1.8 + i * 1.2, 1.2, 0.42, 4.5, 6.6, "gold", n=6)
        h.add(Kugel((-1.8 + i * 1.2, 1.2, 6.7), 0.4, "kupfer" if False else "fass_rost"))
    return h


def pickup_sofort_kill():
    """Sofort-Kill: Baseballschlaeger mit Naegeln, liegt schraeg."""
    h = _pickup("pickup_sofort_kill", 122)
    a0, a1 = np.array([-5.0, -2.5, 0.6]), np.array([5.0, 2.5, 1.6])
    balken(h, tuple(a0), tuple(a1), 0.45, 1.15, "brett_neu")
    d = (a1 - a0) / np.linalg.norm(a1 - a0)
    q = np.array([-d[1], d[0], 0])
    for t in (0.55, 0.7, 0.85):
        p = a0 + (a1 - a0) * t
        for sq in (-1, 1):
            balken(h, tuple(p + np.array([0, 0, 0.6])), tuple(p + q * sq * 1.6 + np.array([0, 0, 1.8])),
                   0.16, 0.1, "blech")
        balken(h, tuple(p), tuple(p + np.array([0, 0, 2.6])), 0.16, 0.1, "blech")
    balken(h, tuple(a0 - d * 0.3), tuple(a0 + d * 2.2), 0.6, 0.55, "dunkel")      # Griffband
    return h


def pickup_doppelte_punkte():
    """Doppelte Punkte: zwei Muenzstapel aus Gold."""
    h = _pickup("pickup_doppelte_punkte", 123)
    for (x, y, n) in ((-1.6, 0, 5), (1.8, 0.6, 3)):
        for i in range(n):
            zylinder(h, x + (i % 2) * 0.25, y, 1.9, i * 1.05, i * 1.05 + 0.9, "gold", n=10)
    zylinder(h, 0.3, -2.4, 1.9, 0, 0.9, "gold", n=10)
    return h


def pickup_bombe():
    """Bombe: rotes Sprengstoff-Fass mit Warnstreifen und Zuendschnur."""
    h = _pickup("pickup_bombe", 124)
    fass(h, 0, 0, r=2.8, hoehe=7.5, mat="fass_rot_band")
    zylinder(h, 0, 0, 2.95, 3.2, 4.4, "warnstreifen", n=8)
    balken(h, (0.8, 0.4, 7.5), (2.0, 1.2, 9.8), 0.25, 0.2, "dunkel")
    h.add(Kugel((2.1, 1.25, 10.0), 0.55, "licht"))
    return h


SPIEL_TEILE = [(lambda: wand("wand_x"), True), (lambda: spiegel_xy(wand("wand_y")), True),
               (lambda: tuer("tuer_x"), True), (lambda: spiegel_xy(tuer("tuer_y")), True),
               (lambda: tuer("tuer_offen_x", offen=True), False),
               (lambda: spiegel_xy(tuer("tuer_offen_y", offen=True)), False)]
for _n in range(6):
    SPIEL_TEILE.append(((lambda n=_n: fenster("fenster_x_%d" % n, n)), True))
    SPIEL_TEILE.append(((lambda n=_n: spiegel_xy(fenster("fenster_y_%d" % n, n))), True))
SPIEL_TEILE += [(pickup_funkteil, False), (pickup_munition, False), (pickup_sofort_kill, False),
                (pickup_doppelte_punkte, False), (pickup_bombe, False)]


# ---------------------------------------------------------------- Interaktive Objekte (interactable.gd)

def wandkauf(name="wandkauf"):
    """Wandkauf: Wandstueck mit Kreide-Rahmen, an zwei Haken haengt ein Gewehr, Preis darunter."""
    h = wand(name)
    L = ZAUN_L
    h.deko(1.0, 1.15, 6.0, L - 0.6, 1.4, 18.5, "kreide")
    for x in (3.0, L - 3.0):                                          # Haken
        h.box(x - 0.3, 1.2, 13.0, x + 0.3, 2.2, 13.6, "blech")
    balken(h, (3.8, 2.2, 12.6), (L - 0.8, 2.2, 15.2), 0.75, 0.6, "blech")         # Lauf
    balken(h, (0.8, 2.2, 10.8), (4.4, 2.2, 12.9), 1.3, 1.0, "brett_neu")          # Schaft
    h.box(4.8, 1.8, 9.4, 6.0, 2.7, 12.6, "dunkel")                     # Magazin
    return h


def mysterybox():
    """Mystery-Box: alte Holzkiste mit Metallecken, Deckel einen Spalt offen, Licht dringt heraus,
    leuchtendes Fragezeichen vorne und an der Seite."""
    h = Haus("mysterybox", 16, 9, seed=130)
    W, T, H = 16, 9, 12
    h.box(0, 0, 0, W, T, H, "holz")
    h.deko(3.5, T - 0.4, 1.5, 12.5, T + 0.4, 10.5, "fragezeichen")
    h.deko(W - 0.4, 1.5, 1.5, W + 0.4, 7.5, 10.5, "fragezeichen")
    for x in (0, W - 1.2):                                            # Metallecken
        for y in (0, T - 1.2):
            h.box(x - 0.1, y - 0.1, -0.1, x + 1.3, y + 1.3, H + 0.1, "blech")
    h.box(0.2, 0.2, H, W - 0.2, T - 0.2, H + 0.6, "licht")            # Lichtspalt
    h.add(hexa([(-0.2, -0.2, H + 0.6), (W + 0.2, -0.2, H + 0.6), (W + 0.2, T + 0.2, H + 1.2), (-0.2, T + 0.2, H + 1.2),
                (-0.2, -0.2, H + 1.6), (W + 0.2, -0.2, H + 1.6), (W + 0.2, T + 0.2, H + 2.2), (-0.2, T + 0.2, H + 2.2)],
               "holz", "holz"))
    return h


def upgrade_werkbank():
    """Upgrade-Werkbank: schwerer Tisch mit Amboss, Schleifstein, Schraubstock, Werkzeugwand dahinter."""
    h = Haus("upgrade_werkbank", 20, 10, seed=131)
    for x in (0.5, 17.5):
        for y in (0.5, 7.5):
            h.box(x, y, 0, x + 2, y + 2, 10, "holz")
    h.box(0, 0, 10, 20, 10, 12, "brett", oben="brett")
    h.box(0, -1, 0, 20, 0, 24, "bretter_senk")                         # Werkzeugwand
    for i, x in enumerate((2, 5, 8, 11, 14, 17)):
        h.box(x, 0, 15 + (i % 2) * 2, x + 0.8, 0.8, 20 + (i % 2) * 2, "blech" if i % 2 else "holz")
    h.add(huelle([(3, 3, 12), (9, 3, 12), (9, 7, 12), (3, 7, 12), (2, 3.5, 16), (11, 3.5, 16), (11, 6.5, 16),
                  (2, 6.5, 16), (12.5, 5, 16)], "dunkel"))                # Amboss
    rad(h, 15, 5, 15.5, 3.4, 1.2, mat="stein", achse="y")               # Schleifstein
    h.box(14.5, 4.2, 12, 15.5, 5.8, 13, "holz")
    h.box(17.5, 7, 12, 19.5, 9.5, 14, "blech")                         # Schraubstock
    return h


def stromschalter(name="stromschalter", an=False):
    """Stromschalter: Sicherungskasten an einem Pfosten, grosser Hebel, Lampe rot (aus) oder gruen (an)."""
    h = Haus(name, 8, 6, seed=132)
    h.box(-1, -1, 0, 1, 1, 26, "holz", oben="holz")
    h.box(-3.5, 1, 9, 3.5, 3.5, 19, "blech")
    h.box(-3.6, 3.4, 15.5, 3.6, 3.6, 18.8, "warnstreifen")
    w = 0.9 if an else -0.9
    balken(h, (2.0, 3.8, 12.5), (2.0 + 1.5, 4.5, 12.5 + w * 4.5), 0.35, 0.3, "dunkel")
    h.add(Kugel((2.0 + 1.5, 4.5, 12.5 + w * 4.8), 0.8, "rot"))
    h.add(Kugel((-2.0, 3.7, 12.0), 0.8, "gruen_licht" if an else "rot"))
    balken(h, (0, -1, 24), (-8, -2, 30), 0.25, 0.25, "dunkel")         # Kabel nach oben
    return h


def jukebox_iso():
    """Jukebox: schmales Holzgehaeuse mit rundem Kopf (Halbzylinder), leuchtender Bogen, Plattenfenster,
    Lautsprechergitter, Chromsockel."""
    h = Haus("jukebox_iso", 10, 7, seed=133)
    W, T = 10, 7
    h.box(0, 0, 0, W, T, 17, "holz")
    rad(h, W / 2, T / 2, 17, W / 2, T, mat="holz", achse="y")          # runder Kopf
    rad(h, W / 2, T / 2 + 0.2, 17, W / 2 - 1.0, T + 0.3, mat="licht", achse="y")
    rad(h, W / 2, T / 2 + 0.4, 17, W / 2 - 2.0, T + 0.7, mat="gelb", achse="y")
    h.box(2.2, T - 0.2, 15, W - 2.2, T + 0.7, 19.5, "glas")             # Plattenfenster
    h.deko(1.5, T - 0.5, 2.5, W - 1.5, T + 0.5, 9.5, "offen")         # Lautsprechergitter
    for x in (0.6, W - 1.4):
        h.box(x, T - 0.2, 1, x + 0.8, T + 0.5, 16.5, "rot")
    h.box(1.5, T - 0.2, 10.5, W - 1.5, T + 0.5, 12, "licht")
    h.box(-0.3, -0.3, 0, W + 0.3, T + 0.3, 1.2, "blech")
    return h


# ---------------------------------------------------------------- Tankstelle

def tankstelle_shop():
    """Tankstellen-Shop: flacher Bau, weisse Wand ueber Steinsockel, grosse (kaputte) Schaufenster,
    roter Dachrand mit Schild, Klimageraet auf dem Dach."""
    h = Haus("tankstelle_shop", 40, 28, seed=140)
    W, T, WH = 40, 28, 26
    h.box(-0.5, -0.5, 0, W + 0.5, T + 0.5, 5, "stein")
    h.box(0, 0, 5, W, T, WH, "putz")
    h.box(-1.5, -1.5, WH, W + 1.5, T + 1.5, WH + 1.5, "dachpappe", oben="dachpappe")
    h.box(-1.6, -1.6, WH + 1.5, W + 1.6, T + 1.6, WH + 5, "rot", oben="dachpappe")
    h.box(10, T + 1.6, WH + 1.8, 30, T + 2.2, WH + 4.6, "leinen")     # Schildflaeche
    h.box(12, T + 2.2, WH + 2.6, 28, T + 2.5, WH + 3.8, "rot")
    h.fenster("y", T, 2, 7, 12, 14, art="glas_kaputt", rahmen="blech")
    h.fenster("y", T, 26, 7, 12, 14, art="vernagelt", rahmen="blech")
    h.tuer("y", T, 16, 5, 7, 18, art="glas", rahmen="blech")
    h.fenster("x", W, 6, 12, 8, 8, art="glas", rahmen="blech")
    h.box(26, 6, WH + 1.5, 34, 13, WH + 6, "blech")                    # Klimageraet
    h.box(W + 1, 18, 0, W + 5, 24, 7, "blech")                         # Gasflaschen-Kaefig
    for y in (19.5, 22.5):
        zylinder(h, W + 3, y, 1.3, 0, 6.5, "lack_w", n=8)
    return h


def tankstelle_dach():
    """Tankstellendach: flaches Dach mit rot-weissem Rand auf vier Pfeilern (darunter kann man gehen)."""
    h = Haus("tankstelle_dach", 36, 22, seed=141)
    W, T = 36, 22
    for x in (3, W - 5):
        for y in (3, T - 5):
            h.box(x, y, 0, x + 2, y + 2, 30, "lack_weiss", oben="lack_weiss")
    h.box(0, 0, 30, W, T, 32, "lack_weiss", oben="dachpappe")
    h.box(-0.3, -0.3, 32, W + 0.3, T + 0.3, 35.5, "rot", oben="dachpappe")
    h.box(-0.4, -0.4, 33, W + 0.4, T + 0.4, 34, "lack_weiss")
    return h


def zapfsaeule():
    """Zapfsaeule auf Betoninsel: rote Saeule mit Anzeige, Schlauch und Zapfpistole."""
    h = Haus("zapfsaeule", 12, 8, seed=142)
    h.box(-1, -1, 0, 13, 9, 1.5, "stein", oben="stein")
    h.box(2, 1.5, 1.5, 10, 6.5, 17, "lack_w")
    h.box(2, 1.5, 6, 10, 6.6, 12, "rot")
    h.box(3.5, 6.5, 12.5, 8.5, 6.9, 15.5, "dunkel")
    h.box(4.2, 6.9, 13.2, 7.8, 7.1, 14.8, "gruen_licht")
    balken(h, (10, 4, 11), (13, 5.5, 3), 0.4, 0.4, "dunkel")
    balken(h, (13, 5.5, 3), (11, 6.5, 8), 0.4, 0.4, "dunkel")
    h.box(10.2, 4.5, 8, 11.2, 6.5, 10.5, "dunkel")
    h.box(-0.5, 2, 1.5, 0.5, 6, 9, "warnstreifen")                     # Anfahrschutz
    return h


def preisschild():
    """Preisschild-Mast der Tankstelle: hoher Pfahl mit rot-weisser Tafel."""
    h = Haus("preisschild", 8, 6, seed=143)
    h.box(-1.2, -1.2, 0, 1.2, 1.2, 40, "lack_weiss", oben="lack_weiss")
    h.box(-6, -1, 30, 6, 1, 42, "lack_weiss")
    h.box(-6.2, -1.2, 38, 6.2, 1.2, 42.4, "rot")
    for z in (31.5, 34.5):
        h.box(-4.5, 1, z, 4.5, 1.3, z + 1.8, "dunkel")
    return h


def telefonzelle():
    h = Haus("telefonzelle", 8, 8, seed=144)
    h.box(0, 0, 0, 8, 8, 1, "stein")
    for x, y in ((0, 0), (7, 0), (7, 7), (0, 7)):
        h.box(x, y, 1, x + 1, y + 1, 26, "rot")
    h.box(1, 7.4, 1, 7, 7.8, 25, "glas_kaputt")
    h.deko(1, 7.2, 2, 7, 7.9, 24, "glas_kaputt")
    h.box(7.4, 1, 1, 7.8, 7, 25, "glas")
    h.deko(7.2, 1, 2, 7.9, 7, 24, "glas")
    h.box(-0.3, -0.3, 26, 8.3, 8.3, 28.5, "rot", oben="rot")
    h.box(1, 1, 12, 3, 2.5, 17, "dunkel")
    return h


def muellcontainer():
    h = Haus("muellcontainer", 16, 10, seed=145)
    h.box(0, 0, 1.5, 16, 10, 11, "container")
    h.add(hexa([(-0.3, -0.3, 11), (16.3, -0.3, 11), (16.3, 10.3, 13), (-0.3, 10.3, 13),
                (-0.3, -0.3, 11.8), (16.3, -0.3, 11.8), (16.3, 10.3, 13.8), (-0.3, 10.3, 13.8)], "dachpappe", "dunkel"))
    for x in (2, 14):
        for y in (1, 9):
            zylinder(h, x, y, 1.0, 0, 1.6, "dunkel", n=6)
    muell = [(3, 11.5, 1.5), (9, 11.2, 1.2)]
    for x, y, r in muell:
        h.add(Kugel((x, y, r), r * 1.3, "plastik"))
    return h


def kanister():
    h = Haus("kanister", 10, 8, seed=146)
    for i, (x, y) in enumerate(((0, 0), (4.5, 0.5), (2, 4.5))):
        h.box(x, y, 0, x + 3.5, y + 2, 5.5, "rot")
        h.box(x + 0.8, y + 0.6, 5.5, x + 2.8, y + 1.4, 6.6, "rot")
        h.box(x + 2.6, y + 0.7, 5.5, x + 3.3, y + 1.3, 7.0, "dunkel")
    return h


def markierung(name="strich_x", farbe="gelb", strich=True):
    """Fahrbahnmarkierung als flacher Aufkleber, eine Kachel lang (entlang x)."""
    h = Haus(name, ZAUN_L, 2, seed=149)
    h.ohne_schatten = True
    if strich:
        h.box(1.5, -0.45, 0, ZAUN_L - 1.5, 0.45, 0.12, farbe, wirft_schatten=False)
    else:
        h.box(0, -0.45, 0, ZAUN_L, 0.45, 0.12, farbe, wirft_schatten=False)
    return h


INTERAKTIV = [(lambda: wandkauf("wandkauf_x"), True), (lambda: spiegel_xy(wandkauf("wandkauf_y")), True),
              (mysterybox, True), (upgrade_werkbank, True),
              (lambda: stromschalter("stromschalter_aus"), True), (lambda: stromschalter("stromschalter_an", an=True), True),
              (jukebox_iso, True)]
TANKSTELLE_HAEUSER = [tankstelle_shop, tankstelle_dach]
TANKSTELLE_DEKO = [(zapfsaeule, True), (preisschild, True), (telefonzelle, True), (muellcontainer, True),
                   (kanister, True), (lambda: auto("limousine", "lack_b"), True), (lieferwagen, True),
                   (polizeiauto, True), (militaerlaster, True),
                   (lambda: markierung("strich_x"), False), (lambda: spiegel_xy(markierung("strich_y")), False),
                   (lambda: markierung("parklinie_x", "leinen", strich=False), False),
                   (lambda: spiegel_xy(markierung("parklinie_y", "leinen", strich=False)), False)]


# ---------------------------------------------------------------- Vegetation, Teil 2

def busch_rund(name="busch_gross", mat="laub", groesse=1.0, seed=161):
    """Grosser, runder Busch aus vielen Blattkugeln."""
    h = Haus(name, 10, 10, seed=seed)
    rnd = np.random.default_rng(seed)
    balken(h, (0, 0, 0), (0.4, 0.3, 4), 1.0, 0.6)
    blattbuschel(h, (0, 0, 7 * groesse), 9 * groesse, mat, rnd, n=int(90 * groesse), rmin=1.5, rmax=2.6,
                 flach=0.75, oben=0.1)
    return h


def busch_beeren():
    """Beerenstrauch: dunkles Laub mit roten Beeren."""
    h = busch_rund("busch_beeren", "laub_dunkel", 0.75, seed=162)
    rnd = np.random.default_rng(162)
    for _ in range(26):
        v = rnd.normal(size=3)
        v /= np.linalg.norm(v)
        h.add(Kugel((v[0] * 7.2, v[1] * 7.2, 5.2 + abs(v[2]) * 5.2), 0.9, "beere"))
    return h


def hecke(name="hecke_x"):
    """Hecke, eine Kachel lang (entlang x), dicht und kantig geschnitten, etwas verwildert."""
    h = Haus(name, ZAUN_L, 5, seed=163)
    rnd = np.random.default_rng(163)
    for _ in range(70):
        x, y = rnd.uniform(0, ZAUN_L), rnd.uniform(-2.2, 2.2)
        z = rnd.uniform(2, 13)
        h.add(Kugel((x, y, z), rnd.uniform(1.6, 2.4), "laub_dunkel"))
    return h


def farn():
    """Farn: Wedel strahlen aus der Mitte flach nach aussen."""
    h = Haus("farn", 8, 8, seed=164)
    rnd = np.random.default_rng(164)
    for i in range(9):
        a = i * 2 * math.pi / 9 + rnd.uniform(-0.2, 0.2)
        l = rnd.uniform(6, 9)
        spitze = (math.cos(a) * l, math.sin(a) * l, rnd.uniform(1.5, 3.5))
        mitte = (math.cos(a) * l * 0.5, math.sin(a) * l * 0.5, rnd.uniform(4, 6.5))
        balken(h, (0, 0, 0.5), mitte, 0.9, 0.8, "farn", wirft_schatten=False)
        balken(h, mitte, spitze, 0.8, 0.3, "farn", wirft_schatten=False)
    return h


def grasbuendel(name="hohes_gras", mat="halm", n=28, hoehe=(8, 15), breite=6, seed=165):
    """Buendel langer Halme (hohes Gras, trockenes Gras, Unkraut)."""
    h = Haus(name, 8, 8, seed=seed)
    rnd = np.random.default_rng(seed)
    for _ in range(n):
        x, y = rnd.uniform(-breite, breite), rnd.uniform(-breite * 0.8, breite * 0.8)
        hz = rnd.uniform(*hoehe)
        dx, dy = rnd.uniform(-3, 3), rnd.uniform(-3, 3)
        balken(h, (x, y, 0), (x + dx, y + dy, hz), 0.5, 0.2, mat, wirft_schatten=False)
    return h


def grasflecken():
    """Flacher, dichter Grasflecken (bricht die Bodenkacheln optisch auf)."""
    h = Haus("grasflecken", 12, 10, seed=166)
    rnd = np.random.default_rng(166)
    for _ in range(60):
        x, y = rnd.uniform(-8, 8), rnd.uniform(-6, 6)
        if (x / 8) ** 2 + (y / 6) ** 2 > 1:
            continue
        hz = rnd.uniform(2, 5)
        balken(h, (x, y, 0), (x + rnd.uniform(-1, 1), y + rnd.uniform(-1, 1), hz), 0.45, 0.2, "halm",
               wirft_schatten=False)
    return h


def wildblumen():
    h = grasbuendel("wildblumen", "halm", n=18, hoehe=(5, 10), breite=6, seed=167)
    rnd = np.random.default_rng(167)
    for _ in range(16):
        x, y = rnd.uniform(-6, 6), rnd.uniform(-5, 5)
        z = rnd.uniform(6, 10)
        balken(h, (x, y, 0), (x, y, z), 0.25, 0.2, "halm", wirft_schatten=False)
        h.add(Kugel((x, y, z + 0.3), 0.9, ["gelb", "stoff_rot", "leinen", "fass_blau"][int(rnd.integers(0, 4))],
                    wirft_schatten=False))
    return h


VEGETATION = [(lambda: busch_rund(), True), (lambda: busch_rund("busch_klein", "laub", 0.55, seed=168), False),
              (lambda: busch_rund("busch_herbst_gross", "laub_herbst", 0.9, seed=169), True),
              (busch_beeren, True), (lambda: hecke("hecke_x"), True), (lambda: spiegel_xy(hecke("hecke_y")), True),
              (farn, False), (lambda: grasbuendel(), False),
              (lambda: grasbuendel("trockenes_gras", "gras_trocken", n=30, hoehe=(6, 12), seed=170), False),
              (lambda: grasbuendel("unkraut", "farn", n=14, hoehe=(4, 9), breite=4, seed=171), False),
              (grasflecken, False), (wildblumen, False)]


# ---------------------------------------------------------------- Weitere Haeuser (heil und verfallen)

def haus_klein():
    """Kleines Haeuschen: Holzwaende, steiles Schindeldach mit Gaube, Vordach ueber der Tuer, Blumen."""
    h = Haus("haus_klein", 30, 26, seed=171)
    W, T, WH = 30, 26, 24
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    h.box(0, 0, 3, W, T, WH, "holz")
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.2, y - 1.2, 3, x + 1.2, y + 1.2, WH, "holz", oben="holz")
    h.satteldach(0, 0, W, T, WH, 20, "schindel", "holz", ueber=3, dicke=2, kante="holz", first="y")
    h.box(19, 7, 32, 24, 12, 50, "ziegel")
    h.tuer("y", T, 4, 3, 8, 18, art="tuer", rahmen="holz")
    h.pultdach(1.5, T + 0.3, 13.5, T + 5, 24.5, 22, "schindel", kante="holz", dicke=1.3)
    h.fenster("y", T, 18, 10, 7, 8, art="fenster_licht", rahmen="holz")
    h.fenster("y", T, 12, 30, 5, 5, art="glas", rahmen="holz")
    h.fenster("x", W, 9, 10, 7, 8, art="glas", rahmen="holz")
    h.box(17, T, 7.5, 26, T + 2.5, 9.5, "brett")
    for i in range(4):
        h.add(Kugel((18 + i * 2.2, T + 1.2, 10.2), 1.0, "stoff_rot" if i % 2 else "gelb"))
    fass(h, W + 3, T - 4)
    return h


def wohnhaus():
    """Zweistoeckiges Wohnhaus: Steinsockel, Putz unten, Holz oben, Balkon mit Gelaender, Walmdach."""
    h = Haus("wohnhaus", 40, 32, seed=172)
    W, T = 40, 32
    h.box(-1, -1, 0, W + 1, T + 1, 4, "stein")
    h.box(0, 0, 4, W, T, 30, "verputz")
    h.box(-0.5, -0.5, 30, W + 0.5, T + 0.5, 56, "holz")
    h.box(-1, -1, 29, W + 1, T + 1, 31, "holz")
    h.walmdach(0, 0, W, T, 56, 0.8, "schindel_rot", ueber=3)
    h.box(28, 6, 48, 34, 12, 78, "ziegel")
    h.tuer("y", T, 16, 4, 9, 20, art="tuer", rahmen="holz")
    for u in (4, 30):
        h.fenster("y", T, u, 12, 7, 10, art="fenster_licht", rahmen="rahmen")
    for u in (4, 16, 30):
        h.fenster("y", T + 0.5, u, 37, 7, 10, art="glas", rahmen="holz")
    for u in (6, 20):
        h.fenster("x", W, u, 12, 7, 10, art="glas", rahmen="rahmen")
        h.fenster("x", W + 0.5, u, 37, 7, 10, art="fenster_licht", rahmen="holz")
    # Balkon vorne im Obergeschoss
    h.box(12, T, 30, 28, T + 6, 31.5, "brett", oben="brett")
    gelaender(h, 12, 28, T + 5, 31.5, hoehe=7, abstand=2.5)
    for x in (12, 26.5):
        h.box(x, T + 4.5, 4, x + 1.5, T + 6, 30, "holz")
    h.box(16, T + 2, 31.5, 20, T + 5, 35, "brett_neu")                  # Blumenkasten/Kiste
    return h


def werkstatt():
    """Werkstatt: Ziegelbau mit flachem Pultdach, grosses Rolltor halb offen, Esse mit Rauchrohr, Werkbank vorm Haus."""
    h = Haus("werkstatt", 40, 28, seed=173)
    W, T = 40, 28
    h.box(-1, -1, 0, W + 1, T + 1, 2, "stein")
    h.box(0, 0, 2, W, T, 26, "ziegel")
    h.pultdach(-2, -2, W + 2, T + 3, 31, 26, "wellblech", kante="holz")
    h.tuer("y", T, 6, 2, 18, 18, art="offen", rahmen="blech")
    h.box(6, T + 0.2, 13, 24, T + 0.8, 20, "blech")                     # halb hochgezogenes Rolltor
    for z in (14.5, 16.5, 18.5):
        h.box(6, T + 0.7, z, 24, T + 0.9, z + 0.4, "dunkel")
    h.fenster("y", T, 29, 10, 7, 7, art="glas_kaputt", rahmen="blech")
    h.fenster("x", W, 10, 10, 8, 7, art="glas", rahmen="blech")
    zylinder(h, 33, 8, 1.6, 26, 44, "dunkel", n=8)                    # Rauchrohr
    zylinder(h, 33, 8, 2.4, 44, 45.5, "dunkel", n=8)
    werkbank_vorn = [(26, T + 3)]
    for x, y in werkbank_vorn:
        h.box(x, y, 0, x + 12, y + 5, 9, "holz", oben="brett")
        h.box(x + 1, y + 1, 9, x + 4, y + 3, 11, "blech")
    h.box(W + 2, 3, 0, W + 6, 9, 7, "rot")
    reifenstapel_pos = (W + 4, 18)
    for i in range(2):
        zylinder(h, reifenstapel_pos[0], reifenstapel_pos[1], 3.5, i * 2.4, i * 2.4 + 2.4, "gummi")
    return h


def _efeu(h, x0, x1, y, z0, z1, rnd, n=30, achse="x"):
    """Efeu/Bewuchs an einer Wand (kleine dunkle Blattkugeln, unten dichter)."""
    for _ in range(n):
        t = rnd.random()
        z = z0 + (z1 - z0) * (rnd.random() ** 1.8)
        p = x0 + (x1 - x0) * t
        pos = (p, y, z) if achse == "x" else (y, p, z)
        h.add(Kugel(pos, rnd.uniform(0.9, 1.6), "laub_dunkel"))


def haus_verfallen():
    """Verfallenes Haus: Dach zur Haelfte eingestuerzt (Sparren sichtbar, Schindeln liegen innen),
    Fenster vernagelt oder zerbrochen, Putz abgeplatzt, Efeu, Schutt und Gestruepp ums Haus."""
    h = Haus("haus_verfallen", 34, 28, seed=174)
    W, T, WH = 34, 28, 26
    rnd = np.random.default_rng(174)
    h.box(-1, -1, 0, W + 1, T + 1, 3, "stein")
    h.box(0, 0, 3, W, T, WH, "verputz")
    h.box(0.2, 0.2, WH - 6, W - 0.2, T - 0.2, WH, "dunkel")             # dunkler Dachboden
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.2, y - 1.2, 3, x + 1.2, y + 1.2, WH, "holz", oben="holz")
    # Giebel und intakte hintere Dachhaelfte
    yc, hoch = T / 2, 18
    e = [(0, 0, WH), (W, 0, WH), (W, T, WH), (0, T, WH), (0, yc, WH + hoch), (W, yc, WH + hoch)]
    h.add(flaechen_koerper(e, [[0, 1, 2, 3], [0, 3, 5, 4], [1, 2, 5, 4], [0, 1, 4], [3, 2, 5]], ["dunkel"] * 5))
    k = hoch / yc
    bot = [(-3, yc, WH + hoch), (W + 3, yc, WH + hoch), (W + 3, -3, WH - 3 * k), (-3, -3, WH - 3 * k)]
    h.add(hexa(bot + [(p[0], p[1], p[2] + 2) for p in bot], "schindel", "holz"))
    # vordere Dachhaelfte: nur ein Stueck links haelt noch, rechts eingestuerzt (Sparren + abgerutschtes Stueck)
    bot = [(-3, yc, WH + hoch), (12, yc, WH + hoch), (12, T + 3, WH - 3 * k), (-3, T + 3, WH - 3 * k)]
    h.add(hexa(bot + [(p[0], p[1], p[2] + 2) for p in bot], "schindel", "holz"))
    for x in (15, 21, 27, 33):
        balken(h, (x, yc, WH + hoch), (x, T + 1, WH - 1), 0.7, 0.6, "holz")
    balken(h, (12, yc, WH + hoch + 0.5), (W + 2, yc, WH + hoch + 0.5), 1.0, 1.0, "holz")
    h.add(hexa([(14, 10, WH - 5), (30, 10, WH - 5), (30, 20, WH - 1), (14, 20, WH - 1),
                (14, 10, WH - 3.5), (30, 10, WH - 3.5), (30, 20, WH + 0.5), (14, 20, WH + 0.5)], "schindel", "holz"))
    h.fenster("y", T, 4, 11, 7, 8, art="vernagelt", rahmen="holz")
    h.tuer("y", T, 14, 3, 8, 18, art="offen", rahmen="holz")
    h.fenster("y", T, 25, 11, 6, 8, art="glas_kaputt", rahmen="holz")
    h.fenster("x", W, 10, 11, 8, 8, art="vernagelt", rahmen="holz")
    h.deko(W - 0.6, 20, 5, W + 0.6, 26, 12, "stein")                     # abgeplatzter Putz
    h.deko(2, T - 0.6, 15, 9, T + 0.6, 21, "stein")
    _efeu(h, 0, 14, T + 0.8, 3, WH, rnd, n=40)
    _efeu(h, 2, 18, W + 0.8, 3, 18, rnd, n=25, achse="y")
    h.add(hexa([(16, T + 1, 3), (22, T + 1, 3), (22, T + 7, 0), (16, T + 7, 0),     # umgefallene Tuer
                (16, T + 1, 3.7), (22, T + 1, 3.7), (22, T + 7, 0.7), (16, T + 7, 0.7)], "tuerbretter", "brett"))
    for _ in range(7):                                                   # Schutt und Schindeln vorm Haus
        x, y = rnd.uniform(18, W + 4), rnd.uniform(T + 1, T + 8)
        b = rnd.uniform(2, 4)
        h.box(x, y, 0, x + b, y + b * 0.6, rnd.uniform(0.6, 1.6), "schindel" if rnd.random() < 0.6 else "stein")
    blattbuschel(h, (-3, T + 3, 3), 4, "laub", rnd, n=26, rmin=1.3, rmax=2.0)
    blattbuschel(h, (W + 4, 4, 3), 4, "laub_dunkel", rnd, n=22, rmin=1.3, rmax=2.0)
    return h


def scheune_verfallen():
    """Verfallene Scheune: fehlende Bretter (dunkle Luecken), Dach durchgebogen mit Loechern,
    Tor aus den Angeln, Gras und Bewuchs."""
    h = Haus("scheune_verfallen", 50, 32, seed=175)
    W, T, WH = 50, 32, 28
    rnd = np.random.default_rng(175)
    h.box(-1, -1, 0, W + 1, T + 1, 2, "stein")
    h.box(0, 0, 2, W, T, WH, "dunkel")                                 # Innenraum dunkel
    # Bretterwaende vorne und rechts mit Luecken
    for wand in ("y", "x"):
        laenge = W if wand == "y" else T
        x = 0.0
        while x < laenge:
            b = 3.0
            if rnd.random() > 0.22 and not (wand == "y" and 18 <= x <= 32):
                hz = WH - (rnd.uniform(0, 6) if rnd.random() < 0.25 else 0)
                if wand == "y":
                    h.box(x, T - 0.2, 2, x + b - 0.3, T + 0.6, hz, "bretter_senk")
                else:
                    h.box(W - 0.2, x, 2, W + 0.6, x + b - 0.3, hz, "bretter_senk")
            x += b
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.3, y - 1.3, 2, x + 1.3, y + 1.3, WH, "holz", oben="holz")
    # Durchgebogenes Dach in Stuecken, zwei fehlen (Loecher)
    yc, hoch = T / 2, 18
    k = hoch / yc
    for s_ in (-1, 1):
        for i in range(5):
            if (s_, i) in ((1, 1), (1, 3)):
                continue
            x0, x1 = -3 + i * (W + 6) / 5, -3 + (i + 1) * (W + 6) / 5
            durch = 3.0 * math.sin((i + 0.5) / 5 * math.pi)            # Mitte haengt durch
            ye = yc + s_ * (yc + 3)
            bot = [(x0, yc, WH + hoch - durch), (x1, yc, WH + hoch - durch), (x1, ye, WH - 3 * k - durch * 0.4),
                   (x0, ye, WH - 3 * k - durch * 0.4)]
            if s_ < 0:
                bot = [bot[3], bot[2], bot[1], bot[0]]
            h.add(hexa(bot + [(p[0], p[1], p[2] + 1.6) for p in bot], "wellblech", "holz"))
    e = [(0, 0, WH), (W, 0, WH), (W, T, WH), (0, T, WH), (0, yc, WH + hoch - 1), (W, yc, WH + hoch - 1)]
    h.add(flaechen_koerper(e, [[0, 1, 2, 3], [0, 3, 5, 4], [1, 2, 5, 4], [0, 1, 4], [3, 2, 5]], ["dunkel"] * 5))
    for x in (17, 27):                                                 # Sparren sichtbar in den Loechern
        balken(h, (x, yc, WH + hoch - 2), (x, T + 1, WH - 2), 0.7, 0.6, "holz")
    # Tor liegt schief angelehnt
    h.add(hexa([(19, T + 1, 0), (31, T + 1, 0), (31, T + 2, 0), (19, T + 2, 0),
                (19, T + 6, 22), (31, T + 6, 22), (31, T + 7, 22), (19, T + 7, 22)], "bretter_senk", "holz"))
    blattbuschel(h, (-3, T - 2, 3), 5, "laub", rnd, n=30, rmin=1.3, rmax=2.2)
    blattbuschel(h, (W + 4, 10, 3), 5, "laub_herbst", rnd, n=26, rmin=1.3, rmax=2.2)
    _efeu(h, 0, 16, T + 0.9, 2, 22, rnd, n=30)
    return h


def huette_schief():
    """Schiefe Bretterhuette: Waende neigen sich, Dach aus Wellblechresten, Stuetzbalken, Gerumpel."""
    h = Haus("huette_schief", 24, 18, seed=176)
    W, T = 24, 18
    rnd = np.random.default_rng(176)
    neig = 3.0                                                          # obere Kante nach rechts versetzt
    h.add(hexa([(0, 0, 0), (W, 0, 0), (W, T, 0), (0, T, 0),
                (neig, 0, 20), (W + neig, 0, 19), (W + neig, T, 18), (neig, T, 19)], "holz_grau", "bretter_senk"))
    h.deko(4, T - 0.5, 0, 10, T + 0.8, 14, "offen")
    h.deko(W - 0.5, 5, 6, W + 3.5, 11, 12, "vernagelt")
    for i, (x0, x1) in enumerate(((-0.5, 9), (8, 17), (16.5, W + 1))):
        z = 19.5 - i * 0.6
        bot = [(x0 + neig, -0.5, z + 2), (x1 + neig, -0.5, z + 1.5), (x1 + neig, T + 0.8, z - 0.2), (x0 + neig, T + 0.8, z + 0.3)]
        h.add(hexa(bot + [(p[0], p[1], p[2] + 0.8) for p in bot], "wellblech" if i != 1 else "fass_rost", "holz"))
    balken(h, (W + 7, T / 2, 0), (W + 2.5, T / 2, 16), 0.8, 0.7, "holz")    # Stuetzbalken
    h.box(13, T + 1, 0, 19, T + 5, 4, "holz_grau", oben="holz")
    fass(h, -4, T - 3, mat="fass_rost")
    _efeu(h, 0, 8, T + 0.8, 0, 12, rnd, n=16)
    return h


HAEUSER_MEHR = [haus_klein, wohnhaus, werkstatt, haus_verfallen, scheune_verfallen, huette_schief]


# ---------------------------------------------------------------- Begehbare Haeuser
# Ein begehbares Haus wird in vier Bildern gerendert, alle auf demselben Grundstueck:
#   innen      Boden, Innenraum, hintere Waende (bis zur Geschosshoehe)
#   vorne      die Waende zur Kamera hin (voll hoch, mit Fenstern und Tuer)
#   vorne_tief dieselben Waende nur kniehoch (wenn man drinnen ist)
#   dach       Dach, Obergeschoss, Kamin
# Im Spiel: draussen sieht man innen+vorne+dach (= ganzes Haus); drinnen blendet das Dach aus und
# vorne wird gegen vorne_tief getauscht.

EBENEN = ["innen", "vorne", "vorne_tief", "dach"]


def heldenhaus_begehbar():
    """Das Heldenhaus zum Betreten: hohle Fachwerkwaende, offene Tuer, Dielenboden, eingerichtet mit
    Kamin, Bett, Tisch mit Stuehlen und Lampe, Regal, Teppich, Waffenstaender und Vorraeten."""
    h = Haus("heldenhaus", 46, 34, seed=8.2)
    W, T, D, G = 46, 34, 1.6, 36            # Breite, Tiefe, Wanddicke, Geschosshoehe
    t0, t1, th = 6, 16, 27                  # Tuer: von x, bis x, Hoehe

    h.ebene("innen")
    h.box(-1, -1, 0, W + 1, T + 1, 5, "stein", oben="stein")
    h.box(D, D, 5, W - D, T - D, 5.6, "brett", oben="brett")                      # Dielen
    h.box(-0.5, -0.5, 5, W + 0.5, D, G, "verputz")                                 # hintere Wand (y=0)
    h.box(-0.5, D, 5, D, T + 0.5, G, "verputz")                                    # linke Wand (x=0)
    for x, y in ((0, 0), (W, 0), (0, T)):
        h.box(x - 1.5, y - 1.5, 5, x + 1.5, y + 1.5, G, "holz", oben="holz")
    h.box(-0.8, -0.8, G - 2, W + 0.8, D + 0.4, G, "holz")
    h.box(-0.8, -0.8, G - 2, D + 0.4, T + 0.8, G, "holz")
    h.deko(6, D - 0.3, 14, 15, D + 0.3, 25, "glas")                               # Fenster hinten (innen)
    h.deko(D - 0.3, 18, 14, D + 0.3, 27, 25, "glas")
    # Kamin an der Rueckwand mit Feuer
    h.box(29, D, 5, 38, 7, 24, "stein", oben="stein")
    h.deko(30.5, 6.6, 5.6, 36.5, 7.4, 12, "offen")
    for i in range(4):
        h.box(31 + i * 1.3, 5.6, 5.6, 32 + i * 1.3, 6.6, 8 + (i % 2) * 2, "flamme", wirft_schatten=False)
    h.box(28.5, D, 15, 38.5, 7.6, 16, "holz")                                      # Kaminsims
    # Bett links hinten
    h.box(D + 0.5, 4, 5.6, D + 10, 18, 9, "holz", oben="leinen")
    h.box(D + 0.8, 4.3, 9, D + 9.7, 12, 10.2, "stoff_rot")                         # Decke
    h.box(D + 0.8, 14.5, 9, D + 9.7, 17.5, 10.5, "leinen")                         # Kissen
    h.box(D + 0.5, 3.5, 5.6, D + 10, 4.5, 13, "holz")
    # Tisch mit zwei Stuehlen und Lampe in der Mitte
    tx, ty = 22, 17
    for x in (tx, tx + 9):
        for y in (ty, ty + 6):
            h.box(x, y, 5.6, x + 1, y + 1, 12, "holz")
    h.box(tx - 0.5, ty - 0.5, 12, tx + 10.5, ty + 7.5, 13, "brett", oben="brett")
    h.box(tx + 4, ty + 2.5, 13, tx + 6, ty + 4.5, 16, "licht")
    h.box(tx + 2, ty + 1, 13, tx + 3.5, ty + 2, 14, "papier")
    for cx in (tx - 4, tx + 13):
        h.box(cx, ty + 1.5, 5.6, cx + 3.5, ty + 5.5, 9.5, "holz", oben="brett")
        h.box(cx + (0 if cx < tx else 2.8), ty + 1.5, 9.5, cx + (0.7 if cx < tx else 3.5), ty + 5.5, 15, "holz")
    h.box(tx - 3, ty + 9, 5.6, tx + 12, ty + 15, 5.9, "stoff_rot")                # Teppich
    # Regal an der Rueckwand
    h.box(16, D, 5.6, 26, 4.5, 6.5, "holz")
    for z in (11, 17, 23):
        h.box(16, D, z, 26, 4.5, z + 0.8, "brett", oben="brett")
    rnd = np.random.default_rng(81)
    for z in (6.5, 11.8, 17.8):
        x = 16.5
        while x < 25:
            b = float(rnd.uniform(1.2, 2.5))
            h.box(x, D + 0.6, z, x + b, 4, z + float(rnd.uniform(2, 4)),
                  ["rot", "munition", "leinen", "papier", "fass"][int(rnd.integers(0, 5))])
            x += b + 0.5
    # Waffenstaender an der linken Wand, Vorraete in der Ecke
    for i, y in enumerate((22, 25, 28)):
        balken(h, (D + 0.6, y, 6), (D + 1.2, y, 20), 0.5, 0.4, "dunkel")
        h.box(D, y - 0.7, 5.6, D + 1.8, y + 0.7, 9, "holz")
    fass(h, W - 6, 6, r=2.6, hoehe=8)
    holzkiste(h, W - 11, 3, b=5, t=5, hoehe=5, z=5.6)
    sack(h, W - 8, 11)
    # Veranda und Treppe (flach, bleiben immer sichtbar)
    h.box(-2, T + 1, 0, W + 2, T + 12, 5, "brett", oben="brett")
    h.box(t0 - 2, T + 12, 0, t1 + 2, T + 15, 3, "brett", oben="brett")
    h.box(t0 - 2, T + 15, 0, t1 + 2, T + 18, 1.5, "brett", oben="brett")
    fass(h, W + 6, T + 2)
    holzstapel(h, W + 3, 4, laenge=14)

    def vorderwaende(hoch, mit_details):
        # Front (+y): links neben der Tuer, rechts daneben, Sturz ueber der Tuer
        h.box(-0.5, T - D, 5, t0, T + 0.5, hoch, "verputz")
        h.box(t1, T - D, 5, W + 0.5, T + 0.5, hoch, "verputz")
        if hoch > th:
            h.box(t0, T - D, th, t1, T + 0.5, hoch, "verputz")
        h.box(W - D, -0.5, 5, W + 0.5, T - D, hoch, "verputz")                    # rechte Wand (x=W)
        h.box(W - 1.5, T - 1.5, 5, W + 1.5, T + 1.5, hoch, "holz", oben="holz")    # Eckpfosten vorne
        for x in (t0 - 1, t1):                                                  # Tuerzarge
            h.box(x, T - D - 0.2, 5, x + 1, T + 0.8, min(hoch, th + 1), "holz")
        if mit_details:
            h.box(-0.8, T - D - 0.4, G - 2, W + 0.8, T + 0.8, G, "holz")
            h.box(W - D - 0.4, -0.8, G - 2, W + 0.8, T + 0.8, G, "holz")
            h.box(t0 - 1, T - D - 0.2, th, t1 + 1, T + 0.8, th + 1.2, "holz")
            h.fenster("y", T, 28, 14, 9, 11, art="fenster_licht", rahmen="holz")
            h.fenster("x", W, 7, 14, 9, 11, art="fenster_licht", rahmen="holz")
            h.fenster("x", W, 21, 14, 9, 11, art="fenster_licht", rahmen="holz")
            h.box(18.5, T + 0.5, 22, 21, T + 3, 26.5, "licht")                    # Laterne an der Tuer
            h.box(18, T + 0.3, 26.5, 21.5, T + 3.3, 27.8, "dunkel")
        else:                                                                   # Schnittkante oben
            h.box(-0.5, T - D - 0.1, hoch, t0, T + 0.6, hoch + 0.6, "holz")
            h.box(t1, T - D - 0.1, hoch, W + 0.6, T + 0.6, hoch + 0.6, "holz")
            h.box(W - D - 0.1, -0.5, hoch, W + 0.6, T + 0.6, hoch + 0.6, "holz")

    h.ebene("vorne")
    vorderwaende(G, True)
    h.ebene("vorne_tief")
    vorderwaende(12, False)

    h.ebene("dach")
    h.box(-0.5, -0.5, G, W + 0.5, T + 0.5, 64, "verputz")                         # Obergeschoss
    for x, y in ((0, 0), (W, 0), (W, T), (0, T)):
        h.box(x - 1.5, y - 1.5, G, x + 1.5, y + 1.5, 64, "holz", oben="holz")
    h.box(-0.8, -0.8, 61.5, W + 0.8, T + 0.8, 64, "holz")
    h.satteldach(0, 0, W, T, 64, 24, "schindel", "verputz", ueber=4, dicke=2.5, kante="holz", first="y")
    h.box(30, 7, G, 37, 14, 100, "ziegel")
    h.box(29.3, 6.3, 100, 37.7, 14.7, 102, "stein")
    h.fenster("y", T, 6, 42, 8, 10, art="fenster_licht", rahmen="holz")
    h.fenster("y", T, 32, 42, 8, 10, art="fenster_licht", rahmen="holz")
    h.box(18.5, T + 0.2, 37, 27.5, T + 1, 58, "stoff_rot")
    h.deko(18.5, T + 0.6, 37.5, 27.5, T + 1.4, 58, "banner")
    h.box(17.5, T, 57.5, 28.5, T + 2, 59, "holz")
    h.fenster("y", T, 19.5, 72, 6, 7, art="fenster_licht", rahmen="holz")
    h.fenster("x", W, 21, 42, 8, 10, art="fenster_licht", rahmen="holz")
    h.raum = (0, 0, W, T)                    # Innenraum (Modell-Einheiten) fuers Spiel
    h.tuer_x = (t0, t1)
    return h


def begehbar_rendern(bau, infos, ordner):
    """Rendert alle Ebenen eines begehbaren Hauses und schreibt Raum/Tuer-Daten in infos."""
    grund = grundflaeche(bau)
    voll = None
    for e in EBENEN:
        def teil(e=e):
            h = bau()
            h.koerper = [k for k in h.koerper if k.ebene == e]
            h.grund = grund
            h.name = "%s_%s" % (h.name, e)
            return h
        haus, img, (ox, oy) = rendere_im_stil(teil)
        img.save(os.path.join(ordner, haus.name + ".png"))
        infos[haus.name] = {"kacheln": [int(round(haus.breite / KACHEL)), int(round(haus.tiefe / KACHEL))],
                            "ursprung": [int(round(ox)), int(round(oy))], "groesse": [img.width, img.height],
                            "datei": "begehbar/" + haus.name + ".png"}
        voll = haus
    roh = bau()
    bx, by = voll.breite, voll.tiefe                       # Grundstueck in Einheiten (nach Skalierung)
    vx, vy = voll.versatz

    def fx(x):
        return round((x * MASSSTAB + vx) / bx, 4)

    def fy(y):
        return round((y * MASSSTAB + vy) / by, 4)
    infos[roh.name + "_begehbar"] = {"kacheln": infos[roh.name + "_innen"]["kacheln"],
                                     "raum": [fx(roh.raum[0]), fy(roh.raum[1]), fx(roh.raum[2]), fy(roh.raum[3])],
                                     "tuer": [fx(roh.tuer_x[0]), fx(roh.tuer_x[1])],
                                     "ebenen": EBENEN}


BEGEHBAR = [heldenhaus_begehbar]


# ---------------------------------------------------------------- Vorschau

def _in_raute(x, y, rand=0.0):
    """Pixel (x, y) liegt in der 64x32-Raute. rand > 0: Abstand zum Rand in Kachel-Pixeln (senkrecht)."""
    return abs(x - 31.5) / 32 + abs(y - 15.5) / 16 < 1.0 - rand / 16


def boden_farben(art):
    """Grundfarben (basis, dunkel, hell, mitte) einer Bodenart im aktuellen Stil."""
    if art == "gras":
        return STIL.get("gras") or tuple(umfaerben(c) for c in ((74, 102, 62), (64, 90, 56), (98, 124, 72), (68, 96, 58)))
    if art == "wasser":
        return STIL.get("wasser") or tuple(umfaerben(c) for c in ((34, 66, 74), (24, 48, 58), (96, 142, 140), (40, 76, 84)))
    if art == "asphalt":
        return STIL.get("asphalt") or tuple(umfaerben(c) for c in ((62, 60, 62), (42, 40, 44), (98, 94, 90), (70, 68, 68)))
    return STIL.get("erde") or tuple(umfaerben(c) for c in ((112, 84, 62), (92, 68, 52), (136, 106, 80), (104, 78, 58)))


def boden_kachel(art="gras", variante=0):
    """Eine 64x32-Bodenkachel. Pixelmitten liegen nie genau auf der Rautenkante, daher
    passen die Kacheln im Raster (Schritt 32/16 px) lueckenlos ohne Ueberlappung."""
    basis, dunkel, hell, mitte = boden_farben(art)
    img = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    px = img.load()
    seed = variante * 3.7 + {"gras": 0, "erde": 50, "wasser": 90, "asphalt": 130}[art]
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
    if art == "asphalt":                       # Risse: kurze dunkle Zickzacklinien im Inneren
        for _ in range(2 + variante):
            x, y = int(rnd.integers(14, 50)), int(rnd.integers(9, 23))
            for _s in range(int(rnd.integers(5, 10))):
                if _in_raute(x, y, 3):
                    px[x, y] = dunkel + (255,)
                x += int(rnd.choice([-1, 1, 1, 2]))
                y += int(rnd.choice([-1, 0, 0, 1]))
    for _ in range({"gras": 16, "erde": 10, "wasser": 7, "asphalt": 12}[art]):
        x, y = int(rnd.integers(4, 60)), int(rnd.integers(4, 29))
        if not _in_raute(x, y, 3):
            continue
        if art == "asphalt":   # helle Splittkoerner
            px[x, y] = hell + (255,)
        elif art == "wasser":    # Wellen: kurze helle Striche, darunter ein dunkler
            for dx in range(3):
                if _in_raute(x + dx, y, 3):
                    px[x + dx, y] = hell + (255,)
                if _in_raute(x + dx + 1, y + 1, 3):
                    px[x + dx + 1, y + 1] = dunkel + (255,)
        elif art == "gras":      # Grashalm: dunkler Fuss, heller Spitz
            px[x, y] = dunkel + (255,)
            px[x, y - 1] = hell + (255,)
            if rnd.random() < 0.4 and _in_raute(x + 1, y, 3):
                px[x + 1, y] = dunkel + (255,)
        else:                  # Kiesel: heller Punkt mit dunklem Schatten rechts unten
            px[x, y] = hell + (255,)
            if _in_raute(x + 1, y + 1, 2):
                px[x + 1, y] = dunkel + (255,)
    if variante >= 2 or (art == "gras" and variante >= 4):
        _boden_detail(px, art, variante, basis, dunkel, hell, mitte, rnd)
    return img


def _misch(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _boden_detail(px, art, v, basis, dunkel, hell, mitte, rnd):
    """Seltene Detailkacheln (zweite Atlas-Zeile). Alles bleibt mindestens 3 px vom Rand weg,
    damit die Kanten wie bei den normalen Kacheln aussehen und keine Naehte entstehen."""
    def setze(x, y, c, rand=3):
        if 0 <= x < 64 and 0 <= y < 32 and _in_raute(x, y, rand):
            px[x, y] = c + (255,)

    def ellipse(cx, cy, rx, ry, farbe_fn, rand=3):
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
                if d <= 1.0:
                    c = farbe_fn(x, y, d)
                    if c:
                        setze(x, y, c, rand)

    if art == "gras" and v == 4:                     # Klee mit ein paar Bluetchen
        klee = _misch(hell, (150, 170, 90), 0.4)
        for _ in range(7):
            x, y = int(rnd.integers(10, 54)), int(rnd.integers(7, 25))
            for dx, dy in ((0, 0), (1, 0), (0, -1), (-1, 0)):
                setze(x + dx, y + dy, klee if (dx, dy) != (0, 0) else hell)
            setze(x, y + 1, dunkel)
        for _ in range(4):
            setze(int(rnd.integers(12, 52)), int(rnd.integers(8, 24)),
                  (236, 232, 214) if rnd.random() < 0.6 else (230, 196, 80))
    elif art == "gras" and v == 5:                   # Moos und Steinchen
        moos = _misch(basis, (96, 120, 58), 0.6)
        ellipse(32, 16, 13, 6, lambda x, y, d: moos if rnd.random() < 0.7 - d * 0.4 else None)
        for _ in range(5):
            x, y = int(rnd.integers(14, 50)), int(rnd.integers(9, 23))
            setze(x, y, (150, 146, 134))
            setze(x + 1, y, (120, 116, 108))
            setze(x, y + 1, _misch(dunkel, (40, 40, 40), 0.3))
    elif art == "gras" and v == 6:                   # trockene Stelle (gelbliches Gras)
        trocken = _misch(basis, (150, 136, 80), 0.45)
        trocken_h = _misch(hell, (186, 168, 96), 0.45)
        ellipse(31 + rnd.integers(-4, 5), 16, 17, 7.5,
                lambda x, y, d: None if d > 0.45 + 0.5 * rnd.random() else
                (trocken_h if rnd.random() < 0.18 else trocken))
    elif art == "gras" and v == 7:                   # Maulwurfshuegel
        erde_b, erde_d, erde_h, _ = boden_farben("erde")
        ellipse(32, 17, 6, 3.5, lambda x, y, d: erde_h if (y < 16 and d < 0.6) else (erde_d if y > 17 else erde_b))
        for dx, dy in ((-7, 1), (7, 0), (-3, 4), (5, 4)):
            setze(32 + dx, 17 + dy, erde_d)
    elif art == "erde" and v == 2:                   # groessere Steine
        for _ in range(4):
            x, y = int(rnd.integers(14, 50)), int(rnd.integers(9, 23))
            ellipse(x, y, 2.2, 1.4, lambda xx, yy, d: (172, 164, 150) if yy < y else (128, 120, 110))
            setze(x + 2, y + 2, dunkel)
            setze(x + 1, y + 2, dunkel)
    elif art == "erde" and v == 3:                   # Pfuetze
        ellipse(32, 16, 12, 5.5, lambda x, y, d: _misch(dunkel, (40, 34, 30), 0.4) if d > 0.75 else
                ((120, 140, 150) if (y == 14 and 28 < x < 36) else (56, 66, 74)))
    elif art == "erde" and v == 4:                   # Laub
        for _ in range(28):
            setze(int(rnd.integers(8, 56)), int(rnd.integers(6, 26)),
                  [(176, 98, 40), (150, 70, 36), (196, 146, 60), (120, 80, 40)][int(rnd.integers(0, 4))])
    elif art == "erde" and v == 5:                   # Zweige und Wurzelstueck
        holz = [(92, 62, 40), (124, 88, 56)]
        for _ in range(3):
            x, y = int(rnd.integers(16, 46)), int(rnd.integers(10, 22))
            dx = int(rnd.choice([-1, 1]))
            for i in range(int(rnd.integers(5, 9))):
                setze(x + i * dx, y - (i // 2), holz[1] if i % 3 else holz[0])
                setze(x + i * dx, y - (i // 2) + 1, dunkel)
                if i == 3:
                    setze(x + i * dx, y - 2, holz[0])
    elif art == "asphalt" and v == 2:                # Oelfleck
        ellipse(30, 16, 9, 4.5, lambda x, y, d: (34, 32, 38) if d < 0.55 else ((44, 40, 52) if (x + y) % 3 else (58, 50, 70)))
    elif art == "asphalt" and v == 3:                # Flicken (neuer, dunklerer Belag)
        for y in range(32):
            for x in range(64):
                if abs(x - 31.5) / 32 + abs(y - 15.5) / 16 < 0.5:
                    setze(x, y, _misch(basis, (36, 34, 38), 0.55) if rnd.random() > 0.08 else hell)
    elif art == "asphalt" and v == 4:                # Gullydeckel
        ellipse(32, 16, 7, 3.5, lambda x, y, d: (40, 38, 40) if d > 0.7 else
                ((112, 108, 104) if (x % 2 == 0 and y % 2 == 0) else (84, 80, 78)))
    elif art == "asphalt" and v == 5:                # Riss mit Gras darin
        x, y = 14, 20
        gras = boden_farben("gras")
        for _ in range(34):
            setze(x, y, dunkel)
            if rnd.random() < 0.35:
                setze(x, y - 1, gras[2])
                setze(x + 1, y - 1, gras[0])
            x += 1
            y += int(rnd.choice([-1, 0, 0, 1])) if 8 < y < 24 else (1 if y <= 8 else -1)
    elif art == "wasser" and v == 2:                 # Kreise im Wasser
        for r in (3, 6.5):
            for i in range(28):
                if i % 4 == 3:
                    continue                         # Kreise mit Luecken, wirken wie Wellen
                w = i / 28 * 6.283
                setze(int(round(32 + r * 1.9 * np.cos(w))), int(round(16 + r * np.sin(w))), mitte if r > 4 else hell)


BODEN = [("gras", 0), ("gras", 1), ("gras", 2), ("gras", 3), ("erde", 0), ("erde", 1), ("wasser", 0), ("wasser", 1),
         ("asphalt", 0), ("asphalt", 1)]


## Zweite Atlas-Zeile: seltene Detailkacheln (Reihenfolge = Spalte; build_iso_test.gd kennt sie)
BODEN_DETAIL = [("gras", 4), ("gras", 5), ("gras", 6), ("gras", 7), ("erde", 2), ("erde", 3), ("erde", 4),
                ("erde", 5), ("asphalt", 2), ("asphalt", 3), ("asphalt", 4), ("asphalt", 5), ("wasser", 2)]


def boden_bild():
    bild = Image.new("RGBA", (64 * max(len(BODEN), len(BODEN_DETAIL)), 64), (0, 0, 0, 0))
    for i, (art, v) in enumerate(BODEN):
        bild.alpha_composite(boden_kachel(art, v), (i * 64, 0))
    for i, (art, v) in enumerate(BODEN_DETAIL):
        bild.alpha_composite(boden_kachel(art, v), (i * 64, 32))
    return bild


def uebergang_kachel(n, o, su, w, variante=0, art="erde"):
    """Gras-Erde-Uebergang nach Ecken (Wang-Ecken): n/o/su/w = 1 wenn die Ecke oben/rechts/unten/links Erde ist.

    Ueber der Raute laufen zwei Achsen u (oben->rechts) und v (oben->links). Der Erdanteil wird
    zwischen den vier Ecken gemischt, das Rauschen macht den Rand unregelmaessig. Zum Kachelrand hin
    wird das Rauschen ausgeblendet: Auf einer Kante bestimmen dann nur die zwei Ecken dieser Kante den
    Verlauf, deshalb passt jede Kachel an jede Nachbarkachel mit gleichen Ecken (keine Naehte)."""
    gras = np.array(boden_kachel("gras", variante))
    erde = np.array(boden_kachel(art, variante % 2))
    gf = boden_farben("gras")
    ef = boden_farben(art)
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
    if art == "asphalt":
        # Asphaltkante: bröckeliger, heller Splitt am Rand, daneben etwas dunkleres Gras
        out[erdrand, :3] = (104, 96, 86)
        out[grasrand, :3] = gf[1]
    elif art == "wasser":
        # Ufer: flaches, helleres Wasser am Rand, darueber ein Streifen dunkler, nasser Schlamm
        out[erdrand, :3] = tuple((a + b) // 2 for a, b in zip(ef[2], ef[0]))
        out[grasrand, :3] = (62, 50, 34)
    else:
        out[erdrand, :3] = ef[1]
        out[grasrand, :3] = gf[2]
    out[..., 3] = gras[..., 3]
    return Image.fromarray(out.astype(np.uint8), "RGBA")


def uebergang_bild(art="erde"):
    """Alle 16 Eckkombinationen als 4x4-Raster (256x128). Index = oben + 2*rechts + 4*unten + 8*links."""
    bild = Image.new("RGBA", (256, 128), (0, 0, 0, 0))
    for i in range(16):
        bild.alpha_composite(uebergang_kachel(i & 1, (i >> 1) & 1, (i >> 2) & 1, (i >> 3) & 1, art=art),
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


# Aufstellung der Basis in Kacheln (obere Grundstuecksecke). Auch tools/build_iso_test.gd nutzt sie.
BASIS_PLAN = [("heldenhaus", 4, 1), ("laden", 13, 6), ("auftragsbrett", 5, 10),
              ("laterne", 4, 10), ("laterne", 10, 10), ("lagerfeuer", 10, 7)]


def basis_vorschau(bilder, infos):
    """Die Basis wie im Konzept: Heldenhaus hinten, Laden rechts, Auftragsbrett mit Laternen vorne,
    alles auf einem Erdhof."""
    hof = {(x, y) for x in range(3, 17) for y in range(1, 13)}
    rnd = np.random.default_rng(5)
    for x in range(2, 18):
        for y in (0, 13):
            if rnd.random() < 0.5:
                hof.add((x, y))
    xs, ys = [], []
    for n, tx, ty in BASIS_PLAN:
        ox, oy = infos[n]["ursprung"]
        x, y = (tx - ty) * 32 - ox, (tx + ty) * 16 - oy
        xs += [x, x + bilder[n].width]
        ys += [y, y + bilder[n].height]
    rand = 40
    W, H = max(xs) - min(xs) + 2 * rand, max(ys) - min(ys) + 2 * rand + 120
    bild, ecke = raster_flaeche(W, H, hof, ursprung=(-min(xs) + rand, -min(ys) + rand))
    objekte = []
    for n, tx, ty in BASIS_PLAN:
        kx, ky = infos[n]["kacheln"]
        objekte.append((tx + kx + ty + ky, n, tx, ty))
    spieler = os.path.join(ROOT, "art", "test_aufloesung", "32", "spieler.png")
    objekte.append((8 + 12, "__figur", 8, 12))
    for _t, n, tx, ty in sorted(objekte):
        x, y = ecke(tx, ty)
        if n == "__figur":
            if os.path.exists(spieler):
                s = Image.open(spieler).convert("RGBA")
                bild.alpha_composite(s, (x - s.width // 2, y - s.height))
            continue
        ox, oy = infos[n]["ursprung"]
        bild.alpha_composite(bilder[n], (x - ox, y - oy))
    return bild.resize((W * 2, H * 2), Image.NEAREST)


def schatten_oval(b=16, h=8):
    """Kleiner weicher Schatten fuer schwebende Pickups (im Spiel unter das Bild legen)."""
    o = Image.new("RGBA", (b, h), (0, 0, 0, 0))
    px = o.load()
    for y in range(h):
        for x in range(b):
            d = ((x - (b - 1) / 2) / (b / 2)) ** 2 + ((y - (h - 1) / 2) / (h / 2)) ** 2
            if d < 1:
                px[x, y] = SCHATTEN[:3] + (100 if d < 0.5 else 60,)
    return o


def deko_vorschau(bilder, infos):
    """Alle Deko-Teile in einem Raster auf einer Wiese, mit Namen darunter."""
    from PIL import ImageDraw
    spalten, zw, zh = 6, 300, 270
    zeilen = (len(bilder) + spalten - 1) // spalten
    W, H = spalten * zw, zeilen * zh + 20
    bild, _ecke = raster_flaeche(W, H)
    d = ImageDraw.Draw(bild)
    for i, (n, img) in enumerate(bilder):
        cx, cy = (i % spalten) * zw + zw // 2, (i // spalten) * zh + zh - 40
        ox, oy = infos[n]["ursprung"]
        kx, ky = infos[n]["kacheln"]
        # Mitte des Grundstuecks auf den Zellpunkt setzen
        mx, my = ox + (kx - ky) * 16, oy + (kx + ky) * 8
        bild.alpha_composite(img, (cx - mx, cy - my))
        d.text((cx - len(n) * 3, cy + 22), n, fill=(240, 230, 210, 255))
    return bild.resize((W * 2, H * 2), Image.NEAREST)


def verschiebe(haus, t):
    t = np.asarray(t, float)
    for k in haus.koerper:
        if isinstance(k, Kugel):
            k.c = k.c + t
            k._ecken()
            continue
        k.ebenen = [(n, d + n @ t, m) for (n, d, m) in k.ebenen]
        k.ecken = k.ecken + t
    haus.dekor = [(d[0] + t[0], d[1] + t[1], d[2] + t[2], d[3] + t[0], d[4] + t[1], d[5] + t[2], d[6])
                  for d in haus.dekor]


def drehe(haus):
    """Dreht das Modell um 90 Grad um die senkrechte Achse: (x, y) -> (y, -x). Die alte Vorderseite (+y,
    schaut im Bild nach links unten / Suedwest) zeigt danach nach +x (rechts unten / Suedost). Das Licht
    bleibt, wo es ist - anders als beim Spiegeln des fertigen Bilds stimmen Schattierung und Schatten."""
    def r(v):
        v = np.asarray(v, float)
        return np.stack([v[..., 1], -v[..., 0], v[..., 2]], axis=-1)
    for k in haus.koerper:
        if isinstance(k, Kugel):
            k.c = r(k.c)
            k._ecken()
            continue
        k.ebenen = [(r(n), d, m) for (n, d, m) in k.ebenen]
        k.ecken = r(k.ecken)
    neu = []
    for (a0, b0, c0, a1, b1, c1, m) in haus.dekor:
        neu.append((b0, -a1, c0, b1, -a0, c1, m))
    haus.dekor = neu
    if getattr(haus, "grund", None) is not None:
        x0, y0, x1, y1 = haus.grund
        haus.grund = (y0, -x1, y1, -x0)
    haus.breite, haus.tiefe = haus.tiefe, haus.breite
    haus.name += "_se"


## Was es zusaetzlich nach Suedost gedreht gibt (python3 tools/make_iso_houses.py --gedreht)
DREHEN = {
    "holzhuette", "backsteinhaus", "scheune", "vorstadthaus", "ruine", "bauernhaus", "scheune_holz",
    "kapelle", "jagdhuette", "haus_klein", "wohnhaus", "werkstatt", "haus_verfallen", "scheune_verfallen",
    "huette_schief",
    "autowrack", "limousine", "lieferwagen", "polizeiauto", "militaerlaster",
    "werkbank", "heuballen", "karren", "zelt_sanitaet", "plumpsklo", "kistenstapel", "generator", "graeber",
    "ruderboot", "huehnerstall", "bienenstoecke", "holzhaufen", "sandsaecke", "wegweiser", "schrotthaufen",
    "kaputte_kiste", "muellcontainer", "telefonzelle", "reifenstapel",
}


def rendere_im_stil(bau, drehen=False):
    """Baut und rendert ein Haus im aktuellen Stil. Stil 'grob' rendert halb so gross und verdoppelt die Pixel.
    drehen = True: Modell vorher nach Suedost drehen (Name bekommt '_se')."""
    haus = bau()
    if drehen:
        drehe(haus)
    f = 0.5 if STIL.get("grob") else 1.0
    f *= getattr(haus, "skala", 1.0)                                # z.B. Pickups groesser
    skaliere(haus, MASSSTAB * f)
    # Auf ganze Kacheln einrasten: alles, was den Boden beruehrt (Waende, Veranda, Kisten), bestimmt das Grundstueck
    kach = KACHEL * f
    alle = np.concatenate([k.ecken for k in haus.koerper])
    boden = alle[alle[:, 2] < alle[:, 2].min() + 0.5]              # was den Boden beruehrt (oder am tiefsten liegt)
    lo, hi = boden[:, :2].min(axis=0), boden[:, :2].max(axis=0)
    if getattr(haus, "grund", None) is not None:                    # vorgegebene Grundflaeche (Ausbaustufen)
        lo = np.array(haus.grund[:2], float) * MASSSTAB * f
        hi = np.array(haus.grund[2:], float) * MASSSTAB * f
    n = np.maximum(np.ceil((hi - lo) / kach - 1e-6).astype(int), 1)
    t = np.round(-lo + (n * kach - (hi - lo)) / 2)
    verschiebe(haus, (t[0], t[1], 0.0))
    haus.versatz = (t[0], t[1])                                     # merken: Modell -> Grundstueck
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


def gedreht_rendern():
    """Nur die nach Suedost gedrehten Varianten (DREHEN) rendern und in haeuser.json nachtragen."""
    import sys
    stil = sys.argv[sys.argv.index("--stil") + 1] if "--stil" in sys.argv else "rustikal"
    setze_stil(stil)
    pfad = os.path.join(OUT, "haeuser.json")
    with open(pfad) as f:
        infos = json.load(f)
    nur = [a for a in sys.argv[1:] if not a.startswith("--") and a != stil]
    bilder = []
    for bau in HAEUSER + HAEUSER_RUSTIKAL + HAEUSER_MEHR:
        name = bau().name
        if name not in DREHEN or (nur and name not in nur):
            continue
        haus, img, (ox, oy) = rendere_im_stil(bau, drehen=True)
        img.save(os.path.join(OUT, haus.name + ".png"))
        sx, sy = projiziere(np.array([haus.breite, haus.tiefe, 0.0]))
        infos[haus.name] = {
            "kacheln": [int(round(haus.breite / KACHEL)), int(round(haus.tiefe / KACHEL))],
            "anker": [int(round(sx + ox)), int(round(sy + oy))],
            "ursprung": [int(round(ox)), int(round(oy))],
            "groesse": [img.width, img.height],
        }
        bilder.append((haus.name, img))
        print(f"{haus.name}: {img.width}x{img.height}")
    for bau, fest in DEKO + DEKO2 + DEKO3 + TANKSTELLE_DEKO:
        name = bau().name
        if name not in DREHEN or (nur and name not in nur):
            continue
        haus, img, (ox, oy) = rendere_im_stil(bau, drehen=True)
        img.save(os.path.join(OUT, "deko", haus.name + ".png"))
        infos[haus.name] = {
            "kacheln": [int(round(haus.breite / KACHEL)), int(round(haus.tiefe / KACHEL))],
            "ursprung": [int(round(ox)), int(round(oy))],
            "groesse": [img.width, img.height],
            "datei": "deko/" + haus.name + ".png",
            "deko": True,
            "fest": fest,
        }
        bilder.append((haus.name, img))
        print(f"{haus.name}: {img.width}x{img.height}")
    with open(pfad, "w") as f:
        json.dump(infos, f, indent=2)
    print(f"{len(bilder)} gedrehte Varianten")


def main():
    import sys
    os.makedirs(OUT, exist_ok=True)
    if "--vergleich" in sys.argv:
        vergleich()
        return
    if "--gedreht" in sys.argv:
        gedreht_rendern()
        return
    stil = sys.argv[sys.argv.index("--stil") + 1] if "--stil" in sys.argv else "rustikal"
    setze_stil(stil)
    infos, bilder = {}, []
    for bau in HAEUSER + BASIS + HAEUSER_RUSTIKAL + TANKSTELLE_HAEUSER + HAEUSER_MEHR:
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
    os.makedirs(os.path.join(OUT, "deko"), exist_ok=True)
    deko_bilder = []
    for bau, fest in DEKO + DEKO2 + DEKO3 + TANKSTELLE_DEKO + VEGETATION:
        haus, img, (ox, oy) = rendere_im_stil(bau)
        img.save(os.path.join(OUT, "deko", haus.name + ".png"))
        infos[haus.name] = {
            "kacheln": [int(round(haus.breite / KACHEL)), int(round(haus.tiefe / KACHEL))],
            "ursprung": [int(round(ox)), int(round(oy))],
            "groesse": [img.width, img.height],
            "datei": "deko/" + haus.name + ".png",
            "deko": True,
            "fest": fest,
        }
        deko_bilder.append((haus.name, img))
    print(f"{len(DEKO) + len(DEKO2) + len(DEKO3) + len(TANKSTELLE_DEKO) + len(VEGETATION)} Deko-Teile")
    os.makedirs(os.path.join(OUT, "spiel"), exist_ok=True)
    spiel_bilder = []
    for bau, fest in SPIEL_TEILE + INTERAKTIV:
        haus, img, (ox, oy) = rendere_im_stil(bau)
        img.save(os.path.join(OUT, "spiel", haus.name + ".png"))
        infos[haus.name] = {
            "kacheln": [int(round(haus.breite / KACHEL)), int(round(haus.tiefe / KACHEL))],
            "ursprung": [int(round(ox)), int(round(oy))],
            "groesse": [img.width, img.height],
            "datei": "spiel/" + haus.name + ".png",
            "deko": True,
            "fest": fest,
        }
        spiel_bilder.append((haus.name, img))
    schatten_oval().save(os.path.join(OUT, "spiel", "schatten_pickup.png"))
    os.makedirs(os.path.join(OUT, "begehbar"), exist_ok=True)
    for bau in BEGEHBAR:
        begehbar_rendern(bau, infos, os.path.join(OUT, "begehbar"))
    print(f"{len(BEGEHBAR)} begehbare Haeuser")
    print(f"{len(SPIEL_TEILE) + len(INTERAKTIV)} Spielobjekte")
    with open(os.path.join(OUT, "haeuser.json"), "w") as f:
        json.dump(infos, f, indent=2)
    deko_vorschau(deko_bilder[:len(DEKO)], infos).save(os.path.join(OUT, "vorschau_deko.png"))
    deko_vorschau(deko_bilder[len(DEKO):len(DEKO) + len(DEKO2)], infos).save(os.path.join(OUT, "vorschau_deko2.png"))
    n3 = len(DEKO) + len(DEKO2) + len(DEKO3)
    deko_vorschau(deko_bilder[len(DEKO) + len(DEKO2):n3], infos).save(os.path.join(OUT, "vorschau_deko3.png"))
    deko_vorschau(spiel_bilder, infos).save(os.path.join(OUT, "vorschau_spiel.png"))
    boden_bild().save(os.path.join(OUT, "boden.png"))
    uebergang_bild().save(os.path.join(OUT, "boden_uebergang.png"))
    uebergang_bild("wasser").save(os.path.join(OUT, "boden_ufer.png"))
    uebergang_bild("asphalt").save(os.path.join(OUT, "boden_asphaltrand.png"))
    vorschau(bilder[:len(HAEUSER)], infos).save(os.path.join(OUT, "vorschau.png"))
    basis_vorschau(dict(bilder), infos).save(os.path.join(OUT, "vorschau_basis.png"))


if __name__ == "__main__":
    main()
