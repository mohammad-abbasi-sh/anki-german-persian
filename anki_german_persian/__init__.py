"""anki-german-persian — German–Persian Anki decks from a CSV."""

from .csv_input import Card, ReadReport, read_cards
from .apkg import build_apkg, verify_apkg
from .export_tsv import to_tsv_text, write_tsv

__all__ = [
    "Card",
    "ReadReport",
    "read_cards",
    "build_apkg",
    "verify_apkg",
    "to_tsv_text",
    "write_tsv",
]
__version__ = "1.0.0"
