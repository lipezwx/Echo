"""Reading and saving your cards.

Saving is quick for the interface: a change marks the cards as changed, and a moment later one write saves them all,
however many changes came in between (rating a card, counting the review and updating your streak is one write, not
three). The JSON is written off the UI thread, to a temporary file that then replaces cards.json, so a crash or a
full disk never leaves half a file behind. Before the first save of each day the previous file is copied to
cards.backup.json, and a damaged cards.json falls back to that copy.
"""

import datetime
import itertools
import json
import os
import shutil
import threading

from echo_app.config import CARDS, log

BACKUP = CARDS.with_name("cards.backup.json")
DELAY_MS = 400  # changes within this long become one write

_lock = threading.Lock()  # one writer at a time, newest snapshot wins
_seq = itertools.count(1)
_state = {"pending": None, "timer": None, "backup_day": None, "written": 0}


def load_cards():
    for path in (CARDS, BACKUP):
        try:
            cards = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        except (OSError, ValueError) as e:
            log(f"couldn't read {path.name}: {e}")
            continue
        if isinstance(cards, list):
            return [c for c in cards if isinstance(c, dict) and c.get("id")]
    return []


def _rotate_backup():
    today = datetime.date.today()
    if _state["backup_day"] == today:
        return
    _state["backup_day"] = today
    try:
        if CARDS.exists() and (not BACKUP.exists() or datetime.date.fromtimestamp(BACKUP.stat().st_mtime) < today):
            shutil.copyfile(CARDS, BACKUP)
    except OSError as e:
        log(f"couldn't keep a backup of the cards: {e}")


def _write(seq, snapshot):
    """Write one snapshot of the cards. Runs on a worker thread, or right away when there's no event loop."""
    data = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"))
    with _lock:
        if seq < _state["written"]:  # a newer snapshot is already on disk
            return
        tmp = CARDS.with_suffix(".tmp")
        try:
            _rotate_backup()
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, CARDS)
            _state["written"] = seq
        except OSError as e:
            log(f"couldn't save the cards: {e}")


def _take():
    """The pending cards as a numbered copy that's safe to serialise while the interface keeps changing them."""
    cards, _state["pending"] = _state["pending"], None
    return None if cards is None else (next(_seq), [dict(c) for c in cards])


def flush():
    """Write any pending change now and wait for it (on quit, and in tests)."""
    if _state["timer"] is not None:
        _state["timer"].stop()
    job = _take()
    if job:
        _write(*job)


def _flush_soon():
    job = _take()
    if job:
        threading.Thread(target=_write, args=job, name="echo-save").start()


def save_cards(cards, now=False):
    """Save the cards: shortly and off the UI thread inside the app; right away with now=True or with no event loop."""
    from PySide6.QtCore import QCoreApplication, QTimer

    _state["pending"] = cards
    app = QCoreApplication.instance()
    if now or app is None:
        flush()
        return
    t = _state["timer"]
    if t is None:
        t = _state["timer"] = QTimer()
        t.setSingleShot(True)
        t.setInterval(DELAY_MS)
        t.timeout.connect(_flush_soon)
        app.aboutToQuit.connect(flush)
    if not t.isActive():
        t.start()
