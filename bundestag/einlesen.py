"""Liest die XML-Plenarprotokolle (Format ab der 19. Wahlperiode) ein."""
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .abstimmungen import lies_abstimmungen

GRUPPEN = ["CDU/CSU", "SPD", "Grüne", "Linke", "AfD", "Regierung", "fraktionslos", "Weitere"]


EINZELPLAENE = {
    1: "Bundespräsident", 4: "Bundeskanzleramt", 5: "Auswärtiges Amt", 6: "Inneres", 7: "Justiz und Verbraucherschutz",
    8: "Finanzen", 9: "Wirtschaft und Energie", 10: "Landwirtschaft, Ernährung und Heimat", 11: "Arbeit und Soziales",
    12: "Verkehr", 14: "Verteidigung", 15: "Gesundheit", 16: "Umwelt, Klimaschutz und nukleare Sicherheit",
    17: "Bildung, Familie, Senioren, Frauen und Jugend", 23: "Wirtschaftliche Zusammenarbeit und Entwicklung",
    24: "Digitales und Staatsmodernisierung", 25: "Wohnen, Stadtentwicklung und Bauwesen",
    30: "Forschung, Technologie und Raumfahrt", 32: "Bundesschuld", 60: "Allgemeine Finanzverwaltung",
}


@dataclass
class Beitrag:
    """Alles, was eine Person innerhalb einer protokollierten Rede sagt."""
    rede_id: str
    sitzung: int
    top: int
    person_id: str
    name: str
    gruppe: str
    amt: str
    hauptredner: bool
    zu_protokoll: bool
    seite: int
    absaetze: list = field(default_factory=list)
    kommentare: list = field(default_factory=list)   # (Position im Text, Kommentar)

    @property
    def text(self):
        return "\n".join(self.absaetze)

    @property
    def woerter(self):
        return len(self.text.split())


@dataclass
class Sitzung:
    nr: int
    datum: str          # ISO
    beginn: str
    ende: str
    dauer: int          # Minuten
    tops: list = field(default_factory=list)          # (Kennung, Titel)
    beitraege: list = field(default_factory=list)
    abstimmungen: list = field(default_factory=list)


def sauber(text):
    text = (text or "").replace("\xa0", " ").replace("\xad", "")
    return re.sub(r"\s+", " ", text).strip()


def volltext(element):
    return sauber("".join(element.itertext()))


def _minuten(beginn, ende):
    def m(t):
        std, minute = re.findall(r"\d+", t)[:2]
        return int(std) * 60 + int(minute)
    dauer = m(ende) - m(beginn)
    return dauer if dauer > 0 else dauer + 24 * 60    # Sitzung endet nach Mitternacht


def gruppe_von(fraktion, amt):
    if amt:
        if re.search(r"^(Bundes|Parl\.|Beauftragte)|beim? (Bundes|der Bundes)", amt):
            return "Regierung"
        return "Weitere"
    f = sauber(fraktion)
    if "GRÜNE" in f.upper():
        return "Grüne"
    if "Linke" in f:
        return "Linke"
    if f in ("CDU/CSU", "SPD", "AfD"):
        return f
    return "fraktionslos" if "fraktionslos" in f.lower() else "Weitere"


def lies_redner(p):
    redner = p.find("redner")
    if redner is None:
        return None
    n = redner.find("name")
    teile = [n.findtext(t) for t in ("titel", "vorname", "namenszusatz", "nachname")]
    name = sauber(" ".join(t for t in teile if t))
    amt = sauber(n.findtext("rolle/rolle_lang"))
    return redner.get("id"), name, gruppe_von(n.findtext("fraktion"), amt), amt


