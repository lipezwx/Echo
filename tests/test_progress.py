import datetime

import pytest

from echo_app.progress import FREEZE_MAX, Progress


class Clock:
    """A clock the test moves by hand."""

    def __init__(self, y=2026, m=12, d=1, h=10):
        self.now = datetime.datetime(y, m, d, h)

    def __call__(self):
        return self.now

    def days(self, n):
        self.now += datetime.timedelta(days=n)


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def prog(tmp_path, clock):
    return Progress(tmp_path / "progress.json", clock=clock)


def test_streak_grows_once_a_day(prog, clock):
    g = prog.review(True)
    assert g.extended and g.streak == 1
    assert not prog.review(True).extended  # a second card the same day doesn't add a day
    clock.days(1)
    assert prog.review(False).streak == 2  # "not yet" still counts: you showed up


def test_missed_day_uses_a_freeze(prog, clock):
    prog.review(True)
    assert prog.freezes == 1
    clock.days(2)  # skipped one day
    prog.settle()
    assert prog.streak == 1 and prog.freezes == 0
    assert prog.review(True).streak == 2
    assert "2026-12-02" in prog.d["streak"]["frozen"]


def test_streak_ends_without_freezes(prog, clock):
    prog.review(True)
    clock.days(3)  # two days missed, one freeze
    prog.settle()
    assert prog.streak == 0 and prog.d["streak"]["lost"] == 1
    assert prog.review(True).streak == 1


def test_freeze_earned_every_week_up_to_the_cap(prog, clock):
    earned = 0
    for _ in range(28):
        earned += prog.review(True).freeze_earned
        clock.days(1)
    assert prog.freezes == FREEZE_MAX and earned == FREEZE_MAX - 1


def test_repair_brings_back_a_lost_streak(prog, clock):
    for _ in range(5):
        prog.review(True)
        clock.days(1)
    clock.days(2)  # gone for three days: more than one freeze covers
    prog.settle()
    assert prog.streak == 0 and prog.can_repair()
    prog.review(True)  # back today
    assert prog.repair()
    assert prog.streak == 6 and prog.best == 6
    clock.days(1)
    assert prog.review(True).streak == 7


def test_repair_window_closes(prog, clock):
    prog.review(True)
    clock.days(4)
    prog.settle()
    clock.days(3)
    assert not prog.can_repair() and not prog.repair()


def test_xp_goal_and_combo(prog):
    prog.set_goal(30)
    gains = [prog.review(True, said=True) for _ in range(3)]
    assert [g.xp for g in gains] == [12, 12, 14]  # 10 + 2 for saying it, + combo bonus from the third in a row
    assert gains[2].goal_reached and not gains[1].goal_reached
    assert prog.review(False).combo == 0


def test_new_cards_xp_is_capped(prog):
    assert prog.cards_made(3).xp == 15
    assert prog.cards_made(10).xp == 10  # 25 a day at most


def test_achievements_unlock_once(prog, clock):
    g = prog.review(True, ctx={"cards": 12})
    assert {"first_review", "first_card", "cards_10"} <= set(g.unlocked)
    assert "first_review" not in prog.review(True, ctx={"cards": 12}).unlocked


def test_night_owl(tmp_path):
    p = Progress(tmp_path / "p.json", clock=Clock(h=23))
    assert "night_owl" in p.review(True).unlocked


def test_costumes_follow_achievements_or_pro(prog, clock):
    assert prog.costume_ok("none") and not prog.costume_ok("scarf")
    assert prog.costume_ok("scarf", pro=True)
    for _ in range(7):
        prog.review(True)
        clock.days(1)
    assert prog.costume_ok("scarf") and prog.set_costume("scarf")
    assert not prog.set_costume("crown") and prog.costume == "scarf"


def test_levels(prog):
    prog.d["xp"] = 0
    assert prog.level() == (1, 0, 100)
    prog.d["xp"] = 230
    assert prog.level() == (3, 5, 150)


def test_saved_and_loaded(tmp_path, clock):
    p = Progress(tmp_path / "p.json", clock=clock)
    p.review(True)
    q = Progress(tmp_path / "p.json", clock=clock)
    assert q.streak == 1 and q.xp_today() == 10


def test_broken_file_starts_fresh(tmp_path, clock):
    (tmp_path / "p.json").write_text("{nope")
    assert Progress(tmp_path / "p.json", clock=clock).streak == 0


def test_calendar_and_week(prog, clock):
    prog.review(True)
    cal = prog.calendar(weeks=4)
    assert len(cal) == 28 and cal[0][0].weekday() == 0
    assert any(s == "done" for _, _, s in cal)
    assert prog.week()[-1][1] == 10
