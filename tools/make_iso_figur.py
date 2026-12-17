"""Isometrische Figur aus einem einfachen 3D-Modell rendern (Pixel-Art, Palette zombie_48).

Aufruf im Projektordner:  python3 tools/make_iso_figur.py [--bilder 6]
Ergebnis: art/characters/iso_spieler/spieler_iso.png
    Sheet: Spalten = Laufbilder, Zeilen = Richtungen 0 SO, 1 SW, 2 NO, 3 NW (Füsse unten Mitte).

Wie: Die Figur besteht aus Quadern und Ellipsoiden (Kopf, Haare, Rumpf, Arme, Beine, Stiefel).
Pro Pixel wird ein Strahl aus der Iso-Kamera (2:1, 30° von oben) geschickt, die nächste Fläche
gewinnt; Helligkeit aus Flächenrichtung und Licht von links oben, in 3 Stufen je Material.
Gerendert wird 4-fach fein und dann pro 4x4-Block die häufigste Farbe genommen (kein Weichzeichnen).
Danach: Umriss aussen und an Tiefenkanten (z. B. Arm vor dem Körper).
Laufen = Beine und Arme schwingen um Hüfte/Schulter, Körper wippt.
"""
import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PALETTE = ROOT / "art" / "palette" / "zombie_48.png"
OUT = ROOT / "art" / "characters" / "iso_spieler" / "spieler_iso.png"
UMRISS = (38, 17, 19)
FEIN = 4                    # Render-Auflösung pro Endpixel
HOEHE = 32                  # Endhöhe der Figur in px

# Wunschfarben (hell, mittel, dunkel) - werden auf die nächste zombie_48-Farbe gezogen
MATERIAL = {
    "haut": [(222, 168, 120), (186, 126, 84), (138, 86, 58)],
    "haar": [(78, 56, 48), (52, 36, 32), (34, 22, 22)],
    "jacke": [(112, 124, 74), (84, 96, 58), (56, 66, 44)],
    "hose": [(84, 76, 72), (62, 54, 54), (44, 38, 40)],
    "stiefel": [(92, 60, 42), (66, 42, 32), (44, 28, 24)],
    "auge": [(30, 20, 22)] * 3,
    "guertel": [(120, 92, 64), (92, 70, 52), (66, 50, 40)],
}


