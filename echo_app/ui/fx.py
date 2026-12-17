"""Motion: one shared clock, card flips in 3D, cards flying off when you rate them, particles, and the ghost that flies
out of a deck.

Everything that moves runs on the same Ticker, which only runs while something is actually moving and stops by itself
afterwards, so an idle Echo costs almost nothing. All of it respects Settings, Look and feel, Motion effects.
"""

import math
import random
import time

from PySide6.QtCore import (
    QEasingCurve,
    QObject,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    Qt,
    QTimer,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QRegion,
    QTransform,
)
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget

from echo_app.config import motion
from echo_app.ui.art import mascot, sprite
from echo_app.ui.theme import PANEL
from echo_app.ui.util import repolish


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_out_back(x, s=1.7):
    x = max(0.0, min(1.0, x)) - 1
    return 1 + (s + 1) * x**3 + s * x**2


def snapshot(w):
    """A picture of a widget and its children on a transparent background: grab() would also paint the window colour
    behind a rounded card, which shows as square corners once the picture turns or flies."""
    dpr = w.devicePixelRatioF()
    pm = QPixmap(max(1, int(w.width() * dpr)), max(1, int(w.height() * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    w.render(pm, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)
    return pm


def alive(w):
    from shiboken6 import isValid

    return w is not None and isValid(w)


# ---------- the clock ----------
class Ticker(QObject):
    """One timer for every animation in Echo, instead of one per widget.

    Subscribers are called with (now, dt) at up to their own frame rate. The timer runs only while there are
    subscribers, and a subscriber whose widget is gone is dropped on its own."""

    _one = None

    @classmethod
    def get(cls):
        if cls._one is None:
            cls._one = Ticker()
        return cls._one

    def __init__(self):
        super().__init__()
        self.subs = {}  # key -> [fn, 1 / fps, last call]
        self.tm = QTimer(self)
        self.tm.setTimerType(Qt.PreciseTimer)
        self.tm.setInterval(16)
        self.tm.timeout.connect(self._tick)

    def add(self, key, fn, fps=60):
        self.subs[key] = [fn, 1 / fps, 0.0]
        if not self.tm.isActive():
            self.tm.start()

    def remove(self, key):
        self.subs.pop(key, None)
        if not self.subs:
            self.tm.stop()

    def __contains__(self, key):
        return key in self.subs

    def _tick(self):
        now = time.monotonic()
        for key, sub in list(self.subs.items()):
            fn, every, last = sub
            if now - last < every * 0.92:
                continue
            dt = min(0.1, now - last) if last else every
            sub[2] = now
            try:
                keep = fn(now, dt)
            except RuntimeError:  # its widget was deleted
                keep = False
            if keep is False:
                self.remove(key)


class Anim:
    """Mixin: a widget whose tick(now, dt) runs on the shared clock while it's on screen."""

    def animate(self, ms):
        self._fps = max(1, round(1000 / ms))

    def _on_tick(self, now, dt):
        self.tick()

    def showEvent(self, e):
        Ticker.get().add(id(self), self._on_tick, self._fps)
        super().showEvent(e)

    def hideEvent(self, e):
        Ticker.get().remove(id(self))
        super().hideEvent(e)


# ---------- a card turning over, in 3D ----------
class FlipFx(QWidget):
    """A card turning over in perspective: it lifts a little, turns about its vertical axis, catches the light as it
    passes edge-on, and settles. Drawn from two snapshots, so it costs the same whatever is on the card."""

    MS = 0.46

    def __init__(self, host, before, after):
        super().__init__(host)
        self.a, self.b, self.t0 = before, after, time.monotonic()
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        Ticker.get().add(id(self), self.step)

    def step(self, now, dt):
        if now - self.t0 >= self.MS:
            self.done()
            return False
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
        if hasattr(h, "flipped"):
            h.flipped()

    def paintEvent(self, e):
        k = ease(min(1.0, (time.monotonic() - self.t0) / self.MS))
        angle = 180 * k
        back = angle > 90
        pm = self.b if back else self.a
        w, h = self.width(), self.height()
        lift = math.sin(math.pi * k)
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        t = QTransform()
        t.translate(w / 2, h / 2)
        t.scale(1 + 0.05 * lift, 1 + 0.05 * lift)
        t.rotate(angle - 180 if back else angle, Qt.YAxis, max(w, h) * 2.2)
        t.translate(-w / 2, -h / 2)
        p.save()  # a soft shadow under the card, wider while it's in the air
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, int(70 * lift)))
        p.drawRoundedRect(QRectF(w * 0.08, h * 0.12 + 10 * lift, w * 0.84, h * 0.86), 24, 24)
        p.restore()
        p.setTransform(t)
        p.drawPixmap(QRectF(0, 0, w, h), pm, QRectF(pm.rect()))
        edge = abs(math.cos(math.radians(angle)))  # 1 face-on, 0 edge-on
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(0, 0, w, h), 20, 20)
        p.setClipPath(clip)
        p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, int(110 * (1 - edge))))  # the turning face falls into shadow
        x = w * (k * 1.6 - 0.3)  # and a band of light sweeps across it
        g = QLinearGradient(x - w * 0.25, 0, x + w * 0.25, h * 0.3)
        g.setColorAt(0, QColor(255, 255, 255, 0))
        g.setColorAt(0.5, QColor(255, 255, 255, int(46 * lift)))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillRect(QRectF(0, 0, w, h), g)


