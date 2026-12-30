"""Draw the README screenshots offscreen, over a sample wallpaper, with sample cards.

    python tools/screenshots.py [out_dir]      (default: assets/)

Runs in a throwaway HOME, so your own cards and settings are never touched or shown.
"""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets"
home = tempfile.mkdtemp(prefix="echo-shots-")
os.environ.update(
    HOME=home,
    XDG_CONFIG_HOME=f"{home}/.config",
    XDG_DATA_HOME=f"{home}/.local/share",
    APPDATA=f"{home}/AppData",
    QT_QPA_PLATFORM=os.environ.get("QT_QPA_PLATFORM", "offscreen"),
)
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QRadialGradient  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

SAMPLE = [  # title, topic, question, answer, why
    (
        "Photosynthesis",
        "Biology",
        "How do plants turn light into food?",
        "They use light to make sugar from water and carbon dioxide, giving off oxygen.",
        "Chlorophyll captures the light, and its energy is stored in the sugar's bonds.",
    ),
    (
        "Compound interest",
        "Finance",
        "Why does compound interest grow faster than simple interest?",
        "You also earn interest on the interest you already got.",
        "Each year the interest joins the balance, so next year's interest is worked out on a bigger amount.",
    ),
    (
        "Tides",
        "Earth science",
        "What causes ocean tides?",
        "Mostly the Moon's gravity pulling on Earth's oceans.",
        "The Moon pulls hardest on the water closest to it, so the ocean bulges toward it as Earth turns.",
    ),
    (
        "Mitochondria",
        "Biology",
        "What do mitochondria make for the cell?",
        "ATP, the energy cells run on.",
        "They break down sugar with oxygen and store the energy released in ATP.",
    ),
    (
        "French Revolution",
        "History",
        "When did the French Revolution begin?",
        "In 1789, with the storming of the Bastille.",
        "Debt, hunger and anger at privilege came to a head in Paris that summer.",
    ),
    (
        "Supply and demand",
        "Economics",
        "What happens to price when demand rises and supply stays the same?",
        "The price goes up.",
        "More buyers compete for the same goods, so sellers can ask more.",
    ),
    (
        "Black holes",
        "Physics",
        "Why can't light escape a black hole?",
        "Its gravity is so strong that escape speed is faster than light.",
        "Inside the event horizon, every path leads further in.",
    ),
    (
        "Binary search",
        "Programming",
        "Why is binary search fast on a sorted list?",
        "Each step halves what's left to search.",
        "A million items take only about twenty steps.",
    ),
    (
        "Osmosis",
        "Biology",
        "Which way does water move in osmosis?",
        "Toward the side with more dissolved stuff.",
        "Water moves to even out the concentration on both sides of the membrane.",
    ),
    (
        "Inflation",
        "Economics",
        "What is inflation?",
        "Prices in general rising over time.",
        "When there's more money for the same goods, each unit of money buys less.",
    ),
    (
        "Renaissance",
        "History",
        "Where did the Renaissance begin?",
        "In Italy, in the 14th century.",
        "Rich trading cities like Florence paid for art and the study of ancient texts.",
    ),
    (
        "Recursion",
        "Programming",
        "What must every recursive function have?",
        "A base case that stops it.",
        "Without one, the function calls itself forever and runs out of memory.",
    ),
]


DEEPER = {  # the "go deeper" questions of the cards the pictures open
    "Photosynthesis": [
        {"q": "Where does it happen?", "a": "In the chloroplasts."},
        {"q": "Why do plants need it?", "a": "It's how they make their food."},
        {"q": "Where do you see it?", "a": "Leaves turning toward light."},
    ],
    "Compound interest": [
        {"q": "What makes it grow faster?", "a": "More time, and interest added more often."},
        {"q": "When does it work against you?", "a": "When you're the one who owes, as on a credit card."},
        {"q": "Where do you see it?", "a": "Savings accounts, loans and credit cards."},
    ],
}


def sample_cards():
    today = time.strftime("%Y-%m-%d")
    out = []
    import datetime

    for i, (title, topic, front, back, why) in enumerate(SAMPLE * 3):
        c = {
            "id": f"s{i}",
            "created": time.time() - i * 3600,
            "title": title,
            "topic": topic,
            "front": front,
            "back": back,
            "reasoning": why,
            "questions": DEEPER.get(title, DEEPER["Photosynthesis"]),
        }
        if i % 6:
            later = (datetime.date.today() + datetime.timedelta(days=2 + i % 9)).isoformat()
            c.update(box=6 if topic == "Biology" else 2 + i % 3, due=today if i % 5 == 1 else later, seen=i % 4)
        out.append(c)
    return out


