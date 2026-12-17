"""New card: talk or type, paste notes or drop a file."""

import threading, time, uuid
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QTextEdit, QVBoxLayout, QWidget
from echo_app.ai.cards import keep, make_from_notes
from echo_app.ai.prompts import NOTE_FILES
from echo_app.ai.router import command, route
from echo_app.ai.text import offline_card, read_notes, split_notes
from echo_app.i18n import count, tr
from echo_app.jobs import Job
from echo_app.speech import vocab
from echo_app.ui.recorder import Recorder
from echo_app.ui.theme import MOD
from echo_app.ui.widgets import L, Mic


class NotesEdit(QTextEdit):
    """The text box on New card. Drop (or paste) a .txt, .md or .pdf file on it and its text comes in, ready to become cards."""

    files = Signal(list)

    def canInsertFromMimeData(self, m):
        return m.hasUrls() or super().canInsertFromMimeData(m)

    def insertFromMimeData(self, m):
        paths = (
            [u.toLocalFile() for u in m.urls() if u.isLocalFile() and u.toLocalFile().lower().endswith(NOTE_FILES)]
            if m.hasUrls()
            else []
        )
        if paths:
            self.files.emit(paths)
        elif m.hasText():
            super().insertFromMimeData(m)


LONG = 1200  # longer than this, what you send is read as notes: a few cards per passage


