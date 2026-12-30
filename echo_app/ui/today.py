"""Today: the card you're closest to forgetting."""

import datetime

from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget
from echo_app.ai.cards import grade
from echo_app.config import motion
from echo_app.i18n import day_text, tr
from echo_app.jobs import Job
from echo_app.speech import vocab
from echo_app.srs import back_in, daily_card, due_cards, exam_in, group_of, next_exam, today_iso, when
from echo_app.ui.fx import CardExit, flip_anim, rise_in
from echo_app.ui.streak import GoalBar, Stat
from echo_app.ui.recorder import Recorder
from echo_app.ui.widgets import Col, L, MiniMic, QA, caps, how_it_works, link
from echo_app.ui.util import repolish, wipe


class Flip(QFrame):
    def __init__(self, c, on_seen=None):
        super().__init__()
        self.setObjectName("flip")
        self.c, self.back, self.on_seen = c, False, on_seen
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(170)
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 16)
        v.setSpacing(12)
        self.k = caps("Question", "kicker")
        v.addWidget(self.k)
        self.t = L(c["front"], "q")
        v.addWidget(self.t)
        v.addStretch()
        self.h = L("Answer first, then click or press Space to flip", "mut")
        self.h.setAlignment(Qt.AlignCenter)
        v.addWidget(self.h)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.StyleChange:  # the theme's sizes follow the window's
            self.fit()

    def fit(self):
        """Keep the whole question or answer in view: a long one steps down in size until it fits the card."""
        m = self.layout().contentsMargins()
        w = self.width() - m.left() - m.right()
        self.t.setStyleSheet("")
        self.t.ensurePolished()
        full = self.t.font().pixelSize()
        room = self.height() - m.top() - m.bottom() - 2 * self.layout().spacing() - 2
        room -= self.k.sizeHint().height() + self.h.heightForWidth(w)
        px = full
        while px > full * 0.55 and self.t.heightForWidth(w) > room:
            px -= 1
            self.t.setStyleSheet(f"font-size:{px}px")

    def flip(self):
        flip_anim(self, self.swap)
        if self.back and self.on_seen:
            self.on_seen()

    def swap(self):
        self.back = not self.back
        self.setProperty("back", self.back)
        repolish(self)
        self.k.setText(tr("Answer" if self.back else "Question").upper())
        self.t.setText(self.c["back"] if self.back else self.c["front"])
        self.t.setObjectName("ans" if self.back else "q")
        repolish(self.t)
        self.h.setText(
            tr(
                "Click or press Space to see the question"
                if self.back
                else "Answer first, then click or press Space to flip"
            )
        )
        self.fit()

    def mousePressEvent(self, e):
        self.flip()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.flip()
        else:
            super().keyPressEvent(e)


VERDICT = {"right": ("✓", "You got it"), "close": ("≈", "Almost"), "wrong": ("✗", "Not quite")}


