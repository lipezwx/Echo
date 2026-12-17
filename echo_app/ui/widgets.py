"""Reusable widgets: labels, buttons, the ghost microphone, switches, columns."""

import math, sys
from PySide6.QtCore import QDate, QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QTextCharFormat, QTransform
from PySide6.QtWidgets import (
    QCalendarWidget,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from echo_app.config import motion
from echo_app.i18n import tr
from echo_app.ui.art import GP, ghost, glyph, mascot
from echo_app.ui.fx import Anim
from echo_app.ui.util import repolish, wipe
from echo_app.ui.theme import BG, MOD, MUT, TX, WELL, WHITE


def L(t, name=None, wrap=True):
    l = QLabel(tr(t))
    l.setWordWrap(wrap)
    if name in ("body", "ans"):
        l.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if name:
        l.setObjectName(name)
    return l


def caps(t, name="section"):
    """A small, quiet label in capitals with a little air between the letters: section names, Question / Answer."""
    l = QLabel(tr(t).upper())
    l.setObjectName(name)
    f = l.font()
    f.setLetterSpacing(QFont.AbsoluteSpacing, 1.4)
    l.setFont(f)
    return l


def link(t, fn, tip=None):
    b = QPushButton(tr(t))
    b.setObjectName("link")
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda _=False: fn())
    if tip:
        b.setToolTip(tr(tip))
    return b


STEPS = [
    ("Say it", "Tell Echo something you learned. Talk, or type."),
    ("Echo writes the card", "A question on the front, the answer on the back."),
    ("Remember it", "Say or type the answer, then flip the card. What you know comes back less often."),
]


def how_it_works(row=False):
    """What a flashcard is and how Echo uses it, in three numbered steps."""
    w = QWidget()
    lay = QHBoxLayout(w) if row else QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(40 if row else 20)
    for i, (t, sub) in enumerate(STEPS):
        it = QHBoxLayout()
        it.setSpacing(16)
        n = L(str(i + 1), "num", False)
        n.setFixedWidth(26)
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addWidget(L(t, "ct", False))
        s = L(sub, "cs")
        col.addWidget(s)
        if row:
            # side by side, a wrapped line can be measured short at some widths and cut off: keep room for three
            s.ensurePolished()
            s.setMinimumHeight(s.fontMetrics().lineSpacing() * 3 + 4)
            col.addStretch()
        it.addWidget(n, 0, Qt.AlignTop)
        it.addLayout(col, 1)
        lay.addLayout(it, 1 if row else 0)
    return w


# ---------- widgets ----------
class QA(QWidget):
    def __init__(self, q, a, first=False):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.q = q
        self.b = QPushButton()
        self.b.setObjectName("row")
        self.b.setProperty("first", first)
        self.b.setCursor(Qt.PointingHandCursor)
        self.a = L(a, "body")
        self.a.setStyleSheet(f"color:{MUT}; padding:0 2px 14px 26px;")
        self.a.hide()
        v.addWidget(self.b)
        v.addWidget(self.a)
        self.b.clicked.connect(self.toggle)
        self.sync()

    def sync(self):
        self.b.setText(("–    " if self.a.isVisible() else "+    ") + self.q)

    def toggle(self):
        self.a.setVisible(not self.a.isVisible())
        self.sync()


