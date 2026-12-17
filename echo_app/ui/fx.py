"""Motion: card flips, dealing cards, the ghost that flies out of a deck."""

import math, time
from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    QTimer,
    Qt,
)
from PySide6.QtGui import QColor, QPainter, QRadialGradient, QTransform
from PySide6.QtWidgets import QWidget
from echo_app.config import motion
from echo_app.ui.art import mascot
from echo_app.ui.theme import PANEL
from echo_app.ui.util import repolish


class FlipFx(QWidget):
    """A card turning over: the old face squeezes to an edge, the new one opens out. Drawn from two snapshots, so it's cheap."""

    def __init__(self, host, before, after, ms=300):
        super().__init__(host)
        self.a, self.b, self.t0, self.ms = before, after, time.monotonic(), ms / 1000
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.step)
        self.tm.start(12)

    def step(self):
        if time.monotonic() - self.t0 >= self.ms:
            self.tm.stop()
            self.done()
            return
        self.update()

    def done(self):
        h = self.parentWidget()
        self.hide()
        self.deleteLater()
        h.setProperty("flipping", False)
        repolish(h)
        for c in h.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            if c is not self:
                c.setVisible(True)

    def paintEvent(self, e):
        k = min(1.0, (time.monotonic() - self.t0) / self.ms)
        k = k * k * (3 - 2 * k)
        pm = self.a if k < 0.5 else self.b
        sx = abs(math.cos(math.pi * k))
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        p.translate(w / 2, h / 2)
        p.scale(max(0.02, sx), 1 + 0.04 * (1 - sx))
        p.translate(-w / 2, -h / 2)
        p.drawPixmap(QRectF(0, 0, w, h), pm, QRectF(pm.rect()))


def flip_anim(w, swap):
    """Run swap() (which changes the card's face) with a turn-over animation, or just do it when motion is off."""
    if not motion() or not w.isVisible() or w.width() < 10:
        swap()
        return
    before = w.grab()
    swap()
    w.ensurePolished()
    after = w.grab()
    for c in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
        c.setVisible(False)
    w.setProperty("flipping", True)
    repolish(w)
    FlipFx(w, before, after)


class Anim:
    """Mixin: a widget whose animation timer only runs while it's on screen."""

    def animate(self, ms):
        self._tm = QTimer(self)
        self._tm.setInterval(ms)
        self._tm.timeout.connect(self.tick)

    def showEvent(self, e):
        self._tm.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self._tm.stop()
        super().hideEvent(e)


def deal(widgets, dy=36, step=45, ms=320, origin=None):
    """Cards land one after another: each rises into place a moment after the one before.
    origin (a point on screen): they're dealt from there instead, like cards thrown out of the deck you opened."""
    if not motion() or not widgets:
        return

    def go():
        from shiboken6 import isValid

        live = [
            w for w in widgets if isValid(w) and w.parentWidget() is not None
        ]  # the view may have been rebuilt meanwhile
        if not live:
            return
        grids = {w.parentWidget() for w in live}
        for g in grids:  # final places first: the grid may still be re-flowing
            if hasattr(g, "flow"):
                g.flow()
            g.layout().activate()
        for i, w in enumerate(live):
            end = w.pos()
            start = (
                (w.parentWidget().mapFromGlobal(origin) - QPoint(w.width() // 2, w.height() // 2))
                if origin is not None
                else end + QPoint(0, dy)
            )
            w.move(start)
            seq = QSequentialAnimationGroup(w)
            seq.addPause(i * (28 if origin is not None else step))
            a = QPropertyAnimation(w, b"pos")
            a.setDuration(ms + (110 if origin is not None else 0))
            a.setEasingCurve(QEasingCurve.OutCubic if origin is not None else QEasingCurve.OutBack)
            a.setStartValue(start)
            a.setEndValue(end)
            seq.addAnimation(a)
            if i == len(live) - 1:  # afterwards, let the layout own the places again
                seq.finished.connect(lambda: [g.layout().invalidate() or g.layout().activate() for g in grids if g])
            seq.start(QSequentialAnimationGroup.DeleteWhenStopped)

    QTimer.singleShot(40, go)


class GhostZoom(QWidget):
    """Opening a deck: its ghost leaves the card and flies toward you, growing until it fills the view,
    the room dims, the cards change underneath, and it passes by. Drawn on top of everything, ~0.75 s."""

    MS = 0.78

    def __init__(self, win, box, white, pose, mid):
        super().__init__(win.fr)
        self.box, self.white, self.pose, self.mid, self.t0, self.done_mid = (
            box,
            white,
            pose,
            mid,
            time.monotonic(),
            False,
        )
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(win.fr.rect())
        self.show()
        self.raise_()
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.step)
        self.tm.start(12)

    def step(self):
        k = (time.monotonic() - self.t0) / self.MS
        if k >= 0.42 and not self.done_mid:
            self.done_mid = True
            self.mid()
            self.raise_()
        if k >= 1:
            self.tm.stop()
            self.hide()
            self.deleteLater()
            return
        self.update()

    def at(self, k):
        """Where the ghost is at moment k: it speeds up as it comes closer (ease in), turning to face you."""
        W, H = self.width(), self.height()
        e = k * k * k
        c0 = self.box.center()
        c1 = QPointF(W / 2, H * 0.55)
        c = c0 + (c1 - c0) * min(1.0, k * 1.6)
        size = self.box.width() * (1 + 16 * e)
        t = QTransform()
        t.translate(c.x(), c.y())
        t.rotate(self.pose[0] * (1 - min(1, k * 2)))
        t.translate(-size / 2, -size * 0.55)
        t.scale(size, size * 1.1)
        return t

    def paintEvent(self, ev):
        k = min(1.0, (time.monotonic() - self.t0) / self.MS)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        veil = math.sin(math.pi * min(1, k * 1.15))
        p.fillRect(self.rect(), QColor(*PANEL, int(215 * veil)))
        fade = 1 - ease((k - 0.55) / 0.45)
        for back, a in ((0.09, 0.18), (0.045, 0.35), (0, 1)):  # a short trail behind it: motion blur
            kk = max(0.0, k - back)
            p.setOpacity(a * fade)
            mascot(p, self.at(kk), (0, 0), min(1.0, kk * 2.2))
        p.setOpacity(fade * 0.5 * veil)
        glow = QRadialGradient(self.at(k).map(QPointF(0.5, 0.45)), self.width() * 0.6)
        glow.setColorAt(0, QColor(255, 255, 255, 40))
        glow.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(self.rect(), glow)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)
