"""Grafiken fuer den Testraum «Testgelände» (Aufloesungs-Vergleich 16 / 24 / 32).

Aufruf im Projektordner:  python3 tools/make_test_art.py

Quellen (hochaufgeloeste Konzeptbilder) liegen in art/test_aufloesung/quelle/:
    spieler.png, zombie.png, objekte.png
Ergebnis pro Rastergroesse N in art/test_aufloesung/<N>/:
    spieler.png, zombie.png, jukebox.png, kacheln.png (Boden, Gras, Wand, Fenster je N x N)

Regel: Eine Kachel ist N x N Pixel. Ein Mensch ist etwa 1 Kachel hoch (wie im Asset-Pack:
16 hoch auf 16er-Kacheln). Die Jukebox ist 18 x 24 bei 16 und wird mitskaliert.
Verkleinert wird nicht mit Weichzeichnen, sondern pro Zielpixel mit der haeufigsten Farbe
aus einer kleinen Palette; danach bekommt die Figur einen dunklen 1-Pixel-Umriss.
"""
from pathlib import Path
import random

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "art" / "test_aufloesung" / "quelle"
OUT = ROOT / "art" / "test_aufloesung"
SIZES = [16, 24, 32]
OUTLINE = (24, 20, 28, 255)


# ------------------------------------------------------------------ Figuren verkleinern

def crop_to_content(im: Image.Image) -> Image.Image:
    return im.crop(im.getbbox())


def key_out(im: Image.Image, bg: tuple, tol: int = 28) -> Image.Image:
    """Hintergrundfarbe transparent machen."""
    im = im.convert("RGBA")
    px = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) < tol:
                px[x, y] = (0, 0, 0, 0)
    return im


def pixelate(src: Image.Image, w: int, h: int, colors: int) -> Image.Image:
    """Auf w x h verkleinern: pro Zielpixel die haeufigste Palettenfarbe, Alpha nach Deckung."""
    src = src.convert("RGBA")
    # Palette nur aus den Pixeln der Figur (sonst frisst der Hintergrund Farben)
    opaque_px = [c[:3] for c in getattr(src, "get_flattened_data", src.getdata)() if c[3] > 128]
    sample = Image.new("RGB", (len(opaque_px), 1))
    sample.putdata(opaque_px)
    pal_src = sample.quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
    palette = pal_src.getpalette()[: colors * 3]
    idx = src.convert("RGB").quantize(palette=pal_src, dither=Image.Dither.NONE).load()
    alpha = src.split()[3].load()
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    o = out.load()
    sx, sy = src.width / w, src.height / h
    for ty in range(h):
        for tx in range(w):
            x0, x1 = int(tx * sx), max(int((tx + 1) * sx), int(tx * sx) + 1)
            y0, y1 = int(ty * sy), max(int((ty + 1) * sy), int(ty * sy) + 1)
            counts: dict[int, int] = {}
            opaque = total = 0
            for y in range(y0, min(y1, src.height)):
                for x in range(x0, min(x1, src.width)):
                    total += 1
                    if alpha[x, y] > 128:
                        opaque += 1
                        k = idx[x, y]
                        counts[k] = counts.get(k, 0) + 1
            if total and opaque / total >= 0.45 and counts:
                k = max(counts, key=counts.get)
                o[tx, ty] = (palette[k * 3], palette[k * 3 + 1], palette[k * 3 + 2], 255)
    return out


def add_outline(im: Image.Image) -> Image.Image:
    """Randpixel der Figur dunkel faerben (Umriss innerhalb der Figur)."""
    out = im.copy()
    px, o = im.load(), out.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            if px[x, y][3] == 0:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if not (0 <= nx < w and 0 <= ny < h) or px[nx, ny][3] == 0:
                    o[x, y] = OUTLINE
                    break
    return out


def figure(src: Image.Image, height: int, colors: int) -> Image.Image:
    src = crop_to_content(src)
    width = max(1, round(src.width * height / src.height))
    return add_outline(pixelate(src, width, height, colors))


