"""Liest die namentlichen Abstimmungen aus den Namenslisten der Protokolle."""
import re
import tomllib
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

STIMMEN = ["Ja", "Nein", "Enthalten"]


@dataclass
class Abstimmung:
    sitzung: int
    nr: int                                       # laufende Nummer in der Sitzung
    ansage: str                                   # Wortlaut der Sitzungsleitung
    amtlich: dict = field(default_factory=dict)   # Ergebnis laut Protokoll
    stimmen: list = field(default_factory=list)   # (Name, Gruppe, Stimme)

    @property
    def schluessel(self):
        return f"{self.sitzung}.{self.nr}"

    def vollstaendig(self):
        """Stimmt die Zahl der Namen mit dem amtlichen Ergebnis überein?"""
        gezaehlt = Counter(s for _, _, s in self.stimmen)
        return all(gezaehlt[s] == self.amtlich.get(s, 0) for s in STIMMEN)


def _name(text):
    return re.sub(r"\s*\([^)]*\)", "", text).strip()      # Ortszusatz: "Brand (Fulda)"


def lies_abstimmungen(wurzel, nr, volltext, gruppe_von):
    ergebnis, aktuell, stimme, gruppe, vorher = [], None, None, None, []
    # Nur der Sitzungsverlauf: In den Anlagen stehen ähnliche Listen über Anwesende bei Wahlen.
    for p in wurzel.find("sitzungsverlauf").iter("p"):
        klasse, text = p.get("klasse") or "", volltext(p)
        if klasse == "AL_Vorspann_1":
            ansage = [t for t in vorher if "bstimmung" in t or "Drucksache" in t] or vorher[-1:]
            aktuell = Abstimmung(nr, len(ergebnis) + 1, ansage[-1] if ansage else "")
            ergebnis.append(aktuell)
            stimme = gruppe = None
        elif aktuell and klasse in ("AL_Vorspann_2", "AL_Vorspann_3"):
            treffer = re.match(r"(ja|nein|enthalten):\s*(\d+)", text)
            if treffer:
                aktuell.amtlich[treffer[1].capitalize()] = int(treffer[2])
        elif aktuell and klasse == "AL_Ja-Nein-Enth":
            stimme = next((s for s in STIMMEN if text.startswith(s[:4])), None)
        elif aktuell and klasse == "AL_Partei":
            gruppe = gruppe_von(text, "")
        elif aktuell and klasse == "AL_Namen" and stimme and gruppe:
            if text:
                aktuell.stimmen.append((_name(text), gruppe, stimme))
        elif not klasse.startswith("AL_"):
            vorher = (vorher + [text])[-5:]
    return ergebnis


def lade_angaben(datei):
    return tomllib.loads(Path(datei).read_text(encoding="utf-8"))


def parteien(abstimmungen):
    """Fraktion je Name, abgelesen an den Abstimmungslisten."""
    zaehler = {}
    for a in abstimmungen:
        for name, gruppe, _ in a.stimmen:
            zaehler.setdefault(name, Counter())[gruppe] += 1
    return {n: c.most_common(1)[0][0] for n, c in zaehler.items()}