# ---------- pages ----------
class Today(QWidget):
    """Review. The card you're closest to forgetting: answer it (say it, type it, or in your head), flip it, say whether you knew it.
    Say or type the answer and Echo checks it: producing an answer is what makes it stick. Why it's true and the extra
    questions stay hidden until you flip, so you think before you see the answer. `deck`: study just one deck."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.extra = False
        self.c = None
        self.shown = False
        self.deck = None
        self.said = None
        self.checking = False
        h = QHBoxLayout(self)
        h.setContentsMargins(32, 8, 32, 8)
        h.setSpacing(32)
        self.left = QVBoxLayout()
        self.left.setSpacing(8)
        self.left.setContentsMargins(0, 0, 0, 0)
        self.right = Col()
        h.addLayout(self.left, 5)
        h.addWidget(self.right, 6)
        self.qas = []
        sc = lambda k, f: QShortcut(QKeySequence(k), self, f, context=Qt.WidgetWithChildrenShortcut)
        for k in (Qt.Key_Right, Qt.Key_N):
            sc(k, self.skip)
        sc(Qt.Key_1, lambda: self.grade(False))
        sc(Qt.Key_2, lambda: self.grade(True))
        sc(Qt.Key_S, self.listen)
        sc(Qt.Key_Escape, self.hush)
        self.rec = Recorder(self)
        self.rec.tick.connect(self.on_tick)
        self.rec.stopped.connect(self.rec_stopped)
        self.rec.heard.connect(self.heard)
        self.rec.failed.connect(self.rec_failed)

    def pool(self, cards):
        return [c for c in cards if group_of(c) == self.deck] if self.deck else cards

    def pick(self, cards, skip):
        """Today's card; in a deck, the next due card of that deck (the one you're closest to forgetting)."""
        if not self.deck:
            return daily_card(cards, extra=True) if self.extra else daily_card(cards, skip)
        t = today_iso()
        pool = self.pool(cards)
        q = (
            sorted((c for c in pool if c.get("rated") != t), key=lambda c: str(c.get("due", "")))
            if self.extra
            else due_cards(pool)
        )
        if not q:
            return None
        cur = (
            next((c for c in q if self.c is not None and c["id"] == self.last), None) if hasattr(self, "last") else None
        )
        if cur and skip:
            k = q.index(cur) + 1
            q = q[k:] + q[:k]
        elif cur:
            return cur
        return q[0]

    def refresh(self, cards, skip=False, entering=False):
        """Show today's card. entering: the card arrives with a little rise (after you rated the one before)."""
        self.goalbar = None
        if self.rec.on:
            self.rec.cancel()
            self.win.rec_ui()
            self.win.hold.clear()
        prev = self.c
        wipe(self.left)
        self.right.clear()
        self.qas, self.shown, self.said, self.checking = [], False, None, False
        d = day_text(datetime.date.today(), True)
        if self.deck and not self.pool(cards):
            self.deck = None
        if not cards:
            self.c = None
            self.first_time(d)
            return
        self.c = prev
        c = self.pick(cards, skip)
        self.c = c
        if not c:
            self.all_done(cards, d)
            return
        self.last = c["id"]
        self.goalbar = GoalBar(self.win)
        self.left.addWidget(self.goalbar)
        self.left.addSpacing(4)
        pool = self.pool(cards)
        due = len(due_cards(pool))
        hr = datetime.datetime.now().hour
        ex = (self.deck, exam_in(self.deck)) if self.deck else next_exam()  # studying one deck: only its own exam
        exam = [tr("{g} exam {w}", g=tr(ex[0]), w=when(ex[1]))] if ex and ex[1] is not None else []
        if self.deck:
            self.left.addWidget(L(tr("Studying {g}", g=tr(self.deck)), "hand", False))
            row = QHBoxLayout()
            row.setSpacing(16)
            row.addWidget(
                L(
                    (
                        "  ·  ".join([tr("{n} cards left", n=due) if due != 1 else tr("Last card"), *exam[:1]])
                        if due or exam
                        else tr("Practice")
                    ),
                    "over",
                    False,
                )
            )
            row.addWidget(link("All decks  ↩", self.leave_deck))
            row.addStretch()
            self.left.addLayout(row)
        else:
            self.left.addWidget(
                L("Good morning" if hr < 12 else "Good afternoon" if hr < 18 else "Good evening", "hand", False)
            )
            self.left.addWidget(
                L(
                    "  ·  ".join(
                        [d, tr("{n} cards to review", n=due) if due > 1 else tr("Card of the day").lower(), *exam]
                    ),
                    "over",
                )
            )
        self.left.addWidget(L(c["title"], "h1"))
        self.flipw = Flip(c, self.reveal)
        self.left.addWidget(self.flipw, 1)
        foot = QHBoxLayout()
        foot.setSpacing(8)
        foot.setContentsMargins(0, 8, 0, 0)
        self.mm = MiniMic()
        self.mm.clicked.connect(self.listen)
        self.ans = QLineEdit()
        self.ans.setPlaceholderText(tr("Say or type your answer…"))
        self.ans.setMinimumHeight(46)
        self.chk = QPushButton(tr("Check"))
        self.chk.setCursor(Qt.PointingHandCursor)
        self.chk.setFocusPolicy(Qt.NoFocus)
        self.chk.setEnabled(False)
        self.ans.textChanged.connect(lambda t: self.chk.setEnabled(bool(t.strip()) and not self.checking))
        self.ans.returnPressed.connect(self.check)
        self.chk.clicked.connect(self.check)
        self.nx = link("Skip  →", self.skip, "→ or N")
        self.nx.setVisible(due > 1 and not self.extra)
        self.ask = L("Did you know it?", "status", True)
        self.no = QPushButton(tr("Not yet"))
        self.no.setToolTip(tr("Comes back tomorrow  ·  1"))
        self.yes = QPushButton(tr("I knew it"))
        self.yes.setObjectName("pri")
        self.yes.setToolTip(tr("Comes back later and later  ·  2"))
        for b, k in ((self.no, False), (self.yes, True)):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, k=k: self.grade(k))
        foot.addWidget(self.mm)
        foot.addWidget(self.ans, 1)
        foot.addWidget(self.chk)
        foot.addWidget(self.nx)
        foot.addWidget(self.ask, 1)
        for w in (self.no, self.yes):
            foot.addWidget(w)
        for w in (self.ask, self.no, self.yes):
            w.hide()
        self.no.setMinimumHeight(self.yes.sizeHint().height())
        self.no.setMinimumWidth(120)
        self.left.addLayout(foot)
        self.think()
        QTimer.singleShot(0, self.flipw.setFocus)
        if entering:
            rise_in(self.flipw)

    def think(self):
        """Before the flip: a calm reminder to answer first, instead of the answer's explanation."""
        self.right.v.addSpacing(max(40, self.height() // 2 - 120))
        t = L("Think first", "h2", False)
        t.setAlignment(Qt.AlignCenter)
        self.right.v.addWidget(t)
        m = L("Say your answer out loud or type it, and Echo checks it. Saying it helps it stick.", "mut")
        m.setAlignment(Qt.AlignCenter)
        self.right.v.addWidget(m)

    def reveal(self, again=False):
        """After the flip: how your answer went, a mix-up to watch for, why it's true, questions to go deeper, and did you know it?"""
        if (self.shown and not again) or not self.c:
            return
        self.shown = True
        self.right.clear()
        c = self.c
        if self.said:
            mark, word = VERDICT[self.said["verdict"]]
            said = self.said.get("said") or tr("(nothing)")
            fb = self.said.get("feedback") or ""
            self.right.section("Your answer")
            self.right.card(
                L(f"“{said}”", "body"), *([L(f"{mark}  {fb}", "status")] if fb else []), pad=(24, 16, 24, 16)
            )
        if c.get("fix"):
            self.right.section("Heads up")
            self.right.card(L(c["fix"], "body"), pad=(24, 16, 24, 16))
        if c.get("reasoning"):
            self.right.section("Your notes" if c.get("simple") else "Why it's true")
            self.right.card(L(c["reasoning"], "body"), pad=(24, 16, 24, 16))
        if c.get("questions"):
            self.right.section("Go deeper")
            self.qas = [QA(x["q"], x["a"], i == 0) for i, x in enumerate(c["questions"])]
            self.right.card(*self.qas, pad=(24, 0, 24, 0))
        elif c.get("q_pending"):
            self.right.section("Go deeper")
            self.right.card(L("Writing a few questions to go deeper…", "mut"), pad=(24, 16, 24, 16))
        if again:
            return
        if self.rec.on:
            self.rec.cancel()
            self.win.rec_ui()
            self.win.hold.clear()
        for w in (self.nx, self.mm, self.ans, self.chk):
            w.hide()
        v = self.said["verdict"] if self.said else None
        self.ask.setText(f"{VERDICT[v][0]}  {tr(VERDICT[v][1])}" if v else tr("Did you know it?"))
        self.no.setObjectName("pri" if v in ("wrong", "close") else "")
        self.yes.setObjectName("" if v in ("wrong", "close") else "pri")
        for w in (self.ask, self.no, self.yes):
            repolish(w)
            w.show()

    # --- say or type the answer
    def listen(self):
        """S or the mic: start listening for your answer, or stop and check it."""
        if not self.c or self.shown or self.checking:
            return
        if self.rec.on:
            self.rec.stop()
            return
        err = self.rec.start(vocab([], f"{self.c['title']}, {self.c.get('topic', '')}"))
        if err:
            self.ans.setPlaceholderText(tr(err))
            return
        self.mm.state(live=True)
        self.ans.clear()
        self.win.hold.set()

    def hush(self):
        if self.rec.on:
            self.rec.cancel()
            self.mm.state()
            self.win.rec_ui()
            self.win.hold.clear()
            self.ans.setPlaceholderText(tr("Say or type your answer…"))

    def on_tick(self, sec):
        self.mm.state(live=True, lv=self.rec.lv)
        self.ans.setPlaceholderText(f"{tr('Listening…')}  {sec // 60}:{sec % 60:02d}   ·   {tr('S or click to stop')}")
        self.win.rec_ui(True, sec, lv=self.rec.lv)

    def rec_stopped(self):
        self.mm.state(busy=True)
        self.ans.setPlaceholderText(tr("Writing down what you said…"))
        self.win.rec_ui(busy=True)

    def rec_failed(self, msg):
        self.mm.state()
        self.win.rec_ui()
        self.win.hold.clear()
        self.ans.setPlaceholderText(tr(msg))

    def heard(self, t):
        self.win.rec_ui()
        if not self.c or self.shown:
            self.mm.state()
            self.win.hold.clear()
            return
        if not t:
            self.mm.state()
            self.win.hold.clear()
            self.ans.setPlaceholderText(tr("I didn't hear anything. Try again, a bit closer to the mic."))
            return
        self.ans.setText(t)
        self.check()

    def check(self):
        said = self.ans.text().strip()
        if not said or not self.c or self.shown or self.checking:
            return
        self.checking = True
        self.mm.state(busy=True)
        self.ans.setReadOnly(True)
        self.chk.setEnabled(False)
        self.chk.setText(tr("Checking…"))
        self.win.hold.set()
        cid = self.c["id"]
        self._g = Job(grade, dict(self.c), said)
        self._g.ok.connect(lambda r: self.graded(cid, r))
        self._g.fail.connect(lambda e: self.graded(cid, {"verdict": "close", "feedback": "", "said": said}))
        self._g.start()

    def graded(self, cid, r):
        self.win.hold.clear()
        self.checking = False
        if not self.c or self.c["id"] != cid or self.shown:
            return
        self.said = r
        self.mm.state()
        self.flipw.flip() if not self.flipw.back else self.reveal()

    def grade(self, knew):
        """1 / 2 or the buttons: the card flies off (tossed away when you knew it, a shake and a drop when not yet),
        and the next one rises in."""
        if self.c and self.shown:
            self.extra = False
            btn = self.yes if knew else self.no
            at = self.win.fxl.at(btn) if btn.isVisible() else None
            if self.isVisible() and motion():
                CardExit(self.win.fr, self.flipw, knew)
            self.win.rate(self.c["id"], knew, said=bool(self.said), at=at)

    def skip(self):
        if self.c and not self.extra and len(due_cards(self.pool(self.win.cards))) > 1:
            self.refresh(self.win.cards, True)

    def more(self):
        self.extra = True
        self.refresh(self.win.cards)

    def leave_deck(self):
        self.deck = None
        self.extra = False
        self.refresh(self.win.cards)

    def all_done(self, cards, d):
        """Nothing due: the session's numbers (cards, how many you knew, XP, the streak), when the next card comes
        back, and one more for practice, which still counts toward your goal."""
        pool = self.pool(cards)
        nxt = min(pool, key=lambda c: str(c.get("due", "")))
        n = back_in(nxt) or 0
        pg = self.win.progress
        day = pg.day()
        if self.deck:
            self.left.addWidget(L(tr("Studying {g}", g=tr(self.deck)), "hand", False))
            self.left.addWidget(L(d, "over"))
            self.left.addWidget(L(tr("You've seen every card in {g} that's due.", g=tr(self.deck)), "h1"))
        else:
            self.left.addWidget(L("Session complete" if day["reviews"] else "All done", "hand", False))
            self.left.addWidget(L(d, "over"))
            self.left.addWidget(L("You've seen every card that's due.", "h1"))
        self.left.addWidget(
            L(
                tr("Each card you know comes back later, so it sticks. Next up: {t}, {w}.", t=nxt["title"], w=when(n)),
                "body",
            )
        )
        if day["reviews"]:  # today's numbers, counting up
            stats = QHBoxLayout()
            stats.setSpacing(12)
            stats.setContentsMargins(0, 8, 0, 4)
            right = round(100 * day["right"] / day["reviews"])
            for value, label, kind in (
                (str(day["reviews"]), tr("cards today"), None),
                (f"{right}%", tr("you knew"), None),
                (str(day["xp"]), tr("XP today"), None),
                (str(pg.streak), tr("day streak"), "streak"),
            ):
                stats.addWidget(Stat(value, label, kind), 1)
            self.left.addLayout(stats)
        row = QHBoxLayout()
        row.setSpacing(16)
        row.setContentsMargins(0, 8, 0, 0)
        short = max(0, pg.goal - pg.xp_today())
        b = QPushButton(tr("Practice one more") if short else tr("Make a new card"))
        b.setObjectName("pri")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(self.more if short else lambda: self.win.go(1))
        row.addWidget(b)
        if short:
            row.addWidget(L(tr("{x} XP to your daily goal", x=short), "mut", False))
            row.addWidget(link("Make a new card", lambda: self.win.go(1)))
        else:
            row.addWidget(link("Practice one more", self.more))
        if self.deck:
            row.addWidget(link("All decks  ↩", self.leave_deck))
        row.addStretch()
        self.left.addLayout(row)
        self.left.addStretch()
        self.right.v.addSpacing(16)
        self.right.section("Your progress")
        self.right.v.addWidget(GoalBar(self.win))
        self.right.v.addSpacing(8)
        self.right.v.addWidget(
            link("See your streak, achievements and your ghost's outfits  →", self.win.show_progress)
        )

    def first_time(self, d):
        """No cards yet: what Echo is, in three steps, and the way to start."""
        self.left.addWidget(L(d, "over"))
        self.left.addWidget(L("Welcome to Echo", "h1"))
        self.left.addWidget(
            L(
                "Say something you want to remember. Echo turns it into a flashcard, and brings it back just before you'd forget it.",
                "body",
            )
        )
        b = QPushButton(tr("Make my first card"))
        b.setObjectName("pri")
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: self.win.go(1))
        self.left.addSpacing(8)
        self.left.addWidget(b, 0, Qt.AlignLeft)
        self.left.addStretch()
        self.right.section("How it works")
        self.right.card(how_it_works(), pad=(24, 24, 24, 24))
