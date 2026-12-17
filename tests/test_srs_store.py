import datetime
import json

from echo_app import srs, store
from echo_app.config import S


def card(i, **kw):
    return {"id": f"c{i}", "title": f"T{i}", "front": "Q?", "back": "A.", "created": i, **kw}


def test_rate_doubles_and_resets():
    c = card(1)
    assert srs.rate(c, True) == 2 and c["box"] == 1
    assert srs.rate(c, True) == 4
    assert srs.rate(c, False) == 1 and c["box"] == 0


def test_exam_caps_the_wait():
    S.setValue("mode", "university")
    exam = (datetime.date.today() + datetime.timedelta(days=5)).isoformat()
    srs.set_exam("Calculus I", exam)
    c = card(2, cat="Calculus I", box=5)
    assert srs.rate(c, True) == 4  # 64 days, but the exam is in 5: back the day before
    assert srs.exam_in("Calculus I") == 5
    srs.set_exam("Calculus I")
    assert srs.exam_in("Calculus I") is None
    S.setValue("mode", "personal")


def test_deck_info_matches_per_deck_math():
    today = srs.today_iso()
    cards = [
        card(1, topic="Bio", box=6, due="2999-01-01"),
        card(2, topic="Bio"),
        card(3, topic="Art", due=today),
        card(4, cat="Mine", box=3, due=today, rated=today),
    ]
    info = srs.deck_info(cards)
    assert info["Bio"] == (2, 1, 0.5)
    assert info["Art"][:2] == (1, 1) and info["Mine"][:2] == (1, 0)
    assert [g for g, _ in srs.groups(cards)][0] == "Bio"


def test_due_order_and_daily_card():
    today = srs.today_iso()
    cards = [card(1, box=1, due="2000-01-01"), card(2), card(3, box=2, due="2999-01-01")]
    assert [c["id"] for c in srs.due_cards(cards)] == ["c1", "c2"]
    assert srs.daily_card(cards)["id"] == "c1"
    cards[0]["rated"] = today
    assert srs.daily_card(cards)["id"] == "c2"


def test_store_round_trip_and_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "CARDS", tmp_path / "cards.json")
    monkeypatch.setattr(store, "BACKUP", tmp_path / "cards.backup.json")
    store._state["backup_day"] = None
    (tmp_path / "cards.json").write_text(json.dumps([card(1)]))  # yesterday's cards
    store.save_cards([card(1), card(2)], now=True)  # today's first save keeps yesterday's file as the backup
    store.save_cards([card(1), card(2)], now=True)
    assert [c["id"] for c in store.load_cards()] == ["c1", "c2"]
    assert json.loads((tmp_path / "cards.backup.json").read_text())[0]["id"] == "c1"
    (tmp_path / "cards.json").write_text("{broken")
    assert [c["id"] for c in store.load_cards()] == ["c1"]  # falls back to the backup


def test_store_skips_stale_snapshots(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "CARDS", tmp_path / "cards.json")
    store._write(10**9, [card(9)])
    store._write(10**9 - 1, [card(1)])  # an older snapshot finishing late must not win
    assert store.load_cards()[0]["id"] == "c9"
