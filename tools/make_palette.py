"""Feste Palette fuer die Iso-Grafik ableiten und vergleichen.

Aufruf im Projektordner:  python3 tools/make_palette.py
- Sammelt alle deckenden Farben aus art/haeuser_iso/ (Haeuser, Boden, Deko, Spielobjekte).
- Leitet daraus Paletten mit 32 und 48 Farben ab (k-means im Lab-Farbraum, seltene Akzentfarben
  zaehlen ueber die Wurzel der Haeufigkeit mit; jede Palettenfarbe ist eine echt verwendete Farbe;
  die Umrissfarbe ist immer dabei).
- Schreibt art/palette/zombie_<n>.gpl (Aseprite/GIMP) und .png (1 Pixel pro Farbe).
- Baut art/palette/vergleich.png: dieselbe Szene im Original, mit 48, 32 und mit Resurrect 64.
"""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "art" / "haeuser_iso"
OUT = ROOT / "art" / "palette"
UMRISS = (38, 17, 19)
# Resurrect 64 von Kerrie Lake (lospec.com/palette-list/resurrect-64)
RES64 = """2e222f 3e3546 625565 966c6c ab947a 694f62 7f708a 9babb2 c7dcd0 ffffff 6e2727 b33831 ea4f36 f57d4a
ae2334 e83b3b fb6b1d f79617 f9c22b 7a3045 9e4539 cd683d e6904e fbb954 4c3e24 676633 a2a947 d5e04b fbff86 165a4c
239063 1ebc73 91db69 cddf6c 313638 374e4a 547e64 92a984 b2ba90 0b5e65 0b8a8f 0eaf9b 30e1b9 8ff8e2 323353 484a77
4d65b4 4d9be6 8fd3ff 45293f 6b3e75 905ea9 a884f3 eaaded 753c54 a24b6f cf657f ed8099 831c5d c32454 f04f78 f68181
fca790 fdcbb0""".split()
RES64 = [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in RES64]

# Weitere fertige Paletten von lospec.com
EDG64 = """ff0040 131313 1b1b1b 272727 3d3d3d 5d5d5d 858585 b4b4b4 ffffff c7cfdd 92a1b9 657392 424c6e 2a2f4e 1a1932 0e071b
1c121c 391f21 5d2c28 8a4836 bf6f4a e69c69 f6ca9f f9e6cf edab50 e07438 c64524 8e251d ff5000 ed7614 ffa214 ffc825 ffeb57
d3fc7e 99e65f 5ac54f 33984b 1e6f50 134c4c 0c2e44 00396d 0069aa 0098dc 00cdf9 0cf1ff 94fdff fdd2ed f389f5 db3ffd 7a09fa
3003d9 0c0293 03193f 3b1443 622461 93388f ca52c9 c85086 f68187 f5555d ea323c c42430 891e2b 571c27""".split()
AAP64 = """060608 141013 3b1725 73172d b4202a df3e23 fa6a0a f9a31b ffd541 fffc40 d6f264 9cdb43 59c135 14a02e 1a7a3e 24523b
122020 143464 285cc4 249fde 20d6c7 a6fcdb ffffff fef3c0 fad6b8 f5a097 e86a73 bc4a9b 793a80 403353 242234 221c1a 322b28
71413b bb7547 dba463 f4d29c dae0ea b3b9d1 8b93af 6d758d 4a5462 333941 422433 5b3138 8e5252 ba756a e9b5a3 e3e6ff b9bffb
849be4 588dbe 477d85 23674e 328464 5daf8d 92dcba cdf7e2 e4d2aa c7b08b a08662 796755 5a4e44 423934""".split()
APOLLO = """172038 253a5e 3c5e8b 4f8fba 73bed3 a4dddb 19332d 25562e 468232 75a743 a8ca58 d0da91 4d2b32 7a4841 ad7757 c09473
d7b594 e7d5b3 341c27 602c2c 884b2b be772b de9e41 e8c170 241527 411d31 752438 a53030 cf573c da863e 1e1d39 402751 7a367b
a23e8c c65197 df84a5 090a14 10141f 151d28 202e37 394a50 577277 819796 a8b5b2 c7cfcc ebede9""".split()
EDG64, AAP64, APOLLO = ([tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in p] for p in (EDG64, AAP64, APOLLO))


def lab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def bilder():
    for f in sorted(SRC.rglob("*.png")):
        if f.name.startswith(("stil", "vorschau")):
            continue
        yield f


def farben():
    cnt = {}
    for f in bilder():
        a = np.asarray(Image.open(f).convert("RGBA")).reshape(-1, 4)
        a = a[a[:, 3] == 255][:, :3]
        u, n = np.unique(a, axis=0, return_counts=True)
        for c, k in zip(map(tuple, u), n):
            cnt[c] = cnt.get(c, 0) + int(k)
    cols = np.array(list(cnt.keys()))
    return cols, np.array([cnt[tuple(c)] for c in cols], float)


def bodenfarben(n):
    """Die n haeufigsten Farben der Bodenkacheln: sie bleiben fest, sonst wird der Boden flach."""
    a = np.asarray(Image.open(SRC / "boden.png").convert("RGBA")).reshape(-1, 4)
    a = a[a[:, 3] == 255][:, :3]
    u, c = np.unique(a, axis=0, return_counts=True)
    return [tuple(x) for x in u[np.argsort(-c)][:n]]


