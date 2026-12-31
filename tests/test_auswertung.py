"""Start:  python -m unittest discover tests   (im Projektordner)"""
import io
import sys
import unittest
import zipfile
from collections import Counter
from pathlib import Path

ORDNER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ORDNER))

from bundestag.abstimmungen import lade_angaben  # noqa: E402
from bundestag.einlesen import gruppe_von, lies_alles, lies_sitzung  # noqa: E402
from bundestag.ki import deuten, passagen  # noqa: E402
from bundestag.pruefung import lies_blatt, vergleiche  # noqa: E402
from bundestag.statistik import typische_woerter  # noqa: E402
from bundestag.themen import Themen  # noqa: E402
from bundestag.zurufe import zerlege  # noqa: E402

PROTOKOLL = """<dbtplenarprotokoll sitzung-nr="7" sitzung-datum="05.02.2026" sitzung-start-uhrzeit="9:00"
 sitzung-ende-uhrzeit="0:30"><sitzungsverlauf><tagesordnungspunkt top-id="Tagesordnungspunkt 1">
 <p klasse="T_fett">Ein Titel für den Test</p><rede id="ID1">
 <p klasse="redner"><redner id="1"><name><vorname>Anna</vorname><nachname>Muster</nachname><fraktion>SPD</fraktion></name></redner>Anna Muster (SPD):</p>
 <p klasse="J_1">Eins zwei drei.</p><kommentar>(Beifall bei der SPD)</kommentar>
 <name>Vizepräsident Beispiel:</name><p klasse="J_1">Gestatten Sie eine Zwischenfrage?</p>
 <p klasse="redner"><redner id="2"><name><vorname>Bernd</vorname><nachname>Probe</nachname><fraktion>AfD</fraktion></name></redner>Bernd Probe (AfD):</p>
 <p klasse="J_1">Vier fünf?</p>
 <p klasse="redner"><redner id="1"><name><vorname>Anna</vorname><nachname>Muster</nachname><fraktion>SPD</fraktion></name></redner>Anna Muster (SPD):</p>
 <p klasse="J_1">Sechs.</p></rede></tagesordnungspunkt></sitzungsverlauf></dbtplenarprotokoll>"""


class Einlesen(unittest.TestCase):
    def setUp(self):
        self.s = lies_sitzung(io.BytesIO(PROTOKOLL.encode()))

    def test_sprecher_werden_getrennt(self):
        self.assertEqual([(b.name, b.woerter, b.hauptredner) for b in self.s.beitraege],
                         [("Anna Muster", 4, True), ("Bernd Probe", 2, False)])

    def test_sitzungsleitung_zaehlt_nicht(self):
        self.assertNotIn("Gestatten", " ".join(b.text for b in self.s.beitraege))

    def test_sitzung_nach_mitternacht(self):
        self.assertEqual((self.s.dauer, self.s.datum), (930, "2026-02-05"))

    def test_gruppen(self):
        self.assertEqual(gruppe_von("BÜNDNIS\xa090/DIE GRÜNEN", ""), "Grüne")
        self.assertEqual(gruppe_von(None, "Parl. Staatssekretär beim Bundesminister der Finanzen"), "Regierung")
        self.assertEqual(gruppe_von(None, "Ministerpräsident (Hessen)"), "Weitere")


class Zurufe(unittest.TestCase):
    def test_gemischter_kommentar(self):
        r = zerlege("(Beifall bei der SPD und der CDU/CSU – Luke Hoß [Die Linke]: Ich auch nicht!)")
        self.assertEqual([(x.typ, x.gruppe, x.name) for x in r],
                         [("Beifall", "CDU/CSU", ""), ("Beifall", "SPD", ""), ("Zuruf", "Linke", "Luke Hoß")])

    def test_einzelne_abgeordnete(self):
        r = zerlege("(Beifall bei Abgeordneten der SPD und des Abg. Marcel Emmerich [BÜNDNIS 90/DIE GRÜNEN])")
        self.assertEqual([(x.gruppe, x.name) for x in r], [("Grüne", "Marcel Emmerich"), ("SPD", "")])

    def test_ortszusatz(self):
        self.assertEqual(zerlege("(Michael Brand [Fulda] [CDU/CSU]: Genau!)")[0].name, "Michael Brand")

    def test_ganzes_haus(self):
        self.assertEqual(len(zerlege("(Beifall im ganzen Hause)")), 5)


