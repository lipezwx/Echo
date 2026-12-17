"""The words in your language, and dates written your language's way."""

from PySide6.QtCore import QDate
from echo_app.translations import TABLES
from echo_app.config import cfg

_UI = {"lang": None}


def ui_lang():
    if _UI["lang"] is None:
        _UI["lang"] = cfg("ui", "en")
    return _UI["lang"]


def tr(s, **kw):
    """The words in your language (English if there's no translation), with {names} filled in."""
    s = TABLES.get(ui_lang(), {}).get(s, s)
    return s.format(**kw) if kw else s


def day_text(d, weekday=False, year=False):
    """A date written the way your language writes it: Tuesday, December 8 / terça-feira, 8 de dezembro."""
    from PySide6.QtCore import QLocale

    loc = QLocale({"pt": "pt_BR", "es": "es_ES"}.get(ui_lang(), "en_US"))
    q = QDate(d.year, d.month, d.day)
    if ui_lang() == "en":
        f = ("dddd, " if weekday else "") + ("MMMM d, yyyy" if year else "MMMM d" if weekday else "MMM d")
    else:
        f = ("dddd, " if weekday else "") + ("d 'de' MMMM 'de' yyyy" if year else "d 'de' MMMM" if weekday else "d MMM")
    return loc.toString(q, f)


def count(n):
    return tr("{n} card" if n == 1 else "{n} cards", n=n)
