"""Baut das Dashboard aus den Plenarprotokollen.

Aufruf:  python build.py                 sucht ZIP oder XML-Dateien im Ordner "daten"
         python build.py Pfad\\zum.zip    nimmt die angegebene Quelle
"""
import sys
import time
import tomllib
from pathlib import Path

from bundestag.abstimmungen import lade_angaben
from bundestag.ausgabe import berechne, schreibe_html, schreibe_sqlite
from bundestag.einlesen import lies_alles
from bundestag.pruefung import vergleiche
from bundestag.statistik import lade_fuellwoerter
from bundestag.themen import Themen

ORDNER = Path(__file__).resolve().parent


def finde_quelle():
    if len(sys.argv) > 1:
        return Path(sys.argv[1])
    archive = sorted((ORDNER / "daten").glob("*.zip"))
    return archive[-1] if archive else ORDNER / "daten"


def main():
    start = time.time()
    quelle = finde_quelle()
    if not quelle.exists():
        sys.exit(f"Quelle nicht gefunden: {quelle}")
    print(f"Lese {quelle.name} ...")
    sitzungen = lies_alles(quelle)
    if not sitzungen:
        sys.exit("Keine Protokolle gefunden. Bitte das ZIP mit den XML-Dateien in den Ordner 'daten' legen.")
    nummern = [s.nr for s in sitzungen]
    fehlend = sorted(set(range(min(nummern), max(nummern) + 1)) - set(nummern))
    print(f"  {len(sitzungen)} Sitzungen, {sum(len(s.beitraege) for s in sitzungen)} Beiträge")
    if fehlend:
        print(f"  Achtung, es fehlen die Sitzungen: {fehlend}")
    einst = ORDNER / "einstellungen"
    themen = Themen(einst / "themen.toml")
    daten, automatisch = berechne(
        sitzungen, themen, Themen(einst / "ki_deutungen.toml"), lade_angaben(einst / "abstimmungen.toml"),
        lade_angaben(einst / "regierung.toml"), lade_fuellwoerter(einst / "fuellwoerter.txt"),
        tomllib.loads((einst / "synonyme.toml").read_text(encoding="utf-8"))["gruppen"])
    daten["hand"] = vergleiche(ORDNER / "pruefung" / "handpruefung.xlsx", automatisch, themen.namen)
    if daten["hand"] and daten["hand"]["geprueft"]:
        print(f"  Handprüfung: {daten['hand']['passend']} von {daten['hand']['geprueft']} Beiträgen passend")
    richtig, reden = (sum(z[i] for z in daten["kontrolle"]) for i in (1, 2))
    if reden:
        print(f"  Kontrolle an Haushaltsreden: {richtig} von {reden} passend ({richtig / reden:.0%})")
    ausgabe = ORDNER / "ausgabe"
    ausgabe.mkdir(exist_ok=True)
    schreibe_sqlite(daten, ausgabe / "protokolle.sqlite")
    schreibe_html(daten, ORDNER / "vorlage" / "dashboard.html", ausgabe / "dashboard.html")
    print(f"Fertig in {time.time() - start:.0f} Sekunden: {ausgabe / 'dashboard.html'}")


if __name__ == "__main__":
    main()