def flip_anim(w, swap):
    """Run swap() (which changes the card's face) with a turn-over animation, or just do it when motion is off."""
    if not motion() or not w.isVisible() or w.width() < 10:
        swap()
        return
    before = snapshot(w)
    swap()
    w.ensurePolished()
    after = snapshot(w)
    for c in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
        c.setVisible(False)
    w.setProperty("flipping", True)
    repolish(w)
    FlipFx(w, before, after)


# ---------- rating a card: it flies off, the next one rises in ----------
class CardExit(QWidget):
    """The card you just rated leaves: tossed up and away with a spin when you knew it, a small shake and a drop when
    you didn't yet. A snapshot drawn on top, so the real page underneath can already show the next card."""

    MS = 0.56

    def __init__(self, host, card, knew):
        super().__init__(host)
        self.pm, self.knew, self.t0 = snapshot(card), knew, time.monotonic()
        self.r0 = QRectF(card.mapTo(host, QPoint(0, 0)), card.size().toSizeF())
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(host.rect())
        self.show()
        self.raise_()
        Ticker.get().add(id(self), self.step)

    def step(self, now, dt):
        if now - self.t0 >= self.MS:
            self.hide()
            self.deleteLater()
            return False
        self.update()

    def paintEvent(self, e):
        k = min(1.0, (time.monotonic() - self.t0) / self.MS)
        r, p = self.r0, QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.setRenderHint(QPainter.Antialiasing)
        c = r.center()
        t = QTransform()
        if self.knew:
            e_ = k * k
            t.translate(
                c.x() + r.width() * 0.9 * e_, c.y() - r.height() * 0.55 * e_ + 40 * math.sin(math.pi * k) * -0.4
            )
            t.rotate(16 * e_)
            t.scale(1 - 0.16 * e_, 1 - 0.16 * e_)
            p.setOpacity(1 - ease((k - 0.45) / 0.55))
        else:
            shake = math.sin(k * math.pi * 7) * 14 * (1 - min(1, k * 1.8)) if k < 0.55 else 0
            drop = ease((k - 0.4) / 0.6)
            t.translate(c.x() + shake, c.y() + r.height() * 0.35 * drop)
            t.rotate(-4 * drop)
            t.scale(1 - 0.08 * drop, 1 - 0.08 * drop)
            p.setOpacity(1 - drop)
        t.translate(-r.width() / 2, -r.height() / 2)
        p.setTransform(t)
        p.drawPixmap(QRectF(0, 0, r.width(), r.height()), self.pm, QRectF(self.pm.rect()))


def rise_in(w, dy=26, ms=360, delay=0):
    """A widget arriving: it rises a little and fades in."""
    if not motion() or not alive(w):
        return
    fx = QGraphicsOpacityEffect(w)
    fx.setOpacity(0.0)
    w.setGraphicsEffect(fx)

    def go():
        if not alive(w):
            return
        end = w.pos()
        a = QPropertyAnimation(w, b"pos", w)
        a.setDuration(ms)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.setStartValue(end + QPoint(0, dy))
        a.setEndValue(end)
        o = QPropertyAnimation(fx, b"opacity", w)
        o.setDuration(int(ms * 0.8))
        o.setStartValue(0.0)
        o.setEndValue(1.0)
        o.finished.connect(lambda: w.setGraphicsEffect(None) if alive(w) else None)  # effects cost every repaint
        a.start(QPropertyAnimation.DeleteWhenStopped)
        o.start(QPropertyAnimation.DeleteWhenStopped)

    QTimer.singleShot(40 + delay, go)


