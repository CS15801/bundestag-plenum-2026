"""Schreibt die Ergebnisse als SQLite-Datenbank und als eigenständige HTML-Datei."""
import base64
import gzip
import json
import sqlite3
from pathlib import Path

from .abstimmungen import STIMMEN, parteien
from .einlesen import EINZELPLAENE, GRUPPEN
from .ki import deuten, passagen
from .statistik import inhaltswoerter, typische_woerter, zaehle
from .zurufe import FRAKTIONEN, zerlege

TYPEN = ["Beifall", "Zuruf", "Lachen", "Heiterkeit", "Widerspruch"]

# Erwartete Themen je Einzelplan: externe Kontrolle der Themenzuordnung.
KONTROLLE = {
    5: ["Außenpolitik und Entwicklung", "Ukraine und Russland"], 6: ["Innere Sicherheit", "Migration und Asyl"],
    7: ["Demokratie, Recht und Medien"], 9: ["Wirtschaft und Industrie", "Energie"],
    10: ["Landwirtschaft und Ernährung"], 11: ["Arbeit und Sozialstaat", "Rente"], 12: ["Verkehr und Infrastruktur"],
    14: ["Verteidigung und Bundeswehr"], 15: ["Gesundheit und Pflege"], 16: ["Klima und Umwelt"],
    17: ["Bildung und Forschung", "Familie, Jugend und Gleichstellung"], 23: ["Außenpolitik und Entwicklung"],
    24: ["Digitales", "Künstliche Intelligenz"], 25: ["Wohnen und Bauen"], 30: ["Bildung und Forschung"],
}


def pruefe_themen(sitzungen, zuordnung, namen):
    zeilen = []
    for plan, ziel in KONTROLLE.items():
        titel = "Haushalt: " + EINZELPLAENE[plan]
        reden = [b for s in sitzungen for b in s.beitraege
                 if b.hauptredner and b.woerter > 150 and s.tops[b.top][1] == titel]
        if reden:
            richtig = sum(any(namen[i] in ziel for i in zuordnung[id(b)]) for b in reden)
            zeilen.append([EINZELPLAENE[plan], richtig, len(reden)])
    return zeilen


def typisch_je_gruppe(beitraege, gruppen, gruppe_von, erlaubt, anzahl, **grenzen):
    """Typische Wörter jeder Gruppe im Vergleich zu allen Beiträgen."""
    gesamt, _ = zaehle(beitraege)
    ergebnis = {}
    for g in gruppen:
        eigene, wer = zaehle([b for b in beitraege if gruppe_von(b) == g])
        ergebnis[g] = typische_woerter(eigene, wer, gesamt, erlaubt, anzahl, **grenzen)
    return ergebnis


