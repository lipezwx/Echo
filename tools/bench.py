"""Time Echo's desktop app offscreen: startup, the My cards views, search, rating a card, and how much CPU the
animations use while nothing happens.

    python tools/bench.py . new 600                  this checkout
    python tools/bench.py ../echo-2.4.1 orig 600     a checkout from before the echo_app package (echo.py only)

Prints one line of JSON. Runs in a throwaway HOME, so your own settings and cards are never touched.
"""

import json
import os
import random
import sys
import tempfile
import time

APP, MODE = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 600
home = tempfile.mkdtemp(prefix="echo-bench-")
os.environ.update(
    HOME=home, XDG_CONFIG_HOME=f"{home}/.config", XDG_DATA_HOME=f"{home}/.local/share", QT_QPA_PLATFORM="offscreen"
)
sys.path.insert(0, APP)
os.chdir(APP)

TOPICS = [
    "Biology",
    "Finance",
    "History",
    "Chemistry",
    "Physics",
    "Programming",
    "Calculus I",
    "Economics",
    "Geography",
    "Music",
    "Psychology",
    "Literature",
]


def fake_cards(n, seed=1):
    rnd = random.Random(seed)
    today = time.strftime("%Y-%m-%d")
    out = []
    for i in range(n):
        c = {
            "id": f"c{i:05d}",
            "created": 1.7e9 + i,
            "title": f"Topic {i} {rnd.choice(TOPICS)}",
            "topic": rnd.choice(TOPICS),
            "front": f"What is the key idea number {i} about {rnd.choice(TOPICS).lower()}?",
            "back": "A short answer sentence that fits on a flashcard and is easy to remember.",
            "reasoning": "Because the reasons are short and clear.",
            "source": "note " * 20,
            "questions": [{"q": "Why?", "a": "Because."}] * 3,
        }
        if rnd.random() < 0.7:
            c.update(box=rnd.randint(0, 6), due=today if rnd.random() < 0.3 else "2099-01-01", seen=rnd.randint(0, 9))
        out.append(c)
    return out


t0 = time.perf_counter()
if MODE == "orig":
    import echo as E
    from PySide6.QtWidgets import QApplication
    from PySide6.QtGui import QFont, QIcon

    DATA, S = E.DATA, E.S
else:
    from echo_app import config as E_cfg
    from PySide6.QtWidgets import QApplication

    DATA, S = E_cfg.DATA, getattr(E_cfg, "SETTINGS", None) or E_cfg.S
import_s = time.perf_counter() - t0

S.setValue("welcomed", "1")
S.setValue("remind", "0")
(DATA / "cards.json").write_text(json.dumps(fake_cards(N)), encoding="utf-8")

app = QApplication.instance() or QApplication(sys.argv)


def pump(sec=0.0):
    end = time.perf_counter() + sec
    app.processEvents()
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.002)
    app.processEvents()


t0 = time.perf_counter()
if MODE == "orig":
    E.load_fonts()
    app.setFont(QFont("Inter", 12))
    app.setStyleSheet(E.QSS)
    app.setWindowIcon(QIcon(E.logo(256)))
    w = E.Win()
    w.dock()
    w.bring(0)
else:
    from echo_app.main import build_app_window

    w = build_app_window(app)
    w.bring(0)
pump()
startup_s = time.perf_counter() - t0


def timed(fn, settle=0.0):
    t = time.perf_counter()
    fn()
    pump()
    d = time.perf_counter() - t
    if settle:
        pump(settle)
    return d


lib = w.pages[2]
deck_s = timed(lambda: w.go(2), settle=0.6)
all_s = timed(lambda: lib.pick_cat(lib.EVERY), settle=0.6)
search_s = timed(lambda: (lib.search.setText("biology"), lib.refresh(w.cards)), settle=0.3)
lib.search.setText("")
pump(0.3)

# idle CPU with the deck view on screen (animations running)
w.go(2)
pump(0.8)
w.activateWindow()
pump(0.2)
c0 = time.process_time()
pump(3.0)
idle_decks = (time.process_time() - c0) / 3.0
# idle CPU on Today
w.go(0)
pump(0.8)
c0 = time.process_time()
pump(3.0)
idle_today = (time.process_time() - c0) / 3.0

# rating cards (schedules, saves, refreshes Today)
ids = [c["id"] for c in w.cards[:30]]
t = time.perf_counter()
for i in ids:
    w.rate(i, True)
    app.processEvents()
rate_ms = (time.perf_counter() - t) / len(ids) * 1000

if MODE == "orig":
    t = time.perf_counter()
    for _ in range(20):
        E.deck_info(w.cards)
        E.groups(w.cards)
    stats_ms = (time.perf_counter() - t) / 20 * 1000
else:
    from echo_app import srs

    t = time.perf_counter()
    for _ in range(20):
        srs.deck_info(w.cards)
        srs.groups(w.cards)
    stats_ms = (time.perf_counter() - t) / 20 * 1000

res = dict(
    mode=MODE,
    cards=N,
    import_s=round(import_s, 3),
    startup_s=round(startup_s, 3),
    deck_view_s=round(deck_s, 3),
    all_cards_view_s=round(all_s, 3),
    search_s=round(search_s, 3),
    idle_cpu_decks=round(idle_decks, 3),
    idle_cpu_today=round(idle_today, 3),
    rate_ms=round(rate_ms, 1),
    deck_stats_ms=round(stats_ms, 2),
)
print(json.dumps(res))
if hasattr(w, "quit_all"):
    w.quitting = True
os._exit(0)
