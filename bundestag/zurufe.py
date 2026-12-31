"""Zerlegt Kommentare des Stenografischen Dienstes in einzelne Reaktionen.

Beispiel: "(Beifall bei der SPD – Luke Hoß [Die Linke]: Ich auch nicht!)"
ergibt einen Beifall der SPD und einen Zuruf von Luke Hoß.
"""
import re
from dataclasses import dataclass

FRAKTIONSMUSTER = [
    ("CDU/CSU", re.compile(r"CDU/CSU")),
    ("SPD", re.compile(r"\bSPD\b")),
    ("Grüne", re.compile(r"GRÜNEN?\b")),
    ("Linke", re.compile(r"\bLinken?\b")),
    ("AfD", re.compile(r"\bAfD\b")),
    ("fraktionslos", re.compile(r"fraktionslos")),
]
FRAKTIONEN = ["CDU/CSU", "SPD", "Grüne", "Linke", "AfD"]

# Ein neuer Teil beginnt nach Gedankenstrich plus Name mit Fraktion oder Reaktionswort.
_REAKTION = (r"(?:Anhaltender |Lebhafter |Langanhaltender |Demonstrativer |Weiterer? |Weitere )?"
             r"(?:Beifall|Zurufe?|Gegenrufe?|Lachen|Heiterkeit|Widerspruch|Unruhe)\b")
_NAME = r"[A-ZÄÖÜ][^\[\]:–!?]{2,70}\[[^\]]+\]"
_TRENNER = re.compile(rf"\s+[–-]\s+(?={_REAKTION}|{_NAME})")
_NAMENTLICH = re.compile(r"^(?P<name>[^\[\]:]{3,80}?)\s*\[(?P<fraktion>[^\]]+)\](?P<rest>[^:]{0,80}):\s*(?P<text>.+)$", re.S)
# Einzelne Abgeordnete, auch Aufzählungen: "der Abg. A [SPD] und B [AfD]"
_ABG = re.compile(r"(?:\bAbg\.\s+|,\s*|\bund\s+(?:de[sr]\s+)?(?:Abg\.\s+)?)"
                  r"(?P<name>(?!Abg)[A-ZÄÖÜ][^\[\],]{2,55}?)\s*\[(?P<fraktion>[^\]]+)\]")


@dataclass(frozen=True)
class Reaktion:
    typ: str            # Beifall, Zuruf, Lachen, Heiterkeit, Widerspruch
    gruppe: str         # Fraktion, von der die Reaktion kommt
    name: str = ""      # nur bei einzelnen Abgeordneten
    text: str = ""      # Wortlaut, falls protokolliert


def fraktion_aus(text):
    for name, muster in FRAKTIONSMUSTER:
        if muster.search(text):
            return name
    return ""


def _typ(teil):
    kopf = teil[:45]
    for wort in ("Beifall", "Widerspruch", "Lachen", "Heiterkeit"):
        if wort in kopf:
            return wort
    if re.search(r"[Rr]ufe?\b|[Zz]urufe?\b", kopf):
        return "Zuruf"
    return ""


def zerlege(kommentar):
    text = re.sub(r"\s+", " ", kommentar.replace("\xa0", " ")).strip()
    if text.startswith("(") and text.endswith(")"):
        text = text[1:-1]
    text = re.sub(r"\[[^\]]*\] (?=\[)", "", text)    # Ortszusatz: "Heil [Peine] [SPD]"
    ergebnis = []
    for teil in _TRENNER.split(text):
        teil = teil.strip()
        treffer = _NAMENTLICH.match(teil)
        if treffer and not re.match(_REAKTION, teil):
            gruppe = fraktion_aus(treffer["fraktion"])
            if gruppe:
                ergebnis.append(Reaktion("Zuruf", gruppe, treffer["name"].strip(" ("), treffer["text"].strip()))
            continue
        typ = _typ(teil)
        if not typ:
            continue
        kopf, _, wortlaut = teil.partition(": ")
        if "ganzen Haus" in kopf:
            ergebnis += [Reaktion(typ, f) for f in FRAKTIONEN]
            continue
        for person in _ABG.finditer(kopf[kopf.index("Abg."):] if "Abg." in kopf else ""):
            gruppe = fraktion_aus(person["fraktion"])
            if gruppe:
                ergebnis.append(Reaktion(typ, gruppe, person["name"].strip(), wortlaut))
        ohne_personen = re.sub(r"\[[^\]]*\]", "", kopf)
        for name, muster in FRAKTIONSMUSTER:
            if muster.search(ohne_personen):
                ergebnis.append(Reaktion(typ, name, "", wortlaut))
    return ergebnis
