"""The daily loop on screen: the streak chip in the top bar and the daily-goal bar on Today."""

import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QTransform
from PySide6.QtWidgets import QWidget

from echo_app.config import motion
from echo_app.i18n import tr
from echo_app.ui.art import GP, flame, flame_path, snowflake
from echo_app.ui.fx import Ticker, ease_out, ease_out_back

TRACK, FULL = QColor(255, 255, 255, 46), QColor(255, 255, 255)


def ring(p, c, r, k, width=3.0, track=TRACK, fill=FULL):
    """A progress ring, k from 0 to 1, starting at 12 o'clock. Full: a disc with a check."""
    p.save()
    p.setBrush(Qt.NoBrush)
    if k >= 1:
        p.setPen(Qt.NoPen)
        p.setBrush(fill)
        p.drawEllipse(c, r + width / 2, r + width / 2)
        p.setPen(QPen(QColor(18, 18, 20), max(1.6, width * 0.75), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([c + QPointF(-r * 0.45, 0), c + QPointF(-r * 0.1, r * 0.38), c + QPointF(r * 0.5, -r * 0.38)])
    else:
        p.setPen(QPen(track, width))
        p.drawEllipse(c, r, r)
        if k > 0:
            p.setPen(QPen(fill, width, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), 90 * 16, -int(360 * 16 * k))
    p.restore()


class StreakChip(QWidget):
    """Top bar: the streak flame and its number, and a ring that fills with today's XP. Click it for your progress.

    The flame is lit once you've reviewed a card today; until then it's an outline. When the streak grows the flame
    flares up and the number rolls over to the new one."""

    clicked = Signal()

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(34)
        self.shown_n, self.old_n, self.roll_t0 = 0, 0, 0.0
        self.shown_k, self.goal_k = 0.0, 0.0
        self.flare_t0, self.t = -10.0, 0.0
        self.refresh(animate=False)

    def _font(self):
        f = QFont("Inter")
        f.setPixelSize(17)
        f.setWeight(QFont.Bold)
        return f

    def refresh(self, animate=True):
        pg = self.win.progress
        n, k = pg.streak, min(1.0, pg.xp_today() / max(1, pg.goal))
        if n != self.shown_n:
            self.old_n, self.shown_n, self.roll_t0 = self.shown_n, n, time.monotonic() if animate else 0.0
        self.goal_k = k
        if not animate or not motion():
            self.shown_k = k
        w = 16 + 18 + 6 + QFontMetrics(self._font()).horizontalAdvance(str(max(n, self.old_n))) + 14 + 24 + 12
        self.setFixedWidth(int(w))
        self.setToolTip(
            tr("{n}-day streak", n=n)
            + "  ·  "
            + tr("{x} of {g} XP today", x=pg.xp_today(), g=pg.goal)
            + ("" if pg.done_today() else "  ·  " + tr("Review a card to keep it going"))
        )
        self._run()
        self.update()

    def flare(self):
        """The flame flares up: the streak just grew."""
        self.flare_t0 = time.monotonic()
        self._run()

    def _run(self):
        if motion():
            Ticker.get().add(id(self), self._tick, 60)

    def _tick(self, now, dt):
        self.t += dt
        self.shown_k += (self.goal_k - self.shown_k) * min(1.0, 7 * dt)
        busy = (
            now - self.flare_t0 < 2.6
            or now - self.roll_t0 < 0.7
            or abs(self.goal_k - self.shown_k) > 0.002
            or self.underMouse()
        )
        self.update()
        if not busy:
            self.shown_k = self.goal_k
            return False

    def enterEvent(self, e):
        self._run()
        self.update()

    def leaveEvent(self, e):
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()
            self.win.show_progress()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pg, now = self.win.progress, time.monotonic()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(QColor(255, 255, 255, 30 if self.underMouse() else 16))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        fl = now - self.flare_t0
        pop = 1 + 0.35 * math.sin(math.pi * min(1.0, fl / 0.5)) if fl < 0.5 else 1.0
        fr = QRectF(14, 7, 16, 20)
        p.save()
        p.translate(fr.center().x(), fr.bottom())
        p.scale(pop, pop)
        p.translate(-fr.center().x(), -fr.bottom())
        lit = pg.done_today()
        flame(p, fr, self.t if (fl < 2.6 or self.underMouse()) else 0.0, lit=lit)
        p.restore()
        if fl < 1.2 and motion():  # a halo as it flares
            g = 1 - fl / 1.2
            p.setPen(QPen(QColor(255, 255, 255, int(120 * g)), 1.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(fr.center(), 10 + 14 * (1 - g), 10 + 14 * (1 - g))
        f = self._font()
        p.setFont(f)
        x0 = 38
        roll = ease_out((now - self.roll_t0) / 0.6) if self.roll_t0 else 1.0
        tr_ = QRectF(x0, 0, self.width() - x0 - 40, self.height())
        p.save()
        p.setClipRect(QRectF(x0 - 2, 4, tr_.width() + 4, self.height() - 8))
        p.setPen(QColor(255, 255, 255) if lit else QColor(255, 255, 255, 170))
        if roll < 1:
            p.drawText(tr_.translated(0, -self.height() * roll), Qt.AlignVCenter | Qt.AlignLeft, str(self.old_n))
            p.drawText(tr_.translated(0, self.height() * (1 - roll)), Qt.AlignVCenter | Qt.AlignLeft, str(self.shown_n))
        else:
            p.drawText(tr_, Qt.AlignVCenter | Qt.AlignLeft, str(self.shown_n))
        p.restore()
        ring(p, QPointF(self.width() - 22, self.height() / 2), 8.5, self.shown_k if self.shown_k < 0.999 else 1.0, 3)


class GoalBar(QWidget):
    """Today's goal as a bar that fills with XP, like the progress bar at the top of a Duolingo lesson.
    A band of light runs along the filled part; reaching the goal fills it with a flash."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setFixedHeight(34)
        self.k = self.goal_k = 0.0
        self.flash_t0, self.t, self.changed = -10.0, 0.0, -10.0
        self.combo, self.combo_t0 = 0, -10.0
        self.refresh(animate=False)

    def refresh(self, animate=True, combo=0):
        pg = self.win.progress
        self.goal_k = min(1.0, pg.xp_today() / max(1, pg.goal))
        if combo >= 3 and combo != self.combo:
            self.combo_t0 = time.monotonic()
        self.combo = combo
        if not animate or not motion():
            self.k = self.goal_k
        else:
            self._run()
        self.update()

    def flash(self):
        self.flash_t0 = time.monotonic()
        self._run()

    def _run(self):
        self.changed = time.monotonic()
        if motion():
            Ticker.get().add(id(self), self._tick, 60)

    def _tick(self, now, dt):
        self.t += dt
        self.k += (self.goal_k - self.k) * min(1.0, 6 * dt)
        self.update()
        if abs(self.goal_k - self.k) < 0.002 and now - self.changed > 3.5:  # the light runs a while after a change
            self.k = self.goal_k
            return False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pg, now = self.win.progress, time.monotonic()
        f = QFont("Inter")
        f.setPixelSize(13)
        f.setWeight(QFont.Bold)
        p.setFont(f)
        done = self.goal_k >= 1
        label = tr("Daily goal reached") if done else tr("Daily goal")
        p.setPen(QColor(255, 255, 255, 200))
        p.drawText(QRectF(0, 0, self.width(), 14), Qt.AlignLeft | Qt.AlignVCenter, label.upper())
        right = tr("{x} / {g} XP", x=pg.xp_today(), g=pg.goal)
        p.drawText(QRectF(0, 0, self.width(), 14), Qt.AlignRight | Qt.AlignVCenter, right)
        if self.combo >= 3:  # a run of right answers
            ck = now - self.combo_t0
            pop = ease_out_back(min(1.0, ck / 0.35)) if ck < 0.35 else 1.0
            txt = tr("{n} in a row", n=self.combo)
            fm = QFontMetrics(f)
            x = fm.horizontalAdvance(label.upper()) + 14
            bw = fm.horizontalAdvance(txt) + 16
            p.save()
            p.translate(x + bw / 2, 7)
            p.scale(pop, pop)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawRoundedRect(QRectF(-bw / 2, -9, bw, 18), 9, 9)
            p.setPen(QColor(18, 18, 20))
            p.drawText(QRectF(-bw / 2, -9, bw, 18), Qt.AlignCenter, txt)
            p.restore()
        bar = QRectF(0, 20, self.width(), 12)
        track = QPainterPath()
        track.addRoundedRect(bar, 6, 6)
        p.fillPath(track, QColor(255, 255, 255, 30))
        if self.k > 0.001:
            fill = QPainterPath()
            fill.addRoundedRect(QRectF(bar.left(), bar.top(), max(12.0, bar.width() * self.k), bar.height()), 6, 6)
            p.fillPath(fill, QColor(255, 255, 255))
            p.save()
            p.setClipPath(fill)
            p.fillRect(QRectF(bar.left(), bar.top() + 2, bar.width(), 3), QColor(255, 255, 255, 120).darker(103))
            x = (self.t * 220) % (bar.width() + 240) - 120  # the band of light
            g = QLinearGradient(x - 60, 0, x + 60, 0)
            g.setColorAt(0, QColor(170, 170, 178, 0))
            g.setColorAt(0.5, QColor(170, 170, 178, 120))
            g.setColorAt(1, QColor(170, 170, 178, 0))
            p.fillRect(bar, g)
            p.restore()
        fl = now - self.flash_t0
        if fl < 1.0:
            p.setPen(QPen(QColor(255, 255, 255, int(200 * (1 - fl))), 2))
            p.setBrush(Qt.NoBrush)
            grow = 6 * ease_out(fl)
            p.drawRoundedRect(bar.adjusted(-grow, -grow, grow, grow), 6 + grow, 6 + grow)


def freezes(p, at, n, held, r=7.0):
    """n snowflakes, `held` of them bright: the streak freezes you hold."""
    for i in range(n):
        snowflake(p, at + QPointF(i * (r * 2 + 8), 0), r, QColor(255, 255, 255, 235 if i < held else 60))


# ---------- banners: a goal reached, an achievement, a level ----------
def medal(p, c, r, kind, lit=True):
    """The round badge on banners and in the achievements grid. kind: goal, streak, freeze, level, or an achievement id."""
    p.save()
    if lit:
        g = QLinearGradient(c.x() - r, c.y() - r, c.x() + r, c.y() + r)
        g.setColorAt(0, QColor("#ffffff"))
        g.setColorAt(1, QColor("#bdbdc4"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
    else:
        p.setPen(QPen(QColor(255, 255, 255, 60), 1.5))
        p.setBrush(QColor(255, 255, 255, 10))
    p.drawEllipse(c, r, r)
    ink = QColor(18, 18, 20) if lit else QColor(255, 255, 255, 90)
    box = QRectF(c.x() - r * 0.55, c.y() - r * 0.6, r * 1.1, r * 1.2)
    if kind == "goal" or kind == "goal_first":  # a target with a check
        p.setPen(QPen(ink, max(2.0, r * 0.12)))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, r * 0.52, r * 0.52)
        p.setPen(QPen(ink, max(2.0, r * 0.13), Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolyline([c + QPointF(-r * 0.24, 0), c + QPointF(-r * 0.05, r * 0.2), c + QPointF(r * 0.28, -r * 0.2)])
    elif kind.startswith("streak") or kind == "streak":
        inner = QRectF(c.x() - r * 0.4, c.y() - r * 0.52, r * 0.8, r * 1.0)
        flame_dark(p, inner) if lit else flame(p, inner, 0.0, lit=False)
    elif kind == "freeze":
        snowflake(p, c, r * 0.5, ink)
    else:  # a little ghost, the same for every other medal
        t = QTransform()
        t.translate(box.left() + box.width() * 0.08, box.top() + box.height() * 0.05)
        t.scale(box.width() * 0.84, box.height() * 0.84)
        p.fillPath(t.map(GP), ink)
    p.restore()


def flame_dark(p, r):
    """A dark flame, for a light badge."""
    p.fillPath(flame_path(r), QColor(18, 18, 20))


class Banner(QWidget):
    """A card that drops in under the top bar to say something worth celebrating, then rises away.
    Several in a row wait their turn. Click one to see your progress."""

    W, H = 460, 84

    def __init__(self, win):
        super().__init__(win.fr)
        self.win, self.queue, self.cur, self.t0 = win, [], None, 0.0
        self.setCursor(Qt.PointingHandCursor)
        self.hide()

    def say(self, title, line, kind="medal"):
        self.queue.append((title, line, kind))
        if self.cur is None:
            self._next()

    def covered(self):
        """The welcome, the shortcuts or your progress is open: banners wait until it closes."""
        o = getattr(self.win, "over", None)
        return o is not None and o.isVisible()

    def _next(self):
        if not self.queue:
            self.cur = None
            self.hide()
            return False
        if self.covered():
            self.cur = None
            self.hide()
            QTimer.singleShot(700, lambda: self._next() if self.cur is None else None)
            return False
        self.cur, self.t0 = self.queue.pop(0), time.monotonic()
        self.resize(min(self.W, self.parentWidget().width() - 40), self.H + 20)
        self.show()
        self.raise_()
        Ticker.get().add(id(self), self._tick, 60)

    def hold(self):
        return 2.6 if motion() else 3.2

    def _tick(self, now, dt):
        if self.covered():  # wait, without losing its place
            self.hide()
            self.t0 += dt
            return
        if not self.isVisible():
            self.show()
            self.raise_()
        k = now - self.t0
        pw = self.parentWidget().width()
        top = self.win.bar.height() + 10 if getattr(self.win, "bar", None) else 64
        if not motion():
            self.move((pw - self.width()) // 2, top)
        else:
            enter = ease_out_back(min(1.0, k / 0.42))
            leave = ease_out(max(0.0, (k - 0.42 - self.hold()) / 0.35))
            self.move((pw - self.width()) // 2, int(top - 40 * (1 - enter) - 70 * leave))
        self.update()
        if k > 0.42 + self.hold() + 0.35:
            return self._next()

    def mouseReleaseEvent(self, e):
        self.queue.clear()
        self.t0 = time.monotonic() - 0.42 - self.hold()
        self.win.show_progress()

    def paintEvent(self, e):
        if not self.cur:
            return
        title, line, kind = self.cur
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = time.monotonic() - self.t0
        fade = 1 - ease_out(max(0.0, (k - 0.42 - self.hold()) / 0.35)) if motion() else 1.0
        p.setOpacity(fade)
        r = QRectF(6, 4, self.width() - 12, self.H)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 120))
        p.drawRoundedRect(r.translated(0, 6), 22, 22)
        card = QPainterPath()
        card.addRoundedRect(r, 22, 22)
        p.fillPath(card, QColor(30, 30, 34))
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawPath(card)
        if motion() and k < 1.2:  # a shine passes over it as it lands
            x = r.left() + (r.width() + 200) * ease_out(k / 1.2) - 100
            g = QLinearGradient(x - 80, 0, x + 80, 0)
            g.setColorAt(0, QColor(255, 255, 255, 0))
            g.setColorAt(0.5, QColor(255, 255, 255, 40))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.fillPath(card, g)
        pop = ease_out_back(min(1.0, k / 0.5)) if motion() else 1.0
        c = QPointF(r.left() + 44, r.center().y())
        p.save()
        p.translate(c)
        p.scale(pop, pop)
        p.translate(-c)
        medal(p, c, 26, kind)
        p.restore()
        f = QFont("Inter")
        f.setPixelSize(18)
        f.setWeight(QFont.Bold)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        x0 = r.left() + 84
        p.drawText(
            QRectF(x0, r.top() + 14, r.width() - 100, 26),
            Qt.AlignLeft | Qt.AlignVCenter,
            QFontMetrics(f).elidedText(title, Qt.ElideRight, int(r.width() - 100)),
        )
        f.setPixelSize(14)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(200, 200, 206))
        p.drawText(
            QRectF(x0, r.top() + 42, r.width() - 100, 24),
            Qt.AlignLeft | Qt.AlignVCenter,
            QFontMetrics(f).elidedText(line, Qt.ElideRight, int(r.width() - 100)),
        )


class Stat(QWidget):
    """A number and what it means, for the end of a session: 12 cards, 92% right, 140 XP."""

    def __init__(self, value, label, kind=None):
        super().__init__()
        self.value, self.label, self.kind, self.t0 = str(value), label, kind, time.monotonic()
        self.setMinimumSize(150, 104)
        if motion():
            Ticker.get().add(id(self), self._tick, 60)

    def _tick(self, now, dt):
        self.update()
        if now - self.t0 > 0.9:
            return False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(255, 255, 255, 22), 1))
        p.setBrush(QColor(29, 29, 32))
        p.drawRoundedRect(r, 18, 18)
        k = ease_out((time.monotonic() - self.t0) / 0.8) if motion() else 1.0
        txt = self.value
        num = "".join(ch for ch in txt if ch.isdigit())
        if num and k < 1:  # the number counts up
            txt = txt.replace(num, str(round(int(num) * k)), 1)
        x = r.left() + 20
        if self.kind == "streak":
            flame(p, QRectF(x, r.top() + 22, 24, 30), 0.0, lit=True)
            x += 32
        f = QFont("Instrument Serif")
        f.setPixelSize(40)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        p.drawText(QRectF(x, r.top() + 12, r.width() - 40, 48), Qt.AlignLeft | Qt.AlignVCenter, txt)
        f = QFont("Inter")
        f.setPixelSize(14)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(189, 189, 189))
        p.drawText(
            QRectF(r.left() + 20, r.bottom() - 36, r.width() - 40, 22), Qt.AlignLeft | Qt.AlignVCenter, self.label
        )
