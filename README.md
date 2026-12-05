# anki-german-persian

[🇮🇷 توضیحات فارسی](README-fa.md)

**Turn a German–Persian vocabulary CSV into a real Anki deck — zero dependencies.**

```bash
python3 anki_de.py words.csv --deck "German A1"
# → words.apkg  (import into Anki: File → Import)
# → words.tsv   (plain-text fallback for Anki's text importer)
```

No `pip install`, no API key, no Anki install needed to build the deck.
Python 3.10+ standard library only.

## What it does

If you learn German as a Persian speaker, your vocabulary lives in a
spreadsheet — and getting it into Anki usually means a paid plugin, a
web converter, or hand-copying cards one by one. This tool does the
boring part:

1. **Reads your CSV** — columns `german, article, persian, example_de,
   example_fa, level, tags`. Only `german` and `persian` are required.
2. **Normalizes both languages** — Arabic Yeh/Kaf become Persian Yeh/Kaf,
   tatweel is removed, spaced half-spaces are repaired (`می روم` →
   `می‌روم`); a leading article is split off the German word
   (`der Apfel` → article `der` + `Apfel`).
3. **Builds a real `.apkg`** — a zip with a `collection.anki2` SQLite
   database in Anki's own schema (v11), written directly with `sqlite3`.
   No genanki, no Anki install. Every word becomes **two cards**:
   German → Persian and Persian → German.
4. **Also writes a `.tsv`** — the same cards as tab-separated text, for
   Anki's File → Import, in case you prefer the text route.
5. **Verifies its own output** — after building, the `.apkg` is opened
   again and checked: zip members, SQLite integrity, note/card counts.

Skips are reported, not hidden: rows with an empty side, exact
duplicates, and invalid CEFR levels are counted in the summary.

## Example — real run on the bundled sample

The sample in `examples/sample-a1.csv` is 24 A1 words I wrote for this
demo (see "About the sample data" below). Real output:

```text
$ python3 anki_de.py examples/sample-a1.csv --deck "German A1"
read examples/sample-a1.csv: 24 rows → 24 cards kept
deck 'German A1': 24 notes, 48 cards (24 notes / 48 cards verified in .apkg)
wrote examples/sample-a1.apkg (5.4 KB)
wrote examples/sample-a1.tsv (24 lines, 2.2 KB)
```

Import the generated `sample-a1.apkg` into Anki and you get deck
"German A1" with 24 notes and 48 cards. The deck was verified by
importing it into a fresh collection with Anki's own Python library
(`anki` 26.9.5): 24 notes, 48 cards, note type "German-Persian",
both directions render — the reversed card asks in Persian and
answers in German. Full import log: `examples/demo-output.md`.

## CSV format

| Column | Required | Example |
| --- | --- | --- |
| `german` | yes | `Apfel` (or `der Apfel` — the article is split off) |
| `article` | no | `der` / `die` / `das` (empty for adjectives, adverbs, phrases) |
| `persian` | yes | `سیب` |
| `example_de` | no | `Ich esse einen Apfel.` |
| `example_fa` | no | `من یک سیب می‌خورم.` |
| `level` | no | `A1` … `C2` (invalid values are kept, unrated, and counted) |
| `tags` | no | `essen,obst` (comma/semicolon separated; spaces become `-`) |

Extra columns are ignored; a UTF-8 BOM is handled. A row is skipped
when the German or Persian side is empty, or when the same normalized
German + Persian pair already appeared.

## The deck

- **Note type "German-Persian"**, 6 fields: German, Article, Persian,
  ExampleDE, ExampleFA, Level. Persian fields render right-to-left.
- **Two card templates per note** — *German → Persian* (word + German
  example on the front, Persian + example + level on the back) and
  *Persian → German* (the reverse). `--forward-only` builds only the
  first direction.
- **Deck id** is derived from the deck name, so rebuilding the same
  deck gives the same id; note GUIDs are derived from the card content,
  so re-importing an updated deck updates notes instead of duplicating
  them.
- **Default study settings** (20 new/day, 200 reviews/day) — the deck
  behaves like a normal deck the moment it is imported.

## Options

```text
usage: anki_de.py [-h] [--deck DECK] [--out OUT] [--no-tsv] [--forward-only] csv

positional arguments:
  csv            vocabulary CSV (columns: german, persian, ...)

options:
  --deck DECK    deck name (default: CSV file stem)
  --out OUT      output directory (default: CSV directory)
  --no-tsv       skip the TSV export, build only the .apkg
  --forward-only only German → Persian cards, no reversed cards
```

## About the sample data

The 24 words in `examples/sample-a1.csv` are **authored for this demo**
— plain A1 vocabulary I wrote myself (apple, house, water, …). No
dictionary export is bundled: bring your own CSV in the format above
and the tool builds a deck from any number of words. Nothing here comes
from Almanibama's dictionary or any other internal data.

## Tests

```bash
python3 -m unittest discover -s tests
# 22 tests — CSV parsing, normalization, deck build + verify, TSV, CLI
```

The tests build a real `.apkg` and check it structurally (SQLite
integrity, note/card counts, field contents, both templates). The
import check against Anki's own library is a manual verification step
documented in `examples/demo-output.md`.

## Limitations

- Text only: no audio or images (yet). If your CSV has media columns,
  they are ignored for now.
- The `.apkg` targets Anki's classic schema (v11); it imports cleanly
  into current Anki, verified with the `anki` 26.9.5 Python library.
  The desktop GUI import itself was not run here — the library check
  above uses the same import code Anki ships.

---

*Week 7 of 12 — one real SEO × AI project every Saturday.*
*Part of [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh)'s 12-week
build-in-public series. Built for [Almanibama](https://almanibama.ir) —
German learning for Persian speakers.*
