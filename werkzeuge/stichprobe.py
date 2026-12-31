"""Zieht die Zufallsstichprobe für die Handprüfung und schreibt sie als Excel-Datei.

Braucht openpyxl. Muss nur einmal laufen, die fertige Datei liegt in "pruefung".
"""
import random
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))
from bundestag.einlesen import lies_alles  # noqa: E402
from bundestag.themen import Themen  # noqa: E402

ZIEL = ORDNER / "pruefung" / "handpruefung.xlsx"
UMFANG, MINDESTWOERTER, STARTWERT = 200, 50, 2026


def main():
    if ZIEL.exists():
        sys.exit(f"{ZIEL.name} gibt es schon und wird nicht überschrieben.")
    quelle = sorted((ORDNER / "daten").glob("*.zip"))[-1]
    alle = [b for s in lies_alles(quelle) for b in s.beitraege if b.woerter >= MINDESTWOERTER]
    probe = random.Random(STARTWERT).sample(alle, UMFANG)
    namen = Themen(ORDNER / "einstellungen" / "themen.toml").namen + ["kein Thema passt"]

    mappe = Workbook()
    blatt = mappe.active
    blatt.title = "Beiträge"
    blatt.append(["Kennung", "Nr.", "Text des Beitrags", "Thema 1", "Thema 2", "Thema 3", "Bemerkung"])
    for i, b in enumerate(probe, 1):
        text = b.text if len(b.text) < 6000 else b.text[:6000] + " [gekürzt]"
        blatt.append([f"{b.rede_id}/{b.person_id}", i, text, None, None, None, None])
    liste = mappe.create_sheet("Themen")
    for n in namen:
        liste.append([n])
    auswahl = DataValidation(type="list", formula1=f"=Themen!$A$1:$A${len(namen)}", allow_blank=True)
    blatt.add_data_validation(auswahl)
    auswahl.add(f"D2:F{UMFANG + 1}")
    for spalte, breite in zip("ABCDEFG", (22, 6, 110, 30, 30, 30, 30)):
        blatt.column_dimensions[spalte].width = breite
    for zelle in blatt[1]:
        zelle.font = Font(bold=True, color="FFFFFF")
        zelle.fill = PatternFill("solid", fgColor="123B5D")
    for zeile in blatt.iter_rows(min_row=2):
        for zelle in zeile:
            zelle.alignment = Alignment(wrap_text=True, vertical="top")
        blatt.row_dimensions[zeile[0].row].height = 150
        for zelle in zeile[3:6]:
            zelle.fill = PatternFill("solid", fgColor="F4F6F8")
    blatt.freeze_panes = "D2"
    hilfe = mappe.create_sheet("Anleitung")
    for z in ["Wähle je Beitrag bis zu drei Themen, das wichtigste zuerst.",
              "Entscheide nur nach dem Text. Schau nicht im Dashboard nach, sonst ist die Prüfung wertlos.",
              "Passt nichts, wähle „kein Thema passt“. Leere Zeilen werden nicht gewertet.",
              "Speichere die Datei am selben Ort und starte neu_bauen.bat. Das Ergebnis steht danach unter „Methode“.",
              f"Die {UMFANG} Beiträge sind zufällig gezogen, aus allen mit mindestens {MINDESTWOERTER} Wörtern."]:
        hilfe.append([z])
    hilfe.column_dimensions["A"].width = 120
    ZIEL.parent.mkdir(exist_ok=True)
    mappe.save(ZIEL)
    print("Geschrieben:", ZIEL)


if __name__ == "__main__":
    main()