class Capture(QWidget):
    """The ghost on the left, your words on the right. Long notes (pasted, or a dropped .txt / .md / .pdf) become many cards."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.notes = False
        self.stop_ev = threading.Event()
        h = QHBoxLayout(self)
        h.setContentsMargins(32, 8, 32, 24)
        h.setSpacing(30)
        lv = QVBoxLayout()
        lv.setSpacing(8)
        lv.addStretch()
        self.mic = Mic()
        lv.addWidget(self.mic, 0, Qt.AlignHCenter)
        self.st = L("Click the ghost or hold Space to talk", "status")
        self.st.setAlignment(Qt.AlignCenter)
        self.st.setFixedWidth(280)
        lv.addWidget(self.st, 0, Qt.AlignHCenter)
        lv.addStretch()
        rv = QVBoxLayout()
        rv.setSpacing(8)
        rv.addWidget(L("Talk to Echo", "h2"))
        rv.addWidget(
            L(
                "Say what you want to remember, even a few things at once, and Echo writes the flashcards. "
                "Ask a question and it answers. Say find, open or delete to work with your cards.",
                "mut",
            )
        )
        self.tx = NotesEdit()
        self.tx.setAcceptRichText(False)
        self.tx.setPlaceholderText(
            tr("What you say appears here. You can also type, paste your notes, or drop a .txt, .md or .pdf file.")
        )
        self.tx.textChanged.connect(self.sync)
        self.tx.files.connect(self.load_files)
        rv.addWidget(self.tx, 1)
        self.rep = QFrame()
        self.rep.setObjectName("reply")
        rv_ = QVBoxLayout(self.rep)
        rv_.setContentsMargins(16, 12, 8, 12)
        rv_.setSpacing(8)
        rl = QHBoxLayout()
        self.rept = L("", "body")
        rl.addWidget(self.rept, 1)
        x = QPushButton(tr("✕"))
        x.setObjectName("open")
        x.setFixedSize(28, 24)
        x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(self.rep.hide)
        rl.addWidget(x, 0, Qt.AlignTop)
        rv_.addLayout(rl)
        self.keepb = QPushButton(tr("Keep as a card"))
        self.keepb.setCursor(Qt.PointingHandCursor)
        self.keepb.clicked.connect(self.keep_it)
        kr = QHBoxLayout()
        kr.addWidget(self.keepb)
        kr.addStretch()
        rv_.addLayout(kr)
        self.asked = None
        self.rep.hide()
        rv.addWidget(self.rep)
        self.go = QPushButton(tr("Send"))
        self.go.setObjectName("pri")
        self.go.setCursor(Qt.PointingHandCursor)
        self.go.clicked.connect(self.make)
        self.go.setToolTip(f"{MOD}Enter")
        bot = QHBoxLayout()
        bot.addWidget(L(f"{MOD}Enter sends", "mut", False))
        bot.addStretch()
        bot.addWidget(self.go)
        rv.addLayout(bot)
        h.addLayout(lv, 0)
        h.addLayout(rv, 1)
        self.rec = Recorder(self)
        self.rec.tick.connect(self.on_tick)
        self.rec.stopped.connect(self.rec_stopped)
        self.rec.heard.connect(self.heard)
        self.rec.failed.connect(lambda m: self.set_busy(False, m))
        QShortcut(QKeySequence("Ctrl+Return"), self.tx, self.make)
        QShortcut(QKeySequence("Ctrl+Enter"), self.tx, self.make)
        self.busy = False
        self.sync()
        self.setFocusPolicy(Qt.StrongFocus)
        self.held = None
        self.mic.pressed.connect(self.hold)
        self.mic.released.connect(self.let_go)

    def hold(self):
        """Press: start (or stop) talking. Remember when, so a long press can be push-to-talk."""
        self.held = (time.monotonic(), self.mic.on)
        self.toggle()

    def let_go(self):
        if self.held and not self.held[1] and self.mic.on and time.monotonic() - self.held[0] > 0.45:
            self.toggle()  # held down: stop on release
        self.held = None

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.hold()
        elif e.key() == Qt.Key_Escape and self.mic.on:
            self.toggle()
        elif (
            e.text()
            and e.text().isprintable()
            and not e.modifiers() & (Qt.ControlModifier | Qt.MetaModifier)
            and not self.tx.isReadOnly()
        ):
            self.tx.setFocus()
            self.tx.insertPlainText(e.text())  # just start typing
        else:
            super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat():
            self.let_go()
        else:
            super().keyReleaseEvent(e)

    def sync(self):
        self.go.setEnabled(self.notes or (bool(self.tx.toPlainText().strip()) and not self.busy and not self.mic.on))

    def on_tick(self, sec):
        self.mic.lv = self.rec.lv
        self.win.rec_ui(True, sec, lv=self.rec.lv)
        self.st.setText(
            tr("Listening…")
            + f"  {sec // 60}:{sec % 60:02d}\n"
            + tr("let go to stop" if self.held else "click or press Space to stop")
        )

    def toggle(self):
        if self.busy:
            return
        if not self.rec.on:
            err = self.rec.start(vocab(self.win.cards))  # your card titles help Whisper spell your subject's words
            if err:
                self.st.setText(tr(err))
                return
            self.mic.on = True
            self.sync()
        else:
            self.rec.stop()

    def rec_stopped(self):
        self.mic.on = False
        self.mic.lv = 0
        self.set_busy(True, "Writing down what you said…")

    def set_busy(self, on, msg):
        self.busy = on
        self.mic.busy = on
        self.st.setText(tr(msg or "Click the ghost or hold Space to talk"))
        self.sync()
        self.win.rec_ui(False, busy=on)
        (self.win.hold.set() if on else self.win.hold.clear()) if not self.notes else None

    def load_files(self, paths):
        """A notes file was dropped or pasted: read it in the background, then it's ready to send."""
        if self.busy:
            return
        self.set_busy(True, "Reading your notes…")
        self.tx.setReadOnly(True)
        self.job = Job(lambda ps: "\n\n".join(read_notes(x) for x in ps), paths)

        def ok(t):
            self.tx.setReadOnly(False)
            cur = self.tx.toPlainText().strip()
            self.tx.setPlainText((cur + "\n\n" + t).strip() if cur else t)
            self.set_busy(False, "")
            self.st.setText(
                tr("Notes ready: about {n} cards' worth. Press Send.", n=max(1, len(split_notes(t)) * 3))
                if t
                else tr("That file has no text I can read.")
            )

        self.job.ok.connect(ok)
        self.job.fail.connect(
            lambda e: (
                self.tx.setReadOnly(False),
                self.set_busy(
                    False,
                    (
                        "Reading PDFs needs pypdf. Copy the text in instead."
                        if "pypdf" in e
                        else "Couldn't read that file."
                    ),
                ),
            )
        )
        self.job.start()

    def heard(self, t):
        if not t:
            self.set_busy(False, "I didn't hear anything. Try again, a bit closer to the mic.")
            return
        cur = self.tx.toPlainText().strip()
        self.tx.setPlainText((cur + " " + t).strip() if cur else t)
        self.set_busy(False, "")
        self.make()  # Echo takes it from here

    def make(self):
        if self.notes:
            self.stop_ev.set()
            self.go.setEnabled(False)
            self.go.setText(tr("Stopping…"))
            return
        t = self.tx.toPlainText().strip()
        if not t or not self.go.isEnabled():
            return
        if len(t) > LONG and not command(t):
            self.read_notes(t)
            return
        self.rep.hide()
        self.go.setText(tr("Thinking…"))
        self.set_busy(True, "Thinking about what you said…")
        self.tx.setReadOnly(True)
        self.job = Job(route, t, list(self.win.cards))
        self.job.ok.connect(self.done)
        self.job.fail.connect(
            lambda e: self.done(
                {
                    "action": "cards",
                    "cards": [{"id": uuid.uuid4().hex, "created": time.time(), "source": t, **offline_card(t)}],
                }
            )
        )
        self.job.start()

    def read_notes(self, t):
        """Long notes: a passage at a time, each passage's cards saved as soon as they're written. Send turns into Stop."""
        self.rep.hide()
        self.stop_ev = threading.Event()
        self.got = []
        self.set_busy(True, "Reading your notes…")
        self.notes = True
        self.win.hold.set()
        self.tx.setReadOnly(True)
        self.go.setText(tr("Stop"))
        self.sync()
        self.job = Job(make_from_notes, t, self.stop_ev, steps=True)
        self.job.step.connect(self.notes_step)
        self.job.ok.connect(self.notes_done)
        self.job.fail.connect(lambda e: self.notes_done({"action": "notes", "n": len(self.got), "stopped": True}))
        self.job.start()

    def notes_step(self, d):
        self.got += [c["id"] for c in d["cards"]]
        self.win.add_cards(d["cards"])
        self.st.setText(tr("Reading your notes: part {i} of {n}", i=d["part"], n=d["of"]) + "\n" + count(d["total"]))

    def notes_done(self, r):
        self.notes = False
        self.win.hold.clear()
        self.go.setText(tr("Send"))
        self.tx.setReadOnly(False)
        self.set_busy(False, "")
        if not r.get("stopped"):
            self.tx.clear()
        self.win.handle({"action": "notes", "ids": list(self.got), "stopped": r.get("stopped")})

    def say(self, msg, asked=None):
        """A reply under the text box. For an answered question, a button keeps question and answer as a card."""
        self.rept.setText(tr(msg))
        self.rep.setVisible(bool(msg))
        self.asked = (asked, msg) if asked else None
        self.keepb.setVisible(bool(asked))
        self.keepb.setEnabled(True)
        self.keepb.setText(tr("Keep as a card"))

    def keep_it(self):
        if not self.asked or self.busy:
            return
        q, a = self.asked
        self.keepb.setEnabled(False)
        self.keepb.setText(tr("Writing the card…"))
        self.set_busy(True, "Writing the card…")
        self.job = Job(keep, q, a)
        self.job.ok.connect(
            lambda cs: (self.rep.hide(), self.set_busy(False, ""), self.win.handle({"action": "cards", "cards": cs}))
        )
        self.job.fail.connect(lambda e: self.set_busy(False, "Couldn't make the card. Try again."))
        self.job.start()

    def done(self, r):
        self.go.setText(tr("Send"))
        self.tx.setReadOnly(False)
        self.set_busy(False, "")
        if r["action"] != "answer" or r.get("reply"):
            self.tx.clear()
        self.win.handle(r)
