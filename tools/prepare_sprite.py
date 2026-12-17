"""Figur aus SpriteCook (oder einem anderen KI-/Fremd-Bild) spielfertig machen.

Aufruf im Projektordner, z. B.:
    python3 tools/prepare_sprite.py --so laufen_so.png --no laufen_no.png --frames 4 \\
        --out art/characters/iso_spieler/spieler_iso.png

Eingaben
    --so   Laufzyklus schräg von vorne (Blick nach rechts unten): ein Streifen mit --frames Bildern
           nebeneinander ODER mehrere Einzelbilder (--so a.png b.png c.png d.png)
    --no   dasselbe schräg von hinten (Blick nach rechts oben). Fehlt es, wird --so verwendet.
    Blickt die Figur im Bild nach links statt nach rechts: --gespiegelt
    Hat das Bild einen deckenden Schatten unter den Füssen: --unten-weg 8  (untere 8 % abschneiden)

Was passiert (Regeln aus claude/zombie-game-grafikstil.md)
    1. Hintergrund weg (Transparenz oder Farbe der Bildecke), halbtransparente Pixel weg
       (damit fällt ein eingezeichneter Schatten unter den Füssen meist mit weg)
    2. Auf 32 px Höhe bringen: pro Zielpixel die häufigste Farbe (kein Weichzeichnen)
    3. Alle Farben auf die Palette zombie_48 (art/palette/zombie_48.png)
    4. Aussenrand der Figur = Umrissfarbe (38, 17, 19)
    5. Sheet 4 Spalten x 4 Zeilen: SO, SW (gespiegelt), NO, NW (gespiegelt); Füsse unten Mitte,
       alle Bilder gleich gross. Godot: Sprite2D hframes=4, vframes=4 (iso_test.gd setzt den Offset).
"""
import argparse
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PALETTE = ROOT / "art" / "palette" / "zombie_48.png"
UMRISS = (38, 17, 19)
HOEHE = 32


def lab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def palette():
    im = Image.open(PALETTE).convert("RGB")
    return [tuple(int(v) for v in im.getpixel((x, 0))) for x in range(im.width)]


def bilder(pfade, frames):
    """Einzelbilder aus Streifen oder Dateiliste."""
    out = []
    for p in pfade:
        im = Image.open(p).convert("RGBA")
        if len(pfade) == 1 and frames > 1:
            w = im.width // frames
            out += [im.crop((i * w, 0, (i + 1) * w, im.height)) for i in range(frames)]
        else:
            out.append(im)
    return out


def freistellen(im):
    a = np.asarray(im).copy()
    if (a[..., 3] == 255).all():                       # kein Alpha: Farbe der Bildecke = Hintergrund
        bg = a[0, 0, :3].astype(int)
        a[np.abs(a[..., :3].astype(int) - bg).sum(2) < 40, 3] = 0
    a[a[..., 3] < 200, 3] = 0                           # halbtransparent (Schatten, Kantenglättung) weg
    a[a[..., 3] > 0, 3] = 255
    return Image.fromarray(a)


def verkleinern(im, scale, pal):
    """Pro Zielpixel die häufigste Palettenfarbe der deckenden Quellpixel."""
    a = np.asarray(im)
    h, w = a.shape[:2]
    th, tw = max(1, round(h * scale)), max(1, round(w * scale))
    pl = lab(pal)
    rgb = a[..., :3].reshape(-1, 3)
    near = ((lab(rgb)[:, None] - pl[None]) ** 2).sum(2).argmin(1).reshape(h, w)
    out = np.zeros((th, tw, 4), np.uint8)
    for ty in range(th):
        y0, y1 = int(ty / scale), max(int((ty + 1) / scale), int(ty / scale) + 1)
        for tx in range(tw):
            x0, x1 = int(tx / scale), max(int((tx + 1) / scale), int(tx / scale) + 1)
            al = a[y0:y1, x0:x1, 3] > 0
            if al.mean() < 0.45:
                continue
            k = np.bincount(near[y0:y1, x0:x1][al]).argmax()
            out[ty, tx] = pal[k] + (255,)
    return Image.fromarray(out)


def umriss(im):
    a = np.asarray(im).copy()
    op = a[..., 3] > 0
    pad = np.pad(op, 1)
    rand = op & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
    a[rand, :3] = UMRISS
    return Image.fromarray(a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--so", nargs="+", required=True)
    ap.add_argument("--no", nargs="+")
    ap.add_argument("--frames", type=int, default=4)
    ap.add_argument("--gespiegelt", action="store_true")
    ap.add_argument("--hoehe", type=int, default=HOEHE)
    ap.add_argument("--unten-weg", type=float, default=0.0, help="Prozent der Figurhöhe unten abschneiden")
    ap.add_argument("--out", default=str(ROOT / "art/characters/iso_spieler/spieler_iso.png"))
    args = ap.parse_args()
    pal = palette()

    reihen = []
    for pfade in (args.so, args.no or args.so):
        fr = [freistellen(b) for b in bilder(pfade, args.frames)]
        if args.gespiegelt:
            fr = [f.transpose(Image.Transpose.FLIP_LEFT_RIGHT) for f in fr]
        # gemeinsamer Massstab: die grösste Figurhöhe der Reihe wird --hoehe px
        boxes = [f.getbbox() for f in fr]
        if args.unten_weg:
            boxes = [(b[0], b[1], b[2], b[3] - round((b[3] - b[1]) * args.unten_weg / 100)) for b in boxes]
        fh = max(b[3] - b[1] for b in boxes)
        scale = args.hoehe / fh
        reihen.append([umriss(verkleinern(f.crop(b), scale, pal)) for f, b in zip(fr, boxes)])
    while any(len(r) < 4 for r in reihen):
        for r in reihen:
            if len(r) < 4:
                r.append(r[len(r) % max(1, len(r))])
    so, no = [r[:4] for r in reihen]
    alle = so + no
    fw = max(f.width for f in alle) + 2
    fh = max(f.height for f in alle) + 1
    sheet = Image.new("RGBA", (fw * 4, fh * 4), (0, 0, 0, 0))
    for zeile, (reihe, spiegel) in enumerate([(so, False), (so, True), (no, False), (no, True)]):
        for sp, f in enumerate(reihe):
            if spiegel:
                f = f.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            x = sp * fw + (fw - f.width) // 2
            y = zeile * fh + (fh - f.height)
            sheet.paste(f, (x, y), f)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    arr = np.asarray(sheet)
    farben = len(np.unique(arr[arr[..., 3] > 0][:, :3], axis=0))
    print("Sheet %s: Bilder %d x %d px, %d Farben (alle aus zombie_48)" % (args.out, fw, fh, farben))


if __name__ == "__main__":
    main()
