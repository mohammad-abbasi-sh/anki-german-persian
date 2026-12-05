"""Build a real Anki deck file (.apkg) from cards — standard library only.

An .apkg is a zip containing ``collection.anki2`` (a SQLite database in
Anki's schema version 11) and a ``media`` JSON file. This module writes
that database directly with ``sqlite3`` — no Anki install, no genanki,
no other dependency.

Model: one note type, "German-Persian", with two card templates —
German → Persian and Persian → German — so every word is tested in
both directions. Fields: German, Article, Persian, ExampleDE,
ExampleFA, Level.

Deck ids are derived from the deck name (stable per name, different
names get different ids), note GUIDs are derived from the card content
(re-importing the same deck updates notes instead of duplicating them).
"""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
import time
import zipfile

from .csv_input import Card

MODEL_ID = 1704067200001  # fixed: the note type is the same for every deck
BASE91 = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!#$%&()*+,-./:;<=>?@[]^_`{|}~"

MODEL_CSS = (
    ".card { font-family: Tahoma, Arial, sans-serif; font-size: 22px;"
    " text-align: center; color: #111; background: #fff; }"
    " .de { font-size: 28px; font-weight: bold; }"
    " .fa { font-size: 26px; direction: rtl; }"
    " .ex { font-size: 16px; color: #555; margin-top: 12px; }"
    " .level { font-size: 13px; color: #888; margin-top: 16px; }"
)

# Anki's default deck config, as shipped by genanki — plain study
# settings (20 new/day, 200 reviews/day) so the deck behaves like a
# normal deck the moment it is imported.
DEFAULT_DCONF = {
    "1": {
        "name": "Default",
        "replayq": True,
        "lapse": {"leechFails": 8, "delays": [10], "minInt": 1, "leechAction": 0, "mult": 0},
        "rev": {
            "perDay": 200,
            "ease4": 1.3,
            "fuzz": 0.05,
            "minSpace": 1,
            "ivlFct": 1,
            "maxIvl": 36500,
            "bury": True,
            "hardFactor": 1.2,
        },
        "new": {
            "bury": True,
            "delays": [1, 10],
            "initialFactor": 2500,
            "ints": [1, 4, 0],
            "order": 1,
            "perDay": 20,
        },
        "timer": 0,
        "maxTaken": 60,
        "usn": 0,
        "autoplay": True,
        "id": 1,
        "mod": 0,
    }
}

DEFAULT_DECK = {
    "id": 1,
    "mod": 0,
    "name": "Default",
    "usn": 0,
    "lrnToday": [0, 0],
    "revToday": [0, 0],
    "newToday": [0, 0],
    "timeToday": [0, 0],
    "collapsed": False,
    "browserCollapsed": False,
    "desc": "",
    "dyn": 0,
    "conf": 1,
    "extendNew": 0,
    "extendRev": 0,
}

SCHEMA_SQL = """
CREATE TABLE col (
    id integer primary key,
    crt integer not null,
    mod integer not null,
    scm integer not null,
    ver integer not null,
    dty integer not null,
    usn integer not null,
    ls integer not null,
    conf text not null,
    models text not null,
    decks text not null,
    dconf text not null,
    tags text not null
);
CREATE TABLE notes (
    id integer primary key,
    guid text not null,
    mid integer not null,
    mod integer not null,
    usn integer not null,
    tags text not null,
    flds text not null,
    sfld integer not null,
    csum integer not null,
    flags integer not null,
    data text not null
);
CREATE TABLE cards (
    id integer primary key,
    nid integer not null,
    did integer not null,
    ord integer not null,
    mod integer not null,
    usn integer not null,
    type integer not null,
    queue integer not null,
    due integer not null,
    ivl integer not null,
    factor integer not null,
    reps integer not null,
    lapses integer not null,
    left integer not null,
    odue integer not null,
    odid integer not null,
    flags integer not null,
    data text not null
);
CREATE TABLE revlog (
    id integer primary key,
    cid integer not null,
    usn integer not null,
    ease integer not null,
    ivl integer not null,
    lastIvl integer not null,
    factor integer not null,
    time integer not null,
    type integer not null
);
CREATE TABLE graves (
    usn integer not null,
    oid integer not null,
    type integer not null
);
CREATE INDEX ix_notes_usn on notes (usn);
CREATE INDEX ix_cards_usn on cards (usn);
CREATE INDEX ix_revlog_usn on revlog (usn);
CREATE INDEX ix_cards_nid on cards (nid);
CREATE INDEX ix_notes_csum on notes (csum);
"""