def berechne(sitzungen, themen, deutungen, angaben, regierung, fuellwoerter, synonyme, melde=print):
    alle = [b for s in sitzungen for b in s.beitraege]
    zuordnung = {id(b): themen.zuordnen(b.text) for b in alle}
    melde("  Themen zugeordnet")

    abstimmungen = [a for s in sitzungen for a in s.abstimmungen]
    partei = parteien(abstimmungen) | regierung
    ohne = sorted({b.name for b in alle if b.gruppe == "Regierung" and b.name not in partei})
    if ohne:
        melde(f"  Achtung, ohne Partei in regierung.toml: {', '.join(ohne)}")

    personen, index = [], {}

    def person(name, gruppe, amt=""):
        schluessel = (name, gruppe)
        if schluessel not in index:
            index[schluessel] = len(personen)
            seite = partei.get(name, gruppe) if gruppe == "Regierung" else gruppe
            personen.append([name, GRUPPEN.index(gruppe), amt, GRUPPEN.index(seite)])
        return index[schluessel]

    reden, zeilen, reaktionen, ki = {}, [], [], []
    for si, s in enumerate(sitzungen):
        for b in s.beitraege:
            nr = len(zeilen)
            zeilen.append([si, b.top, person(b.name, b.gruppe, b.amt), reden.setdefault(b.rede_id, len(reden)),
                           int(b.hauptredner) + 2 * int(b.zu_protokoll), b.seite, b.woerter,
                           zuordnung[id(b)], b.text, b.kommentare])
            for _, kommentar in b.kommentare:
                for r in zerlege(kommentar):
                    reaktionen.append([nr, TYPEN.index(r.typ), GRUPPEN.index(r.gruppe),
                                       person(r.name, r.gruppe) if r.name else -1, r.text])
            ki += [[nr, deuten(p, deutungen), p] for p in passagen(b.text)]
    melde(f"  {len(reaktionen)} Reaktionen aus dem Plenum, {len(ki)} Passagen zu KI")

    stelle = {s.nr: i for i, s in enumerate(sitzungen)}
    voten = []
    for a in abstimmungen:
        t = angaben.get(a.schluessel, {"titel": a.ansage[:160], "von": "unbekannt", "thema": ""})
        listen = [[person(n, g) for n, g, st in a.stimmen if st == wert] for wert in STIMMEN]
        voten.append([stelle[a.sitzung], t["titel"], t["von"],
                      themen.namen.index(t["thema"]) if t["thema"] in themen.namen else -1,
                      int(t.get("umkehren", False)) + 2 * int(t.get("frei", False)), a.ansage, listen])
    fehlerhaft = [a.schluessel for a in abstimmungen if not a.vollstaendig()]
    melde(f"  {len(voten)} namentliche Abstimmungen, {len(voten) - len(fehlerhaft)} stimmen mit dem amtlichen Ergebnis überein")
    if fehlerhaft:
        melde(f"  Achtung, abweichende Stimmenzahl: {fehlerhaft}")

    namen = {t for b in alle for t in b.name.replace("-", " ").split()} | {b.name.split()[-1] for b in alle}
    erlaubt = inhaltswoerter(zaehle(alle)[0], namen | fuellwoerter)
    # Zwei Zählweisen: Regierung als eigene Gruppe oder bei der Partei der Mitglieder.
    zaehlweisen = {"getrennt": lambda b: b.gruppe,
                   "partei": lambda b: partei.get(b.name, b.gruppe) if b.gruppe == "Regierung" else b.gruppe}
    typisch, je_thema = {}, {}
    for art, gruppe_von in zaehlweisen.items():
        typisch[art] = typisch_je_gruppe(alle, FRAKTIONEN + ["Regierung"], gruppe_von, erlaubt, 24)
        je_thema[art] = [typisch_je_gruppe([b for b in alle if i in zuordnung[id(b)]], FRAKTIONEN, gruppe_von,
                                           erlaubt, 8, min_personen=3, min_haeufigkeit=5)
                         for i in range(len(themen.namen))]
    melde("  Typische Wörter berechnet")

    automatisch = {f"{b.rede_id}/{b.person_id}": [themen.namen[i] for i in zuordnung[id(b)]] for b in alle}
    return {
        "gruppen": GRUPPEN, "typen": TYPEN, "themen": themen.namen,
        "begriffe": [t.begriffe for t in themen.liste],
        "deutungen": [[t.name, t.begriffe] for t in deutungen.liste], "synonyme": synonyme,
        "sitzungen": [[s.nr, s.datum, s.beginn, s.ende, s.dauer, s.tops] for s in sitzungen],
        "personen": personen, "b": zeilen, "r": reaktionen, "ki": ki, "abst": voten,
        "typisch": typisch, "typischThema": je_thema,
        "kontrolle": pruefe_themen(sitzungen, zuordnung, themen.namen),
    }, automatisch


