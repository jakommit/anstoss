"""Languages of the dashboard.

German is the source language: the German text itself is the key, and locales/<code>.json holds its
translation. Labels that double as identifiers (metrics, filters, streaks, ...) therefore stay German
inside the package and are translated only when they are shown.

A key can end in "|hint" where one German word needs several translations, e.g. "Gegner" and
"Gegner|tab". The hint is never shown. To add a language, add it to LANGUAGES, write its JSON file and
add a column to reference/club_names.csv;
tests/test_i18n.py lists what is missing.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import date
from pathlib import Path

LOCALES = Path(__file__).parent / "locales"
SOURCE = "de"


@dataclass(frozen=True)
class Language:
    name: str  # in the language itself
    decimal: str
    thousands: str
    ordinal: Callable[[int], str]  # for league positions


def _english_ordinal(n: int) -> str:
    suffix = "th" if n % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


LANGUAGES = {
    "de": Language("Deutsch", ",", ".", lambda n: f"{n}."),
    "en": Language("English", ".", ",", _english_ordinal),
    "es": Language("Español", ",", ".", lambda n: f"{n}.º"),
    "fr": Language("Français", ",", "\u202f", lambda n: "1re" if n == 1 else f"{n}e"),  # feminine as in "1re place"
    "it": Language("Italiano", ",", ".", lambda n: f"{n}º"),
    "pt": Language("Português", ",", ".", lambda n: f"{n}.º"),
}
CATALOGUES: dict[str, dict[str, str]] = {
    code: json.loads((LOCALES / f"{code}.json").read_text(encoding="utf-8")) for code in LANGUAGES if code != SOURCE}

# A context variable and not a global: the server handles every visitor in a thread of its own
_current: ContextVar[str] = ContextVar("language", default=SOURCE)


def activate(code: str) -> None:
    """Set the language for the current run of the app."""
    _current.set(code)


def language() -> str:
    return _current.get()


def translate(text: str, code: str) -> str:
    """`text` in the given language; untranslated texts stay German."""
    return CATALOGUES.get(code, {}).get(text, text.split("|")[0])


def tr(text: str, **values) -> str:
    """`text` in the current language, with {placeholders} filled in."""
    translated = translate(text, language())
    return translated.format(**values) if values else translated


def tr_all(*texts: str) -> list[str]:
    return [tr(text) for text in texts]


def number(value: float, digits: int = 2) -> str:
    """Number with the decimal and thousands separators of the current language."""
    current = LANGUAGES[language()]
    return f"{value:,.{digits}f}".translate(str.maketrans({",": current.thousands, ".": current.decimal}))


def day(value: date, short: bool = False) -> str:
    """Date, e.g. 13.12.2026 or 13 Dec 2026; `short` has a two-digit year."""
    return value.strftime(tr("%d.%m.%y") if short else tr("%d.%m.%Y"))


def place(position: int) -> str:
    """League position, e.g. "3." or "3rd"."""
    return LANGUAGES[language()].ordinal(position)