def deck_id_for(name: str) -> int:
    """Stable deck id derived from the deck name (13 digits)."""
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()
    return 10**12 + int(digest[:10], 16) % 10**12


def _guid_for(card: Card) -> str:
    """Stable 10-char GUID from the card content (base91 of its sha1)."""
    digest = hashlib.sha1(f"{card.german}\x1f{card.persian}".encode("utf-8")).digest()
    num = int.from_bytes(digest[:8], "big")
    chars = []
    while num > 0:
        num, rem = divmod(num, len(BASE91))
        chars.append(BASE91[rem])
    guid = "".join(reversed(chars)) or BASE91[0]
    return guid[:10].ljust(10, BASE91[0])


def _csum(text: str) -> int:
    return int(hashlib.sha1(text.encode("utf-8")).hexdigest()[:8], 16)


def _model_json(deck_id: int, now_ms: int) -> dict:
    return {
        "id": MODEL_ID,
        "name": "German-Persian",
        "type": 0,
        "mod": now_ms,
        "usn": 0,
        "sortf": 0,
        "did": deck_id,
        "tmpls": [
            {
                "name": "German → Persian",
                "ord": 0,
                "qfmt": (
                    '<div class="de">{{#Article}}{{Article}} {{/Article}}'
                    "{{German}}</div>"
                    '{{#ExampleDE}}<div class="ex">{{ExampleDE}}</div>{{/ExampleDE}}'
                ),
                "afmt": (
                    "{{FrontSide}}"
                    '<hr id="answer">'
                    '<div class="fa">{{Persian}}</div>'
                    '{{#ExampleFA}}<div class="ex fa">{{ExampleFA}}</div>{{/ExampleFA}}'
                    '{{#Level}}<div class="level">{{Level}}</div>{{/Level}}'
                ),
                "bqfmt": "",
                "bafmt": "",
                "did": None,
                "bfont": "",
                "bsize": 0,
            },
            {
                "name": "Persian → German",
                "ord": 1,
                "qfmt": (
                    '<div class="fa">{{Persian}}</div>'
                    '{{#ExampleFA}}<div class="ex fa">{{ExampleFA}}</div>{{/ExampleFA}}'
                ),
                "afmt": (
                    "{{FrontSide}}"
                    '<hr id="answer">'
                    '<div class="de">{{#Article}}{{Article}} {{/Article}}'
                    "{{German}}</div>"
                    '{{#ExampleDE}}<div class="ex">{{ExampleDE}}</div>{{/ExampleDE}}'
                    '{{#Level}}<div class="level">{{Level}}</div>{{/Level}}'
                ),
                "bqfmt": "",
                "bafmt": "",
                "did": None,
                "bfont": "",
                "bsize": 0,
            },
        ],
        "flds": [
            {"name": name, "ord": i, "font": "Arial", "size": 20, "media": [],
             "rtl": name in ("Persian", "ExampleFA"), "sticky": False}
            for i, name in enumerate(
                ["German", "Article", "Persian", "ExampleDE", "ExampleFA", "Level"]
            )
        ],
        "css": MODEL_CSS,
        "latexPre": (
            "\\documentclass[12pt]{article}\n\\special{papersize=3in,5in}\n"
            "\\usepackage[utf8]{inputenc}\n\\usepackage{amssymb,amsmath}\n"
            "\\pagestyle{empty}\n\\setlength{\\parindent}{0in}\n\\begin{document}\n"
        ),
        "latexPost": "\\end{document}",
        "req": [[0, "any", [0, 1]], [1, "any", [2]]],
    }


