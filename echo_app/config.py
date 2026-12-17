"""Where Echo keeps its files and settings, and the log."""

import datetime, os, sys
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
S = QSettings("echo", "echo")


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
    return cfg("motion", "1") != "0"
