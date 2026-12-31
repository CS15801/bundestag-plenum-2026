# Plenum 2026: a year of Bundestag debates, analysed in Python

[Deutsche Fassung](README.de.md)

All 68 plenary sessions the German Bundestag held in 2026, turned into one searchable dashboard: 9,376 contributions, 3.9 million words, 95,226 reactions from the floor and 66 roll-call votes. The dashboard itself is in German, like the debates.

![Overview](docs/overview.png)

## Try it

Download [`ausgabe/dashboard.html`](ausgabe/dashboard.html) and double-click it. It is a single file and needs no server and no internet connection.

## What it answers

- **Topics:** which of 21 topics each parliamentary group focuses on, month by month, and which words set the groups apart
- **AI in parliament:** in which context each group talks about artificial intelligence, from competition to surveillance
- **Votes:** how the groups voted, who broke ranks, and which groups end up on the same side
- **Heckling:** who interrupts, applauds or laughs at whom, with the wording
- **Search:** full text across all speeches, with inflected forms and synonyms, compared by group and month

![Roll-call votes](docs/votes.png)

## How it works

```
XML minutes → parse → topics, reactions, votes → SQLite + one HTML file
```

| File | Job |
| --- | --- |
| `bundestag/einlesen.py` | reads the XML and separates the speakers within a speech |
| `bundestag/zurufe.py` | splits stenographers' notes into applause, heckles and laughter |
| `bundestag/abstimmungen.py` | counts the roll-call votes from the lists of names |
| `bundestag/themen.py` | assigns topics from word lists, every match can be traced |
| `bundestag/ki.py` | finds passages about AI and their context |
| `bundestag/statistik.py` | distinctive words: log-odds with an informative Dirichlet prior (Monroe, Colaresi and Quinn 2008) |
| `bundestag/pruefung.py` | compares the topics with a manual coding |
| `einstellungen/` | word lists, vote titles, synonyms, all editable |
| `vorlage/dashboard.html` | interface, plain JavaScript and SVG |

The build uses the Python standard library only.

```
python build.py                      # Python 3.11 or newer, about half a minute
python -m unittest discover tests
```

It also writes `ausgabe/protokolle.sqlite` for your own queries, for example from R.

## How far you can trust it

- **Votes:** all 66 counts match the official results, and a test checks this. Titles, sponsors and topics were added by hand. The Bundestag often votes on a recommendation to *reject* a motion. The dashboard converts those votes, so "for" always means for the proposal.
- **Topics:** in budget debates the ministry sets the topic. The word lists agree in 529 of 591 speeches (90%). For all other debates a manual check is still open. The random sample of 200 contributions is ready in `pruefung/handpruefung.xlsx`.
- **AI contexts:** also based on word lists and not yet checked by hand. Small groups have few passages, so their shares vary a lot.
- Word counts show what is talked about. They say nothing about approval or rejection.

## Data and licence

The minutes are official documents published by the German Bundestag ([open data](https://www.bundestag.de/services/opendata)). The code is under the [MIT licence](LICENSE). The font is Inter, under the SIL Open Font License (`vorlage/schrift/OFL-Inter.txt`).

Built by Christian Sysa with AI assistance: Claude wrote the code.