def lab(rgb):
    c = np.asarray(rgb, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def palette():
    im = Image.open(PALETTE).convert("RGB")
    return [im.getpixel((x, 0)) for x in range(im.width)]


def rot(axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    if axis == "x":
        return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if axis == "y":
        return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


class Teil:
    """Quader ('box') oder Ellipsoid ('ell'). Lokale Achsen: x rechts, y vorne, z oben.
    pos = Mittelpunkt im Modell, R = Drehung; clip(lp) -> True = Punkt zählt nicht (für Haare)."""

    def __init__(self, art, mat, halb, pos, R=np.eye(3), clip=None):
        self.art, self.mat, self.h = art, mat, np.asarray(halb, float)
        self.pos, self.R, self.clip = np.asarray(pos, float), R, clip

    def treffer(self, o, d):
        """o, d: (N,3) Strahlen in Weltkoordinaten -> t (N,), Normale (N,3)."""
        lo = (o - self.pos) @ self.R
        ld = d @ self.R
        n = len(o)
        t = np.full(n, np.inf)
        nl = np.zeros((n, 3))
        if self.art == "box":
            with np.errstate(divide="ignore", invalid="ignore"):
                t1 = (-self.h - lo) / ld
                t2 = (self.h - lo) / ld
            tmin = np.nanmax(np.minimum(t1, t2), 1)
            tmax = np.nanmin(np.maximum(t1, t2), 1)
            ok = (tmax >= tmin) & (tmax > 0)
            t[ok] = tmin[ok]
            ax = np.argmax(np.minimum(t1, t2), 1)
            sgn = -np.sign(ld[np.arange(n), ax])
            nl[np.arange(n), ax] = sgn
        else:
            so, sd = lo / self.h, ld / self.h
            a = (sd * sd).sum(1)
            b = 2 * (so * sd).sum(1)
            c = (so * so).sum(1) - 1
            disc = b * b - 4 * a * c
            ok = disc >= 0
            sq = np.sqrt(np.where(ok, disc, 0))
            for tt in ((-b - sq) / (2 * a), (-b + sq) / (2 * a)):
                lp = lo + ld * tt[:, None]
                good = ok & (tt > 0) & np.isinf(t)
                if self.clip is not None:
                    good &= ~self.clip(lp / self.h)
                t[good] = tt[good]
                nl[good] = (lp / (self.h ** 2))[good]
            ok = np.isfinite(t)
        nw = nl @ self.R.T
        nw /= np.linalg.norm(nw, axis=1, keepdims=True) + 1e-9
        return t, nw


def modell(phase):
    """Teile der Figur in Modellkoordinaten (Füsse auf z=0, Blick nach +y)."""
    sw = math.sin(phase)                       # -1..1 Schwung
    bob = abs(math.cos(phase)) * 0.6           # Körper hebt sich zwischen den Schritten
    teile = []
    hip_z = 11.0 + bob
    for seite, s in ((-1, sw), (1, -sw)):
        R = rot("x", 0.45 * s)                 # Bein schwingt vor/zurück
        x = 1.9 * seite
        top = np.array([x, 0, hip_z])
        mitte = top + R @ np.array([0, 0, -4.6])
        teile.append(Teil("box", "hose", (1.5, 1.6, 4.6), mitte, R))
        fuss = top + R @ np.array([0, 0.6, -10.0])
        teile.append(Teil("box", "stiefel", (1.7, 2.3, 1.2), fuss, R))
    rumpf_z = hip_z + 4.6
    teile.append(Teil("box", "guertel", (4.4, 2.5, 0.6), (0, 0, hip_z + 0.2)))
    teile.append(Teil("box", "jacke", (4.3, 2.4, 4.4), (0, 0, rumpf_z)))
    for seite, s in ((-1, -sw), (1, sw)):
        R = rot("x", 0.32 * s)
        sh = np.array([5.6 * seite, 0, rumpf_z + 3.6])
        teile.append(Teil("box", "jacke", (1.25, 1.35, 3.6), sh + R @ np.array([0, 0, -3.4]), R))
        teile.append(Teil("box", "haut", (1.15, 1.2, 1.1), sh + R @ np.array([0, 0, -7.6]), R))
    kopf = np.array([0, 0.3, rumpf_z + 4.4 + 6.2])
    teile.append(Teil("box", "haut", (1.4, 1.4, 0.9), (0, 0, rumpf_z + 4.6)))      # Hals
    teile.append(Teil("ell", "haut", (6.4, 5.4, 6.0), kopf))
    # Haare: grösseres Ellipsoid, vorne unten offen (Gesicht frei)
    teile.append(Teil("ell", "haar", (6.9, 6.0, 6.5), kopf + (0, -0.4, 0.5),
                      clip=lambda p: (p[:, 1] > 0.15) & (p[:, 2] < 0.38)))
    for x in (-2.3, 2.3):                                                            # Augen
        teile.append(Teil("box", "auge", (0.65, 0.5, 1.2), kopf + (x, 5.0, -0.3)))
    return teile


def kamera():
    el, az = math.atan(0.5), math.radians(45)          # 2:1-Iso: Boden um die Hälfte gestaucht
    f = -np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    return f, r, u


def render(teile, yaw, f, r, u, groesse=(128, 208)):
    W, H = groesse
    xs = (np.arange(W) - W / 2 + 0.5) / FEIN
    ys = 46 - (np.arange(H) + 0.5) / FEIN          # Bildschirm-Höhe in Einheiten, Boden bei 0
    gx, gy = np.meshgrid(xs, ys)
    o = gx.reshape(-1, 1) * r + gy.reshape(-1, 1) * u - f * 100
    d = np.tile(f, (len(o), 1))
    Ry = rot("z", yaw)
    best = np.full(len(o), np.inf)
    mat = np.full(len(o), -1)
    stufe = np.zeros(len(o), int)
    licht = -0.6 * f + 0.7 * u - 0.5 * r; licht /= np.linalg.norm(licht)
    namen = list(MATERIAL)
    for tl in teile:
        t2 = Teil(tl.art, tl.mat, tl.h, Ry @ tl.pos, Ry @ tl.R, tl.clip)
        t, n = t2.treffer(o, d)
        win = t < best
        best[win] = t[win]
        mat[win] = namen.index(tl.mat)
        hell = n[win] @ licht
        stufe[win] = np.where(hell > 0.45, 0, np.where(hell > 0.0, 1, 2))
    return best.reshape(H, W), mat.reshape(H, W), stufe.reshape(H, W)


def verkleinern(tiefe, mat, stufe, pal_mat):
    H, W = mat.shape
    h, w = H // FEIN, W // FEIN
    img = np.zeros((h, w, 4), np.uint8)
    dep = np.full((h, w), np.inf)
    for y in range(h):
        for x in range(w):
            m = mat[y * FEIN:(y + 1) * FEIN, x * FEIN:(x + 1) * FEIN]
            if (m >= 0).mean() < 0.5:
                continue
            s = stufe[y * FEIN:(y + 1) * FEIN, x * FEIN:(x + 1) * FEIN]
            key = (m * 3 + s)[m >= 0]
            k = np.bincount(key).argmax()
            auge = list(MATERIAL).index("auge")
            if (m == auge).sum() >= 2:            # kleine Details (Augen) gewinnen gegen die Fläche
                k = auge * 3
            img[y, x, :3] = pal_mat[k // 3][k % 3]
            img[y, x, 3] = 255
            dep[y, x] = np.median(tiefe[y * FEIN:(y + 1) * FEIN, x * FEIN:(x + 1) * FEIN][m >= 0])
    # Umriss: aussen und an Tiefenkanten (der hintere Pixel wird dunkel)
    op = img[..., 3] > 0
    out = img.copy()
    for y in range(h):
        for x in range(w):
            if not op[y, x]:
                continue
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if not (0 <= ny < h and 0 <= nx < w) or not op[ny, nx]:
                    out[y, x, :3] = UMRISS
                    break
                if dep[y, x] - dep[ny, nx] > 2.2:
                    out[y, x, :3] = UMRISS
                    break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bilder", type=int, default=6)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    pal = palette()
    pl = lab(pal)
    pal_mat = [[pal[int(((lab(c) - pl) ** 2).sum(1).argmin())] for c in MATERIAL[m]] for m in MATERIAL]
    f, r, u = kamera()
    # Blick zum Betrachter auf dem Boden = Richtung zur Kamera; rechts = r
    zu_kamera = -np.array([f[0], f[1]]); zu_kamera /= np.linalg.norm(zu_kamera)
    rechts = np.array([r[0], r[1]]); rechts /= np.linalg.norm(rechts)
    # Leicht zum Betrachter gedreht (wie in vielen Iso-Spielen), damit das Gesicht lesbar bleibt
    richtungen = {"SO": 1.6 * zu_kamera + rechts, "NO": -1.6 * zu_kamera + rechts}
    frames = {}
    for name, v in richtungen.items():
        yaw = math.atan2(v[1], v[0]) - math.pi / 2       # Modell blickt nach +y
        frames[name] = []
        for i in range(args.bilder):
            phase = 2 * math.pi * i / args.bilder
            frames[name].append(verkleinern(*render(modell(phase), yaw, f, r, u), pal_mat))
    # zuschneiden: gemeinsamer Rahmen, Füsse unten Mitte
    alle = [im for v in frames.values() for im in v]
    ys = [np.where(im[..., 3].any(1))[0] for im in alle]
    xs = [np.where(im[..., 3].any(0))[0] for im in alle]
    y0, y1 = min(y[0] for y in ys), max(y[-1] for y in ys) + 1
    cx = alle[0].shape[1] // 2
    halb = max(max(cx - x[0], x[-1] + 1 - cx) for x in xs) + 1
    fw, fh = 2 * halb, y1 - y0
    sheet = Image.new("RGBA", (fw * args.bilder, fh * 4), (0, 0, 0, 0))
    for zeile, (name, spiegel) in enumerate([("SO", False), ("SO", True), ("NO", False), ("NO", True)]):
        for i, im in enumerate(frames[name]):
            fr = Image.fromarray(im[y0:y1, cx - halb:cx + halb])
            if spiegel:
                fr = fr.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            sheet.paste(fr, (i * fw, zeile * fh), fr)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out)
    print("Sheet %s: %d Bilder pro Richtung, je %d x %d px" % (args.out, args.bilder, fw, fh))


if __name__ == "__main__":
    main()
