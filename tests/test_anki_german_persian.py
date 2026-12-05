"""Tests for anki-german-persian — run with: python -m unittest discover -s tests"""

import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from anki_german_persian import build_apkg, read_cards, to_tsv_text, verify_apkg
from anki_german_persian.normalize import (
    normalize_article,
    normalize_german,
    normalize_level,
    normalize_persian,
    normalize_tags,
    split_article,
)
from anki_german_persian.csv_input import Card

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_CSV = os.path.join(PROJECT_ROOT, "examples", "sample-a1.csv")


def _cards(n=3):
    return [
        Card(german="Apfel", article="der", persian="سیب",
             example_de="Ich esse einen Apfel.", example_fa="من یک سیب می‌خورم.",
             level="A1", tags=["essen", "obst"]),
        Card(german="Haus", article="das", persian="خانه",
             example_de="Das Haus ist groß.", example_fa="خانه بزرگ است.",
             level="A1", tags=["wohnen"]),
        Card(german="gut", persian="خوب",
             example_de="Das Essen ist gut.", example_fa="غذا خوب است.",
             level="A1", tags=["adjektiv"]),
    ][:n]


class TestNormalizePersian(unittest.TestCase):
    def test_arabic_letters_become_persian(self):
        # Arabic Yeh/Kaf typed by mistake are fixed; tatweel is removed.
        self.assertEqual(normalize_persian("كتاب ي"), "کتاب ی")
        self.assertEqual(normalize_persian("مـدرسه"), "مدرسه")

    def test_half_space_join(self):
        self.assertEqual(normalize_persian("من می روم"), "من می‌روم")
        self.assertEqual(normalize_persian("خانه ها بزرگ است"), "خانه‌ها بزرگ است")

    def test_whitespace_collapse(self):
        self.assertEqual(normalize_persian("  کتاب   خوب  "), "کتاب خوب")


class TestNormalizeGerman(unittest.TestCase):
    def test_split_article(self):
        self.assertEqual(split_article("der Apfel"), ("der", "Apfel"))
        self.assertEqual(split_article("Die Frau"), ("die", "Frau"))
        self.assertEqual(split_article("gut"), ("", "gut"))

    def test_article_validation(self):
        self.assertEqual(normalize_article("DER"), "der")
        self.assertEqual(normalize_article(""), "")
        with self.assertRaises(ValueError):
            normalize_article("den")

    def test_level(self):
        self.assertEqual(normalize_level("a1"), "A1")
        self.assertEqual(normalize_level(""), "")
        with self.assertRaises(ValueError):
            normalize_level("D1")

    def test_tags(self):
        self.assertEqual(normalize_tags("essen, obst;essen"), ["essen", "obst"])
        self.assertEqual(normalize_tags("my tag"), ["my-tag"])
        self.assertEqual(normalize_tags(""), [])


class TestReadCards(unittest.TestCase):
    def test_sample_csv(self):
        cards, report = read_cards(SAMPLE_CSV)
        self.assertEqual(len(cards), 24)
        self.assertEqual(report.rows_seen, 24)
        self.assertEqual(report.kept, 24)
        self.assertEqual(report.skipped_empty, 0)
        self.assertEqual(report.skipped_duplicate, 0)
        first = cards[0]
        self.assertEqual((first.german, first.article, first.persian),
                         ("Apfel", "der", "سیب"))
        self.assertEqual(first.level, "A1")
        self.assertEqual(first.tags, ["essen", "obst"])
        # Rows without an article keep it empty (adjective, phrase).
        self.assertEqual(cards[-1].article, "")
        self.assertEqual(cards[-1].german, "danke")

    def test_article_split_from_german_column(self):
        cards, _ = read_cards(io.StringIO(
            "german,persian\nder Apfel,سیب\n", newline=""))
        self.assertEqual((cards[0].article, cards[0].german), ("der", "Apfel"))

    def test_empty_and_duplicate_rows_skipped(self):
        cards, report = read_cards(io.StringIO(
            "german,persian\nApfel,سیب\n,خالی\nApfel,سیب\nHaus,خانه\n",
            newline=""))
        self.assertEqual(len(cards), 2)
        self.assertEqual(report.skipped_empty, 1)
        self.assertEqual(report.skipped_duplicate, 1)

    def test_missing_required_column(self):
        with self.assertRaises(ValueError):
            read_cards(io.StringIO("german\nApfel\n", newline=""))

    def test_bom_is_stripped(self):
        text = "﻿german,persian\nApfel,سیب\n"  # BOM at the start
        cards, _ = read_cards(io.StringIO(text, newline=""))
        self.assertEqual(cards[0].german, "Apfel")

    def test_invalid_level_kept_unrated(self):
        cards, report = read_cards(io.StringIO(
            "german,persian,level\nApfel,سیب,X9\n", newline=""))
        self.assertEqual(cards[0].level, "")
        self.assertEqual(report.level_warnings, 1)