def _top_titel(top):
    """Kurzer Titel: die ersten Titelzeilen ohne Drucksachen und Ausschusshinweise."""
    plan = re.match(r"Einzelplan\s*(\d+)", sauber(top.get("top-id")))
    if plan and int(plan[1]) in EINZELPLAENE:
        return "Haushalt: " + EINZELPLAENE[int(plan[1])]
    zeilen = []
    for p in top.findall("p"):
        klasse = p.get("klasse") or ""
        if klasse in ("T_NaS", "T_fett", "T_ZP_NaS"):
            z = re.sub(r"^(?:[–\-]|\w\)|\d+\.?|[a-z]\)|ZP \d+)\s*", "", volltext(p))
            if len(z) > 3 and not z.startswith(("Beschlussempfehlung und Bericht", "Bericht des Haushalt", "hier:")):
                zeilen.append(z)
    fett = [volltext(p) for p in top.findall("p") if p.get("klasse") == "T_fett"]
    titel = " / ".join(fett) if fett and len(" ".join(fett)) > 12 else " / ".join(zeilen[:2])
    return titel[:400]


def lies_sitzung(quelle):
    wurzel = ET.parse(quelle).getroot()
    t, m, j = wurzel.get("sitzung-datum").split(".")
    beginn, ende = wurzel.get("sitzung-start-uhrzeit"), wurzel.get("sitzung-ende-uhrzeit")
    s = Sitzung(int(wurzel.get("sitzung-nr")), f"{j}-{m}-{t}", beginn, ende, _minuten(beginn, ende))
    seiten = {x.get("rid"): int(x.get("pnr") or 0) for x in wurzel.iter("xref")}
    for top in wurzel.iter("tagesordnungspunkt"):
        s.tops.append((sauber(top.get("top-id")), _top_titel(top)))
        for rede in top.findall("rede"):
            s.beitraege += lies_rede(rede, s.nr, len(s.tops) - 1, seiten, False)
    s.abstimmungen = lies_abstimmungen(wurzel, s.nr, volltext, gruppe_von)
    protokoll = [r for a in wurzel.iter("anlagen-text") for r in a.iter("rede")]
    if protokoll:
        s.tops.append(("Anlage", "Zu Protokoll gegebene Reden"))
        for rede in protokoll:
            s.beitraege += lies_rede(rede, s.nr, len(s.tops) - 1, seiten, True)
    return s


def lies_rede(rede, nr, top, seiten, zu_protokoll):
    """Trennt eine Rede nach Sprechern. Worte des Präsidiums fallen heraus."""
    beitraege, aktuell = {}, None
    for kind in rede:
        if kind.tag == "name":              # Sitzungsleitung übernimmt
            aktuell = None
        elif kind.tag == "p" and kind.get("klasse") == "redner":
            angaben = lies_redner(kind)
            if angaben is None:
                aktuell = None
                continue
            pid, name, gruppe, amt = angaben
            schluessel = (pid, gruppe)
            if schluessel not in beitraege:
                beitraege[schluessel] = Beitrag(rede.get("id"), nr, top, pid, name, gruppe, amt,
                                                not beitraege, zu_protokoll, seiten.get(rede.get("id"), 0))
            aktuell = beitraege[schluessel]
        elif aktuell is None:
            continue
        elif kind.tag == "p" and not (kind.get("klasse") or "").startswith("AL_"):
            absatz = volltext(kind)
            if absatz:
                aktuell.absaetze.append(absatz)
        elif kind.tag == "kommentar":
            aktuell.kommentare.append((len(aktuell.absaetze), volltext(kind)))
    return [b for b in beitraege.values() if b.absaetze]


def lies_alles(quelle):
    """Quelle ist ein Ordner mit XML-Dateien oder ein ZIP-Archiv."""
    quelle = Path(quelle)
    sitzungen = []
    if quelle.suffix.lower() == ".zip":
        with zipfile.ZipFile(quelle) as z:
            for name in sorted(n for n in z.namelist() if n.lower().endswith(".xml")):
                with z.open(name) as datei:
                    sitzungen.append(lies_sitzung(datei))
    else:
        for datei in sorted(quelle.rglob("*.xml")):
            sitzungen.append(lies_sitzung(datei))
    sitzungen.sort(key=lambda s: s.nr)
    return sitzungen
