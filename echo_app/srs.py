"""Remembering: when each card comes back, decks, exams and today's card."""

import datetime, json, time
from echo_app.config import S, cfg
from echo_app.i18n import tr


# ---------- remembering: every card you know comes back twice as late, a card you don't comes back tomorrow ----------
def today_iso():
    return datetime.date.today().isoformat()


def is_due(c, today=None):
    return str(c.get("due", "")) <= (today or today_iso())  # a card with no date yet is due now


def due_cards(cards):
    """Cards to review today, the ones you're closest to forgetting first; brand-new cards after them."""
    t = today_iso()
    return sorted(
        (c for c in cards if is_due(c, t) and c.get("rated") != t),
        key=lambda c: ("box" not in c, str(c.get("due", "")), c.get("last", 0), -c.get("created", 0)),
    )


def back_in(c):
    """How many days until a card comes back: 0 today, 1 tomorrow. None for a card you haven't rated yet."""
    if "box" not in c:
        return None
    try:
        return max(0, (datetime.date.fromisoformat(str(c.get("due"))) - datetime.date.today()).days)
    except ValueError:
        return 0


def rate(c, knew):
    """You knew it: it comes back in 2, 4, 8 … up to 64 days. Not yet: it comes back tomorrow.
    With an exam ahead for its deck, a card never waits past the day before the exam."""
    box = min(6, c.get("box", 0) + 1) if knew else 0
    days = 2**box if knew else 1
    left = exam_in(group_of(c))
    if left is not None and left >= 2:
        days = min(days, left - 1)
    c.update(
        box=box,
        due=(datetime.date.today() + datetime.timedelta(days=days)).isoformat(),
        rated=today_iso(),
        seen=c.get("seen", 0) + 1,
        last=time.time(),
    )
    return days


def mastery(cs):
    """How well some cards are known, 0 to 1: each card counts by how far it has climbed (64 days apart = fully known)."""
    return sum(min(c.get("box", 0), 6) / 6 for c in cs if "box" in c) / len(cs) if cs else 0.0


def deck_info(cards):
    """For each deck: (cards, due today, mastery 0..1), in one pass over the cards."""
    t, by = today_iso(), {}
    auto = group_mode() == "auto"
    for c in cards:
        g = c.get("cat") or ((c.get("topic") or GENERAL) if auto else UNSORTED)
        n, due, known = by.get(g, (0, 0, 0.0))
        due += str(c.get("due", "")) <= t and c.get("rated") != t
        known += min(c.get("box", 0), 6) / 6 if "box" in c else 0.0
        by[g] = (n + 1, due, known)
    return {g: (n, due, known / n) for g, (n, due, known) in by.items()}


_EXAMS = {"raw": None, "dates": {}}


def exams():
    """Exam dates you set for your courses: {deck: "YYYY-MM-DD"}. Parsed once per change, not once per card."""
    raw = cfg("exams", "{}") or "{}"
    if raw != _EXAMS["raw"]:
        try:
            d = json.loads(raw)
        except (ValueError, TypeError):
            d = {}
        _EXAMS["raw"] = raw
        _EXAMS["dates"] = {k: v for k, v in d.items() if isinstance(v, str) and v} if isinstance(d, dict) else {}
    return dict(_EXAMS["dates"])


def set_exam(g, iso=""):
    d = exams()
    d.pop(g, None)
    if iso:
        d[g] = iso
    S.setValue("exams", json.dumps(d, ensure_ascii=False))


def exam_in(g):
    """Days until this deck's exam (0 = today), or None when there's no exam ahead."""
    exams()  # refresh the parsed dates if they changed
    try:
        n = (datetime.date.fromisoformat(_EXAMS["dates"][g]) - datetime.date.today()).days
    except (KeyError, ValueError):
        return None
    return n if n >= 0 else None


def next_exam():
    """The closest exam ahead within a month: (deck, days) or None."""
    ahead = [(n, g) for g in exams() for n in [exam_in(g)] if n is not None and n <= 30]
    return (min(ahead)[1], min(ahead)[0]) if ahead else None


def daily_card(cards, skip=False, extra=False):
    """Today's card: the one you're closest to forgetting. It stays until you say whether you knew it, then the next due card.
    `skip` moves on without rating; `extra` picks the card coming back soonest, for practice once everything is done."""
    if not cards:
        return None
    today = today_iso()
    cur = None
    if S.value("daily_date") == today:
        did = S.value("daily_id")
        cur = next((x for x in cards if x["id"] == did), None)
    if cur and not skip and not extra and cur.get("rated") != today:
        return cur
    if extra:
        pool = sorted((c for c in cards if c.get("rated") != today), key=lambda c: str(c.get("due", "")))
    else:
        pool = due_cards(cards)
        if skip and cur in pool:
            k = pool.index(cur) + 1
            pool = pool[k:] + pool[:k]  # the next one in line, round and round
    if not pool:
        return None
    c = pool[0]
    S.setValue("daily_date", today)
    S.setValue("daily_id", c["id"])
    return c


# ---------- who it's for: personal study or university, and your main language ----------
def study_mode():
    return cfg("mode", "personal")


def cat_word():
    return "Course" if study_mode() == "university" else "Category"


# ---------- groups: the AI picks a topic for each card, or you sort cards into your own categories ----------
GENERAL, UNSORTED = "General", "Unsorted"


def group_mode():
    return cfg("group", "auto")  # "auto" = AI topics, "manual" = your categories


def group_of(c):
    """Your own category always wins. Otherwise the AI's topic, or Unsorted when you sort by hand."""
    return c.get("cat") or (c.get("topic") or GENERAL if group_mode() == "auto" else UNSORTED)


def groups(cards):
    """Group names with how many cards each has, biggest first; Unsorted / General last."""
    n, auto = {}, group_mode() == "auto"
    for c in cards:
        g = c.get("cat") or ((c.get("topic") or GENERAL) if auto else UNSORTED)
        n[g] = n.get(g, 0) + 1
    return sorted(n.items(), key=lambda kv: (kv[0] in (GENERAL, UNSORTED), -kv[1], kv[0].lower()))


def when(n):
    return tr("today") if n <= 0 else tr("tomorrow") if n == 1 else tr("in {n} days", n=n)


def back_text(c):
    """When a card comes back, for its tile: New, Today, Back tomorrow, Back in 4 days."""
    n = back_in(c)
    return (
        tr("New")
        if n is None
        else tr("Today") if n == 0 else tr("Back tomorrow") if n == 1 else tr("Back in {n} days", n=n)
    )
