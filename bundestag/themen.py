"""Ordnet Beiträge anhand von Begriffslisten einem oder mehreren Themen zu.

Bewusst regelbasiert: Jede Zuordnung lässt sich an den gefundenen Wörtern nachprüfen.
"""
import re
import tomllib
from pathlib import Path

MINDESTDICHTE = 6      # Treffer je 1.000 Wörter
MINDESTANTEIL = 0.4    # im Verhältnis zum stärksten Thema des Beitrags
HOECHSTZAHL = 3        # Themen je Beitrag
_WORT = re.compile(r"\w+")


class Thema:
    def __init__(self, name, begriffe):
        self.name, self.begriffe = name, begriffe
        self.genau = {b[1:] for b in begriffe if b.startswith("=")}
        self.mitte = tuple(b[1:].lower() for b in begriffe if b.startswith("*"))
        self.ohne = tuple(b[1:].lower() for b in begriffe if b.startswith("!"))
        rest = [b.lower() for b in begriffe if b[0] not in "=*!"]
        # Begriffe mit Leerzeichen oder Bindestrich werden im ganzen Text gesucht.
        self.anfang = tuple(b for b in rest if _WORT.fullmatch(b))
        self.wendungen = [b for b in rest if not _WORT.fullmatch(b)]

    def passt(self, wort):
        if wort in self.genau:
            return True
        klein = wort.lower()
        if self.ohne and klein.startswith(self.ohne):
            return False
        return klein.startswith(self.anfang) or any(m in klein for m in self.mitte)


class Themen:
    def __init__(self, datei):
        daten = tomllib.loads(Path(datei).read_text(encoding="utf-8"))["thema"]
        self.liste = [Thema(t["name"], t["begriffe"]) for t in daten]
        self.namen = [t.name for t in self.liste]
        self._bekannt = {}      # jedes Wort wird nur einmal geprüft

    def treffer(self, text):
        zahl = [0] * len(self.liste)
        for wort in _WORT.findall(text):
            if wort not in self._bekannt:
                self._bekannt[wort] = [i for i, t in enumerate(self.liste) if t.passt(wort)]
            for i in self._bekannt[wort]:
                zahl[i] += 1
        klein = text.lower()
        for i, t in enumerate(self.liste):
            zahl[i] += sum(klein.count(w) for w in t.wendungen)
        return zahl

    def zuordnen(self, text):
        """Liefert die Indizes der Themen, das stärkste zuerst."""
        woerter = len(text.split())
        treffer = self.treffer(text)
        staerkstes = max(treffer, default=0)
        if not staerkstes:
            return []
        mindestens = 1 if woerter < 150 else 3
        passend = [i for i, n in enumerate(treffer)
                   if n >= mindestens and n / woerter * 1000 >= MINDESTDICHTE and n >= MINDESTANTEIL * staerkstes]
        return sorted(passend, key=lambda i: -treffer[i])[:HOECHSTZAHL]