class Zuordnung(unittest.TestCase):
    def setUp(self):
        self.t = Themen(ORDNER / "einstellungen" / "themen.toml")

    def thema(self, text):
        return [self.t.namen[i] for i in self.t.zuordnen(text)]

    def test_klare_faelle(self):
        self.assertEqual(self.thema("Die Rentner brauchen ein stabiles Rentenniveau.")[0], "Rente")
        self.assertEqual(self.thema("Die KI verändert die Verwaltung.")[0], "Künstliche Intelligenz")

    def test_bekannte_fehltreffer(self):
        self.assertEqual(self.thema("Das ist zugleich ein transparenter Referentenentwurf, der sich lohnt."), [])


class KI(unittest.TestCase):
    def test_passage_mit_nachbarsaetzen(self):
        text = "Erster Satz. Wir nutzen künstlicher Intelligenz wegen viel. Dritter Satz. Vierter Satz."
        self.assertEqual(passagen(text), ["Erster Satz. Wir nutzen künstlicher Intelligenz wegen viel. Dritter Satz."])

    def test_woerter_mit_ki_im_innern_zaehlen_nicht(self):
        self.assertEqual(passagen("Der SKI-Verband tagt in Kiew. Die KITA hat zu."), [])

    def test_zusammenhang(self):
        d = Themen(ORDNER / "einstellungen" / "ki_deutungen.toml")
        self.assertIn("Überwachung und Sicherheit",
                      [d.namen[i] for i in deuten("KI darf nicht der Überwachung dienen.", d)])


class Abstimmungen(unittest.TestCase):
    """Prüft alle namentlichen Abstimmungen gegen das amtliche Ergebnis."""

    @classmethod
    def setUpClass(cls):
        archiv = sorted((ORDNER / "daten").glob("*.zip"))[-1]
        cls.alle = [a for s in lies_alles(archiv) for a in s.abstimmungen]
        cls.angaben = lade_angaben(ORDNER / "einstellungen" / "abstimmungen.toml")

    def test_stimmen_entsprechen_dem_protokoll(self):
        self.assertEqual([a.schluessel for a in self.alle if not a.vollstaendig()], [])

    def test_jede_abstimmung_hat_einen_titel(self):
        self.assertEqual({a.schluessel for a in self.alle}, set(self.angaben))

    def test_antragsteller_ist_fuer_das_eigene_vorhaben(self):
        """Fängt Abstimmungen ab, bei denen "umkehren" fehlt oder zu viel ist."""
        seite = {"Regierung": ["CDU/CSU", "SPD"], "Koalition": ["CDU/CSU", "SPD"], "übergreifend": []}
        for a in self.alle:
            t = self.angaben[a.schluessel]
            fuer = "Nein" if t.get("umkehren") else "Ja"
            for g in seite.get(t["von"], [t["von"]]):
                stimmen = Counter(s for _, gruppe, s in a.stimmen if gruppe == g)
                self.assertEqual(stimmen.most_common(1)[0][0], fuer, f"{a.schluessel} {t['titel']}, {g}")


class Handpruefung(unittest.TestCase):
    def test_leere_tabelle_wird_nicht_gewertet(self):
        datei = ORDNER / "pruefung" / "handpruefung.xlsx"
        if any(any(z[3:6]) for z in lies_blatt(datei)[1:]):
            self.skipTest("Tabelle ist schon ausgefüllt")
        self.assertEqual(vergleiche(datei, {}, ["Rente"])["geprueft"], 0)

    def test_quoten(self):
        zeile = '<row r="{0}"><c r="A{0}" t="inlineStr"><is><t>{1}</t></is></c><c r="D{0}" t="inlineStr"><is><t>{2}</t></is></c></row>'
        inhalt = "".join(zeile.format(*z) for z in [(1, "Kennung", "Thema 1"), (2, "a", "Rente"), (3, "b", "Energie")])
        puffer = io.BytesIO()
        with zipfile.ZipFile(puffer, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml",
                       '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                       f"<sheetData>{inhalt}</sheetData></worksheet>")
        self.assertEqual(lies_blatt(puffer)[1][3], "Rente")


class Statistik(unittest.TestCase):
    def test_auffaelliges_wort_steht_vorn(self):
        eigene = Counter(Mieten=60, Haus=500, Tag=500)
        alle = Counter(Mieten=70, Haus=2500, Tag=2500)
        worte = typische_woerter(eigene, {w: 20 for w in eigene}, alle, set(alle))
        self.assertEqual([w[0] for w in worte], ["Mieten"])


if __name__ == "__main__":
    unittest.main()
