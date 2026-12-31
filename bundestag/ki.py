"""Untersucht, in welchem Zusammenhang im Plenum über KI gesprochen wird."""
import re

KI = re.compile(r"\bKI\b|\b[Kk]ünstliche[nrsm]? Intelligenz|\b[Cc]hatbot|\b[Dd]eepfake|\b[Ss]prachmodell|\bChatGPT\b")
# Satzende: Satzzeichen, Leerzeichen, Großbuchstabe. Nicht nach Abkürzungen und Ordnungszahlen.
_SATZENDE = re.compile(r"(?<!\bDr\.)(?<!\bbzw\.)(?<!\bca\.)(?<!\bAbg\.)(?<!\bz\. B\.)(?<!\d\.)(?<=[.!?])\s+(?=[A-ZÄÖÜ„])")


def saetze(text):
    return [s for absatz in text.split("\n") for s in _SATZENDE.split(absatz) if s]


def passagen(text):
    """Sätze mit KI-Bezug samt je einem Nachbarsatz. Überlappendes wird zusammengefasst."""
    s = saetze(text)
    bloecke = []
    for i in (i for i, satz in enumerate(s) if KI.search(satz)):
        von, bis = max(0, i - 1), min(len(s), i + 2)
        if bloecke and von <= bloecke[-1][1]:
            bloecke[-1][1] = bis
        else:
            bloecke.append([von, bis])
    return [" ".join(s[a:b]) for a, b in bloecke]


def deuten(passage, deutungen):
    """Alle Zusammenhänge, für die mindestens ein Begriff fällt."""
    return [i for i, n in enumerate(deutungen.treffer(passage)) if n]
