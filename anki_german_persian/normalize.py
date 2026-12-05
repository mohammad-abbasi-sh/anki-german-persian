"""Normalization for German and Persian vocabulary text.

Small, explicit rules — no NLP library needed:

* Persian: Arabic Yeh/Kaf become Persian Yeh/Kaf, tatweel is removed,
  and the common spaced prefixes/suffixes (می‌، نمی‌، …ها، …تر، …ترین)
  are joined with a ZWNJ (half-space), the way Persian is actually typed.
* German: whitespace cleanup plus article handling (der/die/das).
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- Persian

_ARABIC_YEH = "\u064a"  # ي
_PERSIAN_YEH = "\u06cc"  # ی
_ARABIC_KAF = "\u0643"  # ك
_PERSIAN_KAF = "\u06a9"  # ک
_TATWEEL = "\u0640"  # ـ
_ZWNJ = "\u200c"

# Prefixes that attach to the following word with a half-space, and
# suffixes that attach to the preceding word — applied only when the
# word is separated by a plain space (the most common typo).
_HALF_SPACE_PREFIXES = ("می", "نمی")
_HALF_SPACE_SUFFIXES = ("ها", "های", "تر", "ترین", "ام", "ای", "ایم", "اید", "اند")


def normalize_persian(text: str) -> str:
    """Normalize Persian text: letters, tatweel, spacing, half-spaces."""
    if text is None:
        return ""
    out = str(text)
    out = out.replace(_ARABIC_YEH, _PERSIAN_YEH)
    out = out.replace(_ARABIC_KAF, _PERSIAN_KAF)
    out = out.replace(_TATWEEL, "")
    out = re.sub(r"\s+", " ", out).strip()
    for prefix in _HALF_SPACE_PREFIXES:
        # "می روم" -> "می‌روم" (only when the next token is a word)
        out = re.sub(rf"\b{prefix} ([^\s])", prefix + _ZWNJ + r"\1", out)
    for suffix in _HALF_SPACE_SUFFIXES:
        # "خانه ها" -> "خانه‌ها"
        out = re.sub(rf"([^\s]) {suffix}\b", r"\1" + _ZWNJ + suffix, out)
    return out


# ---------------------------------------------------------------- German

_ARTICLES = ("der", "die", "das")
_LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")


def normalize_german(text: str) -> str:
    """Collapse whitespace; German spelling (incl. umlauts) is kept as-is."""
    if text is None:
        return ""
    return re.sub(r"\s+", " ", str(text)).strip()


def split_article(german: str) -> tuple[str, str]:
    """Split a leading article off a German word.

    ``split_article("der Apfel")`` -> ``("der", "Apfel")``.
    Returns ``("", german)`` when there is no leading article.
    """
    german = normalize_german(german)
    match = re.match(r"^(der|die|das)\s+(.+)$", german, flags=re.IGNORECASE)
    if match:
        return match.group(1).lower(), match.group(2)
    return "", german


def normalize_article(article: str) -> str:
    """Validate/normalize a German article; "" stays "" (e.g. adjectives)."""
    article = normalize_german(article).lower()
    if article == "":
        return ""
    if article not in _ARTICLES:
        raise ValueError(f"not a German article: {article!r} (expected der/die/das)")
    return article


def normalize_level(level: str) -> str:
    """Normalize a CEFR level (``a1`` -> ``A1``); "" stays "" (unrated)."""
    level = normalize_german(level).upper()
    if level == "":
        return ""
    if level not in _LEVELS:
        raise ValueError(f"not a CEFR level: {level!r} (expected A1..C2)")
    return level


def normalize_tags(tags: str) -> list[str]:
    """Split tags on comma/semicolon, dedupe (order kept), spaces -> "-".

    Anki tags cannot contain spaces, so ``"my tag"`` becomes ``"my-tag"``.
    """
    if tags is None:
        return []
    seen: list[str] = []
    for raw in re.split(r"[,;]", str(tags)):
        tag = re.sub(r"\s+", "-", raw.strip()).strip("-")
        if tag and tag not in seen:
            seen.append(tag)
    return seen
