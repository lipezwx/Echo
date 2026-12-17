"""Your daily habit: a streak, a daily goal, XP, combos, levels and achievements.

The loop that keeps people coming back to Duolingo, for the things you choose to learn:

- **Streak.** Review one card a day and your streak grows. Miss a day and a streak freeze (you earn one every 7 days,
  and can hold 2, or 5 with Echo Pro) covers it automatically. Without one the streak starts again.
- **Daily goal.** XP to earn each day: Casual 10, Regular 30, Serious 50 or Intense 100. A card you knew is 10 XP,
  one you didn't yet is 6 (trying counts), saying or typing the answer first adds 2, and a run of right answers
  adds a combo bonus. New cards are 5 XP each, up to 25 a day.
- **Levels and achievements**, for the long run.

Kept in progress.json next to your cards, apart from them, so the card format is unchanged. The clock is injectable,
so every rule here is tested without waiting for midnight.
"""

import datetime
import json
import os
from dataclasses import dataclass, field

from echo_app.config import PROGRESS, log

GOALS = [("Casual", 10), ("Regular", 30), ("Serious", 50), ("Intense", 100)]
DEFAULT_GOAL = 30
XP_KNEW, XP_NOT_YET, XP_SAID, XP_NEW_CARD, NEW_CARD_CAP = 10, 6, 2, 5, 25
FREEZE_EVERY, FREEZE_MAX, FREEZE_MAX_PRO = 7, 2, 5
REPAIR_DAYS = 3  # a lost streak can be repaired (Echo Pro) for this many days

# id, title, how to get it. Titles and lines are translated where they're shown.
ACHIEVEMENTS = [
    ("first_card", "First echo", "Make your first card"),
    ("first_review", "Warm-up", "Review your first card"),
    ("goal_first", "Goal!", "Reach your daily goal"),
    ("streak_3", "On a roll", "A 3-day streak"),
    ("streak_7", "One week", "A 7-day streak"),
    ("streak_30", "One month", "A 30-day streak"),
    ("streak_100", "Hundred days", "A 100-day streak"),
    ("streak_365", "One year", "A 365-day streak"),
    ("combo_10", "In the zone", "10 right answers in a row"),
    ("perfect_day", "Flawless", "5 or more reviews in a day, all right"),
    ("voice_10", "Out loud", "Say 10 answers out loud"),
    ("cards_10", "Collector", "10 cards"),
    ("cards_50", "Library", "50 cards"),
    ("cards_200", "Archive", "200 cards"),
    ("mastered", "Mastered", "Master a deck"),
    ("early_bird", "Early bird", "Review a card before 7 am"),
    ("night_owl", "Night owl", "Review a card after 11 pm"),
    ("notes", "Bookworm", "Make cards from your notes or a PDF"),
]
ACHIEVEMENT_IDS = [a[0] for a in ACHIEVEMENTS]

# The ghost's outfits, and the achievement that unlocks each one (Echo Pro unlocks them all)
COSTUMES = [
    ("none", "Just the ghost", None),
    ("party", "Party hat", "goal_first"),
    ("scarf", "Scarf", "streak_7"),
    ("headphones", "Headphones", "voice_10"),
    ("cap", "Graduation cap", "cards_50"),
    ("wizard", "Wizard hat", "streak_30"),
    ("crown", "Crown", "streak_100"),
]


def _iso(d):
    return d.isoformat()


def _day(iso):
    return datetime.date.fromisoformat(iso)


@dataclass
class Gain:
    """What one action earned, so the interface can celebrate exactly that."""

    xp: int = 0
    combo: int = 0
    streak: int = 0
    extended: bool = False  # this was today's first review: the streak grew
    goal_reached: bool = False  # this action crossed today's goal
    freeze_earned: bool = False
    level_up: int = 0  # the new level, or 0
    unlocked: list = field(default_factory=list)  # achievement ids


