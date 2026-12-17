"""Where Echo keeps its files and settings, and the log."""

import datetime
import os
import sys
from pathlib import Path

from PySide6.QtCore import QSettings

ROOT = Path(__file__).resolve().parent.parent  # the repository: echo.py, fonts/, models/ when run from source
HERE = Path(getattr(sys, "_MEIPASS", ROOT))  # bundled files live here in the packaged app

DATA = (
    (Path(os.environ["APPDATA"]) / "Echo")
    if os.name == "nt" and "APPDATA" in os.environ
    else Path.home() / ".local/share/echo"
)
DATA.mkdir(parents=True, exist_ok=True)
CARDS = DATA / "cards.json"
PROGRESS = DATA / "progress.json"

_UNSET = object()


class Settings:
    """QSettings with a read cache.

    The interface reads a few settings on every animation frame (is motion on? which language?), and a QSettings
    read goes through the platform's settings store each time. Reads here are a dict lookup after the first one.
    A write goes straight to QSettings and drops the cached value, so the next read sees exactly what QSettings
    stored (types included), as before.
    """

    def __init__(self, org="echo", app="echo"):
        self._q = QSettings(org, app)
        self._cache = {}

    def value(self, key, default=None):
        v = self._cache.get(key, _UNSET)
        if v is _UNSET:
            v = self._cache[key] = self._q.value(key)
        return default if v is None else v

    def setValue(self, key, value):  # noqa: N802 - the same name as QSettings, so callers read naturally
        self._q.setValue(key, value)
        self._cache.pop(key, None)

    def remove(self, key):
        self._q.remove(key)
        self._cache.pop(key, None)

    def sync(self):
        self._q.sync()


S = SETTINGS = Settings()


def cfg(k, d=""):
    return S.value(k, d) or d


def log(msg):
    """Note problems in echo.log; the packaged app has no console to print to."""
    try:
        with open(DATA / "echo.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    except OSError:
        pass


def motion():
    """Card flips, slides, particles and drifting ghosts. Off in Settings for a calmer Echo."""
    return cfg("motion", "1") != "0"