def schreibe_html(daten, vorlage, ziel):
    roh = json.dumps(daten, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    paket = base64.b64encode(gzip.compress(roh, 9, mtime=0)).decode("ascii")
    html = Path(vorlage).read_text(encoding="utf-8")
    for datei in ("inter-regular", "inter-medium"):
        schrift = (Path(vorlage).parent / "schrift" / f"{datei}.woff").read_bytes()
        html = html.replace(f"%%{datei}%%", base64.b64encode(schrift).decode("ascii"))
    assert html.count("%%DATEN%%") == 1
    Path(ziel).write_text(html.replace("%%DATEN%%", paket), encoding="utf-8")


def schreibe_sqlite(daten, ziel):
    ziel = Path(ziel)
    ziel.unlink(missing_ok=True)
    db = sqlite3.connect(ziel)
    db.executescript("""
        CREATE TABLE sitzungen (id INTEGER PRIMARY KEY, nr INT, datum TEXT, beginn TEXT, ende TEXT, dauer_minuten INT);
        CREATE TABLE tagesordnung (sitzung_id INT, position INT, kennung TEXT, titel TEXT);
        CREATE TABLE personen (id INTEGER PRIMARY KEY, name TEXT, gruppe TEXT, amt TEXT, partei TEXT);
        CREATE TABLE beitraege (id INTEGER PRIMARY KEY, sitzung_id INT, top_position INT, person_id INT, rede INT,
                                hauptredner INT, zu_protokoll INT, seite INT, woerter INT, text TEXT);
        CREATE TABLE themen (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE beitrag_thema (beitrag_id INT, thema_id INT, rang INT);
        CREATE TABLE reaktionen (beitrag_id INT, typ TEXT, von_gruppe TEXT, von_person_id INT, wortlaut TEXT);
        CREATE TABLE ki_passagen (beitrag_id INT, zusammenhang TEXT, text TEXT);
        CREATE TABLE abstimmungen (id INTEGER PRIMARY KEY, sitzung_id INT, titel TEXT, von TEXT, thema_id INT,
                                   umgekehrt INT, ansage TEXT);
        CREATE TABLE stimmen (abstimmung_id INT, person_id INT, stimme TEXT);
    """)
    g, t = daten["gruppen"], daten["typen"]
    db.executemany("INSERT INTO sitzungen VALUES (?,?,?,?,?,?)", [[i, *s[:5]] for i, s in enumerate(daten["sitzungen"])])
    db.executemany("INSERT INTO tagesordnung VALUES (?,?,?,?)",
                   [[i, j, *top] for i, s in enumerate(daten["sitzungen"]) for j, top in enumerate(s[5])])
    db.executemany("INSERT INTO personen VALUES (?,?,?,?,?)",
                   [[i, p[0], g[p[1]], p[2], g[p[3]]] for i, p in enumerate(daten["personen"])])
    db.executemany("INSERT INTO beitraege VALUES (?,?,?,?,?,?,?,?,?,?)",
                   [[i, b[0], b[1], b[2], b[3], b[4] & 1, b[4] >> 1, b[5], b[6], b[8]] for i, b in enumerate(daten["b"])])
    db.executemany("INSERT INTO themen VALUES (?,?)", enumerate(daten["themen"]))
    db.executemany("INSERT INTO beitrag_thema VALUES (?,?,?)",
                   [[i, th, rang] for i, b in enumerate(daten["b"]) for rang, th in enumerate(b[7], 1)])
    db.executemany("INSERT INTO reaktionen VALUES (?,?,?,?,?)",
                   [[r[0], t[r[1]], g[r[2]], None if r[3] < 0 else r[3], r[4]] for r in daten["r"]])
    db.executemany("INSERT INTO ki_passagen VALUES (?,?,?)",
                   [[k[0], ", ".join(daten["deutungen"][i][0] for i in k[1]), k[2]] for k in daten["ki"]])
    db.executemany("INSERT INTO abstimmungen VALUES (?,?,?,?,?,?,?)",
                   [[i, a[0], a[1], a[2], a[3], a[4] & 1, a[5]] for i, a in enumerate(daten["abst"])])
    db.executemany("INSERT INTO stimmen VALUES (?,?,?)",
                   [[i, p, STIMMEN[k]] for i, a in enumerate(daten["abst"]) for k, liste in enumerate(a[6]) for p in liste])
    db.executescript("CREATE INDEX i1 ON beitraege(person_id); CREATE INDEX i2 ON beitrag_thema(thema_id);"
                     "CREATE INDEX i3 ON reaktionen(beitrag_id);")
    db.commit()
    db.close()
