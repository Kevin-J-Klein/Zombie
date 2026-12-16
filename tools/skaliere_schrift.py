#!/usr/bin/env python3
"""Vergroessert eine TrueType-Schrift, indem unitsPerEm im head-Table verkleinert wird.

Alle Masse (Glyphen, Laufweiten, Zeilenhoehe) stehen in Font-Einheiten und wachsen deshalb
gleichmaessig mit. Gebraucht fuer Jersey 10, das bei gleicher Punktgroesse deutlich kleiner
wirkt als die alte Schrift (so muessen die font_size-Werte im Code nicht geaendert werden).

Aufruf: python3 tools/skaliere_schrift.py quelle.ttf ziel.ttf 1.3
"""
import struct
import sys


def pruefsumme(daten):
    daten += b"\0" * (-len(daten) % 4)
    return sum(struct.unpack(">%dI" % (len(daten) // 4), daten)) & 0xFFFFFFFF


def skaliere(quelle, ziel, faktor):
    f = bytearray(open(quelle, "rb").read())
    anzahl = struct.unpack(">H", f[4:6])[0]
    tabellen = {}
    for i in range(anzahl):
        e = 12 + 16 * i
        tag = bytes(f[e:e + 4]).decode("latin-1")
        tabellen[tag] = (e, *struct.unpack(">III", f[e + 4:e + 16]))
    e, _, off, laenge = tabellen["head"]
    upm = struct.unpack(">H", f[off + 18:off + 20])[0]
    neu = max(16, round(upm / faktor))
    struct.pack_into(">H", f, off + 18, neu)
    struct.pack_into(">I", f, off + 8, 0)                    # checkSumAdjustment neu berechnen
    struct.pack_into(">I", f, e + 4, pruefsumme(bytes(f[off:off + laenge])))
    struct.pack_into(">I", f, off + 8, (0xB1B0AFBA - pruefsumme(bytes(f))) & 0xFFFFFFFF)
    open(ziel, "wb").write(f)
    print("unitsPerEm %d -> %d (x%.2f)" % (upm, neu, upm / neu))


if __name__ == "__main__":
    skaliere(sys.argv[1], sys.argv[2], float(sys.argv[3]))
