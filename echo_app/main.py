"""Starting Echo: the window, the tray, the login item and the build's self-checks."""

import json, sys, time
from pathlib import Path
from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont, QFontDatabase, QIcon
from PySide6.QtMultimedia import QAudioFormat
from PySide6.QtWidgets import QApplication
from echo_app.ai.cards import answer, deepen, grade, make_cards
from echo_app.ai.engines import ask_local, prime_local
from echo_app.ai.prompts import MULTI, cards_sys
from echo_app.ai.router import route
from echo_app.config import DATA, HERE, cfg
from echo_app.speech import to_16k_mono, transcribe
from echo_app.ui.art import logo
from echo_app.ui.platform import already_running, listen
from echo_app.ui.theme import QSS
from echo_app.ui.window import Win


def load_fonts():
    for f in (HERE / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(f))


def selftest(wav, out):
    """Used by the build: transcribe a WAV file and write the text, so CI proves voice works inside the .exe."""
    import wave

    with wave.open(wav) as w:
        f = QAudioFormat()
        f.setSampleRate(w.getframerate())
        f.setChannelCount(w.getnchannels())
        f.setSampleFormat(QAudioFormat.Int16)
        a = to_16k_mono(w.readframes(w.getnframes()), f)
    Path(out).write_text(transcribe(a), encoding="utf-8")


def cardtest(out):
    """Used by the build: make a card with the built-in AI inside the packaged app, and time it.
    Writes what happened, including any error and the end of the log, so a failure is easy to read."""
    import traceback

    said = "Photosynthesis is how plants turn sunlight, water and carbon dioxide into sugar and oxygen."
    res, errs = {}, []
    t0 = time.time()
    try:
        prime_local()
    except Exception:
        errs.append("prime: " + traceback.format_exc()[-1500:])
    res["load_seconds"] = round(time.time() - t0, 1)
    t1 = time.time()
    try:
        raw = ask_local(said, cards_sys(), MULTI, 900)
        res["raw"] = raw[:1500]
    except Exception:
        errs.append("ask: " + traceback.format_exc()[-1500:])
    res["raw_seconds"] = round(time.time() - t1, 1)
    t2 = time.time()
    cs = make_cards(said)
    res["card_seconds"] = round(time.time() - t2, 1)
    res.update({k: v for k, v in cs[0].items()})
    res["n_cards"] = len(cs)
    t5 = time.time()  # the "go deeper" questions, written after the card
    try:
        res["questions"] = cs[0].get("questions") or deepen(cs[0])
    except Exception:
        errs.append("deepen: " + traceback.format_exc()[-1500:])
    res["questions_seconds"] = round(time.time() - t5, 1)
    t6 = time.time()  # checking a spoken answer said in other words, and a wrong one
    try:
        res["grade_right"] = grade(cs[0], "plants use light to make their own food, sugar, and they give off oxygen")
        res["grade_wrong"] = grade(cs[0], "it is when animals sleep through the winter")
    except Exception:
        errs.append("grade: " + traceback.format_exc()[-1500:])
    res["grade_seconds"] = round(time.time() - t6, 1)
    t7 = time.time()
    mix = make_cards(
        "Summer is hot because the Earth gets much closer to the Sun in summer."
    )  # a mistake to catch, unlike the example's
    res["fix"] = mix[0].get("fix", "")
    res["fix_back"] = mix[0].get("back", "")
    res["fix_seconds"] = round(time.time() - t7, 1)
    res["fix_on_correct"] = cs[0].get("fix", "")  # should stay empty: that note was right
    try:
        res["broker"] = route(
            "Delete my card about black holes", [{"id": "x", "title": "Black holes", "front": "", "source": ""}]
        )["action"]
    except Exception:
        errs.append("router: " + traceback.format_exc()[-1500:])
    t3 = time.time()
    try:
        res["answer"] = answer("What is the capital of France?")
    except Exception:
        errs.append("answer: " + traceback.format_exc()[-1500:])
    res["answer_seconds"] = round(time.time() - t3, 1)
    t4 = time.time()
    two = make_cards("Mitochondria make ATP, the energy cells run on. Separately, the French Revolution began in 1789.")
    res["two_topics"] = [c["title"] for c in two]
    res["two_seconds"] = round(time.time() - t4, 1)
    try:
        res["log"] = (DATA / "echo.log").read_text(encoding="utf-8")[-2000:]
    except OSError:
        res["log"] = ""
    res["errors"] = errs
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def build_app_window(app):
    """Fonts, styles and the icon, then the window, placed where you left it."""
    load_fonts()
    app.setFont(QFont("Inter", 12))
    app.setStyleSheet(QSS)
    app.setWindowIcon(QIcon(logo(256)))
    w = Win()
    w.dock()
    return w


def main():
    for flag, n, fn in (
        ("--selftest", 4, selftest),
        ("--cardtest", 3, cardtest),
    ):  # build checks: never show an error dialog
        if len(sys.argv) == n and sys.argv[1] == flag:
            try:
                fn(*sys.argv[2:])
                sys.exit(0)
            except Exception as e:
                Path(sys.argv[-1]).write_text(f"error: {e!r}", encoding="utf-8")
                sys.exit(1)
    daily = "--daily" in sys.argv
    app = QApplication(sys.argv)
    app.setApplicationName("Echo")
    app.setQuitOnLastWindowClosed(False)
    if already_running("daily" if daily else "show"):
        sys.exit(0)
    w = build_app_window(app)
    listen(w)
    mode = cfg("daily", "off")
    if daily and mode == "notify":  # started at login: just the notification

        def first():
            sent = w.notify_today(force=True)
            if not w.tray:
                QTimer.singleShot(60000 if sent else 0, lambda: None if w.isVisible() else app.quit())

        QTimer.singleShot(3000, first)  # give the desktop a moment to finish logging in
    elif daily and mode == "off":
        sys.exit(0)  # a leftover login item: do nothing
    else:
        w.bring(0 if daily else None)
        if cfg("welcomed") != "1":
            QTimer.singleShot(250, w.welcome)
    sys.exit(app.exec())
