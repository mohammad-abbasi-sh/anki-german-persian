# Example run — real output

Command (from `examples/`):

```bash
python3 ../anki_de.py sample-a1.csv --deck "German A1" --out .
```

Output:

```text
read sample-a1.csv: 24 rows → 24 cards kept
deck 'German A1': 24 notes, 48 cards (24 notes / 48 cards verified in .apkg)
wrote ./sample-a1.apkg (5.4 KB)
wrote ./sample-a1.tsv (24 lines, 2.2 KB)
```

The generated deck was imported into a fresh Anki collection with
Anki's own Python library (`anki` 26.9.5) and verified there:

```text
notes in collection: 24
cards in collection: 48
decks: ['Default', 'German A1']
models: [..., 'German-Persian', ...]
notes in 'German A1': 24
first note fields: ['Apfel', 'der', 'سیب', 'Ich esse einen Apfel.', 'من یک سیب می‌خورم.', 'A1']
first note cards: 2 ord: [0, 1]
reversed card question contains Persian: True
reversed card answer contains German: True
```

First three lines of `sample-a1.tsv` (tab-separated):

```text
Apfel	der	سیب	Ich esse einen Apfel.	من یک سیب می‌خورم.	A1	essen obst
Haus	das	خانه	Das Haus ist groß.	خانه بزرگ است.	A1	wohnen
Frau	die	زن	Die Frau trinkt Wasser.	زن آب می‌نوشد.	A1	menschen
```

Files in this folder:

| File | What it is |
| --- | --- |
| `sample-a1.csv` | 24 A1 words, authored for this demo (see README) |
| `sample-a1.apkg` | The deck built from it — import into Anki, deck "German A1" |
| `sample-a1.tsv` | Plain-text export for Anki's File → Import |