class Progress:
    def __init__(self, path=PROGRESS, clock=None):
        self.path = path
        self.clock = clock or datetime.datetime.now  # returns a datetime; tests pass their own
        self.d = self._load()
        self.settle()

    # ---------- storage ----------
    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(d, dict):
                raise ValueError("not an object")
        except FileNotFoundError:
            d = {}
        except (OSError, ValueError) as e:
            log(f"progress.json unreadable, starting fresh: {e}")
            d = {}
        d.setdefault("goal", DEFAULT_GOAL)
        d.setdefault("xp", 0)
        d.setdefault("days", {})
        d.setdefault("streak", {})
        for k, v in (
            ("n", 0),
            ("last", ""),
            ("best", 0),
            ("freezes", 1),
            ("frozen", []),
            ("lost", 0),
            ("lost_on", ""),
            ("lost_last", ""),
        ):
            d["streak"].setdefault(k, v)
        d.setdefault("counts", {})
        d.setdefault("achievements", {})
        d.setdefault("costume", "none")
        d.setdefault("combo", 0)
        return d

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            log(f"couldn't save progress: {e}")

    # ---------- days ----------
    def today(self):
        return self.clock().date()

    def day(self, iso=None):
        """One day's numbers: xp, reviews, right, new (cards made), said (answers said or typed), best combo."""
        iso = iso or _iso(self.today())
        return self.d["days"].get(iso, {"xp": 0, "reviews": 0, "right": 0, "new": 0, "said": 0, "combo": 0})

    def _today_rec(self):
        iso = _iso(self.today())
        if iso not in self.d["days"]:
            self.d["days"][iso] = {"xp": 0, "reviews": 0, "right": 0, "new": 0, "said": 0, "combo": 0}
            self.d["combo"] = 0  # a new day, a new combo
        return self.d["days"][iso]

    @property
    def goal(self):
        return int(self.d.get("goal") or DEFAULT_GOAL)

    def set_goal(self, xp):
        self.d["goal"] = int(xp)
        self.save()

    def xp_today(self):
        return self.day()["xp"]

    def goal_done(self):
        return self.xp_today() >= self.goal

    # ---------- streak ----------
    @property
    def streak(self):
        return self.d["streak"]["n"]

    @property
    def best(self):
        return self.d["streak"]["best"]

    @property
    def freezes(self):
        return self.d["streak"]["freezes"]

    def done_today(self):
        """Today already counts for the streak (at least one card reviewed)."""
        return self.d["streak"]["last"] == _iso(self.today())

    def at_risk(self):
        """A streak that ends tonight unless you review a card."""
        return self.streak > 0 and not self.done_today()

    def settle(self):
        """Bring the streak up to today: missed days are covered by freezes if there are enough, otherwise it ends."""
        st, today = self.d["streak"], self.today()
        if not st["last"] or st["n"] == 0:
            return
        last = _day(st["last"])
        missed = [last + datetime.timedelta(days=k) for k in range(1, (today - last).days)]
        if not missed:
            return
        if len(missed) <= st["freezes"]:
            st["freezes"] -= len(missed)
            st["frozen"] = sorted(set(st["frozen"]) | {_iso(d) for d in missed})[-120:]
            st["last"] = _iso(today - datetime.timedelta(days=1))  # yesterday counts, so today continues the streak
        else:
            st["lost"], st["lost_on"], st["lost_last"], st["n"] = st["n"], _iso(today), st["last"], 0
        self.save()

    def can_repair(self):
        st = self.d["streak"]
        return bool(st["lost"] and st["lost_on"]) and (self.today() - _day(st["lost_on"])).days < REPAIR_DAYS

    def repair(self):
        """Echo Pro: bring back a streak lost in the last few days. The days you missed count as frozen,
        and any days since then join it."""
        if not self.can_repair():
            return False
        st, today, cur = self.d["streak"], self.today(), self.d["streak"]["n"]
        lost_last = _day(st["lost_last"])
        first = _day(st["last"]) - datetime.timedelta(days=cur - 1) if cur else today
        gap = [lost_last + datetime.timedelta(days=k) for k in range(1, (first - lost_last).days)]
        st["frozen"] = sorted(set(st["frozen"]) | {_iso(d) for d in gap})[-120:]
        st["n"] = st["lost"] + cur
        if not cur:
            st["last"] = _iso(today - datetime.timedelta(days=1))  # today's first review continues it
        st["best"] = max(st["best"], st["n"])
        st["lost"], st["lost_on"], st["lost_last"] = 0, "", ""
        self.save()
        return True

    def _extend(self, gain, pro):
        st, today = self.d["streak"], self.today()
        if st["last"] == _iso(today):
            return
        yesterday = _iso(today - datetime.timedelta(days=1))
        st["n"] = st["n"] + 1 if st["last"] == yesterday else 1
        st["last"] = _iso(today)
        st["best"] = max(st["best"], st["n"])
        if st["n"] % FREEZE_EVERY == 0 and st["freezes"] < (FREEZE_MAX_PRO if pro else FREEZE_MAX):
            st["freezes"] += 1
            gain.freeze_earned = True
        gain.extended = True

    # ---------- XP ----------
    def level(self):
        """(level, xp into this level, xp this level needs)."""
        xp, lv, need = self.d["xp"], 1, 100
        while xp >= need:
            xp -= need
            lv += 1
            need = 100 + 25 * (lv - 1)
        return lv, xp, need

    def _add_xp(self, rec, xp, gain):
        before_goal, before_level = rec["xp"] >= self.goal, self.level()[0]
        rec["xp"] += xp
        self.d["xp"] += xp
        gain.xp += xp
        if not before_goal and rec["xp"] >= self.goal:
            gain.goal_reached = True
            self.d["counts"]["goals"] = self.d["counts"].get("goals", 0) + 1
        lv = self.level()[0]
        if lv > before_level:
            gain.level_up = lv

    # ---------- what you did ----------
    def review(self, knew, said=False, pro=False, ctx=None):
        """You rated a card. said: you said or typed the answer before flipping. ctx: see check()."""
        self.settle()
        rec, gain = self._today_rec(), Gain()
        self.d["combo"] = self.d["combo"] + 1 if knew else 0
        combo = gain.combo = self.d["combo"]
        xp = (
            (XP_KNEW if knew else XP_NOT_YET)
            + (XP_SAID if said else 0)
            + (min(10, 2 * (combo - 2)) if combo >= 3 else 0)
        )
        rec["reviews"] += 1
        rec["right"] += bool(knew)
        rec["said"] += bool(said)
        rec["combo"] = max(rec["combo"], combo)
        c = self.d["counts"]
        c["reviews"] = c.get("reviews", 0) + 1
        c["said"] = c.get("said", 0) + bool(said)
        c["combo_best"] = max(c.get("combo_best", 0), combo)
        self._extend(gain, pro)
        self._add_xp(rec, xp, gain)
        gain.streak = self.streak
        gain.unlocked = self.check(ctx)
        self.save()
        return gain

    def cards_made(self, n, notes=False, ctx=None):
        """You made n new cards (from notes or a PDF with notes=True)."""
        rec, gain = self._today_rec(), Gain()
        room = max(0, NEW_CARD_CAP - rec["new"] * XP_NEW_CARD)
        rec["new"] += n
        if notes:
            self.d["counts"]["notes"] = self.d["counts"].get("notes", 0) + 1
        self._add_xp(rec, min(room, n * XP_NEW_CARD), gain)
        gain.streak = self.streak
        gain.unlocked = self.check(ctx)
        self.save()
        return gain

    # ---------- achievements ----------
    def check(self, ctx=None):
        """Unlock what's been earned. ctx: {"cards": how many cards, "mastered": how many decks are mastered}.
        Returns the ids unlocked just now."""
        ctx = ctx or {}
        c, st, rec, hour = self.d["counts"], self.d["streak"], self.day(), self.clock().hour
        got = {
            "first_card": ctx.get("cards", 0) >= 1,
            "first_review": c.get("reviews", 0) >= 1,
            "goal_first": c.get("goals", 0) >= 1,
            "streak_3": st["best"] >= 3,
            "streak_7": st["best"] >= 7,
            "streak_30": st["best"] >= 30,
            "streak_100": st["best"] >= 100,
            "streak_365": st["best"] >= 365,
            "combo_10": c.get("combo_best", 0) >= 10,
            "perfect_day": rec["reviews"] >= 5 and rec["right"] == rec["reviews"],
            "voice_10": c.get("said", 0) >= 10,
            "cards_10": ctx.get("cards", 0) >= 10,
            "cards_50": ctx.get("cards", 0) >= 50,
            "cards_200": ctx.get("cards", 0) >= 200,
            "mastered": ctx.get("mastered", 0) >= 1,
            "early_bird": rec["reviews"] > 0 and hour < 7,
            "night_owl": rec["reviews"] > 0 and hour >= 23,
            "notes": c.get("notes", 0) >= 1,
        }
        new = [a for a in ACHIEVEMENT_IDS if got.get(a) and a not in self.d["achievements"]]
        for a in new:
            self.d["achievements"][a] = _iso(self.today())
        return new

    def unlocked(self, aid):
        return aid in self.d["achievements"]

    # ---------- the ghost's outfit ----------
    def costume_ok(self, cid, pro=False):
        rule = next((r for c, _, r in COSTUMES if c == cid), "missing")
        return rule is None or pro or (rule != "missing" and self.unlocked(rule))

    @property
    def costume(self):
        return self.d.get("costume", "none")

    def set_costume(self, cid, pro=False):
        if self.costume_ok(cid, pro):
            self.d["costume"] = cid
            self.save()
            return True
        return False

    # ---------- for the charts ----------
    def week(self):
        """The last 7 days, oldest first: [(date, xp)]."""
        t = self.today()
        return [
            (t - datetime.timedelta(days=k), self.day(_iso(t - datetime.timedelta(days=k)))["xp"])
            for k in range(6, -1, -1)
        ]

    def calendar(self, weeks=16):
        """Whole weeks ending this week, Monday first: [(date, xp, state)] with state "done", "frozen", "future" or ""."""
        t = self.today()
        start = t - datetime.timedelta(days=t.weekday() + 7 * (weeks - 1))
        frozen, out = set(self.d["streak"]["frozen"]), []
        for k in range(weeks * 7):
            d = start + datetime.timedelta(days=k)
            rec = self.d["days"].get(_iso(d))
            state = "future" if d > t else "done" if rec and rec["reviews"] else "frozen" if _iso(d) in frozen else ""
            out.append((d, rec["xp"] if rec else 0, state))
        return out
