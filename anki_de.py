#!/usr/bin/env python3
"""anki-de — build a German–Persian Anki deck (.apkg) from a CSV file.

Usage:
    python anki_de.py words.csv
    python anki_de.py words.csv --deck "German A1" --out ./deck
    python anki_de.py words.csv --forward-only --no-tsv

CSV columns: german, article, persian, example_de, example_fa, level, tags
(only german + persian are required; see examples/sample-a1.csv).

Outputs, next to the CSV unless --out is given:
    <stem>.apkg   real Anki deck, two cards per word (both directions)
    <stem>.tsv    plain-text export for Anki's File → Import
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from anki_german_persian import build_apkg, read_cards, verify_apkg, write_tsv


def _human_size(path: str) -> str:
    size = os.path.getsize(path)
    if size < 1024:
        return f"{size} B"
    return f"{size / 1024:.1f} KB"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="anki_de.py",
        description="Build a German–Persian Anki deck (.apkg) from a CSV file.",
    )
    parser.add_argument("csv", help="vocabulary CSV (columns: german, persian, ...)")
    parser.add_argument("--deck", help="deck name (default: CSV file stem)")
    parser.add_argument("--out", help="output directory (default: CSV directory)")
    parser.add_argument("--no-tsv", action="store_true",
                        help="skip the TSV export, build only the .apkg")
    parser.add_argument("--forward-only", action="store_true",
                        help="only German → Persian cards, no reversed cards")
    args = parser.parse_args(argv)

    if not os.path.isfile(args.csv):
        print(f"error: no such file: {args.csv}", file=sys.stderr)
        return 2
    stem = os.path.splitext(os.path.basename(args.csv))[0]
    deck_name = args.deck or stem
    out_dir = args.out or os.path.dirname(os.path.abspath(args.csv))
    os.makedirs(out_dir, exist_ok=True)

    try:
        cards, report = read_cards(args.csv)
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not cards:
        print(f"error: {args.csv}: no usable cards "
              f"({report.rows_seen} rows, {report.skipped_empty} empty)", file=sys.stderr)
        return 2

    apkg_path = os.path.join(out_dir, f"{stem}.apkg")
    stats = build_apkg(cards, deck_name, apkg_path, reverse=not args.forward_only)
    check = verify_apkg(apkg_path)

    lines = [
        f"read {args.csv}: {report.rows_seen} rows → {report.kept} cards kept",
    ]
    if report.skipped_empty:
        lines.append(f"  skipped {report.skipped_empty} row(s) with an empty side")
    if report.skipped_duplicate:
        lines.append(f"  skipped {report.skipped_duplicate} duplicate row(s)")
    if report.level_warnings:
        lines.append(f"  {report.level_warnings} row(s) with an invalid level (kept, unrated)")
    lines.append(
        f"deck {deck_name!r}: {stats['notes']} notes, {stats['cards']} cards "
        f"({check['notes']} notes / {check['cards']} cards verified in .apkg)"
    )
    lines.append(f"wrote {apkg_path} ({_human_size(apkg_path)})")
    if not args.no_tsv:
        tsv_path = os.path.join(out_dir, f"{stem}.tsv")
        tsv = write_tsv(cards, tsv_path)
        lines.append(f"wrote {tsv_path} ({tsv['lines']} lines, {_human_size(tsv_path)})")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
