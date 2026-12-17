"""Falsche Pixel-Art «abzeichnen»: Raster des Konzeptbilds finden, pro Feld die Farbe ablesen,
Farben zu einer kleinen Palette zusammenfassen.  python3 tools/trace_pixelart.py"""
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "art/test_aufloesung/quelle/objekte.png"
BOX = (1060, 40, 1400, 450)          # Jukebox in objekte.png (x0, y0, x1, y1)
COLORS = 16


def find_grid(a, axis):
    """Pixelgroesse (Kommazahl) und Versatz: dort, wo die Kanten am regelmaessigsten liegen."""
    d = np.abs(np.diff(a, axis=axis)).sum(axis=2).sum(axis=1 - axis)
    best = (0, 0, 0)
    for p in np.arange(6.0, 16.01, 0.02):
        for off in np.arange(0, p, 0.25):
            pos = np.round(np.arange(off, len(d), p)).astype(int)
            pos = pos[pos < len(d)]
            sc = d[pos].mean()
            if sc > best[0]:
                best = (sc, p, off + 1)   # Kante liegt zwischen Spalte i und i+1
    return best[1], best[2]


def kmeans(x, k, it=30):
    rng = np.random.default_rng(1)
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(it):
        lab = ((x[:, None] - c[None]) ** 2).sum(2).argmin(1)
        for i in range(k):
            if (lab == i).any():
                c[i] = np.median(x[lab == i], axis=0)
    return c, lab


def main():
    img = np.asarray(Image.open(SRC).convert("RGB")).astype(float)
    bg = img[0, 0]
    a = img[BOX[1]:BOX[3], BOX[0]:BOX[2]]
    px, ox = find_grid(a, 1)
    py, oy = find_grid(a, 0)
    print("Pixelgroesse im Konzeptbild: %.2f x %.2f" % (px, py))
    cols = int((a.shape[1] - ox) // px)
    rows = int((a.shape[0] - oy) // py)
    cell = np.zeros((rows, cols, 3))
    spread = np.zeros((rows, cols))
    for r in range(rows):
        for c in range(cols):
            x0, y0 = ox + c * px, oy + r * py
            # nur die Mitte des Feldes lesen (Raender sind oft Mischfarben)
            blk = a[int(y0 + py * 0.25):int(y0 + py * 0.75) + 1, int(x0 + px * 0.25):int(x0 + px * 0.75) + 1]
            blk = blk.reshape(-1, 3)
            cell[r, c] = np.median(blk, axis=0)
            spread[r, c] = blk.std(0).mean()
    # Hintergrund = hintergrundaehnliche Felder, die vom Rand her zusammenhaengen
    # (so bleibt die blaugraue Kuppel innen erhalten)
    cand = np.abs(cell - bg).sum(2) < 90
    alpha = np.ones((rows, cols), bool)
    stack = [(r, c) for r in range(rows) for c in range(cols) if (r in (0, rows - 1) or c in (0, cols - 1)) and cand[r, c]]
    while stack:
        r, c = stack.pop()
        if not (0 <= r < rows and 0 <= c < cols) or not alpha[r, c] or not cand[r, c]:
            continue
        alpha[r, c] = False
        stack += [(r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)]
    pal, lab = kmeans(cell[alpha], COLORS)
    out = np.zeros((rows, cols, 4), np.uint8)
    out[alpha, :3] = pal[lab].round().astype(np.uint8)
    out[alpha, 3] = 255
    res = Image.fromarray(out)
    res = res.crop(res.getbbox())
    dst = ROOT / "art/test_aufloesung/32/jukebox_abgezeichnet.png"
    res.save(dst)
    print("Ergebnis", res.size, "Mischfelder:", int((spread[alpha] > 18).sum()), "von", int(alpha.sum()), "->", dst)


if __name__ == "__main__":
    main()
