"""Drive the whole interface offscreen: every page, every overlay, rating cards with the celebrations, flipping,
opening a deck, sharing a streak, Echo Pro in Settings. Catches anything that would crash on a real screen."""

import json
import time

import pytest
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


def cards(n=40):
    today = time.strftime("%Y-%m-%d")
    out = []
    for i in range(n):
        c = {
            "id": f"c{i}",
            "created": 1.7e9 + i,
            "title": f"Card {i}",
            "topic": ["Biology", "History", "Finance"][i % 3],
            "front": f"What is idea {i}? " + "A longer question that needs to wrap over several lines. " * (i % 3),
            "back": "A short answer.",
            "reasoning": "Because.",
            "questions": [{"q": "Why?", "a": "So."}] * 3,
        }
        if i % 2:
            c.update(box=6 if i % 3 == 0 else 2, due=today if i % 4 == 1 else "2999-01-01")
        out.append(c)
    return out


@pytest.fixture(scope="module")
def win():
    from echo_app import config, pro

    pro.CHECKOUT_URL = "https://example.invalid/checkout"  # show the Echo Pro parts too
    config.S.setValue("welcomed", "1")
    config.S.setValue("remind", "0")
    config.CARDS.write_text(json.dumps(cards()), encoding="utf-8")
    app = QApplication.instance() or QApplication([])
    from echo_app.main import build_app_window

    w = build_app_window(app)
    w.bring(0)
    pump(0.2)
    yield w
    pro.CHECKOUT_URL = ""
    w.quitting = True
    w.close()


def pump(sec=0.05):
    app = QApplication.instance()
    end = time.monotonic() + sec
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    app.processEvents()


def test_every_page(win):
    for i in (0, 1, 2, 3, 0):
        win.go(i)
        pump(0.1)
    assert win.pages[3].__class__.__name__ == "Setup"


def test_review_with_celebrations(win):
    win.go(0)
    t = win.pages[0]
    pump(0.1)
    before = win.progress.xp_today()
    for knew in (True, True, True, False, True):
        if not t.c:
            break
        t.flipw.flip()
        pump(0.6)
        assert t.shown
        t.grade(knew)  # what 1 and 2 do
        pump(0.3)
    assert win.progress.xp_today() > before
    assert win.progress.streak >= 1 and win.progress.done_today()
    pump(1.0)  # particles, banners, the card flying off


def test_typed_answer_is_checked(win):
    win.go(0)
    t = win.pages[0]
    t.more()
    pump(0.1)
    if t.c:
        t.ans.setText("a short answer")
        t.check()
        for _ in range(40):
            pump(0.05)
            if t.shown:
                break
        assert t.shown


def test_session_summary(win):
    t = win.pages[0]
    t.extra = False
    from echo_app import srs

    for c in win.cards:  # rate everything due, then the summary shows
        if srs.is_due(c) and c.get("rated") != srs.today_iso():
            win.rate(c["id"], True)
    pump(0.3)
    win.go(0)
    pump(0.2)
    assert t.c is None


def test_library_tiles_and_decks(win):
    win.go(2)
    lib = win.pages[2]
    pump(0.3)
    deck = lib.flat[1]
    QTest.mouseMove(deck, deck.rect().center())
    pump(0.3)
    lib.fly_open(deck)
    pump(1.0)
    assert lib.cat == deck.name and lib.flat
    tile = lib.flat[0]
    QTest.mouseMove(tile, tile.rect().center())
    pump(0.2)
    tile.flip()
    pump(0.6)
    assert tile.back
    lib.pick_cat(lib.EVERY)
    pump(0.3)
    lib.search.setText("Card 1")
    lib.refresh(win.cards)
    pump(0.2)
    lib.search.setText("")
    win.zoom_cards(1)
    pump(0.2)
    win.zoom_cards(0, reset=True)


def test_overlays_and_progress(win):
    for fn in (win.welcome, win.help, win.show_progress):
        fn()
        pump(0.5)
        assert win.over is not None
        win.over.close_()
        pump(0.5)


def test_goal_costume_share(win, tmp_path, monkeypatch):
    win.set_goal(10)
    assert win.progress.goal == 10
    win.progress.d["achievements"]["streak_7"] = "2026-01-01"
    assert win.progress.set_costume("scarf")
    win.costume_changed()
    from echo_app.ui import share

    img = share.streak_card(win.progress)
    assert img.width() == 1080 and img.height() == 1350
    monkeypatch.setattr(share.QStandardPaths, "writableLocation", lambda *_: str(tmp_path))
    path = share.save_and_copy(win.progress)
    assert path.exists() and path.stat().st_size > 10_000


def test_settings_pro_card(win):
    win.go(3)
    pump(0.2)
    s = win.pages[3]
    assert hasattr(s, "pro_box")
    s.goal.setCurrentIndex(2)
    assert win.progress.goal == 50


def test_listening_and_thinking_ghosts(win):
    win.rec_ui(True, 3, lv=0.6)
    pump(0.4)
    win.rec_ui(busy=True)
    pump(0.4)
    win.rec_ui()
    pump(0.2)
    assert win.fr.mode == "idle"


def test_reminder_and_fold(win):
    win.progress.d["streak"].update(n=4, last="2000-01-01")
    win.progress.settle()
    win.daily_tick()
    assert win.remind_streak(force=True)
    win.collapse(True)
    pump(0.1)
    win.collapse(False)
    pump(0.1)
    win.toast("hello", action=("Show", lambda: None))
    pump(0.1)
    assert win.tl.isVisible()


@pytest.mark.parametrize("lang", ["en", "pt", "es"])
def test_the_whole_question_and_answer_fit_the_card(win, lang, monkeypatch):
    """At the size Echo opens with, a card is about 476 x 179: long questions and answers must not be cut off."""
    from echo_app import i18n
    from echo_app.ui.today import Flip

    monkeypatch.setitem(i18n._UI, "lang", lang)
    monkeypatch.setattr("echo_app.ui.fx.motion", lambda: False)
    for words in (3, 9, 16, 24):
        f = Flip({"front": "question " * words, "back": "answers " * words})
        f.resize(476, 179)
        f.show()
        pump(0.03)
        for _side in ("question", "answer"):
            assert f.t.heightForWidth(f.t.width()) <= f.t.height(), (lang, words, _side)
            f.flip()
            pump(0.03)
        f.deleteLater()


def test_progress_shows_all_of_this_week_at_the_opening_size(win):
    """The right column can't scroll sideways, so anything wider than it (today's bar, the last medals) is lost."""
    from echo_app.ui.widgets import Col

    win.resize(1160, 620)
    win.show_progress()
    pump(0.3)
    col = win.over.findChild(Col)
    assert col.widget().width() <= col.viewport().width()
    win.over.close_()
    pump(0.6)


def test_the_greeting_leaves_when_the_title_needs_its_place(win):
    win.resize(1160, 620)
    win.welcome()
    pump(0.2)
    hello = win.over
    assert hello.greeting(1.0)[1] == 1
    hello.next()
    pump(1.0)
    mid, solid = hello.greeting(1.0)
    assert solid == 0 or mid + hello.word_size() * 0.5 <= hello.step2.y()
    hello.done()
    pump(0.6)
