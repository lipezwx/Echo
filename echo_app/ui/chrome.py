"""The window frame, the window buttons, the floating dock and the record button."""

import math
import random

from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QToolTip, QWidget

from echo_app.config import motion
from echo_app.i18n import tr
from echo_app.ui.art import big_ghost, big_ghost_box, dots, glyph, logo, mascot, soft, sprite
from echo_app.ui.fx import Ticker
from echo_app.ui.streak import StreakChip
from echo_app.ui.theme import BG, MOD, PANEL, RADIUS, TX, WHITE


# ---------- window frame ----------
class Frame(QWidget):
    """The window itself: frosted tint, a fine dot grid, a hairline edge, and Echo's ghosts living behind the pages.

    The ghosts drift at different depths (nearer ones bigger, brighter and faster, shifting more as your pointer moves),
    shy away from your pointer and watch it, and blink now and then. They react to what you do: they gather round the
    record button and pulse with your voice while Echo listens, circle slowly while it thinks, and hop when you get a
    card right. The big ghost in the corner follows your pointer with its eyes.

    Only the little patches the ghosts move through are repainted, on the shared clock, at a lower rate when Echo
    isn't the window you're using. Motion effects off: they stay still."""

    N = 6

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.cache = None
        self.noise = dots()
        self.setMouseTracking(True)
        self.mode, self.level, self.t = "idle", 0.0, 0.0
        rnd = random.Random(7)
        self.gh = []
        for i in range(self.N):
            d = 0.35 + 0.65 * (i / (self.N - 1))  # depth: far (small, faint) to near
            self.gh.append(
                dict(
                    nx=rnd.uniform(0.04, 0.9),
                    ny=rnd.uniform(0.12, 0.8),
                    d=d,
                    ph=rnd.uniform(0, 6.28),
                    sp=rnd.uniform(0.18, 0.4),
                    x=None,
                    y=None,
                    vx=0.0,
                    vy=0.0,
                    hop=0.0,
                    hv=0.0,
                    spin=0.0,
                    look=QPointF(),
                    blink=0.0,
                    next_blink=rnd.uniform(1, 6),
                    slot=rnd.uniform(0, 6.28),
                )
            )
        self.eye = QPointF()  # where the big ghost is looking, eased
        self.eye_blink, self.eye_next, self.eye_rect = 0.0, 4.0, QRectF()
        Ticker.get().add(("frame", id(self)), self.tick, 30)

    # --- what Echo is doing
    def set_mode(self, mode, level=0.0):
        """idle, listen (with your voice level 0..1) or think."""
        self.mode, self.level = mode, level

    def cheer(self, big=False):
        """Every ghost hops, the near ones higher; big: they spin too."""
        for g in self.gh:
            g["hv"] -= (260 + 220 * g["d"]) * (1.3 if big else 1.0) * random.uniform(0.8, 1.1)
            if big:
                g["spin"] = random.choice((-1, 1)) * 360

    def size_of(self, g):
        return (16 + 30 * g["d"]) * max(1.0, min(self.width() / 1160, 1.8))

    def rect_of(self, g):
        w = self.size_of(g)
        return QRectF(g["x"] - w / 2, g["y"] + g["hop"] - w * 0.6, w, w * 1.1).adjusted(-3, -3, 3, 3)

    def paused(self):
        w = self.win
        return (
            not w.isVisible()
            or w.isMinimized()
            or w.collapsed
            or w.resizing()
            or (getattr(w, "over", None) is not None and w.over.isVisible())
        )

    def tick(self, now, dt):
        if self.paused() or not motion():
            return
        active = self.win.isActiveWindow()
        if not active and now % 0.25 > dt:  # in the background: a few slow frames a second
            return
        self.t += dt if active else dt * 0.5
        W, H = self.width(), self.height()
        ptr = QPointF(self.mapFromGlobal(QCursor.pos()))
        inside = self.rect().contains(ptr.toPoint())
        rec = None
        if self.mode == "listen" and getattr(self.win, "dk", None):
            rec = QPointF(self.win.dk.rec.mapTo(self, self.win.dk.rec.rect().center()))
        dirty = QRectF()
        for i, g in enumerate(self.gh):
            if g["x"] is None:
                g["x"], g["y"] = g["nx"] * W, g["ny"] * H
            old = self.rect_of(g)
            d, e = g["d"], self.t * g["sp"] + g["ph"]
            tx = g["nx"] * W + (math.sin(e) * 46 + math.sin(e * 0.37 + 2.1) * 70) * d
            ty = g["ny"] * H + (math.cos(e * 0.8) * 30 + math.sin(e * 0.53 + 1.3) * 44) * d
            if inside:  # nearer ghosts shift more as you move: depth
                tx -= (ptr.x() - W / 2) * 0.05 * d
                ty -= (ptr.y() - H / 2) * 0.04 * d
            if rec is not None:  # listening: they gather round the record button, pulsing with your voice
                a = g["slot"] + self.t * 0.4
                rr = 110 + 46 * i + 30 * self.level
                tx, ty = rec.x() + math.cos(a) * rr * 1.6, rec.y() - 60 - abs(math.sin(a)) * rr * 0.55
            elif self.mode == "think":  # thinking: a slow circle round the middle
                a = self.t * 0.7 + i * 2 * math.pi / self.N
                tx, ty = W / 2 + math.cos(a) * W * 0.3, H * 0.45 + math.sin(a) * H * 0.22
            k, damp = (7.0, 4.2) if self.mode != "idle" else (2.2, 2.6)
            if inside:  # shy: they drift away from your pointer
                dx, dy = g["x"] - ptr.x(), g["y"] - ptr.y()
                dist = max(1.0, math.hypot(dx, dy))
                if dist < 130:
                    push = (130 - dist) * 9
                    g["vx"] += dx / dist * push * dt
                    g["vy"] += dy / dist * push * dt
            g["vx"] += ((tx - g["x"]) * k - g["vx"] * damp) * dt
            g["vy"] += ((ty - g["y"]) * k - g["vy"] * damp) * dt
            g["x"] += g["vx"] * dt
            g["y"] += g["vy"] * dt
            g["hv"] += (-g["hop"] * 60 - g["hv"] * 7) * dt  # the hop springs back
            g["hop"] += g["hv"] * dt
            g["spin"] *= max(0.0, 1 - 5 * dt)
            target = (ptr - QPointF(g["x"], g["y"])) if inside else QPointF(g["vx"], g["vy"])
            n = max(1.0, math.hypot(target.x(), target.y()))
            want = QPointF(target.x() / n, target.y() / n) * min(1.0, n / 140)
            g["look"] += (want - g["look"]) * min(1.0, 6 * dt)
            g["next_blink"] -= dt
            if g["next_blink"] <= 0:
                g["blink"], g["next_blink"] = 1.0, random.uniform(2.5, 7)
            g["blink"] = max(0.0, g["blink"] - dt * 7)
            dirty = dirty.united(old).united(self.rect_of(g))
        self.update(dirty.toAlignedRect())
        # the big ghost's eyes
        want = QPointF()
        if inside and not self.eye_rect.isNull():
            c = self.eye_rect.center()
            v = ptr - c
            n = max(1.0, math.hypot(v.x(), v.y()))
            want = QPointF(v.x() / n, v.y() / n) * min(1.0, n / 300)
        moved = abs(want.x() - self.eye.x()) + abs(want.y() - self.eye.y()) > 0.01
        self.eye += (want - self.eye) * min(1.0, 5 * dt)
        self.eye_next -= dt
        if self.eye_next <= 0:
            self.eye_blink, self.eye_next = 1.0, random.uniform(3, 8)
        blinking = self.eye_blink > 0
        self.eye_blink = max(0.0, self.eye_blink - dt * 6)
        if (moved or blinking) and not self.eye_rect.isNull():
            self.update(self.eye_rect.toAlignedRect())

    def invalidate(self):
        self.cache = None
        self.update()

    def shape(self):
        r = 0 if self.win.isMaximized() else RADIUS
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        return path

    def base(self):
        """Everything that doesn't move, drawn once per size and tint."""
        key = (self.width(), self.height(), self.win.tint())
        if self.cache and self.cache[0] == key:
            return self.cache[1]
        dpr = self.devicePixelRatioF()
        pm = QPixmap(max(1, int(self.width() * dpr)), max(1, int(self.height() * dpr)))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        path = self.shape()
        p.fillPath(path, QColor(*PANEL, key[2]))
        sheen = QLinearGradient(0, 0, 0, self.height() * 0.5)
        sheen.setColorAt(0, QColor(255, 255, 255, 12))
        sheen.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(path, sheen)
        vig = QRadialGradient(
            QPointF(self.width() * 0.45, self.height() * 0.35), max(self.width(), self.height()) * 0.75
        )  # edges fall off to black
        vig.setColorAt(0, QColor(0, 0, 0, 0))
        vig.setColorAt(0.7, QColor(0, 0, 0, 0))
        vig.setColorAt(1, QColor(0, 0, 0, 70))
        p.fillPath(path, vig)
        p.setClipPath(path)
        h = min(self.height() * 0.95, self.width() * 0.36, 720)
        bg = big_ghost(h, dpr, face=False)
        bw, bh = bg.width() / dpr, bg.height() / dpr
        at = QPointF(self.width() - bw * 0.86, self.height() - bh * 0.7)  # peeking up from the lower right
        p.drawPixmap(at, bg)
        x, y, gw, gh = big_ghost_box(h)
        self.big = QTransform()
        self.big.translate(at.x() + x, at.y() + y)
        self.big.scale(gw, gh)
        self.eye_rect = self.big.mapRect(QRectF(0.2, 0.18, 0.62, 0.48))
        p.fillRect(self.rect(), QBrush(self.noise))
        p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 56), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()
        self.cache = (key, pm)
        return pm

    def paintEvent(self, e):
        p = QPainter(self)
        p.setClipRect(e.rect())
        p.drawPixmap(0, 0, self.base())
        p.setRenderHint(QPainter.Antialiasing)
        p.setClipPath(self.shape())
        p.setClipRect(e.rect(), Qt.IntersectClip)
        area = QRectF(e.rect())
        if self.eye_rect.intersects(area):  # the big ghost's eyes, looking at your pointer
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 34))
            mascot(p, self.big, (self.eye.x(), self.eye.y()), body=False, blink=self.eye_blink)
        for g in self.gh:
            if g["x"] is None:
                continue
            r = self.rect_of(g)
            if not r.intersects(area):
                continue
            w = self.size_of(g)
            a = (12 + 24 * g["d"]) / 255
            if self.mode == "listen":
                a *= 1.3 + 1.4 * self.level
            p.setOpacity(min(0.5, a))
            p.save()
            p.translate(g["x"], g["y"] + g["hop"])
            p.rotate(max(-14, min(14, g["vx"] * 0.06)) + g["spin"])
            p.drawPixmap(QPointF(-w / 2, -w * 0.55), sprite(w, PANEL, line=True, face=False))
            m = QTransform()
            m.translate(-w / 2 + 1, -w * 0.55 + 1)
            m.scale(w - 2, (w - 2) * 1.1)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255))
            mascot(
                p,
                m,
                (g["look"].x(), g["look"].y()),
                body=False,
                blink=g["blink"],
                boo=self.level if self.mode == "listen" else 0.0,
            )
            p.restore()


