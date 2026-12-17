"""Von Hand gepixelte Ruhe-Bilder des Helden (48 px, stilisiert) fuer alle 8 Richtungen.

Gerenderte Figuren sind bei 48 px nicht so klar wie von Hand gesetzte Pixel (Augen, Spalt zwischen
den Beinen, Gewehr). Deshalb sind die Ansichten hier Pixel fuer Pixel beschrieben:
- Fuellflaechen als Zeichenketten (ein Zeichen = eine Farbe aus P), Zeile fuer Zeile
- Arme als schattierte Glieder, Haende als kleine Ovale (Licht immer von links oben)
- das Gewehr als Linie mit Kolben, Verschluss, Lauf und Vorderschaft
- die Beine aus einem kleinen Bein-Geruest (Huefte, Knie, Knoechel), in jede Blickrichtung
  projiziert; so laufen alle Richtungen mit demselben Schritt (Gehen: 8 Bilder)
- zum Schluss automatisch der Aussenumriss
Von Hand gezeichnet sind die 5 Richtungen s, sw, w, nw, n; so, o und no sind ihre Spiegelbilder.
make_iso_held.py setzt die Bilder ins Sheet ein.

Koordinaten = Pixel im Sheet-Feld (52 x 57), Fusspunkt (26, 51): Spalte 26 ist die Mitte,
die unterste Fuellzeile (Sohle) ist Zeile 50, der Umriss darunter Zeile 51.
"""
import math

from PIL import Image

BREITE, HOEHE = 52, 57

P = {
    'o': (38, 17, 19),
    # Haare, Haut, Bart, Auge
    'h': (38, 24, 18), 'H': (64, 42, 28), 'i': (98, 68, 44),
    's': (100, 66, 50), 'S': (140, 98, 72), 'k': (176, 132, 98), 'K': (206, 166, 128),
    'b': (32, 20, 16), 'B': (58, 38, 26), 'e': (22, 12, 10),
    # Isomatte, Leder
    'q': (94, 74, 50), 'r': (138, 112, 78), 'R': (186, 160, 120), 'l': (66, 42, 26), 'L': (98, 64, 40),
    # Jacke (dunkel -> hell), Shirt
    '1': (22, 32, 20), '2': (36, 52, 30), '3': (52, 74, 40), '4': (72, 98, 52), '5': (100, 130, 68),
    '6': (84, 80, 72), '7': (118, 112, 98), '8': (152, 144, 126),
    # Traeger, Rucksack (dunkel -> hell)
    'g': (50, 56, 34), 'G': (84, 92, 56),
    'a': (32, 36, 22), 'A': (50, 56, 34), 'c': (70, 78, 46), 'C': (92, 98, 60), 'd': (122, 126, 80),
    # Metall
    'n': (30, 30, 34), 'm': (46, 46, 50), 'N': (80, 80, 86), 'M': (110, 108, 108),
    # Hose, Stiefel
    'p': (30, 28, 28), 'P': (46, 44, 42), 'Q': (62, 60, 56), 'U': (84, 80, 72),
    't': (52, 32, 20), 'T': (82, 54, 32), 'u': (118, 80, 48), 'x': (30, 22, 20),
    # Holz
    'v': (52, 28, 16), 'w': (92, 52, 28), 'y': (132, 82, 46),
    # Muendungsfeuer
    'z': (214, 96, 36), 'F': (250, 186, 72), 'f': (255, 246, 196),
    # Blut
    'X': (62, 10, 12), 'Y': (98, 16, 18), 'Z': (132, 28, 26),
}
_OHNE_UMRISS = {P['X'], P['Y'], P['Z']}       # Blutlache bekommt keinen Umriss
LICHT = (-0.6, -0.8)            # Bildschirmrichtung zum Licht (links oben)


