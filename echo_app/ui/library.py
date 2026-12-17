"""My cards: decks as playing cards, and the flashcards inside them."""

import datetime, json, math, random, time
from PySide6.QtCore import QEasingCurve, QLineF, QPointF, QRectF, QTimer, QVariantAnimation, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QKeySequence,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QShortcut,
    QTransform,
)
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from echo_app.config import S, cfg, motion
from echo_app.i18n import count, day_text, tr, ui_lang
from echo_app.srs import (
    GENERAL,
    UNSORTED,
    back_text,
    cat_word,
    deck_info,
    due_cards,
    exam_in,
    exams,
    group_mode,
    group_of,
    groups,
    mastery,
    set_exam,
    study_mode,
    when,
)
from echo_app.store import save_cards
from echo_app.ui.art import GP, mascot
from echo_app.ui.fx import GhostZoom, Ticker, deal, flip_anim
from echo_app.ui.theme import LINE, MUT, RAISED, SURF, WHITE
from echo_app.ui.widgets import Art, Col, L, QA, caps, pick_date
from echo_app.ui.util import repolish, wipe


class Tile(QWidget):
    """One flashcard in the grid. Click to flip it, double-click or ↗ to open it, right-click for more.

    Painted in one go instead of being built from labels and layouts: a grid of hundreds of cards appears several
    times faster, and the card can lift and tilt toward your pointer, catching the light, like the decks do."""

    SIZES = [(240, 184), (288, 224), (352, 264), (432, 320)]  # pinch or Ctrl +/- in My cards
    W, H = SIZES[1]
    ui = 1.0
    PAD = (24, 16, 16, 16)  # left, top, right, bottom

    @classmethod
    def zoom(cls, k):
        cls.W, cls.H = (int(x * cls.ui) for x in cls.SIZES[k])

    def __init__(self, c, lib, new=False):
        super().__init__()
        self.c, self.lib, self.back, self.new = c, lib, False, new
        self.cache, self.lift, self.tx, self.ty, self.gx, self.gy = None, 0.0, 0.0, 0.0, 0.0, 0.0
        self.hot_open, self.born = False, time.monotonic() if new else 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(self.W - 30, self.H)
        self.setMaximumHeight(self.H)
        self.setToolTip(tr("Click to flip  ·  double-click to open  ·  right-click to move or delete"))
        if new and motion():
            self._run()

    # --- the parts of the card
    def card_rect(self):
        return QRectF(self.rect()).adjusted(3, 5, -3, -2)

    def open_rect(self):
        r = self.card_rect()
        return QRectF(r.right() - self.PAD[2] - 28, r.top() + self.PAD[1], 28, 24)

    def _fonts(self):
        k = self.ui
        pill, q, a, small = QFont("Inter"), QFont("Instrument Serif"), QFont("Inter"), QFont("Inter")
        pill.setPixelSize(round(14 * k))
        pill.setWeight(QFont.Bold)
        q.setPixelSize(round(25 * k))
        a.setPixelSize(round(18 * k))
        small.setPixelSize(round(14 * k))
        return pill, q, a, small

    def face(self):
        """The card, front or back, drawn once per size and side."""
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr, self.back, self.ui, self.c.get("due"), self.c.get("box"))
        if self.cache and self.cache[0] == key:
            return self.cache[1]
        r = self.card_rect()
        pm = QPixmap(max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 18, 18)
        p.fillPath(shape, QColor(RAISED if self.back else SURF))
        p.setPen(QPen(QColor(255, 255, 255, 46 if self.back else 18), 1))
        p.drawPath(shape)
        pill_f, q_f, a_f, small_f = self._fonts()
        L_, T, R_, B = self.PAD
        x0, y0, inner = r.left() + L_, r.top() + T, r.width() - L_ - R_
        # the title, as a pill
        p.setFont(pill_f)
        fm = QFontMetrics(pill_f)
        title = fm.elidedText(self.c["title"], Qt.ElideRight, int(max(40, inner - 64 - 24)))
        ph = fm.height() + 6
        pw = fm.horizontalAdvance(title) + 24
        pr = QRectF(x0, y0, pw, ph)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(LINE))
        p.drawRoundedRect(pr, ph / 2, ph / 2)
        p.setPen(QColor(WHITE))
        p.drawText(pr, Qt.AlignCenter, title)
        # the words: the question, or the answer on the back
        foot_h = QFontMetrics(small_f).height()
        body = QRectF(x0, y0 + ph + 8, inner, r.bottom() - B - foot_h - 8 - (y0 + ph + 8))
        f = a_f if self.back else q_f
        p.setFont(f)
        p.setPen(QColor(WHITE))
        p.drawText(
            body,
            Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap,
            fit_words(self.c["back" if self.back else "front"], f, body),
        )
        # when it comes back
        p.setFont(small_f)
        p.setPen(QColor(MUT))
        p.drawText(
            QRectF(x0, r.bottom() - B - foot_h, inner, foot_h), Qt.AlignLeft | Qt.AlignVCenter, back_text(self.c)
        )
        p.end()
        self.cache = (key, pm)
        return pm

    def paintEvent(self, e):
        if self.property("flipping"):
            return  # the turning card is drawn by the flip itself
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r, k = self.card_rect(), self.lift
        if k > 0.01:  # a soft shadow as it lifts
            p.setPen(Qt.NoPen)
            for i in range(3):
                p.setBrush(QColor(0, 0, 0, int((22 - 6 * i) * k)))
                g = 2 + i * 3
                p.drawRoundedRect(r.adjusted(-g / 2, 4 + g, g / 2, g), 20, 20)
        c = r.center()
        t = QTransform()
        t.translate(c.x(), c.y() - 4 * k)
        if self.tx or self.ty:  # tilt toward the pointer
            t.rotate(-self.ty * 5 * k, Qt.XAxis, 1400)
            t.rotate(self.tx * 5 * k, Qt.YAxis, 1400)
        t.scale(1 + 0.012 * k, 1 + 0.012 * k)
        t.translate(-c.x(), -c.y())
        p.setTransform(t)
        p.drawPixmap(0, 0, self.face())
        shape = QPainterPath()
        shape.addRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 18, 18)
        if k > 0.01:  # the light it catches, and a brighter edge
            p.save()
            p.setClipPath(shape)
            g = QRadialGradient(
                QPointF(r.left() + r.width() * (0.5 + 0.5 * self.tx), r.top() + r.height() * (0.3 + 0.5 * self.ty)),
                r.width(),
            )
            g.setColorAt(0, QColor(255, 255, 255, int(22 * k)))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillRect(r, g)
            p.restore()
            p.setPen(QPen(QColor(255, 255, 255, int(30 * k)), 1))
            p.setBrush(Qt.NoBrush)
            p.drawPath(shape)
        if self.born:  # a new card shimmers for a moment
            a = time.monotonic() - self.born
            if a < 2.6:
                g = QLinearGradient(r.left(), r.top(), r.right(), r.bottom())
                x = (a / 1.3) % 1
                g.setColorAt(max(0, x - 0.15), QColor(255, 255, 255, 60))
                g.setColorAt(x, QColor(255, 255, 255, 255))
                g.setColorAt(min(1, x + 0.15), QColor(255, 255, 255, 60))
                p.setPen(QPen(QBrush(g), 2))
                p.setBrush(Qt.NoBrush)
                p.drawPath(shape)
            else:
                self.born = 0.0
        if self.hasFocus() or self.new:
            p.setPen(QPen(QColor(WHITE), 2))
            p.setBrush(Qt.NoBrush)
            p.drawPath(shape)
        if self.underMouse() or self.hasFocus():  # the open button
            o = self.open_rect()
            if self.hot_open:
                p.setPen(QPen(QColor(LINE), 1))
                p.setBrush(QColor(RAISED))
                p.drawRoundedRect(o, 8, 8)
            f = QFont("Inter")
            f.setPixelSize(round(17 * self.ui))
            p.setFont(f)
            p.setPen(QColor(WHITE if self.hot_open else MUT))
            p.drawText(o, Qt.AlignCenter, "↗")

    # --- motion
    def _run(self):
        Ticker.get().add(id(self), self._tick, 60)

    def _tick(self, now, dt):
        goal = 1.0 if (self.underMouse() or self.hasFocus()) else 0.0
        self.lift += (goal - self.lift) * min(1.0, 14 * dt)
        self.tx += (self.gx * goal - self.tx) * min(1.0, 12 * dt)
        self.ty += (self.gy * goal - self.ty) * min(1.0, 12 * dt)
        self.update()
        settled = abs(goal - self.lift) < 0.01 and abs(self.gx * goal - self.tx) + abs(self.gy * goal - self.ty) < 0.01
        if settled and not self.born:
            self.lift, self.tx, self.ty = goal, self.gx * goal, self.gy * goal
            self.update()
            return False

    def enterEvent(self, e):
        if motion():
            self._run()
        self.update()

    def leaveEvent(self, e):
        self.hot_open = False
        self.gx = self.gy = 0.0
        if motion():
            self._run()
        else:
            self.update()

    def mouseMoveEvent(self, e):
        pt = e.position()
        r = self.card_rect()
        self.gx = max(-1.0, min(1.0, (pt.x() - r.center().x()) / (r.width() / 2)))
        self.gy = max(-1.0, min(1.0, (pt.y() - r.center().y()) / (r.height() / 2)))
        hot = self.open_rect().contains(pt)
        if hot != self.hot_open:
            self.hot_open = hot
            self.setToolTip(
                tr("Open the whole card")
                if hot
                else tr("Click to flip  ·  double-click to open  ·  right-click to move or delete")
            )
            self.update()
        if motion():
            self._run()

    def focusInEvent(self, e):
        self._run() if motion() else self.update()
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self._run() if motion() else self.update()
        super().focusOutEvent(e)

    # --- what it does
    def flip(self):
        flip_anim(self, self.swap)
        if self.back:
            self.lib.win.seen(self.c["id"])

    def swap(self):
        self.back = not self.back
        self.update()

    def flipped(self):
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self.open_rect().contains(e.position()):
                self.lib.open(self.c["id"])
            else:
                self.flip()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.lib.open(self.c["id"])

    def contextMenuEvent(self, e):
        self.lib.menu(self.c, e.globalPos())

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Space,):
            self.flip()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.lib.open(self.c["id"])
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.lib.win.delete(self.c["id"])
        elif e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            self.lib.step(self, e.key())
        else:
            super().keyPressEvent(e)