def deal(widgets, dy=36, step=45, ms=320, origin=None):
    """Cards land one after another: each rises into place a moment after the one before.
    origin (a point on screen): they're dealt from there instead, like cards thrown out of the deck you opened."""
    if not motion() or not widgets:
        return

    def go():
        live = [w for w in widgets if alive(w) and w.parentWidget() is not None]  # the view may have been rebuilt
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
                seq.finished.connect(
                    lambda: [g.layout().invalidate() or g.layout().activate() for g in grids if alive(g)]
                )
            seq.start(QSequentialAnimationGroup.DeleteWhenStopped)

    QTimer.singleShot(40, go)


# ---------- particles: sparks, silver confetti, little ghosts, "+10 XP" ----------
def star(cx, cy, r):
    """A four-point sparkle."""
    s = QPainterPath()
    s.moveTo(cx, cy - r)
    s.quadTo(cx, cy, cx + r, cy)
    s.quadTo(cx, cy, cx, cy + r)
    s.quadTo(cx, cy, cx - r, cy)
    s.quadTo(cx, cy, cx, cy - r)
    return s


SILVER = [
    QColor(255, 255, 255),
    QColor(236, 236, 240),
    QColor(200, 200, 206),
    QColor(150, 150, 158),
    QColor(96, 96, 104),
]


