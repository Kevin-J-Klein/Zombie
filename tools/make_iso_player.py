"""Isometrische Spielerfigur (von Hand gepixelt, Palette «rustikal» aus make_iso_houses.py).

Aufruf im Projektordner:  python3 tools/make_iso_player.py
Ergebnis: art/characters/iso_spieler/spieler_iso.png  - Sheet 4 x 4 Bilder zu 20 x 34 px
    Zeilen (Richtungen):  0 = rechts unten (SO), 1 = links unten (SW), 2 = rechts oben (NO), 3 = links oben (NW)
    Spalten: 4 Bilder Laufzyklus (0 und 2 = Stand), Füsse unten Mitte.
Links-Richtungen sind gespiegelte Rechts-Richtungen.
"""
from pathlib import Path
from PIL import Image

FW, FH = 20, 34
P = {
    "o": (38, 17, 19),      # Umriss (wie die Häuser)
    "h": (34, 22, 22), "H": (62, 42, 40),                       # Haare
    "S": (214, 160, 110), "s": (178, 118, 76), "k": (132, 80, 54),  # Haut
    "e": (38, 17, 19),
    "J": (100, 116, 72), "j": (74, 90, 58), "q": (52, 66, 46),  # Jacke (oliv)
    "l": (92, 70, 58),                                          # Gürtel
    "P": (72, 60, 58), "p": (56, 46, 46),                       # Hose
    "B": (80, 48, 34), "b": (46, 28, 26),                       # Stiefel
}

# Schräg von vorne (Blick nach rechts unten): Gesicht rechts, Hinterkopf links
VORNE = [
    ".......ooooo........",
    ".....oohhhhhoo......",
    "....ohhhhhhhhho.....",
    "...ohhhhHHHhhhho....",
    "...ohhhhhhHHhhhho...",
    "..ohhhhhhhhssssso...",
    "..ohhhhhhsSSSSsso...",
    "..ohhhhhhsSSSSSso...",
    "..ohhskhhsSeSSeso...",
    "..ohhskhhsSeSSeso...",
    "..ohhhhhsSSSSSSko...",
    "...ohhhhssSSkSsko...",
    "....oohhkssssskoo...",
    "......oookkkkoo.....",
    ".....oqqjjjjjjjoo...",
    "....oqqqjjJJjjjjjo..",
    "...oqqqqjjJJjjjjjJo.",
    "...oqoqqjjjJjjjojJo.",
    "...oqoqqjjjjojjojJo.",
    "...oqoqqqjjjojjojjo.",
    "...okoqqqjjjojjojjo.",
    "...okoqqqqjjojjoSSo.",
    "....ooqqqqjjjjjokko.",
    ".....olllllllllooo..",
]
# Schräg von hinten (Blick nach rechts oben): nur Haare, Nacken, Rücken
HINTEN = [
    "........ooooo.......",
    "......oohhhhhoo.....",
    ".....ohhhhhhhhho....",
    "....ohhhhhHHHhhho...",
    "....ohhhhhhhHHhhho..",
    "...ohhhhhhhhhhhhho..",
    "...ohhhhhhhhhhhhho..",
    "...ohhhhhhhhhhhhho..",
    "...ohhhhhhhhhhhskho.",
    "...ohhhhhhhhhhhskho.",
    "...ohhhhhhhhhhhhhho.",
    "....ohhhhhhhhhhhho..",
    ".....oohhhhhhhhoo...",
    ".......oossskoo.....",
    "...oojjjjjjjjqqo....",
    "..oJjjjjjJJjjjqqo...",
    ".oJjojjjjJJjjjqqqo..",
    ".oJjojjjjjjjjqqoqo..",
    ".oJjojjjjjjjqqqoqo..",
    ".ojjojjjjjjjqqqoqo..",
    ".ojjojjjjjjqqqqoko..",
    ".oSSojjjjjjqqqqoko..",
    ".okkojjjjjjjqqqoo...",
    "..ooolllllllllo.....",
]


def legs(img, ox, frame, back):
    """Beine und Stiefel ab Zeile 24. frame 1/3 = Schritt (ein Bein vor, eins gehoben)."""
    px = img.load()
    # (x-Versatz, Hebung) fuer hinteres und vorderes Bein
    step = {0: ((0, 0), (0, 0)), 1: ((-1, 1), (1, 0)), 2: ((0, 0), (0, 0)), 3: ((1, 0), (-1, 1))}[frame]
    base_x = (5, 10) if not back else (6, 11)
    for i, (bx, (dx, lift)) in enumerate(zip(base_x, step)):
        far = i == 0
        cloth = "p" if far else "P"
        boot, boot_l = ("b", "b") if far else ("b", "B")
        x0 = bx + dx
        top, bottom = 24, 33 - lift
        for y in range(top, bottom + 1):
            for x in range(x0, x0 + 5):
                edge = x in (x0, x0 + 4) or y == bottom
                if y >= bottom - 3:               # Stiefel, vorne etwas laenger
                    if not edge and y == bottom - 1 and x == x0 + 3:
                        c = boot_l
                    else:
                        c = "o" if edge else boot
                else:
                    c = "o" if edge else cloth
                if px[ox + x, y][3] == 0 or not edge:
                    px[ox + x, y] = P[c] + (255,)
        # Stiefelspitze zeigt in Blickrichtung (nach rechts)
        tip_y = bottom - 1
        if px[ox + x0 + 5, tip_y][3] == 0:
            px[ox + x0 + 5, tip_y] = P["o"] + (255,)
            px[ox + x0 + 4, tip_y] = P[boot_l] + (255,)


def frame_img(rows, frame, back):
    img = Image.new("RGBA", (FW, FH), (0, 0, 0, 0))
    px = img.load()
    bob = 1 if frame in (1, 3) else 0          # beim Schritt Oberkoerper 1 px tiefer
    legs(img, 0, frame, back)
    for y, row in enumerate(rows):
        assert len(row) == FW, (y, len(row), row)
        for x, ch in enumerate(row):
            if ch != ".":
                yy = y + bob
                if yy < FH:
                    px[x, yy] = P[ch] + (255,)
    return img


def main():
    sheet = Image.new("RGBA", (FW * 4, FH * 4), (0, 0, 0, 0))
    for r, (rows, back, mirror) in enumerate([(VORNE, False, False), (VORNE, False, True),
                                              (HINTEN, True, False), (HINTEN, True, True)]):
        for f in range(4):
            im = frame_img(rows, f, back)
            if mirror:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            sheet.paste(im, (f * FW, r * FH))
    dst = Path(__file__).resolve().parent.parent / "art" / "characters" / "iso_spieler" / "spieler_iso.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dst)
    print(dst)


if __name__ == "__main__":
    main()