class TestApkg(unittest.TestCase):
    def test_build_and_verify(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "test.apkg")
            stats = build_apkg(_cards(3), "Test Deck", path)
            self.assertEqual((stats["notes"], stats["cards"]), (3, 6))
            check = verify_apkg(path)
            self.assertEqual(check["integrity"], "ok")
            self.assertEqual((check["notes"], check["cards"]), (3, 6))
            self.assertEqual(check["members"], ["collection.anki2", "media"])
            self.assertEqual(check["deck_names"], ["Default", "Test Deck"])
            self.assertEqual(check["model_names"], ["German-Persian"])

    def test_note_fields_and_templates(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "test.apkg")
            build_apkg(_cards(1), "Test Deck", path)
            with zipfile.ZipFile(path) as zf:
                raw = zf.read("collection.anki2")
            db_path = os.path.join(tmp, "c.anki2")
            with open(db_path, "wb") as fh:
                fh.write(raw)
            db = sqlite3.connect(db_path)
            try:
                flds = db.execute("SELECT flds FROM notes").fetchone()[0]
                self.assertEqual(
                    flds.split("\x1f"),
                    ["Apfel", "der", "سیب", "Ich esse einen Apfel.",
                     "من یک سیب می‌خورم.", "A1"])
                ords = [r[0] for r in db.execute(
                    "SELECT ord FROM cards ORDER BY ord")]
                self.assertEqual(ords, [0, 1])  # both directions
                models = json.loads(db.execute("SELECT models FROM col").fetchone()[0])
                model = next(iter(models.values()))
                self.assertEqual(len(model["tmpls"]), 2)
                self.assertEqual([f["name"] for f in model["flds"]],
                                 ["German", "Article", "Persian",
                                  "ExampleDE", "ExampleFA", "Level"])
            finally:
                db.close()

    def test_forward_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "fwd.apkg")
            stats = build_apkg(_cards(3), "Test Deck", path, reverse=False)
            self.assertEqual(stats["cards"], 3)

    def test_guids_stable_across_builds(self):
        with tempfile.TemporaryDirectory() as tmp:
            p1, p2 = os.path.join(tmp, "a.apkg"), os.path.join(tmp, "b.apkg")
            build_apkg(_cards(2), "D", p1)
            build_apkg(_cards(2), "D", p2)
            guids = []
            for path in (p1, p2):
                with zipfile.ZipFile(path) as zf:
                    raw = zf.read("collection.anki2")
                db_path = os.path.join(tmp, os.path.basename(path) + ".db")
                with open(db_path, "wb") as fh:
                    fh.write(raw)
                db = sqlite3.connect(db_path)
                try:
                    guids.append([r[0] for r in
                                  db.execute("SELECT guid FROM notes ORDER BY id")])
                finally:
                    db.close()
            self.assertEqual(guids[0], guids[1])

    def test_empty_cards_rejected(self):
        with self.assertRaises(ValueError):
            build_apkg([], "Empty", os.path.join(tempfile.gettempdir(), "x.apkg"))

    def test_verify_rejects_broken_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "bad.apkg")
            with open(path, "wb") as fh:
                fh.write(b"not a zip")
            with self.assertRaises(Exception):
                verify_apkg(path)


class TestTsv(unittest.TestCase):
    def test_tsv_shape(self):
        text = to_tsv_text(_cards(2))
        lines = text.strip().split("\n")
        self.assertEqual(len(lines), 2)
        cells = lines[0].split("\t")
        self.assertEqual(len(cells), 7)  # 6 fields + tags
        self.assertEqual(cells[:3], ["Apfel", "der", "سیب"])
        self.assertEqual(cells[6], "essen obst")


class TestCli(unittest.TestCase):
    def test_cli_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "sample-a1.csv")
            with open(SAMPLE_CSV, encoding="utf-8") as src, \
                    open(csv_path, "w", encoding="utf-8") as dst:
                dst.write(src.read())
            result = subprocess.run(
                [sys.executable, os.path.join(PROJECT_ROOT, "anki_de.py"),
                 csv_path, "--deck", "German A1"],
                capture_output=True, text=True, cwd=PROJECT_ROOT)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("24 cards kept", result.stdout)
            self.assertIn("24 notes, 48 cards", result.stdout)
            self.assertTrue(os.path.isfile(os.path.join(tmp, "sample-a1.apkg")))
            self.assertTrue(os.path.isfile(os.path.join(tmp, "sample-a1.tsv")))
            check = verify_apkg(os.path.join(tmp, "sample-a1.apkg"))
            self.assertEqual((check["notes"], check["cards"]), (24, 48))

    def test_cli_missing_file(self):
        result = subprocess.run(
            [sys.executable, os.path.join(PROJECT_ROOT, "anki_de.py"), "nope.csv"],
            capture_output=True, text=True, cwd=PROJECT_ROOT)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
