"""Kennzahlen, die mehr brauchen als Zählen."""
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

WORT = re.compile(r"[A-Za-zÄÖÜäöüßéèáç]+(?:-[A-Za-zÄÖÜäöüß]+)*")
# Fraktions- und Anredewörter sagen nichts über Inhalte aus.
AUSSCHLUSS = set("""AfD SPD CDU CSU Union Grüne Grünen Grüner Linke Linken AfD-Fraktion SPD-Fraktion Unionsfraktion
CDU-Fraktion CSU-Fraktion Unionsfraktion SPD-Bundestagsfraktion Bundestagsfraktion Fraktion Fraktionen Alternative
Bündnis Sozialdemokraten Sozialdemokratinnen Sozialdemokratie Herr Herrn Frau Kollege Kollegen Kollegin Kolleginnen
Damen Herren Präsident Präsidentin Vizepräsident Vizepräsidentin Abgeordneter Abgeordnete Abgeordneten Minister
Ministerin Bundesminister Bundesministerin Staatssekretär Staatssekretärin Innen Aufmerksamkeit Dank Glück
Liebe Lieber Geehrte Verehrte Zitat Zuschauer Tribüne Tribünen""".split())


def zaehle(beitraege):
    """Zählt Wörter und wie viele verschiedene Personen sie benutzen."""
    anzahl, personen = Counter(), defaultdict(set)
    for b in beitraege:
        c = Counter(w for w in WORT.findall(b.text) if len(w) > 3)
        anzahl.update(c)
        for w in c:
            personen[w].add(b.person_id)
    return anzahl, {w: len(p) for w, p in personen.items()}


def lade_fuellwoerter(datei):
    return set(Path(datei).read_text(encoding="utf-8").split())


def inhaltswoerter(anzahl, ausser=()):
    """Näherung für Substantive: Wörter, die fast nur großgeschrieben vorkommen.

    Namen aus dem Plenum und Füllwörter stehen in "ausser", sonst dominieren sie jede Liste.
    """
    return {w for w, n in anzahl.items()
            if w[0].isupper() and w not in AUSSCHLUSS and w not in ausser
            and n / (n + anzahl.get(w[0].lower() + w[1:], 0)) > 0.95}


def typische_woerter(eigene, personen, alle, erlaubt, anzahl=25, min_personen=8, min_haeufigkeit=15):
    """Log-Odds mit informativem Dirichlet-Prior (Monroe, Colaresi, Quinn 2008).

    Vergleicht eine Gruppe mit allen übrigen. Der z-Wert dämpft seltene Wörter.
    Liefert (Wort, z, Häufigkeit).
    """
    n_eigen, n_alle = sum(eigene.values()), sum(alle.values())
    n_rest = n_alle - n_eigen
    if not n_eigen or not n_rest:
        return []
    staerke = 0.05 * n_eigen
    ergebnis = []
    for w, y in eigene.items():
        if w not in erlaubt or y < min_haeufigkeit or personen.get(w, 0) < min_personen:
            continue
        prior = staerke * alle[w] / n_alle
        rest = alle[w] - y
        delta = (math.log((y + prior) / (n_eigen + staerke - y - prior))
                 - math.log((rest + prior) / (n_rest + staerke - rest - prior)))
        z = delta / math.sqrt(1 / (y + prior) + 1 / (rest + prior))
        if z > 1.96:
            ergebnis.append((w, round(z, 1), y))
    return sorted(ergebnis, key=lambda e: -e[1])[:anzahl]