class Bild:
    """Pixelraster. Gezeichnet wird immer in Koordinaten des 52x57-Felds (Fusspunkt 26/51);
    ox/oy verschieben auf eine groessere Leinwand (Tod: 96x84)."""

    def __init__(self, breite=BREITE, hoehe=HOEHE, ox=0, oy=0):
        self.w, self.h, self.ox, self.oy = breite, hoehe, ox, oy
        self.g = [[None] * breite for _ in range(hoehe)]

    def setz(self, x, y, ch):
        x, y = x + self.ox, y + self.oy
        if 0 <= y < self.h and 0 <= x < self.w:
            self.g[y][x] = ch

    def zeilen(self, z, dx=0):
        """z: {Zeile: [(Spalte, "Pixel"), ...]}; Leerzeichen bleiben frei."""
        for y, teile in z.items():
            for x, s in teile:
                for i, ch in enumerate(s):
                    if ch != " ":
                        self.setz(x + dx + i, y, ch)

    def glied(self, p0, p1, r0, r1, rampe):
        """Rundes Glied von p0 nach p1, schattiert: links oben hell, rechts unten dunkel."""
        (x0, y0), (x1, y1) = p0, p1
        vx, vy = x1 - x0, y1 - y0
        ln2 = vx * vx + vy * vy or 1e-9
        rm = max(r0, r1) + 1
        for y in range(int(min(y0, y1) - rm), int(max(y0, y1) + rm) + 1):
            for x in range(int(min(x0, x1) - rm), int(max(x0, x1) + rm) + 1):
                t = max(0.0, min(1.0, ((x - x0) * vx + (y - y0) * vy) / ln2))
                qx, qy = x0 + vx * t, y0 + vy * t
                d = math.hypot(x - qx, y - qy)
                r = r0 + (r1 - r0) * t
                if d <= r:
                    nx, ny = ((x - qx) / r, (y - qy) / r) if d > 1e-6 else (0.0, 0.0)
                    self.setz(x, y, _ton(rampe, nx * LICHT[0] + ny * LICHT[1]))

    def oval(self, cx, cy, rx, ry, rampe):
        for y in range(int(cy - ry - 1), int(cy + ry + 2)):
            for x in range(int(cx - rx - 1), int(cx + rx + 2)):
                nx, ny = (x - cx) / rx, (y - cy) / ry
                if nx * nx + ny * ny <= 1.0:
                    self.setz(x, y, _ton(rampe, nx * LICHT[0] + ny * LICHT[1]))

    def gewehr(self, kolben, muendung, schaft=(0.6, 0.75), kolben_bis=0.22, verschluss_bis=0.42, nur_lauf=False):
        """Gewehr als Linie; Teile nach Anteil der Laenge. Dicke quer zur Linie: bei flachen Linien
        nach unten, bei steilen (Gewehr zeigt zum Betrachter) zur Seite; helle Kante links oben."""
        (x0, y0), (x1, y1) = kolben, muendung
        steil = abs(y1 - y0) > abs(x1 - x0)
        n = int(max(abs(x1 - x0), abs(y1 - y0)) * 3) + 1
        for i in range(n + 1):
            t = i / n
            x, y = int(round(x0 + (x1 - x0) * t)), int(round(y0 + (y1 - y0) * t))

            def setz3(*farben):
                for k, ch in enumerate(farben):
                    if steil:
                        self.setz(x - 1 + k, y, ch)
                    else:
                        self.setz(x, y - 1 + k, ch)
            if nur_lauf or t >= verschluss_bis and not (schaft[0] < t < schaft[1]):
                setz3("N", "n")                                                     # Lauf
            elif t < kolben_bis:
                setz3("y", "w", "v")
            elif t < verschluss_bis:
                setz3("N", "m", "n")
            else:
                setz3("N", "w", "v")

    def atmen(self):
        """Einatmen: alles oberhalb der Schultern (Zeilen 0..9) sinkt um einen Pixel."""
        for y in range(9 + self.oy, self.oy - 1, -1):
            for x in range(self.w):
                if self.g[y][x]:
                    self.g[y + 1][x] = self.g[y][x]
                self.g[y][x] = None

    def flaeche(self, ecken, ch):
        """Vieleck (Bildpunkte) mit einer Farbe fuellen."""
        xs, ys = [e[0] for e in ecken], [e[1] for e in ecken]
        for y in range(int(min(ys)) - 1, int(max(ys)) + 2):
            for x in range(int(min(xs)) - 1, int(max(xs)) + 2):
                innen = False
                j = len(ecken) - 1
                for i in range(len(ecken)):
                    (xi, yi), (xj, yj) = ecken[i], ecken[j]
                    if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                        innen = not innen
                    j = i
                if innen:
                    self.setz(x, y, ch)

    def png(self, spiegeln=False, umriss_aussen=None):
        W, H = self.w, self.h
        achse = 2 * (26 + self.ox)                              # Spiegelachse = Fusspunkt
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        px = img.load()
        for y in range(H):
            for x in range(W):
                ch = self.g[y][x]
                if ch:
                    xx = achse - x if spiegeln else x
                    if 0 <= xx < W:
                        px[xx, y] = P[ch] + (255,)
        voll = [[px[x, y][3] > 0 and px[x, y][:3] not in _OHNE_UMRISS for x in range(W)] for y in range(H)]
        for y in range(H):
            for x in range(W):
                if px[x, y][3] == 0 and any(0 <= x + dx < W and 0 <= y + dy < H and voll[y + dy][x + dx]
                                            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    px[x, y] = P['o'] + (255,)
        return img


def _ton(rampe, licht):
    """licht -1..1 -> Zeichen aus der Rampe (dunkel -> hell)."""
    i = int(round((licht * 0.5 + 0.5) * (len(rampe) - 1) + 0.15))
    return rampe[max(0, min(len(rampe) - 1, i))]


# ---------------------------------------------------------------- s: von vorne

def ansicht_s(b, arme=True):
    F = {
        0: [(9, "HiiHh")],
        1: [(8, "HiiiHhh")],
        2: [(8, "HiHHHhh")],
        3: [(8, "HkKKkkh")],
        4: [(8, "HbbKbbh")],
        5: [(3, "RrlR"), (7, "o"), (8, "KekKkes"), (15, "o"), (16, "rlrq")],
        6: [(3, "rqlr"), (7, "o"), (8, "BkkKssB"), (15, "o"), (16, "qlqq")],
        7: [(3, "qrlq"), (7, "o"), (8, "BBBBbbb"), (15, "o"), (16, "qlqq")],
        8: [(4, "GGG"), (7, "o"), (8, "bBkSBbb"), (15, "o"), (16, "Ggg")],
        9: [(5, "Gg"), (9, "bBBbb"), (16, "gg")],
        10: [(5, "445"), (8, "34"), (10, "bbb"), (13, "23"), (15, "332")],
        11: [(4, "4544"), (8, "G47662g"), (15, "3321")],
    }
    arm_l = {12: "454", 13: "454", 14: "454", 15: "443", 16: "443", 17: "443", 18: "343", 19: "343", 20: "343",
             21: "332", 22: "332", 23: "332", 24: "332", 25: "332", 26: "GGg"}
    arm_r = {12: "332", 13: "332", 14: "322", 15: "322", 16: "322", 17: "221", 18: "221", 19: "221"}
    for r in range(12, 27):
        F[r] = [(4, arm_l[r]), (7, "1")] if arme else [(6, "43" if r < 20 else "32")]
        if r <= 18:
            F[r].append((8, "M48762m" if r == 14 else "G48762g"))
        elif r <= 23:
            F[r].append((8, "3477612"))
        elif r == 24:
            F[r].append((8, "3lLMLl2"))
        elif r == 25:
            F[r].append((8, "3pQPPp2"))
        else:
            F[r].append((8, "2222221"))
        if not arme:
            F[r] += [(15, "21")]
        elif r in arm_r:
            F[r] += [(15, "1"), (16, arm_r[r])]
        elif r <= 21:
            F[r] += [(15, "322"), (18, "1")]                 # Unterarm nach innen
        else:
            F[r] += [(15, "2221" if r < 26 else "1111")]
    d = 14                                                    # dieses Raster beginnt bei Spalte 14
    b.zeilen(F, d)
    if not arme:
        return
    b.gewehr((19.5 + d, 19.0), (0.0 + d, 33.0))
    b.zeilen({22: [(14, "kK")], 23: [(14, "Ss")], 27: [(4, "kKk")], 28: [(4, "Sks")]}, d)


# ---------------------------------------------------------------- n: von hinten

def ansicht_n(b, arme=True):
    if arme:                                                  # Muendung schaut rechts unten hervor
        b.gewehr((32, 28), (36, 31), nur_lauf=True)
    F = {
        0: [(23, "HiiHh")],
        1: [(22, "HiiiHhh")],
        2: [(22, "HiHHHhh")],
        3: [(22, "iHHHhhh")],
        4: [(21, "s"), (22, "HHHhhhh"), (29, "s")],
        5: [(22, "HHHhhhh")],
        6: [(22, "hHhhhhb")],
        7: [(18, "rRRlRRRRRRRRlRRq")],
        8: [(18, "qrrlrrrrrrrrlrrq")],
        9: [(18, "qqqlqqqqqqqqlqqq")],
        10: [(17, "454"), (20, "CCCCCCCCCCcA"), (32, "332")],
        11: [(17, "454"), (20, "cccccccccccA"), (32, "332")],
        12: [(17, "454"), (20, "AAAAAMAAAAAa"), (32, "322")],
        13: [(17, "454"), (20, "cCCCCCCCCCcA"), (32, "322")],
        16: [(17, "443"), (20, "aAAAAAAAAAAa"), (32, "321")],
        17: [(17, "343"), (20, "cCAAAAAAAAcA"), (32, "221")],
        22: [(17, "332"), (20, "cCAAAAAAAAcA"), (32, "221")],
        23: [(17, "332"), (20, "aaaaaaaaaaaa"), (32, "221")],
        24: [(17, "332"), (20, "233333332222"), (32, "221")],
        25: [(17, "GGg"), (20, "233333322221"), (32, "ggg")],
        26: [(18, "1111111111111111")],
    }
    for y in (14, 15):
        F[y] = [(17, "443"), (20, "cCCCCCCCCCcA"), (32, "321")]
    for y in range(18, 22):
        F[y] = [(17, "343" if y < 20 else "332"), (20, "cCAdCCCCCAcA"), (32, "221")]
    if not arme:                                              # Arme vorne im Anschlag: nur Jacke neben dem Rucksack
        for y in range(13, 26):
            F[y] = [(18, "43" if y < 20 else "32")] + [e for e in F[y] if e[0] == 20] + [(32, "21")]
    b.zeilen(F)


# ---------------------------------------------------------------- w: von der Seite (Blick nach links)

def ansicht_w(b, arme=True):
    F = {
        # Isomatte von der Stirnseite (aufgerollt), hinter dem Kopf
        3: [(31, "RRRr")],
        4: [(30, "RRrrrq")],
        5: [(30, "Rrqqrq")],
        6: [(30, "Rrqrrq")],
        7: [(30, "rrrrqq")],
        8: [(31, "qqqq")],
        # Rucksack
        9: [(29, "dCCCc")],
        10: [(28, "gCCCCcA")],
        11: [(28, "gcccccA")],
        12: [(28, "gAAMAAa")],
        13: [(28, "gcCCCcA")],
        14: [(29, "cCCCcA")],
        15: [(29, "aAAAAa")],
        16: [(29, "cAAAAA")],
        21: [(29, "cAAAAA")],
        25: [(29, "aaaaa")],
    }
    for y in range(17, 21):
        F[y] = [(29, "cAdCCA")]
    for y in range(22, 25):
        F[y] = [(29, "cCCCcA")]
    b.zeilen(F)
    # hinterer Stiefel schaut hinten heraus
    T = {10: [(25, "433")]}
    for y in range(11, 24):
        T[y] = [(22, "7444332" if y < 18 else "7443322")]
    T[14] = [(22, "74G4332")]                                 # Brusttasche
    T[15] = [(22, "74g4332")]
    T[24] = [(22, "lLllllL")]
    T[25] = [(22, "3333222")]
    T[26] = [(22, "1111111")]
    b.zeilen(T)
    K = {
        0: [(23, "HiiHh")],
        1: [(22, "HiiiHhh")],
        2: [(22, "iHHHHhh")],
        3: [(22, "kKiHHhh")],
        4: [(21, "kbbkHHhh")],
        5: [(21, "kekkShhh")],
        6: [(20, "KkksSshhh")],
        7: [(21, "BBBBBbhh")],
        8: [(21, "bBBBBbb")],
        9: [(22, "bBBbb")],
        10: [(23, "bb")],
    }
    b.zeilen(K)
    if not arme:
        return
    b.gewehr((33, 21), (2, 26), schaft=(0.58, 0.72))
    b.glied((25.5, 12), (21.5, 18), 1.7, 1.5, "12345")       # Oberarm
    b.glied((21.5, 18), (15.0, 23.0), 1.5, 1.3, "12345")     # Unterarm zum Vorderschaft
    b.oval(14.5, 23.3, 1.1, 1.3, "gGG")                       # Buendchen
    b.oval(12.8, 23.8, 1.4, 1.2, "sSkK")                      # Hand


# ---------------------------------------------------------------- sw: schraeg von vorne (Blick nach links unten)

def ansicht_sw(b, arme=True):
    F = {
        2: [(30, "RRRr")],
        3: [(29, "RRrrrq")],
        4: [(29, "rrlrqq")],
        5: [(29, "qqlqq")],
        6: [(30, "qqq")],
        8: [(30, "GGgg")],
        12: [(31, "AMAa")],
        16: [(31, "AAAa")],
        24: [(31, "aaa")],
    }
    for y in list(range(9, 12)) + list(range(13, 16)):
        F[y] = [(31, "CCcA")]
    for y in range(17, 24):
        F[y] = [(31, "dCcA" if y < 22 else "cccA")]
    b.zeilen(F)
    T = {
        10: [(20, "445"), (23, "bbb"), (26, "3332")],
        11: [(18, "4544"), (22, "G477g"), (27, "3322")],
        24: [(20, "3lLMLll2"), (28, "221")],
        25: [(20, "3pQPPp22"), (28, "221")],
        26: [(19, "111111111111")],
    }
    for y in range(12, 24):
        mitte = ("M8762m3" if y == 14 else "G8762g3") if y <= 18 else "3876123"
        T[y] = ([(18, "454" if y < 16 else "343"), (21, "1")] if arme else [(20, "43")]) + [(22, mitte), (29, "221")]
    b.zeilen(T)
    K = {
        0: [(23, "HiiHh")],
        1: [(22, "HiiiHhh")],
        2: [(22, "iHHHHhh")],
        3: [(21, "kKKkHHhh")],
        4: [(21, "kbkkbsHh")],
        5: [(21, "KekKesSh")],
        6: [(20, "KkkKssSh"), (28, "h")],
        7: [(21, "BBBBBbbh")],
        8: [(21, "bBkBBbbb")],
        9: [(22, "bBBbbb")],
        10: [(23, "bbb")],
    }
    b.zeilen(K)
    if not arme:
        return
    # hinterer Arm (zur Griffhand), dann Gewehr, dann vorderer Arm zum Vorderschaft
    b.glied((30.0, 12.5), (30.5, 19.0), 1.4, 1.3, "1233")
    b.glied((30.5, 19.0), (25.0, 23.5), 1.3, 1.1, "1233")
    b.gewehr((31, 21), (4, 35))
    b.oval(23.6, 24.6, 1.2, 1.1, "sSkK")
    b.glied((19.5, 12.5), (18.5, 19.5), 1.7, 1.5, "12345")
    b.glied((18.5, 19.5), (16.0, 26.5), 1.5, 1.3, "12345")
    b.oval(15.8, 27.0, 1.2, 1.0, "gGG")
    b.oval(15.0, 28.6, 1.3, 1.2, "sSkK")


# ---------------------------------------------------------------- nw: schraeg von hinten (Blick nach links oben)

def ansicht_nw(b, arme=True):
    if arme:
        b.gewehr((21, 20), (11, 16), nur_lauf=True)            # Lauf schaut vorne links heraus
        b.glied((20.0, 12.5), (19.0, 19.5), 1.7, 1.5, "12345")  # linker Arm, nach vorne
        b.glied((19.0, 19.5), (17.5, 22.5), 1.5, 1.3, "12345")
        b.zeilen({y: [(33, "221")] for y in range(11, 23)})   # rechter Arm hinter dem Rucksack
    else:
        b.zeilen({y: [(20, "43" if y < 20 else "32")] for y in range(12, 24)})
    K = {
        0: [(23, "HiiHh")],
        1: [(22, "HiiiHhh")],
        2: [(22, "iHHHHhh")],
        3: [(22, "iHHHhhh")],
        4: [(21, "kSHHhhhh")],
        5: [(21, "BsSHhhhh")],
        6: [(21, "BBsHhhhh")],
        7: [(22, "BBhhhh")],
        8: [(22, "hhhhh")],
    }
    b.zeilen(K)
    F = {
        7: [(26, "RRRRRRRr")],
        8: [(24, "rRRlRRRlRq")],
        9: [(24, "qrrlrrrlrqq")],
        10: [(22, "dCCCCCCCCCCcA")],
        11: [(21, "4"), (22, "CCCCCCCCCCccA")],
        12: [(21, "4"), (22, "AAAAAAMAAAAAa")],
        16: [(22, "aAAAAAAAAAAAa")],
        22: [(22, "cCAAAAAAAAAcA")],
        23: [(22, "ccccccccccccA")],
        24: [(19, "233"), (22, "ccccccccccccA"), (35, "1")],
        25: [(19, "2333"), (23, "aaaaaaaaaaaa"), (35, "1")],
        26: [(19, "11111111111111111")],
    }
    for y in (13, 14, 15):
        F[y] = [(22, "cCCCCCCCCCccA")]
    for y in range(17, 22):
        F[y] = [(22, "cCAdCCCCCCAcA")]
    b.zeilen(F)


# ---------------------------------------------------------------- Beine (fuer Ruhe und Gehen)
# Bodenrichtungen auf dem Bildschirm (2:1-Isometrie, pro Modelleinheit)
_RICHTUNG = {"n": (0.0, -0.5), "s": (0.0, 0.5), "o": (1.0, 0.0), "w": (-1.0, 0.0),
             "so": (0.71, 0.35), "sw": (-0.71, 0.35), "no": (0.71, -0.35), "nw": (-0.71, -0.35)}
# Blickrichtung -> (vorne, links der Figur)
_ACHSEN = {"s": ("s", "o"), "sw": ("sw", "so"), "w": ("w", "s"), "nw": ("nw", "sw"), "n": ("n", "w")}
OBERSCHENKEL, UNTERSCHENKEL, KNOECHEL = 12.0, 10.5, 1.5     # Pixel (senkrecht)
HUEFTE_BREIT = 3.0


def _bein_winkel(phase):
    """Winkel (Oberschenkel nach vorne, Kniebeuge) beider Beine. phase None = Ruhe."""
    if phase is None:
        return [(0.06, 0.05), (-0.06, 0.05)]
    out = []
    for versatz in (0.0, math.pi):
        ph = phase + versatz
        a = 0.42 * math.sin(ph)                         # Schwung
        k = 0.05 + 0.95 * max(0.0, math.cos(ph)) ** 1.5  # Knie beugt beim Vorschwingen
        out.append((a, k))
    return out


def beine(b, richtung, phase=None, winkel=None):
    """Zeichnet Hose und Stiefel; gibt zurueck, um wie viele Pixel der Koerper tiefer sitzt.
    winkel: feste Bein-Winkel [(Schwung, Knie), (Schwung, Knie)] statt Gehen/Ruhe."""
    vorne, links = (_RICHTUNG[n] for n in _ACHSEN[richtung])
    winkel = winkel or _bein_winkel(phase)
    ruhe_hoehe = OBERSCHENKEL + UNTERSCHENKEL + KNOECHEL
    huefte = max(OBERSCHENKEL * math.cos(a) + UNTERSCHENKEL * math.cos(a - k) for a, k in winkel) + KNOECHEL
    tiefer = int(round(ruhe_hoehe - huefte))

    def bild(x, y, z):                                  # Modell (vorne, links, hoch) -> Pixel
        return (26 + vorne[0] * x + links[0] * y, 50.5 + vorne[1] * x + links[1] * y - z)
    teile = []
    for seite, (a, k) in zip((1, -1), winkel):
        y = HUEFTE_BREIT * seite
        hz = huefte
        knie = (OBERSCHENKEL * math.sin(a), hz - OBERSCHENKEL * math.cos(a))
        fuss = (knie[0] + UNTERSCHENKEL * math.sin(a - k), knie[1] - UNTERSCHENKEL * math.cos(a - k))
        h, kn, f = bild(0, y, hz), bild(knie[0], y, knie[1]), bild(fuss[0], y, fuss[1])
        zehe = bild(fuss[0] + 2.6, y, fuss[1] - 0.6)
        sohle = bild(fuss[0] + 1.0, y, fuss[1] - KNOECHEL + 0.3)
        teile.append((kn[1] + f[1], h, kn, f, zehe, sohle, seite))
    hm = bild(0, 0, huefte + 1.0)
    for _t, h, kn, f, zehe, sohle, seite in sorted(teile, key=lambda e: e[0]):   # hinteres Bein zuerst
        b.glied(h, kn, 2.9, 2.5, "pPQU")
        tasche = ((h[0] * 0.55 + kn[0] * 0.45) + links[0] * seite * 1.7, (h[1] * 0.55 + kn[1] * 0.45) + links[1] * seite * 1.7)
        b.oval(tasche[0], tasche[1], 1.2, 1.7, "pPQU")                            # Cargotasche
        b.glied(kn, f, 2.5, 2.1, "pPQU")
        b.glied(f, zehe, 2.1, 1.7, "tTTu")                                       # Stiefel
        b.glied((f[0], f[1] - 1.8), f, 2.2, 2.2, "tTTu")
        b.glied(sohle, (zehe[0], zehe[1] + 0.9), 1.0, 1.0, "xx")                 # Sohle
    b.oval(hm[0], hm[1] + 1.0, 5.2, 2.4, "pPQU")                                 # Becken
    return tiefer


# ---------------------------------------------------------------- Schiessen (Gewehr im Anschlag)

def _sicht(richtung):
    vorne, links = (_RICHTUNG[n] for n in _ACHSEN[richtung])

    def bild(p):
        x, y, z = p
        return (26 + vorne[0] * x + links[0] * y, 50.5 + vorne[1] * x + links[1] * y - z)

    def tiefe(p):                                       # > 0 = naeher beim Betrachter als der Rumpf
        return vorne[1] * p[0] + links[1] * p[1]
    return bild, tiefe, vorne


def anschlag(richtung, bild_nr):
    """Arme, Gewehr und Muendungsfeuer im Anschlag als Liste (Tiefe, Zeichenfunktion).
    Bild 0 zielen, 1 Schuss (Rueckstoss, Feuer), 2 nachziehen (Lauf leicht hoch)."""
    bild, tiefe, vorne = _sicht(richtung)
    rueck = {0: 0.0, 1: 1.3, 2: 0.5}[bild_nr]
    hoch = {0: 0.0, 1: 0.4, 2: 1.0}[bild_nr]
    v = lambda *a: tuple(a)                                                 # noqa: E731
    kolben = v(0.8 - rueck, 2.2, 42.0)
    muendung = v(kolben[0] + 15.0, 0.6, 42.3 + hoch)
    entlang = lambda t, dz=0.0: v(*(kolben[i] + (muendung[i] - kolben[i]) * t for i in range(2)),  # noqa: E731
                                  kolben[2] + (muendung[2] - kolben[2]) * t + dz)
    griff, vorderhand = entlang(0.24, -0.9), entlang(0.6, -0.7)
    s1, s2 = v(-rueck * 0.5, 3.4, 39.5), v(-rueck * 0.5, -3.4, 39.5)        # Schultern (Kolbenseite, andere)
    e1, e2 = v(1.0 - rueck, 6.2, 37.0), v(4.5 - rueck, -4.0, 37.0)          # Ellbogen
    teile = []

    def arm(sch, ell, hand):
        def f(b):
            b.glied(bild(sch), bild(ell), 1.7, 1.5, "12345")
            b.glied(bild(ell), bild(hand), 1.5, 1.3, "12345")
        return f

    def hand(p):
        def f(b):
            x, y = bild(p)
            b.oval(x, y, 1.3, 1.2, "sSkK")
        return f

    def gewehr(b):
        b.gewehr(bild(kolben), bild(muendung), kolben_bis=0.2, verschluss_bis=0.4, schaft=(0.5, 0.68))

    def feuer(b):
        fx, fy = bild(v(muendung[0] + 1.8, muendung[1], muendung[2]))
        b.oval(fx, fy, 2.4, 1.8, "zFFf")
        b.oval(fx, fy, 1.1, 0.9, "ff")
        for dx, dy in ((3, 0), (-3, 0), (0, -2), (0, 2)):
            b.setz(int(round(fx + dx)), int(round(fy + dy)), "F")

    mitte = lambda a, b_: tuple((a[i] + b_[i]) / 2 for i in range(3))     # noqa: E731
    teile.append((tiefe(mitte(s2, griff)), arm(s2, e2, vorderhand)))
    teile.append((tiefe(mitte(kolben, muendung)), gewehr))
    teile.append((tiefe(mitte(s1, griff)) + 0.2, arm(s1, e1, griff)))
    teile.append((tiefe(griff) + 0.3, hand(griff)))
    teile.append((tiefe(vorderhand) + 0.3, hand(vorderhand)))
    if bild_nr == 1:
        teile.append((tiefe(muendung) + 0.5, feuer))
    return teile


ANSICHTEN = {"s": (ansicht_s, False), "sw": (ansicht_sw, False), "w": (ansicht_w, False),
             "nw": (ansicht_nw, False), "n": (ansicht_n, False),
             "so": (ansicht_sw, True), "o": (ansicht_w, True), "no": (ansicht_nw, True)}
_GRUND = {"so": "sw", "o": "w", "no": "nw"}


def figur(richtung, phase=None, atem=0.0, schuss=None):
    """Ein Bild (52 x 57, Fusspunkt 26/51), ohne Bodenschatten. phase None = Ruhe, sonst Gehen (Rad);
    schuss = 0/1/2 fuer das Schiessen (Gewehr im Anschlag)."""
    zeichne, spiegeln = ANSICHTEN[richtung]
    grund = _GRUND.get(richtung, richtung)
    unten, oben = Bild(), Bild()
    tiefer = beine(unten, grund, phase)
    zeichne(oben, arme=schuss is None)
    if atem > 0.75:
        oben.atmen()
    vor = []
    if schuss is not None:
        for t, f in sorted(anschlag(grund, schuss), key=lambda e: e[0]):
            (f(unten) if t < -0.3 else vor.append(f))       # hinter dem Rumpf: zuerst zeichnen
        for f in vor:
            f(oben)
    # Oberkoerper (mit Armen und Gewehr) ueber die Beine legen, beim Gehen mitwippen
    _auflegen(unten, oben, tiefer)
    return unten.png(spiegeln)


def _auflegen(unten, oben, tiefer=0, kipp=0.0, zurueck=0.0, vorne=(0.0, 0.0)):
    """Oberkoerper auf die Beine legen. kipp = Winkel (Rad), um den er um die Huefte nach hinten
    faellt: Punkte ueber der Huefte wandern entgegen der Blickrichtung `vorne` und werden je nach
    Richtung gestaucht; zurueck = ganzer Oberkoerper so viele Pixel nach hinten."""
    hx, hy = 26 + oben.ox, 27 + oben.oy                     # Drehpunkt: Huefte
    a = vorne[0] * math.sin(kipp)
    c = math.cos(kipp) + vorne[1] * math.sin(kipp)
    for y in range(unten.h):
        for x in range(unten.w):
            # rueckwaerts: Zielpixel -> Quellpixel
            ty = y - tiefer - hy + zurueck * vorne[1] * 2
            tx = x - hx + zurueck * vorne[0]
            if abs(c) < 1e-3:
                continue
            dy = ty / c if ty < 0 else ty
            dx = tx - (a * dy if ty < 0 else 0)
            sx, sy = int(round(hx + dx)), int(round(hy + dy))
            if 0 <= sx < oben.w and 0 <= sy < oben.h and oben.g[sy][sx]:
                unten.g[y][x] = oben.g[sy][sx]


def ruhe(richtung, atem=0.0):
    return figur(richtung, None, atem)


def gehen(richtung, i, n=8):
    return figur(richtung, 2 * math.pi * i / n)


def schiessen(richtung, i):
    return figur(richtung, None, 0.0, i)


# ---------------------------------------------------------------- Tod (6 Bilder, grosse Leinwand)

TOD_BILD, TOD_ANKER = (96, 84), (48, 54)
_TOD_OX, _TOD_OY = TOD_ANKER[0] - 26, TOD_ANKER[1] - 51
# (Beinwinkel oder None, Kippwinkel, nach hinten) fuer Bild 0..3; 4 und 5 liegen am Boden
_TOD = [(None, 0.12, 1.0), ([(0.15, 0.55), (0.1, 0.5)], 0.18, 1.0), ([(0.0, 1.5), (0.05, 1.5)], 0.28, 1.5),
        ([(-0.3, 1.3), (-0.25, 1.25)], 0.95, 2.0)]


def tod(richtung, i):
    """Bild 0 Treffer, 1 Knie geben nach, 2 kniet, 3 kippt nach hinten, 4 liegt, 5 liegt in Blutlache."""
    zeichne, spiegeln = ANSICHTEN[richtung]
    grund = _GRUND.get(richtung, richtung)
    unten = Bild(*TOD_BILD, _TOD_OX, _TOD_OY)
    if i >= 4:
        leiche(unten, grund, blut=i == 5)
        return unten.png(spiegeln)
    winkel, kipp, zurueck = _TOD[i]
    tiefer = beine(unten, grund, winkel=winkel or _bein_winkel(None))
    oben = Bild(*TOD_BILD, _TOD_OX, _TOD_OY)
    zeichne(oben)
    if i == 0:                                              # Treffer: Blutspritzer auf der Brust
        bild, _t, _v = _sicht(grund)
        bx, by = bild((1.5, 0.0, 33.0))
        for dx, dy, ch in ((0, 0, "Z"), (1, -1, "Y"), (-1, 1, "Y"), (2, 0, "Z"), (0, -2, "Z")):
            oben.setz(int(bx) + dx, int(by) + dy, ch)
    _auflegen(unten, oben, tiefer, kipp, zurueck, _RICHTUNG[_ACHSEN[grund][0]])
    return unten.png(spiegeln)


def leiche(b, richtung, blut=False):
    """Der Held liegt auf dem Ruecken, Fuesse am Fusspunkt, Kopf nach hinten (entgegen der Blickrichtung)."""
    bild, _t, vorne = _sicht(richtung)
    links = _RICHTUNG[_ACHSEN[richtung][1]]
    pt = lambda x, y, z=0.0: bild((x, y, z))                                    # noqa: E731
    seite = lambda y: links[1] * y                                             # > 0 = naeher am Betrachter  # noqa: E731
    if blut:
        for r, ch in ((9.0, "X"), (7.0, "Y"), (4.0, "Z")):
            cx, cy = pt(-29, 1.0)
            rx = max(abs(vorne[0]) * r * 1.6 + abs(links[0]) * r, r * 0.9)
            ry = max(abs(vorne[1]) * r * 1.6 + abs(links[1]) * r, r * 0.45)
            b.oval(cx, cy, rx, ry, ch)
    hinten, davor = [], []

    def arm(sy):
        def f():
            sch, ell, hand = pt(-34, 5.5 * sy, 3), pt(-28, 9.5 * sy, 2), pt(-22, 11 * sy, 1.5)
            b.glied(sch, ell, 1.7, 1.5, "12345")
            b.glied(ell, hand, 1.5, 1.3, "12345")
            b.oval(*hand, 1.3, 1.2, "sSkK")
        (hinten if seite(sy * 9) < 0 else davor).append(f)

    def gewehr():
        y = -12.0
        b.gewehr(pt(-26, y, 1), pt(-8, y + 3, 1), kolben_bis=0.2, verschluss_bis=0.38, schaft=(0.5, 0.66))
    (hinten if seite(-12) < 0 else davor).append(gewehr)
    arm(1)
    arm(-1)
    for f in hinten:
        f()
    # Isomatte und Rucksack schauen seitlich unter ihm hervor
    for sy in (1, -1):
        b.oval(*pt(-36, 7.0 * sy, 1.5), 2.0, 1.6, "qrR")
        b.glied(pt(-23, 6.0 * sy, 1.5), pt(-33, 6.5 * sy, 1.5), 1.3, 1.3, "acC")
    # Beine (Fuesse zeigen nach oben)
    for sy in (1, -1):
        huefte, knie, knoechel = pt(-21, 3.0 * sy, 2.5), pt(-11, 3.4 * sy, 3.5), pt(-1.5, 3.4 * sy, 2.0)
        b.glied(huefte, knie, 2.7, 2.4, "pPQU")
        b.glied(knie, knoechel, 2.4, 2.1, "pPQU")
        b.glied(knoechel, pt(0.0, 3.6 * sy, 5.5), 2.0, 1.8, "tTTu")
        b.oval(*pt(0.3, 3.6 * sy, 6.2), 1.4, 1.1, "xx")
    # Rumpf: Jacke, Shirt, Traeger, Guertel
    b.flaeche([pt(-20, -5.2, 4), pt(-35, -6.0, 4), pt(-35, 6.0, 4), pt(-20, 5.2, 4)], "3")
    for sy in (1, -1):
        b.glied(pt(-21, 4.6 * sy, 4.2), pt(-34, 5.4 * sy, 4.2), 0.8, 0.8, "2" if seite(sy) > 0 else "4")
    b.glied(pt(-22, 0, 4.5), pt(-34, 0, 4.5), 1.3, 1.3, "678")
    for sy in (1, -1):
        b.glied(pt(-27, 2.8 * sy, 4.6), pt(-35, 3.2 * sy, 4.6), 0.8, 0.8, "gG")
    b.glied(pt(-21, -5.0, 4.4), pt(-21, 5.0, 4.4), 0.8, 0.8, "lL")
    b.oval(*pt(-21, 0, 4.6), 0.9, 0.8, "MM")
    # Kopf: Haare unten, Gesicht nach oben, Bart Richtung Brust, Augen zu
    b.oval(*pt(-39.5, 0, 3.0), 3.4, 3.0, "hHi")
    b.oval(*pt(-38.6, 0, 4.4), 2.6, 2.3, "sSkK")
    b.oval(*pt(-36.6, 0, 4.6), 2.2, 1.6, "bB")
    for sy in (1, -1):
        b.setz(*(int(round(v)) for v in pt(-39.2, 1.1 * sy, 5.0)), "b")
    for f in davor:
        f()