def ableiten(cols, counts, k, fest=(), it=40):
    L = lab(cols)
    w = np.sqrt(counts)
    rng = np.random.default_rng(3)
    # Start: gewichtet zufaellig; Umriss und Bodenfarben fest
    idx = rng.choice(len(cols), k, replace=False, p=w / w.sum())
    cen = L[idx].copy()
    pins = [UMRISS] + [c for c in fest if c != UMRISS]
    for i, c in enumerate(pins):
        cen[i] = lab(c)
    nfix = len(pins)
    for _ in range(it):
        lab_ = ((L[:, None] - cen[None]) ** 2).sum(2).argmin(1)
        for i in range(nfix, k):
            m = lab_ == i
            if m.any():
                cen[i] = (L[m] * w[m, None]).sum(0) / w[m].sum()
    # jede Palettenfarbe = naechste echt verwendete Farbe
    pal = [tuple(cols[np.argmin(((L - c) ** 2).sum(1))]) for c in cen]
    pal = sorted(set(pal), key=lambda c: (lab(c)[0]))
    return pal


def abbilden(img, pal):
    a = np.asarray(img.convert("RGBA")).copy()
    m = a[..., 3] == 255
    pl = lab(pal)
    src = a[m][:, :3]
    u, inv = np.unique(src, axis=0, return_inverse=True)
    near = ((lab(u)[:, None] - pl[None]) ** 2).sum(2).argmin(1)
    a[m, :3] = np.asarray(pal, np.uint8)[near][inv.ravel()]
    return Image.fromarray(a)


def szene():
    """Kleine Testszene: Boden 10x10 Kacheln, Haeuser und Deko."""
    W, H = 900, 560
    im = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    boden = Image.open(SRC / "boden.png").convert("RGBA")
    tiles = [boden.crop((i * 64, 0, i * 64 + 64, 32)) for i in range(boden.width // 64)]
    rnd = np.random.default_rng(1)
    for y in range(-2, 40):
        for x in range(-2, 16):
            t = tiles[int(rnd.integers(0, min(4, len(tiles))))]
            px, py = x * 64 + (32 if y % 2 else 0) - 32, y * 16 - 16
            im.paste(t, (px, py), t)
    stuecke = [("heldenhaus", 20, 10), ("laden", 430, 0), ("kapelle", 560, 250), ("scheune_holz", 40, 270),
               ("deko/birke", 360, 230), ("deko/busch", 330, 420), ("deko/brennfass", 480, 330),
               ("deko/autowrack", 300, 440), ("lagerfeuer", 400, 360), ("laterne", 250, 250)]
    for name, x, y in stuecke:
        f = SRC / (name + ".png")
        if f.exists():
            s = Image.open(f).convert("RGBA")
            im.paste(s, (x, y), s)
    return im


def gpl(pal, name):
    lines = ["GIMP Palette", "Name: %s" % name, "Columns: 8", "#"]
    lines += ["%3d %3d %3d\t%02x%02x%02x" % (c + c) for c in pal]
    (OUT / (name + ".gpl")).write_text("\n".join(lines) + "\n")
    strip = Image.new("RGB", (len(pal), 1))
    strip.putdata(pal)
    strip.save(OUT / (name + ".png"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cols, counts = farben()
    print("Farben im Bestand:", len(cols))
    p48 = ableiten(cols, counts, 48, bodenfarben(10))
    p32 = ableiten(cols, counts, 32, bodenfarben(6))
    gpl(p48, "zombie_48")
    gpl(p32, "zombie_32")
    base = szene()
    varianten = [("Original (%d Farben)" % len(cols), base), ("Eigene Palette 48", abbilden(base, p48)),
                 ("Eigene Palette 32", abbilden(base, p32)), ("Resurrect 64", abbilden(base, RES64))]
    W, H = base.size
    z = 2
    sheet = Image.new("RGB", (W * z * 2 + 30, (H * z + 50) * 2 + 10), (20, 18, 22))
    d = ImageDraw.Draw(sheet)
    for i, (titel, im) in enumerate(varianten):
        x, y = (i % 2) * (W * z + 30), (i // 2) * (H * z + 50)
        sheet.paste(im.resize((W * z, H * z), Image.NEAREST), (x, y + 40))
        d.text((x + 10, y + 10), titel, fill=(240, 230, 210), font_size=28)
    sheet.save(OUT / "vergleich.png")
    # Eigene 48 gegen fertige Paletten
    fertig = [("Original (%d Farben)" % len(cols), base), ("Eigene Palette 48", abbilden(base, p48)),
              ("Endesga 64", abbilden(base, EDG64)), ("AAP-64", abbilden(base, AAP64)),
              ("Apollo (46)", abbilden(base, APOLLO)), ("Resurrect 64", abbilden(base, RES64))]
    sheet = Image.new("RGB", (W * z * 2 + 30, (H * z + 50) * 3 + 10), (20, 18, 22))
    d = ImageDraw.Draw(sheet)
    for i, (titel, im) in enumerate(fertig):
        x, y = (i % 2) * (W * z + 30), (i // 2) * (H * z + 50)
        sheet.paste(im.resize((W * z, H * z), Image.NEAREST), (x, y + 40))
        d.text((x + 10, y + 10), titel, fill=(240, 230, 210), font_size=28)
    sheet.save(OUT / "vergleich_fertige.png")
    # Palettenstreifen zum Anschauen
    rows = [("48", p48), ("32", p32), ("R64", RES64)]
    sw = Image.new("RGB", (48 * 24 + 80, len(rows) * 30), (20, 18, 22))
    d = ImageDraw.Draw(sw)
    for r, (t, p) in enumerate(rows):
        d.text((6, r * 30 + 6), t, fill=(240, 230, 210), font_size=16)
        for i, c in enumerate(p):
            d.rectangle((70 + i * 24 % (48 * 24), r * 30 + 3, 70 + i * 24 % (48 * 24) + 22, r * 30 + 27), fill=c)
    sw.save(OUT / "paletten.png")
    print("48:", len(p48), " 32:", len(p32))


if __name__ == "__main__":
    main()
