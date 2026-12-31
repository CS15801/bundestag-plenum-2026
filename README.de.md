# Plenum 2026: ein Jahr Bundestag, ausgewertet mit Python

[English version](README.md)

Alle 68 Plenarsitzungen des Bundestages im Jahr 2026 in einem durchsuchbaren Dashboard: 9.376 Beiträge, 3,9 Millionen Wörter, 95.226 Reaktionen aus dem Plenum und 66 namentliche Abstimmungen.

![Überblick](docs/overview.png)

## Ansehen

[`ausgabe/dashboard.html`](ausgabe/dashboard.html) herunterladen und doppelt anklicken. Es ist eine einzige Datei und braucht weder Server noch Internet.

## Neu bauen

Nötig ist Python ab Version 3.11, sonst nichts. Unter Windows genügt ein Doppelklick auf `neu_bauen.bat`, sonst:

```
python build.py
python -m unittest discover tests
```

Das dauert etwa eine halbe Minute. In `ausgabe` liegen danach das Dashboard und `protokolle.sqlite` für eigene Abfragen, zum Beispiel aus R. Weitere Sitzungen kommen als XML-Dateien in das ZIP im Ordner `daten`. Das Skript meldet Lücken in den Sitzungsnummern.

## Anpassen

| Datei in `einstellungen` | Inhalt |
| --- | --- |
| `themen.toml` | Themen und ihre Begriffe |
| `ki_deutungen.toml` | Zusammenhänge, in denen über KI gesprochen wird |
| `abstimmungen.toml` | Titel, Antragsteller und Thema der Abstimmungen |
| `synonyme.toml` | Schreibweisen, die die Suche gemeinsam zählt |
| `regierung.toml` | Partei der Regierungsmitglieder ohne Mandat |
| `fuellwoerter.txt` | Wörter, die nie als typisch gelten |

## Themen von Hand prüfen

1. `pruefung/handpruefung.xlsx` öffnen, das Blatt „Anleitung“ lesen.
2. Je Beitrag bis zu drei Themen auswählen. Nicht im Dashboard nachsehen, sonst ist die Prüfung wertlos.
3. Speichern und neu bauen. Die Trefferquoten stehen danach unter „Methode“.

## Grenzen

- **Abstimmungen:** Alle 66 Auszählungen stimmen mit dem amtlichen Ergebnis überein, ein Test prüft das. Titel, Antragsteller und Thema sind von Hand ergänzt. Oft wird über die Empfehlung abgestimmt, einen Antrag abzulehnen. Das Dashboard rechnet das um: „dafür“ heißt immer für das Vorhaben.
- **Themen:** Bei Haushaltsreden passt die Zuordnung in 529 von 591 Fällen (90 %). Für andere Debatten steht die Prüfung von Hand noch aus.
- **KI-Zusammenhänge:** ebenfalls über Begriffslisten bestimmt und noch nicht von Hand geprüft. Kleine Fraktionen haben wenige Passagen, ihre Anteile schwanken stark.
- Häufigkeit sagt nichts über Zustimmung oder Ablehnung.

## Daten und Lizenz

Die Protokolle sind amtliche Dokumente des Deutschen Bundestages ([Open Data](https://www.bundestag.de/services/opendata)). Der Code steht unter der [MIT-Lizenz](LICENSE), die Schrift Inter unter der SIL Open Font License.

Gebaut von Christian Sysa mit KI-Unterstützung: Den Code hat Claude geschrieben.