def wallpaper(w, h):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    p = QPainter(img)
    g = QLinearGradient(0, 0, w, h)
    g.setColorAt(0, QColor("#3b3f4a"))
    g.setColorAt(0.5, QColor("#22252c"))
    g.setColorAt(1, QColor("#121317"))
    p.fillRect(img.rect(), g)
    glow = QRadialGradient(QPointF(w * 0.25, h * 0.2), w * 0.6)
    glow.setColorAt(0, QColor(170, 180, 200, 70))
    glow.setColorAt(1, QColor(0, 0, 0, 0))
    p.fillRect(img.rect(), glow)
    p.end()
    return img


def shot(win, name, pad=48):
    pump(0.05)
    pm = win.grab()
    W, H = pm.width() + 2 * pad, pm.height() + 2 * pad
    img = wallpaper(W, H)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    for i in range(6):  # the window's shadow
        p.setBrush(QColor(0, 0, 0, 22))
        p.drawRoundedRect(QRectF(pad - i * 2, pad + 10 - i, pm.width() + i * 4, pm.height() + i * 3), 24, 24)
    p.drawPixmap(pad, pad, pm)
    p.end()
    OUT.mkdir(parents=True, exist_ok=True)
    img.save(str(OUT / f"{name}.png"), "PNG")
    print("wrote", OUT / f"{name}.png")


def pump(sec=0.05):
    app = QApplication.instance()
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.004)
    app.processEvents()


def main():
    from echo_app import config

    config.S.setValue("welcomed", "1")
    config.S.setValue("remind", "0")
    config.CARDS.write_text(json.dumps(sample_cards()), encoding="utf-8")
    app = QApplication.instance() or QApplication([])
    from echo_app.main import build_app_window
    from echo_app.progress import Progress

    pg = Progress()  # a believable history: a 12-day streak with one frozen day
    import datetime

    today = datetime.date.today()
    for k in range(1, 40):
        d = (today - datetime.timedelta(days=k)).isoformat()
        if k in (5, 19, 20, 33):
            continue
        pg.d["days"][d] = {
            "xp": [24, 30, 52, 34, 12, 66, 40][k % 7],
            "reviews": 4,
            "right": 3,
            "new": 1,
            "said": 2,
            "combo": 3,
        }
    pg.d["streak"].update(
        n=12,
        last=(today - datetime.timedelta(days=1)).isoformat(),
        best=18,
        freezes=1,
        frozen=[(today - datetime.timedelta(days=5)).isoformat()],
    )
    pg.d["xp"] = 1460
    pg.d["achievements"] = {
        a: "2026-11-20"
        for a in (
            "first_card",
            "first_review",
            "goal_first",
            "streak_3",
            "streak_7",
            "voice_10",
            "cards_10",
            "early_bird",
            "perfect_day",
        )
    }
    pg.d["costume"] = "scarf"
    pg.d["goal"] = 50
    pg.save()
    w = build_app_window(app)
    w.resize(1160, 620)  # the size the README has always shown
    w.bring(0)
    pump(0.6)
    t = w.pages[0]
    shot(w, "today")
    t.flipw.flip()
    pump(0.7)
    shot(w, "checked")
    t.grade(True)
    pump(0.18)
    shot(w, "celebrate")
    pump(2.5)
    w.go(2)
    pump(1.0)
    shot(w, "decks")
    lib = w.pages[2]
    lib.open_deck("Biology")
    pump(1.0)
    shot(w, "deck-open")
    w.go(1)
    pump(0.4)
    shot(w, "capture")
    w.go(3)
    pump(0.4)
    shot(w, "settings")
    w.show_progress()
    pump(1.2)
    shot(w, "progress")
    w.over.close_()
    pump(0.5)
    from echo_app import srs

    for c in w.cards:
        if srs.is_due(c) and c.get("rated") != srs.today_iso():
            w.rate(c["id"], True)
    pump(3.2)
    w.go(0)
    pump(1.2)
    w.banner.queue.clear()
    pump(3.5)
    shot(w, "session")
    w.welcome()
    pump(4.2)
    shot(w, "welcome")
    w.over.next()
    pump(1.4)
    shot(w, "welcome-setup")
    from echo_app.ui.share import streak_card

    streak_card(w.progress).save(str(OUT / "share-streak.png"), "PNG")
    print("wrote", OUT / "share-streak.png")
    w.quitting = True
    os._exit(0)


if __name__ == "__main__":
    main()