# ---------- window chrome: window buttons, the floating dock, the record button ----------
class Lights(QWidget):
    """Window buttons that can't be mixed up: each has its own colour and sign. Close is red with ×, minimize amber with −,
    maximize green with two arrows (pointing in once it's maximized), fold graphite with a chevron. Each says what it does.
    """

    COLS = ("#ff5f57", "#febc2e", "#28c840", "#8e8e93")
    TIPS = ("Close", "Minimize", "Maximize", "Fold the panel")
    STEP, R = 22, 7.0

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setFixedSize(4 * self.STEP, 26)
        self.setMouseTracking(True)
        self.hot, self.over, self.down = -1, False, -1

    def idx(self, x):
        return next((i for i in range(4) if abs(x - (self.STEP / 2 + i * self.STEP)) <= self.STEP / 2 - 1), -1)

    def tip(self, i):
        if i == 2 and self.win.isMaximized():
            return tr("Restore")
        if i == 3 and self.win.collapsed:
            return tr("Open the panel")
        return tr(self.TIPS[i])

    def enterEvent(self, e):
        self.over = True
        self.update()

    def leaveEvent(self, e):
        self.over, self.hot, self.down = False, -1, -1
        QToolTip.hideText()
        self.update()

    def mouseMoveEvent(self, e):
        i = self.idx(e.position().x())
        if i == self.hot:
            return
        self.hot = i
        self.update()
        if i >= 0:
            QToolTip.showText(
                self.mapToGlobal(QPoint(int(self.STEP / 2 + i * self.STEP) - 8, self.height() + 6)), self.tip(i), self
            )
        else:
            QToolTip.hideText()

    def mousePressEvent(self, e):
        self.down = self.idx(e.position().x())
        self.update()
        e.accept()  # don't let the strip start a window drag

    def mouseReleaseEvent(self, e):
        i = self.idx(e.position().x())
        hit = i == self.down
        self.down = -1
        self.update()
        if not hit:
            return
        if i == 0:
            self.win.close()
        elif i == 1:
            self.win.showMinimized()
        elif i == 2:
            self.win.toggle_max()
        elif i == 3:
            self.win.collapse()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cy = self.height() / 2
        for i in range(4):
            c = QPointF(self.STEP / 2 + i * self.STEP, cy)
            col = QColor(self.COLS[i])
            col = col.darker(122) if self.down == i else col.lighter(108) if self.hot == i else col
            p.setPen(QPen(QColor(col).darker(150), 0.8))
            p.setBrush(col)
            p.drawEllipse(c, self.R, self.R)
            ink = (
                QColor(255, 255, 255, 245 if self.over else 200)
                if i == 3
                else QColor(40, 14, 10, 225 if self.over else 120)
            )
            p.setPen(QPen(ink, 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            if i == 0:
                p.drawLine(c + QPointF(-2.5, -2.5), c + QPointF(2.5, 2.5))
                p.drawLine(c + QPointF(-2.5, 2.5), c + QPointF(2.5, -2.5))
            elif i == 1:
                p.drawLine(c + QPointF(-3, 0), c + QPointF(3, 0))
            elif i == 2:  # arrows out to maximize, in to restore
                p.setPen(Qt.NoPen)
                p.setBrush(ink)
                m = self.win.isMaximized()
                for k in (-1, 1):
                    tip_, a_, b_ = (
                        (QPointF(-0.5, -0.5), QPointF(-3.3, -0.5), QPointF(-0.5, -3.3))
                        if m
                        else (QPointF(-3.3, -3.3), QPointF(0.4, -3.3), QPointF(-3.3, 0.4))
                    )
                    p.drawPolygon([c + QPointF(k * -pt.x(), k * -pt.y()) for pt in (tip_, a_, b_)])
            else:
                k = 1 if self.win.collapsed else -1  # chevron up when folded, down when open
                p.drawPolyline([c + QPointF(-2.8, k * 1.4), c + QPointF(0, -k * 1.4), c + QPointF(2.8, k * 1.4)])


class Lens(QWidget):
    """The bright lens over the chosen tab. It inverts what's under it, so the tab under it is dark on white even while
    it glides from one tab to the next (no moment where a label is white on white)."""

    def __init__(self, dock):
        super().__init__(dock)
        self.dock = dock
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, e):
        r = self.dock.lens_rect()
        if r is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setCompositionMode(QPainter.CompositionMode_Difference)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        for i in self.dock.badges:  # a dot on a tab that's waiting for you
            b = self.dock.g.button(i)
            if b is None:
                continue
            g = QRectF(b.geometry())
            c = QPointF(g.left() + 35, g.top() + 10)
            on_lens = i == self.dock.cur
            p.setBrush(QColor(18, 18, 20) if on_lens else QColor(255, 255, 255))
            p.setPen(QPen(QColor(255, 255, 255) if on_lens else QColor(34, 34, 38), 2))
            p.drawEllipse(c, 4.5, 4.5)


class Dock(QWidget):
    """The tabs, as a floating glass pill at the bottom of the panel (like the tab bars of iOS 26 and macOS Tahoe).
    Icons and names; the lens slides to the tab you pick."""

    NAMES = (("Today", "today"), ("New card", "new"), ("My cards", "cards"), ("Settings", "settings"))
    H, TOP = 76, 6  # widget height; the pill starts 6 px down (room for its shadow below)

    def __init__(self, on_tab):
        super().__init__()
        self.setFixedHeight(self.H)
        self.anim = None
        self.cur = 0
        self.badges = set()
        h = QHBoxLayout(self)
        h.setContentsMargins(18, self.TOP + 6, 18, self.H - self.TOP - 56 + 6)
        h.setSpacing(2)
        self.g = QButtonGroup(self)
        self.g.setExclusive(True)
        for i, (n, ic) in enumerate(self.NAMES):
            b = QPushButton(tr(n))
            b.setObjectName("dockb")
            b.setCheckable(True)
            b.setChecked(i == 0)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setIcon(QIcon(glyph(ic, 20, TX)))
            b.setIconSize(QSize(20, 20))
            b.setFixedHeight(44)
            b.setToolTip(f"{MOD}{i + 1}")
            self.g.addButton(b, i)
            h.addWidget(b)
        self.g.idClicked.connect(on_tab)
        self.lens = Lens(self)

    def pill(self):
        return QRectF(12, self.TOP, self.width() - 24, 56)

    def target(self):
        b = self.g.button(self.cur)
        return QRectF(b.geometry()) if b else None

    def lens_rect(self):
        if self.anim is not None and self.anim.state() == QVariantAnimation.Running:
            return self.anim.currentValue()
        return self.target()

    def select(self, i):
        if i == self.cur and self.anim is not None:
            self.g.button(i).setChecked(True)
            return
        start = self.lens_rect()
        self.cur = i
        self.g.button(i).setChecked(True)
        end = self.target()
        if start is None or not motion() or not self.isVisible() or start == end:
            self.lens.update()
            return
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(240)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.setStartValue(start)
        self.anim.setEndValue(end)
        self.anim.valueChanged.connect(lambda _: self.lens.update())
        self.anim.start()

    def badge(self, i, on):
        """Show or hide a dot on tab i."""
        if on != (i in self.badges):
            self.badges ^= {i}
            self.lens.update()

    def resizeEvent(self, e):
        self.lens.setGeometry(self.rect())
        super().resizeEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.pill()
        path = QPainterPath()
        path.addRoundedRect(r, 28, 28)
        p.save()
        p.translate(0, 7)
        size = max(self.width(), self.height()) + 8
        soft(p, path, QColor(0, 0, 0, 150), size, 8, key=("dock", self.width(), self.height()))
        p.restore()
        p.fillPath(path, QColor(34, 34, 38, 238))
        sheen = QLinearGradient(0, r.top(), 0, r.bottom())
        sheen.setColorAt(0, QColor(255, 255, 255, 22))
        sheen.setColorAt(0.5, QColor(255, 255, 255, 0))
        p.fillPath(path, sheen)
        p.setPen(QPen(QColor(255, 255, 255, 44), 1))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)