def build_apkg(cards: list[Card], deck_name: str, out_path: str,
               reverse: bool = True) -> dict:
    """Write ``cards`` to an .apkg file at ``out_path``.

    Returns ``{"notes": n, "cards": m, "deck_id": id, "path": out_path}``.
    ``reverse=False`` builds only the German → Persian direction.
    """
    if not cards:
        raise ValueError("no cards to build a deck from")
    deck_id = deck_id_for(deck_name)
    now_ms = int(time.time() * 1000)
    templates = 2 if reverse else 1
    tmpdir = tempfile.mkdtemp(prefix="anki-german-persian-")
    db_path = os.path.join(tmpdir, "collection.anki2")
    db = sqlite3.connect(db_path)
    try:
        db.executescript(SCHEMA_SQL)
        model = _model_json(deck_id, now_ms)
        decks = {
            str(deck_id): {
                "id": deck_id, "mod": now_ms, "name": deck_name, "usn": 0,
                "lrnToday": [0, 0], "revToday": [0, 0], "newToday": [0, 0],
                "timeToday": [0, 0], "collapsed": False,
                "browserCollapsed": False, "desc": "", "dyn": 0, "conf": 1,
                "extendNew": 0, "extendRev": 0,
            },
            "1": DEFAULT_DECK,
        }
        conf = {
            "nextPos": 1, "estTimes": True, "activeDecks": [1],
            "sortType": "noteFld", "timeLim": 0, "sortBackwards": False,
            "addToCur": True, "curDeck": deck_id, "newBury": True,
            "newSpread": 0, "dueCounts": True,
            "curModel": str(MODEL_ID), "collapseTime": 1200,
        }
        db.execute(
            "INSERT INTO col VALUES (1, ?, ?, ?, 11, 0, 0, 0, ?, ?, ?, ?, ?)",
            (now_ms, now_ms, now_ms,
             json.dumps(conf, ensure_ascii=False),
             json.dumps({str(MODEL_ID): model}, ensure_ascii=False),
             json.dumps(decks, ensure_ascii=False),
             json.dumps(DEFAULT_DCONF, ensure_ascii=False),
             "{}"),
        )
        note_count = 0
        card_count = 0
        for i, card in enumerate(cards):
            note_id = now_ms + i
            fields = [card.german, card.article, card.persian,
                      card.example_de, card.example_fa, card.level]
            db.execute(
                "INSERT INTO notes VALUES (?, ?, ?, ?, 0, ?, ?, ?, ?, 0, '')",
                (note_id, _guid_for(card), MODEL_ID, now_ms,
                 " ".join(card.tags), "\x1f".join(fields),
                 card.german, _csum(card.german)),
            )
            note_count += 1
            for ordinal in range(templates):
                card_id = now_ms + 1_000_000 + 2 * i + ordinal
                db.execute(
                    "INSERT INTO cards VALUES (?, ?, ?, ?, ?, 0, 0, 0, ?, 0, 0, 0, 0, 0, 0, 0, 0, '')",
                    (card_id, note_id, deck_id, ordinal, now_ms,
                     2 * i + ordinal + 1),
                )
                card_count += 1
        db.commit()
    finally:
        db.close()
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(db_path, "collection.anki2")
        zf.writestr("media", "{}")
    os.remove(db_path)
    os.rmdir(tmpdir)
    return {"notes": note_count, "cards": card_count,
            "deck_id": deck_id, "path": out_path}


def verify_apkg(path: str) -> dict:
    """Structural check of an .apkg: zip members, SQLite integrity, counts.

    Returns ``{"members": [...], "integrity": "ok", "notes": n,
    "cards": m, "deck_names": [...], "model_names": [...]}``.
    Raises ``ValueError`` on any problem.
    """
    with zipfile.ZipFile(path) as zf:
        members = sorted(zf.namelist())
        if "collection.anki2" not in members or "media" not in members:
            raise ValueError(f"{path}: missing collection.anki2 or media in zip")
        raw_media = zf.read("media")
        try:
            json.loads(raw_media.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError(f"{path}: media file is not valid JSON") from exc
        db_bytes = zf.read("collection.anki2")
    tmpdir = tempfile.mkdtemp(prefix="anki-verify-")
    db_path = os.path.join(tmpdir, "collection.anki2")
    with open(db_path, "wb") as fh:
        fh.write(db_bytes)
    try:
        db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:
            integrity = db.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity != "ok":
                raise ValueError(f"{path}: SQLite integrity check failed: {integrity}")
            version = db.execute("SELECT ver FROM col").fetchone()[0]
            if version != 11:
                raise ValueError(f"{path}: unexpected schema version {version}")
            notes = db.execute("SELECT COUNT(*) FROM notes").fetchone()[0]
            cards = db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
            decks = json.loads(db.execute("SELECT decks FROM col").fetchone()[0])
            models = json.loads(db.execute("SELECT models FROM col").fetchone()[0])
            deck_names = sorted(d["name"] for d in decks.values())
            model_names = sorted(m["name"] for m in models.values())
        finally:
            db.close()
    finally:
        os.remove(db_path)
        os.rmdir(tmpdir)
    return {"members": members, "integrity": integrity, "notes": notes,
            "cards": cards, "deck_names": deck_names, "model_names": model_names}
