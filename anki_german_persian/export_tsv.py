"""TSV export — the plain-text fallback for Anki's file import.

One card per line, tab-separated fields in model order
(German, Article, Persian, ExampleDE, ExampleFA, Level), tags as the
last column (space-separated, the way Anki's text importer expects).
Import with: File → Import → "Fields separated by: Tab", deck and note
type "German-Persian" (created by importing the .apkg first).
"""

from __future__ import annotations

from .csv_input import Card

FIELD_ORDER = ("german", "article", "persian", "example_de", "example_fa", "level")


def _cell(value: str) -> str:
    """A TSV cell: no tabs or newlines (Anki would split the row)."""
    return value.replace("\t", " ").replace("\r", " ").replace("\n", " ")


def to_tsv_text(cards: list[Card]) -> str:
    """Render cards as TSV text (no trailing blank line)."""
    lines = []
    for card in cards:
        cells = [_cell(getattr(card, name)) for name in FIELD_ORDER]
        cells.append(" ".join(card.tags))
        lines.append("\t".join(cells))
    return "\n".join(lines) + ("\n" if lines else "")


def write_tsv(cards: list[Card], out_path: str) -> dict:
    """Write the TSV file. Returns ``{"lines": n, "path": out_path}``."""
    text = to_tsv_text(cards)
    with open(out_path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    return {"lines": len(cards), "path": out_path}
