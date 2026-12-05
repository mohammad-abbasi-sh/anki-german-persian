"""Read a German–Persian vocabulary CSV into cards.

Expected columns (case-insensitive, extra columns are ignored):

    german, article, persian, example_de, example_fa, level, tags

Only ``german`` and ``persian`` are required. ``article`` may be empty
(adjectives, adverbs, phrases). When the article is missing but the
German word starts with der/die/das, it is split off automatically.

Rows with an empty German or Persian side are skipped; exact duplicates
(same normalized German + Persian) are skipped. Both are counted in the
returned report so the caller can show what happened.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field

from .normalize import (
    normalize_article,
    normalize_german,
    normalize_level,
    normalize_persian,
    normalize_tags,
    split_article,
)

REQUIRED_COLUMNS = ("german", "persian")
OPTIONAL_COLUMNS = ("article", "example_de", "example_fa", "level", "tags")


@dataclass
class Card:
    """One vocabulary entry: a German word and its Persian meaning."""

    german: str
    persian: str
    article: str = ""
    example_de: str = ""
    example_fa: str = ""
    level: str = ""
    tags: list[str] = field(default_factory=list)

    @property
    def display_german(self) -> str:
        """German word with its article, e.g. ``der Apfel``."""
        return f"{self.article} {self.german}".strip() if self.article else self.german


@dataclass
class ReadReport:
    """What happened while reading the CSV."""

    rows_seen: int = 0
    kept: int = 0
    skipped_empty: int = 0
    skipped_duplicate: int = 0
    level_warnings: int = 0


def _norm_headers(fieldnames: list[str] | None) -> dict[str, str]:
    """Map lower-cased, stripped header -> original header."""
    if not fieldnames:
        raise ValueError("CSV has no header row")
    mapping: dict[str, str] = {}
    for name in fieldnames:
        if name is None:
            continue
        # Strip a BOM that a caller-passed text stream may still carry
        # (files opened by path are already decoded with utf-8-sig).
        mapping[name.lstrip("\ufeff").strip().lower()] = name
    missing = [c for c in REQUIRED_COLUMNS if c not in mapping]
    if missing:
        raise ValueError(f"CSV is missing required column(s): {', '.join(missing)}")
    return mapping


def read_cards(source) -> tuple[list[Card], ReadReport]:
    """Read cards from a path or an open text file object.

    Returns ``(cards, report)``. Raises ``ValueError`` on a missing
    header row or missing required columns, ``FileNotFoundError`` for a
    missing path.
    """
    close_after = False
    if isinstance(source, (str, bytes)):
        handle = open(source, encoding="utf-8-sig", newline="")
        close_after = True
    else:
        handle = source
    try:
        reader = csv.DictReader(handle)
        headers = _norm_headers(reader.fieldnames)
        cards: list[Card] = []
        report = ReadReport()
        seen: set[tuple[str, str]] = set()
        for raw in reader:
            report.rows_seen += 1
            row = {key: (raw.get(orig) or "") for key, orig in headers.items()}
            german = normalize_german(row.get("german", ""))
            persian = normalize_persian(row.get("persian", ""))
            if not german or not persian:
                report.skipped_empty += 1
                continue
            article = ""
            if row.get("article"):
                try:
                    article = normalize_article(row["article"])
                except ValueError:
                    article = ""
            if not article:
                article, german = split_article(german)
            key = (german.lower(), persian)
            if key in seen:
                report.skipped_duplicate += 1
                continue
            seen.add(key)
            level = ""
            if row.get("level"):
                try:
                    level = normalize_level(row["level"])
                except ValueError:
                    level = ""
                    report.level_warnings += 1
            cards.append(
                Card(
                    german=german,
                    persian=persian,
                    article=article,
                    example_de=normalize_german(row.get("example_de", "")),
                    example_fa=normalize_persian(row.get("example_fa", "")),
                    level=level,
                    tags=normalize_tags(row.get("tags", "")),
                )
            )
            report.kept += 1
        return cards, report
    finally:
        if close_after:
            handle.close()
