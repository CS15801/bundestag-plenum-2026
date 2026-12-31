"""Vergleicht die automatische Themenzuordnung mit einer Zuordnung von Hand.

Liest pruefung/handpruefung.xlsx nur mit der Standardbibliothek.
"""
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def lies_blatt(datei, nummer=1):
    """Zeilen eines Tabellenblatts als Listen von Texten."""
    with zipfile.ZipFile(datei) as z:
        texte = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
                texte.append("".join(t.text or "" for t in si.iter(f"{{{_NS['m']}}}t")))
        zeilen = []
        for row in ET.fromstring(z.read(f"xl/worksheets/sheet{nummer}.xml")).iter(f"{{{_NS['m']}}}row"):
            zeile = {}
            for c in row.findall("m:c", _NS):
                spalte = 0
                for b in re.match(r"[A-Z]+", c.get("r"))[0]:
                    spalte = spalte * 26 + ord(b) - 64
                if c.get("t") == "inlineStr":
                    wert = "".join(t.text or "" for t in c.iter(f"{{{_NS['m']}}}t"))
                else:
                    v = c.find("m:v", _NS)
                    wert = "" if v is None else v.text or ""
                    if c.get("t") == "s" and wert:
                        wert = texte[int(wert)]
                zeile[spalte] = wert.strip()
            zeilen.append([zeile.get(i, "") for i in range(1, max(zeile, default=0) + 1)])
        return zeilen


def vergleiche(datei, automatisch, themen):
    """Trefferquote je Thema.

    automatisch: {Kennung: Themennamen}. Gewertet werden nur ausgefüllte Zeilen.
    Genauigkeit: Wie oft stimmt ein automatisch vergebenes Thema?
    Abdeckung: Wie viele von Hand vergebene Themen findet das Programm?
    """
    if not Path(datei).exists():
        return None
    zeilen = lies_blatt(datei)
    kopf = next(i for i, z in enumerate(zeilen) if z and z[0] == "Kennung")
    spalten = [i for i, n in enumerate(zeilen[kopf]) if n.startswith("Thema")]
    zahl = {t: [0, 0, 0] for t in themen}      # beide, nur automatisch, nur Hand
    geprueft = passend = 0
    for z in zeilen[kopf + 1:]:
        hand = {z[i] for i in spalten if i < len(z) and z[i]}
        if not hand or z[0] not in automatisch:
            continue
        geprueft += 1
        hand.discard("kein Thema passt")
        auto = set(automatisch[z[0]])
        passend += bool(hand & auto) or not hand and not auto
        for t in themen:
            if t in hand or t in auto:
                zahl[t][0 if t in hand and t in auto else 1 if t in auto else 2] += 1
    return {"geprueft": geprueft, "passend": passend, "themen": [[t, *zahl[t]] for t in themen]}