class FxLayer(QWidget):
    """A see-through layer over the whole panel for celebrations. Clicks go through it. It repaints only the area its
    particles cover, and only while there are any."""

    def __init__(self, host):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.ps, self.dirty = [], QRectF()
        self.setGeometry(host.rect())
        self.show()

    def fit(self):
        self.setGeometry(self.parentWidget().rect())
        self.raise_()

    def at(self, w, pt=None):
        """A point of widget w (its centre by default) in this layer's coordinates."""
        pt = QPointF(w.rect().center()) if pt is None else QPointF(pt)
        return QPointF(self.mapFromGlobal(w.mapToGlobal(pt.toPoint())))

    def _add(self, **p):
        self.ps.append(p)
        if id(self) not in Ticker.get():
            Ticker.get().add(id(self), self.step)
        self.raise_()

    def burst(self, at, kind="spark", n=14, speed=320, spread=360, up=-90, size=1.0):
        """kind: spark, confetti or ghost."""
        if not motion():
            return
        for _ in range(n):
            a = math.radians(up + random.uniform(-spread / 2, spread / 2))
            v = speed * random.uniform(0.45, 1.0)
            self._add(
                kind=kind,
                x=at.x(),
                y=at.y(),
                vx=math.cos(a) * v,
                vy=math.sin(a) * v,
                age=0.0,
                life=random.uniform(0.7, 1.15) * (1.6 if kind == "confetti" else 1.0),
                size=size * (random.uniform(4, 9) if kind != "ghost" else random.uniform(14, 26)),
                rot=random.uniform(0, 360),
                vr=random.uniform(-540, 540),
                flut=random.uniform(4, 9),
                col=random.choice(SILVER),
            )

    def confetti(self, n=70):
        """Silver confetti over the whole panel, from the top edge."""
        if not motion():
            return
        W = self.width()
        for _ in range(n):
            self._add(
                kind="confetti",
                x=random.uniform(0, W),
                y=random.uniform(-60, -10),
                vx=random.uniform(-60, 60),
                vy=random.uniform(60, 220),
                age=-random.uniform(0, 0.5),
                life=random.uniform(1.8, 2.6),
                size=random.uniform(5, 10),
                rot=random.uniform(0, 360),
                vr=random.uniform(-400, 400),
                flut=random.uniform(3, 8),
                col=random.choice(SILVER),
            )

    def ring(self, at, r=60, width=2.0):
        if motion():
            self._add(
                kind="ring",
                x=at.x(),
                y=at.y(),
                vx=0,
                vy=0,
                age=0.0,
                life=0.6,
                size=r,
                rot=width,
                vr=0,
                flut=0,
                col=QColor(255, 255, 255),
            )

    def text(self, at, s, px=26, bold=True):
        """Words that pop up and float away, like "+10 XP"."""
        if motion():
            self._add(
                kind="text",
                x=at.x(),
                y=at.y(),
                vx=random.uniform(-12, 12),
                vy=-70,
                age=0.0,
                life=1.25,
                size=px,
                rot=bold,
                vr=0,
                flut=0,
                col=QColor(255, 255, 255),
                s=s,
            )

    def step(self, now, dt):
        keep, box = [], QRectF()
        for p in self.ps:
            p["age"] += dt
            if p["age"] >= p["life"]:
                continue
            if p["age"] < 0:
                keep.append(p)
                continue
            k = p["kind"]
            if k == "confetti":
                p["vy"] += 520 * dt
                p["vx"] *= 1 - 1.6 * dt
                p["vy"] *= 1 - 1.2 * dt
            elif k == "spark":
                p["vx"] *= 1 - 3.2 * dt
                p["vy"] = p["vy"] * (1 - 3.2 * dt) + 120 * dt
            elif k == "ghost":
                p["vx"] *= 1 - 2.0 * dt
                p["vy"] = p["vy"] * (1 - 2.0 * dt) - 40 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["rot"] += p["vr"] * dt
            keep.append(p)
            m = p["size"] * (3 if k in ("ring", "text") else 1.6) + 4
            if k == "ring":
                m = p["size"] * 1.6 + 6
            if k == "text":
                m = p["size"] * len(p.get("s", "")) * 0.4 + 30
            box = box.united(QRectF(p["x"] - m, p["y"] - m, 2 * m, 2 * m))
        self.ps = keep
        self.update(self.dirty.united(box).toAlignedRect())  # where they were, and where they are now
        self.dirty = box
        if not keep:
            return False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for q in self.ps:
            if q["age"] < 0:
                continue
            k = q["age"] / q["life"]
            kind = q["kind"]
            if kind == "spark":
                r = q["size"] * (1 - k) * (0.75 + 0.25 * math.sin(q["age"] * 30))
                p.setOpacity(1 - k * k)
                p.fillPath(star(q["x"], q["y"], r), q["col"])
            elif kind == "confetti":
                p.setOpacity(min(1.0, (1 - k) * 2.5))
                p.save()
                p.translate(q["x"], q["y"])
                p.rotate(q["rot"])
                flut = math.cos(q["age"] * q["flut"])  # turning over as it falls: thin, then full, catching the light
                c = QColor(q["col"]).lighter(100 + int(30 * max(0, flut)))
                p.scale(1, max(0.12, abs(flut)))
                p.fillRect(QRectF(-q["size"] / 2, -q["size"] * 0.3, q["size"], q["size"] * 0.6), c)
                p.restore()
            elif kind == "ghost":
                w = q["size"] * (1 + 0.3 * k)
                p.setOpacity(0.85 * (1 - k))
                p.drawPixmap(QPointF(q["x"] - w / 2, q["y"] - w * 0.55), sprite(w))
            elif kind == "ring":
                p.setOpacity(1 - k)
                p.setPen(QPen(q["col"], q["rot"] * (1 - k) + 0.5))
                p.setBrush(Qt.NoBrush)
                r = q["size"] * ease_out(k)
                p.drawEllipse(QPointF(q["x"], q["y"]), r, r)
            elif kind == "text":
                pop = ease_out_back(min(1.0, q["age"] / 0.25))
                f = QFont("Inter")
                f.setPixelSize(max(6, int(q["size"] * (0.6 + 0.4 * pop))))
                f.setWeight(QFont.Black if q["rot"] else QFont.DemiBold)
                p.setFont(f)
                p.setOpacity(1 - ease((k - 0.55) / 0.45))
                r = QRectF(q["x"] - 200, q["y"] - q["size"], 400, q["size"] * 2)
                p.setPen(QColor(0, 0, 0, 150))
                p.drawText(r.translated(0, 2), Qt.AlignCenter, q["s"])
                p.setPen(q["col"])
                p.drawText(r, Qt.AlignCenter, q["s"])


# ---------- a deck opening ----------
class GhostZoom(QWidget):
    """Opening a deck: its ghost leaves the card and flies toward you, growing until it fills the view,
    the room dims, the cards change underneath, and it passes by. Drawn on top of everything, ~0.75 s."""

    MS = 0.78

    def __init__(self, win, box, white, pose, mid):
        super().__init__(win.fr)
        self.box, self.white, self.pose, self.mid = box, white, pose, mid
        self.t0, self.done_mid = time.monotonic(), False
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(win.fr.rect())
        self.show()
        self.raise_()
        Ticker.get().add(id(self), self.step)

    def step(self, now, dt):
        k = (now - self.t0) / self.MS
        if k >= 0.42 and not self.done_mid:
            self.done_mid = True
            self.mid()
            self.raise_()
        if k >= 1:
            self.hide()
            self.deleteLater()
            return False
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