def fit_words(text, font, rect):
    """The text, cut at a word with … if it would run past the bottom of rect when wrapped."""
    fm = QFontMetrics(font)
    flags = int(Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap)
    box = rect.toAlignedRect()
    if fm.boundingRect(box, flags, text).height() <= rect.height():
        return text
    words = text.split()
    lo, hi = 1, len(words)
    while lo < hi:  # the most words that still fit
        mid = (lo + hi + 1) // 2
        if fm.boundingRect(box, flags, " ".join(words[:mid]) + "…").height() <= rect.height():
            lo = mid
        else:
            hi = mid - 1
    return " ".join(words[:lo]).rstrip(",;:") + "…"


class DeckCard(QWidget):
    """A deck as a playing card, after the card games people love (Balatro, Pokémon TCG Pocket): corner marks with how many cards
    it holds and its own ghost in the middle; a real stack under it, thicker for bigger decks; a badge with what's due today
    and a bar for how well you know it. Point at it and it lifts and tilts toward you, catching the light. A deck you've
    mastered gets a silver foil edge. 'All cards' is the back of the deck. Click to deal its cards; right-click for more.
    """

    PAD = 20

    @staticmethod
    def size():
        w = int(Tile.W * 0.74)
        return w, int(w * 1.4)

    def __init__(self, name, n, lib, back=False, due=0, known=0.0, exam=None):
        super().__init__()
        self.name, self.n, self.lib, self.back, self.due, self.known, self.exam = name, n, lib, back, due, known, exam
        self.lift = 0.0
        self.cache = None
        self.flying = False
        self.tx = self.ty = self.gx = self.gy = 0.0
        self.t0 = random.uniform(0, 10)
        self.blink, self.under = 0.0, None
        self.setMouseTracking(True)
        w, h = self.size()
        self.setFixedSize(w + 2 * self.PAD, h + 2 * self.PAD)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        tip = [
            tr("All cards") if back else tr(name),
            count(n),
            tr("{n} due today", n=due) if due else tr("Nothing due today"),
            tr("{p}% learned", p=int(round(known * 100))),
        ] + ([tr("Exam {w}", w=when(exam))] if exam is not None else [])
        self.setToolTip("  ·  ".join(tip))
        self.a = QVariantAnimation(self)
        self.a.setDuration(170)
        self.a.setEasingCurve(QEasingCurve.OutCubic)
        self.a.valueChanged.connect(lambda v: (setattr(self, "lift", v), self.update()))
        rnd = random.Random(name)  # each category's ghost has its own pose, always the same one
        self.pose = (
            rnd.choice((-1, 1)) * rnd.uniform(6, 16),
            rnd.uniform(-1, 1),
            rnd.uniform(-0.8, 0.6),
            rnd.choice((0, 0, 0.4, 0.9)),
        )

    def mastered(self):
        return self.known >= 0.8 and self.n >= 3

    # --- motion, on the shared clock: smooth while you point at it, a slow idle bob otherwise
    def showEvent(self, e):
        Ticker.get().add(id(self), self.tick, 30)
        super().showEvent(e)

    def hideEvent(self, e):
        Ticker.get().remove(id(self))
        super().hideEvent(e)

    def tick(self, now, dt):
        if not motion():
            return False
        moving = abs(self.gx - self.tx) + abs(self.gy - self.ty) > 0.002
        if moving:
            self.tx += (self.gx - self.tx) * min(1.0, 7 * dt)
            self.ty += (self.gy - self.ty) * min(1.0, 7 * dt)
        busy = moving or self.lift > 0 or self.blink > 0 or self.a.state() == QVariantAnimation.Running
        if not busy:
            # resting: the bob is small and slow, so a third of the frames is plenty; nothing at all while Echo
            # isn't the window you're using, or while the deck is scrolled out of sight
            if not self.window().isActiveWindow() or self.visibleRegion().isEmpty():
                return
            self.idle = getattr(self, "idle", 0) + 1
            if self.idle % 3:
                return
        if self.blink <= 0 and random.random() < 0.004 * (1 if busy else 3):
            self.blink = 1.0  # now and then, a blink
        self.blink = max(0.0, self.blink - 6 * dt)
        self.update()

    def ghost_box(self):
        """Where the ghost sits on the card, in widget coordinates (for the fly-out)."""
        w, h = self.size()
        gw = w * 0.5
        return QRectF(self.PAD + w / 2 - gw / 2, self.PAD + h * 0.43 - gw * 0.55 - 8 * self.lift, gw, gw * 1.1)

    def hover(self, on):
        self.a.stop()
        self.a.setStartValue(self.lift)
        self.a.setEndValue(1.0 if on else 0.0)
        self.a.start()
        if not on:
            self.gx = self.gy = 0.0

    def enterEvent(self, e):
        self.hover(True)

    def leaveEvent(self, e):
        self.hover(False)

    def mouseMoveEvent(self, e):
        if not motion():
            return
        w, h = self.size()
        pt = e.position()
        self.gx = max(-1.0, min(1.0, (pt.x() - self.width() / 2) / (w / 2)))
        self.gy = max(-1.0, min(1.0, (pt.y() - self.height() / 2) / (h / 2)))

    def focusInEvent(self, e):
        self.hover(True)
        super().focusInEvent(e)

    def focusOutEvent(self, e):
        self.hover(False)
        super().focusOutEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.lib.fly_open(self)

    def contextMenuEvent(self, e):
        self.lib.deck_menu(self, e.globalPos())

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.lib.fly_open(self)
        elif e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down):
            self.lib.step(self, e.key())
        else:
            super().keyPressEvent(e)

    def colours(self):
        return (
            (QColor("#f6f5f1"), QColor("#121214")) if self.back else (QColor("#121214"), QColor("#f6f5f1"))
        )  # ink, paper-ish

    def face(self):
        """The card itself, drawn once per size and contents at full screen resolution."""
        w, h = self.size()
        dpr = self.devicePixelRatioF()
        key = (w, h, dpr, self.n, self.due, round(self.known, 2), self.exam, ui_lang())
        if self.cache and self.cache[0] == key:
            return self.cache[1]
        pm = QPixmap(int(w * dpr), int(h * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        r = w * 0.07
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), r, r)
        ink, paper = QColor("#121214"), QColor("#f6f5f1")
        if self.back:  # the back of the deck: dark, a frame, a white ghost
            g = QLinearGradient(0, 0, w, h)
            g.setColorAt(0, QColor("#2a2a2f"))
            g.setColorAt(1, QColor("#0b0b0d"))
            p.fillPath(shape, g)
            p.setPen(QPen(QColor(255, 255, 255, 70), 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(w * 0.06, w * 0.06, w * 0.88, h - w * 0.12), r * 0.6, r * 0.6)
            p.setPen(QPen(QColor(255, 255, 255, 16), 1))
            p.save()
            p.setClipPath(shape)
            for i in range(-12, 24):
                x = i * w * 0.09
                p.drawLine(QPointF(x, 0), QPointF(x + h * 0.6, h))
                p.drawLine(QPointF(x + h * 0.6, 0), QPointF(x, h))
            p.restore()
            fg = paper
        else:
            g = QLinearGradient(0, 0, 0, h)
            g.setColorAt(0, QColor("#ffffff"))
            g.setColorAt(1, paper)
            p.fillPath(shape, g)
            p.setPen(QPen(QColor(0, 0, 0, 40), 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(w * 0.06, w * 0.06, w * 0.88, h - w * 0.12), r * 0.6, r * 0.6)
            fg = ink
        soft_fg = lambda a: QColor(fg.red(), fg.green(), fg.blue(), a)
        # corner marks: the count, and a tiny ghost under it; the same upside down in the other corner
        for flip in (False, True):
            p.save()
            if flip:
                p.translate(w, h)
                p.rotate(180)
            f = QFont("Instrument Serif")
            f.setPixelSize(int(w * 0.17))
            p.setFont(f)
            p.setPen(fg)
            p.drawText(QRectF(w * 0.03, w * 0.02, w * 0.2, w * 0.2), Qt.AlignCenter, str(self.n))
            m = QTransform()
            m.translate(w * 0.075, w * 0.215)
            m.scale(w * 0.1, w * 0.11)
            p.setPen(Qt.NoPen)
            p.fillPath(m.map(GP), fg)
            p.restore()
        if self.due:  # what's due today, as a badge in the free corner
            f = QFont("Inter")
            f.setPixelSize(max(10, int(w * 0.058)))
            f.setWeight(QFont.Bold)
            p.setFont(f)
            txt = tr("{n} due", n=self.due)
            bw = QFontMetrics(f).horizontalAdvance(txt) + w * 0.09
            bh = w * 0.105
            br = QRectF(w * 0.93 - bw, w * 0.085, bw, bh)
            p.setPen(Qt.NoPen)
            p.setBrush(fg)
            p.drawRoundedRect(br, bh / 2, bh / 2)
            p.setPen(paper if not self.back else ink)
            p.drawText(br, Qt.AlignCenter, txt)
        if self.exam is not None:  # an exam coming up, under the badge
            f = QFont("Inter")
            f.setPixelSize(max(10, int(w * 0.052)))
            f.setWeight(QFont.DemiBold)
            p.setFont(f)
            p.setPen(soft_fg(190))
            p.drawText(
                QRectF(w * 0.3, w * (0.21 if self.due else 0.1), w * 0.63, w * 0.08),
                Qt.AlignRight | Qt.AlignVCenter,
                tr("Exam {w}", w=when(self.exam)),
            )
        f = QFont("Inter")
        f.setPixelSize(max(11, int(w * 0.085)))
        f.setWeight(QFont.Bold)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(
            QRectF(w * 0.1, h * 0.68, w * 0.8, h * 0.1),
            Qt.AlignCenter,
            QFontMetrics(f).elidedText(tr("All cards") if self.back else tr(self.name), Qt.ElideRight, int(w * 0.8)),
        )
        f.setPixelSize(max(10, int(w * 0.062)))
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(soft_fg(150))
        p.drawText(QRectF(w * 0.1, h * 0.77, w * 0.8, h * 0.065), Qt.AlignCenter, count(self.n))
        # how well you know it: a thin bar, full when every card comes back 64 days apart
        bw, bh, bx, by = w * 0.44, max(3.0, w * 0.02), w * 0.28, h * 0.855
        p.setPen(Qt.NoPen)
        p.setBrush(soft_fg(36))
        p.drawRoundedRect(QRectF(bx, by, bw, bh), bh / 2, bh / 2)
        if self.known > 0:
            p.setBrush(soft_fg(210))
            p.drawRoundedRect(QRectF(bx, by, max(bh, bw * self.known), bh), bh / 2, bh / 2)
        p.end()
        self.cache = (key, pm)
        return pm

    def resting(self):
        """The card at rest (shadow, the deck under it, its face, foil), in one image: most frames only add the ghost."""
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), dpr, self.face_key())
        if self.under and self.under[0] == key:
            return self.under[1]
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.Antialiasing)
        q.setRenderHint(QPainter.SmoothPixmapTransform)
        q.translate(self.PAD, self.PAD)
        self.body(q, *self.size(), 0.0)
        q.end()
        self.under = (key, pm)
        return pm

    def face_key(self):
        w, h = self.size()
        return (w, h, self.n, self.due, round(self.known, 2), self.exam, ui_lang(), self.back)

    def body(self, p, w, h, k):
        """Shadow, the deck under the top card, the face and the foil."""
        for i in range(4):  # soft shadow, deeper when lifted
            sp = 2 + i * (2 + 3 * k)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, int(26 - 4 * i)))
            p.drawRoundedRect(
                QRectF(-sp / 2 - 3 * self.tx * k, 4 + sp / 2 + 6 * k - 3 * self.ty * k, w + sp, h + sp / 2),
                w * 0.08,
                w * 0.08,
            )
        depth = 0 if self.n < 2 else 1 if self.n < 4 else 2 if self.n < 10 else 3
        for i in range(depth, 0, -1):  # the rest of the deck under the top card
            o = i * 2.6
            edge = QColor("#1b1b1f") if self.back else QColor(236 - 9 * i, 234 - 9 * i, 228 - 9 * i)
            p.setPen(QPen(QColor(255, 255, 255, 34) if self.back else QColor(0, 0, 0, 46), 1))
            p.setBrush(edge)
            p.drawRoundedRect(QRectF(o, o, w, h), w * 0.07, w * 0.07)
        p.drawPixmap(0, 0, self.face())
        if self.mastered():
            self.foil(p, w, h)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.size()
        k = self.lift
        P = self.PAD
        if k <= 0.001 and not self.tx and not self.ty:  # at rest: one image and the ghost
            p.drawPixmap(0, 0, self.resting())
            p.translate(P, P)
            if not self.flying:
                self.draw_ghost(p, w, h)
            if self.hasFocus():
                p.setPen(QPen(QColor(WHITE), 2.5))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(-4, -4, w + 8, h + 8), w * 0.09, w * 0.09)
            return
        p.translate(P + w / 2, P + h / 2 - 8 * k)
        p.rotate((-1.6 if self.name[:1] < "m" else 1.6) * k)
        p.scale(1 + 0.03 * k, 1 + 0.03 * k)
        if self.tx or self.ty:  # tilt toward the pointer, with perspective
            t = QTransform()
            t.rotate(-self.ty * 9, Qt.XAxis, 900)
            t.rotate(self.tx * 9, Qt.YAxis, 900)
            p.setTransform(t, True)
        p.translate(-w / 2, -h / 2)
        self.body(p, w, h, k)
        if not self.flying:
            self.draw_ghost(p, w, h)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), w * 0.07, w * 0.07)
        if k > 0.01:  # the light the card catches as it tilts
            p.save()
            p.setClipPath(shape)
            c = QPointF(w * (0.5 + 0.55 * self.tx), h * (0.5 + 0.55 * self.ty))
            g = QRadialGradient(c, w * 1.1)
            if self.back:
                g.setColorAt(0, QColor(255, 255, 255, int(46 * k)))
                g.setColorAt(1, QColor(255, 255, 255, 0))
            else:
                g.setColorAt(0, QColor(255, 255, 255, 0))
                g.setColorAt(0.55, QColor(0, 0, 0, 0))
                g.setColorAt(1, QColor(0, 0, 0, int(34 * k)))
            p.fillRect(QRectF(0, 0, w, h), g)
            p.restore()
        if self.hasFocus():
            p.setPen(QPen(QColor(WHITE), 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(-4, -4, w + 8, h + 8), w * 0.09, w * 0.09)

    def foil(self, p, w, h):
        """A mastered deck: the inner frame turns to silver foil, with a glint that runs along it as the card tilts."""
        r = w * 0.07
        fr = QRectF(w * 0.06, w * 0.06, w * 0.88, h - w * 0.12)
        ph = 0.5 + 0.45 * self.tx + 0.25 * self.ty
        g = QLinearGradient(0, 0, w, h)
        for at, c in (
            (0, "#7c7c84"),
            (max(0, ph - 0.2), "#d4d4db"),
            (min(1, max(0.01, ph)), "#ffffff"),
            (min(1, ph + 0.2), "#5f5f67"),
            (1, "#b4b4bc"),
        ):
            g.setColorAt(at, QColor(c))
        p.setPen(QPen(QBrush(g), 3.2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(fr, r * 0.6, r * 0.6)
        st = QPainterPath()
        cx, cy, a_ = w / 2, h * 0.925, w * 0.035  # a small four-point star under the bar
        st.moveTo(cx, cy - a_)
        st.quadTo(cx, cy, cx + a_, cy)
        st.quadTo(cx, cy, cx, cy + a_)
        st.quadTo(cx, cy, cx - a_, cy)
        st.quadTo(cx, cy, cx, cy - a_)
        p.fillPath(st, QBrush(g))

    def draw_ghost(self, p, w, h):
        """The card's ghost, alive: it bobs, its eyes follow your pointer, it blinks, and says boo when you point at its card."""
        gw = w * 0.5
        tilt, lx, ly, boo = self.pose
        e = time.monotonic() + self.t0
        bob = math.sin(e * 1.6) * gw * 0.025 if motion() else 0
        c = self.mapFromGlobal(QCursor.pos())
        d = QPointF(c) - QPointF(self.PAD + w / 2, self.PAD + h * 0.4)
        n = max(1.0, QLineF(QPointF(), d).length())
        look = (
            (d.x() / n * min(1, n / 160), d.y() / n * min(1, n / 160))
            if self.lift > 0.05 or self.hasFocus()
            else (lx, ly)
        )
        m = QTransform()
        m.translate(w / 2, h * 0.43 + bob)
        m.rotate(tilt * (1 - 0.6 * self.lift))
        m.translate(-gw / 2, -gw * 0.55)
        m.scale(gw, gw * 1.1)
        m2 = QTransform(m)
        m2.translate(0, 0.36 * (1 - (1 - self.blink * 0.85)))
        m2.scale(1, 1 - self.blink * 0.85)  # squash the eyes shut for a blink
        say = max(boo, 0.9 * self.lift)
        if self.back:
            mascot(p, m, look, say)
        else:
            dark = QLinearGradient(m.map(QPointF(0.2, 0)), m.map(QPointF(0.8, 1)))
            dark.setColorAt(0, QColor("#3a3a40"))
            dark.setColorAt(1, QColor("#121214"))
            p.fillPath(m.map(GP), dark)
            p.setBrush(QColor("#f6f5f1"))
            mascot(p, m if self.blink == 0 else m2, look, say, body=False)


class Grid(QWidget):
    """Lays its tiles out in as many columns as fit, and re-flows when the window is resized."""

    def __init__(self, tiles=(), item=None, gap=16, stretch=True):
        super().__init__()
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setSpacing(gap)
        self.tiles, self.cols = list(tiles), 0
        self.item, self.gap, self.stretch = item, gap, stretch
        if not stretch:
            self.g.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.flow()

    def flow(self):
        iw, ih = self.item or (Tile.W, Tile.H)
        cols = max(1, (self.width() + self.gap) // (iw + self.gap)) if self.width() > 50 else 3
        if cols == self.cols and self.g.count() == len(self.tiles):
            return
        self.cols = cols
        while self.g.count():
            self.g.takeAt(0)
        for i, t in enumerate(self.tiles):
            self.g.addWidget(t, i // cols, i % cols)
        for c in range(12):
            self.g.setColumnStretch(c, 1 if c < cols and self.stretch else 0)
        rows = (len(self.tiles) + cols - 1) // cols
        self.setFixedHeight(max(0, rows * ih + (rows - 1) * self.gap))

    def resizeEvent(self, e):
        self.flow()
        super().resizeEvent(e)


class Library(QWidget):
    """All your cards as flashcards, grouped by topic or by your own categories. Open one to see everything on it."""

    EVERY = "*"  # the 'All cards' deck

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.sel = None
        self.fresh = set()
        self.blobs = {}
        self.cat = None
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 8, 32, 24)
        v.setSpacing(8)
        bar = QHBoxLayout()
        bar.setSpacing(16)
        self.count = L("", "h2", False)
        bar.addWidget(self.count)
        self.hint = L("Click to flip  ·  right-click for more", "mut", False)
        self.setFocusPolicy(Qt.StrongFocus)
        bar.addWidget(self.hint, 0, Qt.AlignBottom)
        bar.addStretch()
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr("Search your cards   /"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(220)
        self.search.setMaximumWidth(340)
        self.deb = QTimer(self)
        self.deb.setSingleShot(True)
        self.deb.setInterval(150)  # wait for a pause in typing
        self.deb.timeout.connect(lambda: self.refresh(self.win.cards))
        self.search.textChanged.connect(lambda _: self.deb.start())
        self.back = QPushButton(tr("←  All cards"))
        self.back.setObjectName("link")
        self.back.setCursor(Qt.PointingHandCursor)
        self.back.clicked.connect(self.close_card)
        self.sort = QComboBox()
        self.sort.setMinimumWidth(200)
        for n_, k_ in (("Newest first", "new"), ("Oldest first", "old"), ("A to Z", "az"), ("Least reviewed", "seen")):
            self.sort.addItem(tr(n_), k_)
        self.sort.setCurrentIndex(max(0, self.sort.findData(cfg("sort", "new"))))
        self.sort.setToolTip(tr("Sort"))
        self.sort.currentIndexChanged.connect(
            lambda _: (S.setValue("sort", self.sort.currentData()), self.refresh(self.win.cards))
        )
        self.fold = QPushButton()
        self.fold.setObjectName("link")
        self.fold.setCursor(Qt.PointingHandCursor)
        self.fold.clicked.connect(self.fold_all)
        self.up = QPushButton(tr("←  Decks"))
        self.up.setObjectName("link")
        self.up.setCursor(Qt.PointingHandCursor)
        self.up.clicked.connect(self.decks)
        self.up.setToolTip(tr("Esc"))
        self.study = QPushButton()
        self.study.setObjectName("study")
        self.study.setCursor(Qt.PointingHandCursor)
        self.study.clicked.connect(self.study_here)
        self.examb = QPushButton()
        self.examb.setObjectName("link")
        self.examb.setCursor(Qt.PointingHandCursor)
        self.examb.clicked.connect(lambda: self.pick_exam(self.cat))
        self.back.setToolTip(tr("Esc"))
        bar.insertWidget(0, self.up)
        bar.addWidget(self.back)
        bar.addWidget(self.examb)
        bar.addWidget(self.study)
        bar.addWidget(self.fold)
        bar.addWidget(self.sort)
        bar.addWidget(self.search)
        v.addLayout(bar)
        self.origin = None
        try:
            self.folded = set(json.loads(cfg("folded", "[]")))
        except Exception:
            self.folded = set()
        self.chipbox = QScrollArea()
        self.chipbox.setFrameShape(QFrame.NoFrame)
        self.chipbox.setWidgetResizable(True)
        self.chipbox.setFixedHeight(48)
        self.chipbox.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chipbox.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.chipbox.viewport().setAutoFillBackground(False)
        cw = QWidget()
        cw.setObjectName("page")
        self.chips = QHBoxLayout(cw)
        self.chips.setContentsMargins(0, 0, 0, 0)
        self.chips.setSpacing(8)
        self.chipbox.setWidget(cw)
        v.addWidget(self.chipbox)
        self.pages = QStackedWidget()
        self.gridcol = Col()
        self.gridcol.v.setSpacing(16)
        self.detail = Col()
        self.pages.addWidget(self.gridcol)
        self.pages.addWidget(self.detail)
        v.addWidget(self.pages, 1)
        QShortcut(
            QKeySequence(Qt.Key_Escape),
            self,
            lambda: self.close_card() if self.sel else self.search.clear() if self.search.text() else self.decks(),
        )

    def blob(self, c):
        if c["id"] not in self.blobs:
            self.blobs[c["id"]] = json.dumps(c, ensure_ascii=False).lower()
        return self.blobs[c["id"]]

    def chip(self, name, n):
        b = QPushButton(f"{tr('All') if name == self.EVERY else tr(name)}  {n}")
        b.setObjectName("chip")
        b.setCheckable(True)
        b.setChecked(name == self.cat)
        b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=False: self.pick_cat(name))
        self.chips.addWidget(b)

    def pick_cat(self, name):
        self.cat = name
        self.refresh(self.win.cards)

    def refresh(self, cards, open_id=None, fresh=()):
        """Three views: the deck (one playing card per category), one category's flashcards, or all of them."""
        if fresh:
            self.fresh = set(fresh)
            gs_new = {group_of(c) for c in cards if c["id"] in self.fresh}
            self.cat = gs_new.pop() if len(gs_new) == 1 else self.EVERY  # open where the new cards went
        if open_id:
            self.sel = open_id
        if self.sel not in {c["id"] for c in cards}:
            self.sel = None
        gs = groups(cards)
        names = [g for g, _ in gs]
        if self.cat not in (None, self.EVERY) and self.cat not in names:
            self.cat = None
        q = self.search.text().strip().lower()
        deck = self.cat is None and not q and bool(cards)
        inside = self.cat is not None and not self.sel
        n = len(cards)
        self.count.setText(
            tr("My cards")
            if deck or not cards
            else count(n) if q else tr("All cards") if self.cat == self.EVERY else tr(self.cat)
        )
        self.count.setObjectName("h2" if deck or not cards else "h2plain")
        repolish(self.count)
        self.hint.setText(tr("Pick a deck to see its cards") if deck else tr("Click to flip  ·  right-click for more"))
        self.search.setVisible(bool(cards) and not self.sel)
        self.back.setVisible(bool(self.sel))
        self.hint.setVisible(bool(cards) and not self.sel and (deck or self.width() > 1500))
        self.up.setVisible(inside)
        self.chipbox.setVisible(inside and bool(cards))
        self.sort.setVisible(bool(cards) and not self.sel and not deck)
        info = deck_info(cards)
        pool = cards if self.cat == self.EVERY else [c for c in cards if group_of(c) == self.cat]
        ndue = len(due_cards(pool)) if inside else 0
        self.study.setText(tr("Study  ·  {n} due", n=ndue) if ndue else tr("Practice"))
        self.study.setVisible(inside and bool(pool) and not q)
        self.study.setToolTip(tr("Review this deck's cards on Today"))
        uni = study_mode() == "university" and inside and self.cat not in (None, self.EVERY)
        if uni:
            ex = exams().get(self.cat)
            n_ = exam_in(self.cat)
            self.examb.setText(
                tr("Exam {d}  ·  {w}", d=day_text(datetime.date.fromisoformat(ex)), w=when(n_))
                if ex and n_ is not None
                else tr("Set exam date")
            )
        self.examb.setVisible(uni)
        view = (self.cat, bool(q), bool(self.sel))
        dealt = view != getattr(self, "view", None)
        self.view = view
        if self.sel:
            self.detail.clear()
            self.show_card(next(c for c in cards if c["id"] == self.sel))
            self.pages.setCurrentIndex(1)
            return
        wipe(self.chips)
        self.chip(self.EVERY, n)
        for g, k in gs:
            self.chip(g, k)
        self.chips.addStretch()
        self.pages.setCurrentIndex(0)
        self.gridcol.clear()
        self.flat = []
        self.fold.setVisible(False)
        if not cards:
            self.gridcol.v.addWidget(
                L("Nothing here yet. Talk to Echo in New card and your flashcards show up here.", "mut")
            )
            b = QPushButton(tr("Make a card"))
            b.setObjectName("pri")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda: self.win.go(1))
            self.gridcol.v.addWidget(b, 0, Qt.AlignLeft)
            self.gridcol.v.addWidget(Art())
            return
        if deck:  # the deck: All cards first, then one card per category
            alld = len(due_cards(cards))
            self.flat = [DeckCard(self.EVERY, n, self, back=True, due=alld, known=mastery(cards))] + [
                DeckCard(
                    g,
                    k,
                    self,
                    due=info[g][1],
                    known=info[g][2],
                    exam=exam_in(g) if study_mode() == "university" else None,
                )
                for g, k in gs
            ]
            w, h = DeckCard.size()
            self.gridcol.v.addWidget(
                Grid(self.flat, item=(w + 2 * DeckCard.PAD, h + 2 * DeckCard.PAD), gap=8, stretch=False)
            )
            if dealt:
                deal(self.flat, dy=-40)
            return
        shown = [
            c
            for c in cards
            if (not q or q in self.blob(c)) and (self.cat in (None, self.EVERY) or group_of(c) == self.cat)
        ]
        how = self.sort.currentData()
        shown.sort(
            key={
                "new": lambda c: -c.get("created", 0),
                "old": lambda c: c.get("created", 0),
                "az": lambda c: c["title"].lower(),
                "seen": lambda c: (c.get("seen", 0), -c.get("created", 0)),
            }[how]
        )

        def tile(c):
            x = Tile(c, self, c["id"] in self.fresh)
            self.flat.append(x)
            return x

        sectioned = self.cat == self.EVERY and not q and len(gs) > 1
        self.fold.setVisible(sectioned)
        self.fold.setText(tr("Open all" if self.folded >= set(names) else "Fold all"))
        if sectioned:  # all cards: one section per group; click its name to fold it
            for g, k in gs:
                hb = QPushButton(("▸  " if g in self.folded else "▾  ") + tr(g))
                hb.setObjectName("sechead")
                hb.setCursor(Qt.PointingHandCursor)
                hb.clicked.connect(lambda _=False, g=g: self.toggle_fold(g))
                hb.setFocusPolicy(Qt.NoFocus)
                hd = QHBoxLayout()
                hd.setSpacing(16)
                hd.addWidget(hb)
                hd.addWidget(L(count(k), "mut", False), 0, Qt.AlignVCenter)
                hd.addStretch()
                self.gridcol.v.addLayout(hd)
                if g not in self.folded:
                    self.gridcol.v.addWidget(Grid(tile(c) for c in shown if group_of(c) == g))
        elif shown:
            self.gridcol.v.addWidget(Grid(tile(c) for c in shown))
        else:
            self.gridcol.v.addWidget(L("Nothing found. Try another word.", "mut"))
        if dealt:
            deal(self.flat[:30], origin=self.origin)
        self.origin = None

    def open_deck(self, name, origin=None):
        self.cat = name
        self.sel = None
        self.origin = origin
        self.refresh(self.win.cards)
        if self.flat:
            self.flat[0].setFocus()

    def fly_open(self, card):
        """Its ghost flies toward you, the deck opens while it passes, and its cards are dealt out from where the deck was."""
        origin = card.mapToGlobal(card.rect().center())
        if not motion() or getattr(self, "_zoom", None) is not None:
            self.open_deck(card.name, origin)
            return
        box = card.ghost_box()
        tl = card.mapTo(self.win.fr, box.topLeft().toPoint())
        box.moveTopLeft(QPointF(tl))
        card.flying = True
        card.update()

        def mid():
            self._zoom = None
            self.open_deck(card.name, origin)

        self._zoom = GhostZoom(self.win, box, card.back, card.pose, mid)

    def decks(self):
        self.cat = None
        self.sel = None
        self.search.clear()
        self.refresh(self.win.cards)

    def study_here(self):
        self.study_deck(self.cat)

    def study_deck(self, g):
        pool = self.win.cards if g in (None, self.EVERY) else [c for c in self.win.cards if group_of(c) == g]
        self.win.study(None if g in (None, self.EVERY) else g, extra=not due_cards(pool))

    def deck_menu(self, card, at):
        """Right-click on a deck: study it, set its exam date, rename it."""
        g = card.name
        m = QMenu(self)
        m.addAction(tr("Study  ·  {n} due", n=card.due) if card.due else tr("Practice"), lambda: self.study_deck(g))
        m.addAction(tr("Open"), lambda: self.fly_open(card))
        if g != self.EVERY:
            if study_mode() == "university":
                m.addAction(tr("Exam date…"), lambda: self.pick_exam(g))
            if g not in (GENERAL, UNSORTED):
                m.addAction(tr("Rename…"), lambda: self.rename(g))
        m.exec(at)

    def pick_exam(self, g):
        if g in (None, self.EVERY):
            return
        d = pick_date(self, tr("When is the {g} exam?", g=tr(g)), exams().get(g, ""))
        if d is None:
            return
        set_exam(g, d)
        self.refresh(self.win.cards)
        self.win.toast(tr("Exam set: {g}, {w}", g=tr(g), w=when(exam_in(g))) if d else "Exam date removed")

    def rename(self, g):
        name, ok = QInputDialog.getText(self, tr("Rename…").rstrip("…"), tr("New name:"), text=tr(g))
        name = " ".join(name.split())[:30]
        if not ok or not name or name == g:
            return
        for c in self.win.cards:
            if group_of(c) == g:
                c["cat"] = name
        ex = exams().get(g)
        if ex:
            set_exam(g)
            set_exam(name, ex)
        if g in self.folded:
            self.folded ^= {g, name}
            S.setValue("folded", json.dumps(sorted(self.folded)))
        save_cards(self.win.cards)
        self.blobs.clear()
        self.cat = name if self.cat == g else self.cat
        self.refresh(self.win.cards)
        self.win.toast(tr("Renamed to {g}", g=name))

    def toggle_fold(self, g):
        self.folded ^= {g}
        S.setValue("folded", json.dumps(sorted(self.folded)))
        self.refresh(self.win.cards)

    def fold_all(self):
        names = {g for g, _ in groups(self.win.cards)}
        self.folded = set() if self.folded >= names else names
        S.setValue("folded", json.dumps(sorted(self.folded)))
        self.refresh(self.win.cards)

    def step(self, tile, key):
        """Arrow keys: left/right walk the cards in order, up/down jump a row."""
        if tile not in self.flat:
            return
        grid = tile.parentWidget()
        cols = getattr(grid, "cols", 1) or 1
        d = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -cols, Qt.Key_Down: cols}[key]
        j = max(0, min(len(self.flat) - 1, self.flat.index(tile) + d))
        self.flat[j].setFocus()
        self.gridcol.ensureWidgetVisible(self.flat[j], 0, 40)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Down, Qt.Key_Right) and self.flat and not self.sel:
            self.flat[0].setFocus()
        elif e.key() == Qt.Key_Slash and not self.sel:
            self.search.setFocus()
        else:
            super().keyPressEvent(e)

    def open(self, i):
        self.sel = i
        self.win.seen(i)
        self.refresh(self.win.cards)

    def close_card(self):
        self.sel = None
        self.refresh(self.win.cards)

    def find(self, q):
        self.sel = None
        self.cat = None
        self.search.setText(q)
        self.refresh(self.win.cards)

    def menu(self, c, at):
        """Right-click on a card: open, move to a category, delete."""
        m = QMenu(self)
        m.addAction(tr("Open"), lambda: self.open(c["id"]))
        mv = m.addMenu(tr("Move to"))
        for g, _ in groups(self.win.cards):
            if g != group_of(c):
                mv.addAction(tr(g), lambda g=g: self.win.set_cat(c["id"], g))
        mv.addSeparator()
        mv.addAction(
            tr("New course…" if study_mode() == "university" else "New category…"), lambda: self.new_cat(c["id"])
        )
        if c.get("cat") and group_mode() == "auto":
            m.addAction(
                tr("Back to AI topic ({g})", g=tr(c.get("topic") or GENERAL)), lambda: self.win.set_cat(c["id"], "")
            )
        m.addSeparator()
        m.addAction(tr("Delete"), lambda: self.win.delete(c["id"]))
        m.exec(at)

    def new_cat(self, i):
        uni = study_mode() == "university"
        name, ok = QInputDialog.getText(
            self,
            tr("New course…" if uni else "New category…").rstrip("…"),
            tr("Name of the course:" if uni else "Name of the category:"),
        )
        if ok and name.strip():
            self.win.set_cat(i, " ".join(name.split())[:30])

    def show_card(self, c):
        d = self.detail
        top = QHBoxLayout()
        top.addWidget(L(c["title"], "h2"), 1)
        box = QComboBox()
        box.setEditable(True)
        box.setInsertPolicy(QComboBox.NoInsert)
        box.setMinimumWidth(190)
        box.setToolTip(
            tr(
                "Pick a course, or type a new one and press Enter"
                if study_mode() == "university"
                else "Pick a category, or type a new one and press Enter"
            )
        )
        gs = [g for g, _ in groups(self.win.cards)]
        for g in gs:
            box.addItem(tr(g), g)
        box.setCurrentText(tr(group_of(c)))
        box.lineEdit().setPlaceholderText(tr(cat_word()))
        key = lambda txt: next((g for g in gs if tr(g) == txt), " ".join(txt.split())[:30])
        box.textActivated.connect(
            lambda t, i=c["id"]: self.win.set_cat(i, key(t)) if t.strip() and key(t) != group_of(c) else None
        )
        top.addWidget(L(cat_word(), "label", False), 0, Qt.AlignVCenter)
        top.addWidget(box, 0, Qt.AlignVCenter)
        d.v.addLayout(top)
        meta = (
            [tr("Made on {d}", d=day_text(datetime.date.fromtimestamp(c["created"]), year=True))]
            if c.get("created")
            else []
        )
        d.v.addWidget(L("  ·  ".join(meta + [back_text(c)]), "is", False))
        f = QFrame()
        f.setObjectName("card")
        fv = QVBoxLayout(f)
        fv.setContentsMargins(28, 24, 28, 24)
        fv.setSpacing(10)  # the card itself, both sides
        fv.addWidget(caps("Question", "kicker"))
        fv.addWidget(L(c["front"], "q"))
        fv.addSpacing(10)
        fv.addWidget(caps("Answer", "kicker"))
        fv.addWidget(L(c["back"], "ans"))
        d.v.addSpacing(8)
        d.v.addWidget(f)
        if c.get("fix"):
            d.section("Heads up")
            d.card(L(c["fix"], "body"), pad=(24, 16, 24, 16))
        if c.get("reasoning"):
            d.section("Your notes" if c.get("simple") else "Why it's true")
            d.card(L(c["reasoning"], "body"), pad=(24, 16, 24, 16))
        if c.get("questions"):
            d.section("Go deeper")
            d.card(*[QA(x["q"], x["a"], i == 0) for i, x in enumerate(c["questions"])], pad=(24, 0, 24, 0))
        elif c.get("q_pending"):
            d.section("Go deeper")
            d.card(L("Writing a few questions to go deeper…", "mut"), pad=(24, 16, 24, 16))
        dl = QPushButton(tr("Delete card"))
        dl.setObjectName("danger")
        dl.setCursor(Qt.PointingHandCursor)
        dl.setToolTip(tr("You can undo this"))
        dl.clicked.connect(lambda _=False, i=c["id"]: self.win.delete(i))
        r = QHBoxLayout()
        r.addStretch()
        r.addWidget(dl)
        d.v.addSpacing(4)
        d.v.addLayout(r)