class RecordButton(QPushButton):
    """Talk to Echo from any page. White with a microphone; while it listens it turns red with a stop square and
    rings swell with your voice; while Echo works on what you said, a ring spins around it."""

    D = 56

    def __init__(self):
        super().__init__()
        self.setFixedSize(self.D + 22, Dock.H)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.live = self.busy = False
        self.lv, self.t, self.sec = 0.0, 0.0, 0
        self.state()

    def state(self, live=False, busy=False, lv=0.0, sec=0):
        self.live, self.busy, self.sec = live, busy, sec
        self.lv = self.lv * 0.45 + lv * 0.55 if live else 0.0
        if live or busy:
            Ticker.get().add(id(self), self.tick, 30)
        else:
            Ticker.get().remove(id(self))
        self.setToolTip(
            f"{tr('Stop')}  ·  {sec // 60}:{sec % 60:02d}"
            if live
            else tr("Thinking…") if busy else f"{tr('Talk to Echo')}  ({MOD}R)"
        )
        self.update()

    def tick(self, now, dt):
        self.t += dt
        self.update()

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QPointF(self.width() / 2, Dock.TOP + 28)
        R = self.D / 2
        hot = self.underMouse()
        disc = QPainterPath()
        disc.addEllipse(c, R, R)
        p.save()
        p.translate(0, 7)
        soft(p, disc, QColor(0, 0, 0, 150), max(self.width(), self.height()) + 8, 8, key=("rec", self.width()))
        p.restore()
        if self.live:  # rings that swell with your voice
            for i in range(2):
                k = (self.t * 0.9 + i * 0.5) % 1
                rr = R + 2 + k * 5 + self.lv * 3
                p.setPen(QPen(QColor(255, 90, 80, int(170 * (1 - k) * (0.45 + self.lv))), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, rr, rr)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ff5348" if hot else "#ff3b30"))
            p.drawEllipse(c, R, R)
            p.setBrush(QColor(255, 255, 255))
            p.drawRoundedRect(QRectF(c.x() - 8, c.y() - 8, 16, 16), 3.5, 3.5)
            return
        p.setPen(QPen(QColor(255, 255, 255, 44), 1))
        p.setBrush(QColor(255, 255, 255) if hot else QColor(WHITE) if not self.busy else QColor(46, 46, 50))
        p.drawEllipse(c, R - 0.5, R - 0.5)
        if self.busy:
            p.setPen(QPen(QColor(255, 255, 255, 40), 2.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, 13, 13)
            p.setPen(QPen(QColor(WHITE), 2.4, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(QRectF(c.x() - 13, c.y() - 13, 26, 26), int(-self.t * 5200) % 5760, 100 * 16)
            return
        p.drawPixmap(QPointF(c.x() - 13, c.y() - 13), glyph("mic", 26, BG))


class Toolbar(QWidget):
    """The draggable top strip: window buttons and the name on the left, help and pin on the right. The tabs live in the dock."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setFixedHeight(56)
        h = QHBoxLayout(self)
        h.setContentsMargins(18, 0, 14, 0)
        h.setSpacing(14)
        ic = QLabel()
        ic.setPixmap(logo(96).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        t = QLabel("Echo")
        t.setObjectName("brand")
        h.addWidget(Lights(win))
        h.addSpacing(4)
        h.addWidget(ic)
        h.addWidget(t)
        h.addStretch()
        self.pin = Pin(win.pin)
        self.pin.toggled.connect(win.set_pin)
        self.streak = StreakChip(win)
        h.addWidget(self.streak)
        hb = QPushButton(tr("?"))
        hb.setObjectName("open")
        hb.setFixedSize(34, 32)
        hb.setCursor(Qt.PointingHandCursor)
        hb.setFocusPolicy(Qt.NoFocus)
        hb.setToolTip(tr("Shortcuts and gestures  (?)"))
        hb.clicked.connect(win.help)
        r = QHBoxLayout()
        r.setSpacing(6)
        r.addWidget(hb)
        r.addWidget(self.pin)
        h.addLayout(r)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.win.isMaximized():
            self.win.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        self.win.toggle_max()


class DockRow(Toolbar):
    """The bottom of the panel: the tab pill with the record button beside it. Folded, it's all that's left of the panel,
    with the window buttons and the name at its left. Drag its empty parts to move the panel."""

    def __init__(self, win):
        QWidget.__init__(self)
        self.win = win
        self.setFixedHeight(Dock.H)
        h = QHBoxLayout(self)
        h.setContentsMargins(10, 0, 10, 0)
        h.setSpacing(0)
        self.side = QWidget()
        sl = QHBoxLayout(self.side)
        sl.setContentsMargins(8, 0, 0, Dock.H - Dock.TOP - 56)
        sl.setSpacing(14)
        ic = QLabel()
        ic.setPixmap(logo(96).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        t = QLabel("Echo")
        t.setObjectName("brand")
        sl.addWidget(Lights(win))
        sl.addWidget(ic)
        sl.addWidget(t)
        self.tabs = Dock(win.go)
        self.rec = RecordButton()
        self.rec.clicked.connect(win.record)
        h.addWidget(self.side)
        h.addStretch()
        h.addWidget(self.tabs)
        h.addWidget(self.rec)
        h.addStretch()
        self.fold(False)

    def fold(self, on):
        self.side.setVisible(on)


class Pin(QPushButton):
    """Keep-on-top switch, drawn as a small pushpin."""

    def __init__(self, on):
        super().__init__()
        self.setCheckable(True)
        self.setChecked(on)
        self.setFixedSize(30, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setToolTip(tr("Keep Echo above other windows"))

    def enterEvent(self, e):
        self.update()

    def leaveEvent(self, e):
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        on = self.isChecked()
        if self.underMouse():
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 22))
            p.drawRoundedRect(QRectF(self.rect()), 8, 8)
        col = QColor(255, 255, 255, 235 if on else 130)
        p.translate(self.width() / 2, self.height() / 2)
        p.rotate(35)
        p.setPen(QPen(col, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(QBrush(col) if on else QBrush(Qt.NoBrush))
        p.drawRoundedRect(QRectF(-3, -7, 6, 7), 1.5, 1.5)
        p.drawLine(QPointF(-5, 0), QPointF(5, 0))
        p.drawLine(QPointF(0, 0), QPointF(0, 7))