# ------------------------------------------------------------------ Kacheln zeichnen
# Gezeichnet in "Welt-Einheiten": Bretter, Ziegel usw. sind ueberall gleich gross,
# darum hat eine 32er-Kachel mehr Pixel pro Brett und damit Platz fuer Details.

def tiles(n: int) -> Image.Image:
    rnd = random.Random(7)
    s = n / 16.0
    img = Image.new("RGBA", (n * 4, n), (0, 0, 0, 0))
    p = img.load()

    # 0: Holzboden - 4 Bretter pro Kachel, Maserung erst ab genug Pixeln
    plank = n // 4
    for y in range(n):
        for x in range(n):
            row = y // plank
            c = [(134, 92, 62), (124, 84, 56), (140, 98, 66), (128, 88, 58)][row % 4]
            if y % plank == plank - 1:
                c = (84, 56, 40)
            elif (x + row * n // 3) % n == 0:
                c = (96, 64, 44)
            elif s > 1 and rnd.random() < 0.06 * s:
                c = tuple(v - 10 for v in c)
            p[x, y] = c + (255,)

    # 1: Gras - Grundton + Halme, Halme werden mit mehr Pixeln feiner
    for y in range(n):
        for x in range(n):
            p[n + x, y] = (78, 112, 72, 255)
    for _ in range(int(10 * s * s)):
        x, y = rnd.randrange(n), rnd.randrange(1, n)
        p[n + x, y] = (104, 140, 88, 255)
        if s > 1:
            p[n + x, y - 1] = (124, 160, 100, 255)
    for _ in range(int(3 * s)):
        x, y = rnd.randrange(n), rnd.randrange(n)
        p[n + x, y] = (62, 92, 60, 255)

    # 2: Wand - Ziegel 8 x 4 Welt-Pixel
    bw, bh = max(2, round(8 * s)), max(2, round(4 * s))
    for y in range(n):
        for x in range(n):
            r = y // bh
            xo = (x + (bw // 2 if r % 2 else 0)) % bw
            c = (150, 92, 78) if (r + (x + (bw // 2 if r % 2 else 0)) // bw) % 3 else (138, 84, 72)
            if y % bh == bh - 1 or xo == bw - 1:
                c = (92, 80, 84)
            p[2 * n + x, y] = c + (255,)

    # 3: Fenster - Wand mit Glas und Rahmen
    for y in range(n):
        for x in range(n):
            p[3 * n + x, y] = p[2 * n + x, y]
    m = max(1, round(2 * s))
    for y in range(m, n - m):
        for x in range(m, n - m):
            edge = x in (m, n - m - 1) or y in (m, n - m - 1) or x == n // 2
            glass = (120, 160, 190) if (x - y) % max(3, n // 3) else (170, 205, 225)
            p[3 * n + x, y] = ((70, 52, 44) if edge else glass) + (255,)
    return img


# ------------------------------------------------------------------ Hauptteil

def main() -> None:
    spieler = Image.open(SRC / "spieler.png").convert("RGBA")
    zombie = Image.open(SRC / "zombie.png").convert("RGBA")
    objekte = Image.open(SRC / "objekte.png").convert("RGBA")
    bg = objekte.getpixel((0, 0))[:3]
    # Jukebox oben rechts in objekte.png
    jb = key_out(objekte.crop((1060, 40, 1400, 450)), bg)

    for n in SIZES:
        d = OUT / str(n)
        d.mkdir(parents=True, exist_ok=True)
        s = n / 16.0
        colors = 10 if n == 16 else 14 if n == 24 else 20
        figure(spieler, n, colors).save(d / "spieler.png")
        figure(zombie, n, colors).save(d / "zombie.png")
        jbc = crop_to_content(jb)
        jw, jh = round(18 * s), round(24 * s)
        add_outline(pixelate(jbc, jw, jh, colors)).save(d / "jukebox.png")
        tiles(n).save(d / "kacheln.png")
        print(n, "->", d)


if __name__ == "__main__":
    main()