class Mic(Anim, QWidget):
    """The ghost button. Rings pulse with your voice while recording; it spins while thinking. The ghost wears the
    outfit you picked, smiles once your daily goal is done, and looks a little worried late in the day when your
    streak is waiting for you."""

    pressed, released = Signal(), Signal()
    SZ = 180
    costume, mood = "none", None  # set by the window from your progress

    def __init__(self):
        super().__init__()
        self.setFixedSize(self.SZ, self.SZ)
        self.on, self.busy, self.t, self.lv = False, False, 0.0, 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(f"Click to start or stop, or hold to talk  ({MOD}R)")
        self.animate(33)

    def resize_to(self, n):
        self.SZ = n
        self.setFixedSize(n, n)
        self.update()

    def tick(self):
        self.t += 0.06
        self.blink = max(0.0, getattr(self, "blink", 0.0) - 0.25)
        if self.blink <= 0 and math.sin(self.t * 0.9) > 0.999:
            self.blink = 1.0
        if self.on or self.busy or motion():
            self.update()

    def mousePressEvent(self, e):
        if not self.busy and e.button() == Qt.LeftButton:
            self.pressed.emit()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.released.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.SZ / 2, self.SZ / 2)
        R = 46 * self.SZ / 180
        if self.on:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 40))
            p.drawEllipse(c, R + 6 + self.lv * 30, R + 6 + self.lv * 30)
            for i in range(3):
                k = (self.t * 0.5 + i / 3) % 1
                p.setPen(QPen(QColor(255, 255, 255, int(120 * (1 - k))), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, R + k * 36, R + k * 36)
        if self.busy:
            p.setPen(QPen(QColor(WHITE), 2.6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(c.x() - R - 8, c.y() - R - 8, 2 * R + 16, 2 * R + 16), int(-self.t * 400) % 5760, 90 * 16)
        p.setPen(QPen(QColor(255, 255, 255, 255 if self.on else 70), 1.4))
        p.setBrush(QColor(WHITE) if self.on else QColor(255, 255, 255, 14))
        p.drawEllipse(c, R, R)
        bob = math.sin(self.t * 1.5) * 2.5
        g = 46 * self.SZ / 180
        m = QTransform()
        m.translate(c.x() - g / 2, c.y() - g * 0.58 + bob)
        m.scale(g, g * 1.1)
        look = (math.sin(self.t * 0.7) * 0.6, -0.3) if not self.on else (0, 0)
        if self.on:  # listening: a dark ghost on white, mouth moving with your voice
            p.setPen(Qt.NoPen)
            p.fillPath(m.map(GP), QColor(BG))
            p.setBrush(QColor(WHITE))
            mascot(p, m, look, min(1.0, self.lv * 2.2), body=False, costume=self.costume)
        else:
            mascot(
                p,
                m,
                look,
                mood=None if self.busy else self.mood,
                blink=getattr(self, "blink", 0.0),
                costume=self.costume,
            )


class Switch(QPushButton):
    """An on/off switch, like the ones in macOS settings."""

    def __init__(self, on=False):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(42, 26)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(WHITE) if on else QColor(255, 255, 255, 44))
        p.drawRoundedRect(QRectF(1, 1, 40, 24), 12, 12)
        p.setBrush(QColor(BG) if on else QColor(WHITE))
        p.drawEllipse(QPointF(29 if on else 13, 13), 9, 9)


class Art(Anim, QWidget):
    """A big ghost for the empty screens."""

    def __init__(self, size=150, h=220):
        super().__init__()
        self.setMinimumHeight(h)
        self.t = 0.0
        self.sz = size
        self.animate(40)

    def tick(self):
        self.t += 0.04
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = min(self.sz, self.width() * 0.5)
        ghost(
            p,
            (self.width() - w) / 2,
            (self.height() - w * 1.1) / 2 + math.sin(self.t * 1.2) * 5,
            w,
            QColor(255, 255, 255, 235),
            QColor(BG),
            look=0.05 * math.sin(self.t * 0.7),
        )


class Col(QScrollArea):
    """A column that scrolls. Stack its content in `v`."""

    def __init__(self, m=(0, 0, 8, 0)):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.viewport().setAutoFillBackground(False)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget()
        w.setObjectName("page")
        self.setWidget(w)
        self.v = QVBoxLayout(w)
        self.v.setContentsMargins(*m)
        self.v.setSpacing(8)
        self.v.setAlignment(Qt.AlignTop)

    def clear(self):
        wipe(self.v)

    def section(self, t):
        self.v.addWidget(caps(t))

    def card(self, *ws, pad=(24, 8, 24, 8)):
        f = QFrame()
        f.setObjectName("card")
        v = QVBoxLayout(f)
        v.setContentsMargins(*pad)
        v.setSpacing(8)
        for w in ws:
            v.addWidget(w)
        self.v.addWidget(f)
        return f


class MiniMic(QPushButton):
    """A small round microphone for saying an answer: red with a stop square while it listens, a spinning ring while Echo checks."""

    def __init__(self):
        super().__init__()
        self.setFixedSize(46, 46)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.live = self.busy = False
        self.lv = self.t = 0.0
        self.tm = QTimer(self)
        self.tm.timeout.connect(lambda: (setattr(self, "t", self.t + 0.033), self.update()))
        self.setToolTip(tr("Say your answer  ·  S"))

    def state(self, live=False, busy=False, lv=0.0):
        self.live, self.busy, self.lv = live, busy, lv
        (
            self.tm.start(33)
            if (live or busy) and not self.tm.isActive()
            else self.tm.stop() if not (live or busy) else None
        )
        self.update()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(23, 23)
        hot = self.underMouse()
        if self.live:
            p.setPen(QPen(QColor(255, 90, 80, int(80 + 175 * min(1.0, self.lv * 1.6))), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, 21.5, 21.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ff3b30"))
            p.drawEllipse(c, 18, 18)
            p.setBrush(QColor(255, 255, 255))
            p.drawRoundedRect(QRectF(17, 17, 12, 12), 3, 3)
            return
        p.setPen(QPen(QColor(255, 255, 255, 70 if hot else 46), 1))
        p.setBrush(QColor(255, 255, 255, 34 if hot else 18))
        p.drawEllipse(c, 21.5, 21.5)
        if self.busy:
            p.setPen(QPen(QColor(WHITE), 2.2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(13, 13, 20, 20), int(-self.t * 5200) % 5760, 100 * 16)
            return
        p.drawPixmap(QPointF(12, 12), glyph("mic", 22, WHITE))


def pick_date(parent, title, current=""):
    """A small calendar. Returns "YYYY-MM-DD", "" to remove the date, or None if you cancelled."""
    d = QDialog(parent)
    d.setWindowTitle(title)
    v = QVBoxLayout(d)
    v.setContentsMargins(22, 20, 22, 18)
    v.setSpacing(14)
    v.addWidget(L(title, "h2plain", False))
    cal = QCalendarWidget()
    cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
    cal.setGridVisible(False)
    cal.setMinimumDate(QDate.currentDate())
    plain = QTextCharFormat()
    plain.setForeground(QColor(TX))
    head = QTextCharFormat()
    head.setForeground(QColor(MUT))
    head.setBackground(QColor(WELL))
    for day in (Qt.Saturday, Qt.Sunday):
        cal.setWeekdayTextFormat(day, plain)
    cal.setHeaderTextFormat(head)
    past = QTextCharFormat()
    past.setForeground(QColor("#4a4a50"))
    today = QDate.currentDate()
    for k in range(1, 43):
        cal.setDateTextFormat(today.addDays(-k), past)  # days gone by look switched off
    for nm, txt in (("qt_calendar_prevmonth", "‹"), ("qt_calendar_nextmonth", "›")):
        b = cal.findChild(QWidget, nm)
        if b is not None:
            b.setIcon(QIcon())
            b.setText(txt)
    try:
        cal.setSelectedDate(QDate(*map(int, current.split("-"))) if current else QDate.currentDate().addDays(14))
    except (TypeError, ValueError):
        pass
    v.addWidget(cal)
    out = {"v": None}
    row = QHBoxLayout()
    row.setSpacing(8)
    if current:
        row.addWidget(link("Remove the date", lambda: (out.update(v=""), d.accept())))
    row.addStretch()
    no = QPushButton(tr("Cancel"))
    no.clicked.connect(d.reject)
    ok = QPushButton(tr("Save"))
    ok.setObjectName("pri")
    ok.clicked.connect(lambda: (out.update(v=cal.selectedDate().toString("yyyy-MM-dd")), d.accept()))
    row.addWidget(no)
    row.addWidget(ok)
    v.addLayout(row)
    d.exec()
    return out["v"]


# ---------- welcome: "hello" written by hand, ghosts drifting up ----------
KEYMOD = "⌘" if sys.platform == "darwin" else "Ctrl"


def keys(*ks):
    """Little keyboard keys, side by side."""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(5)
    for k in ks:
        h.addWidget(L(k, "key", False))
    h.addStretch()
    return w


class Choice(QPushButton):
    """A big, clear option: a title and a line underneath. Checkable, so it stays lit when picked."""

    def __init__(self, title, sub=""):
        super().__init__()
        self.setObjectName("choice")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 16, 24, 16)
        v.setSpacing(4)
        self.a = L(title, "ct", False)
        self.a.setAttribute(Qt.WA_TransparentForMouseEvents)
        v.addWidget(self.a)
        if sub:
            self.b = L(sub, "cs")
            self.b.setAttribute(Qt.WA_TransparentForMouseEvents)
            v.addWidget(self.b)
        self.toggled.connect(self.lit)
        self.lit(False)

    def lit(self, on=None):
        for x in (self.a, getattr(self, "b", self.a)):
            x.setProperty("on", self.isChecked())
            repolish(x)

    def sizeHint(self):
        return self.layout().sizeHint()
