"""The window frame, the window buttons, the floating dock and the record button."""

import math, random
from PySide6.QtCore import QEasingCurve, QPoint, QPointF, QRectF, QSize, QTimer, QVariantAnimation, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QLabel, QPushButton, QToolTip, QWidget
from echo_app.config import motion
from echo_app.i18n import tr
from echo_app.ui.art import big_ghost, dots, glyph, logo, soft, sprite
from echo_app.ui.theme import BG, MOD, PANEL, RADIUS, TX, WHITE


# ---------- window frame ----------
class Frame(QWidget):
    """The window itself: frosted tint, grain, a few faint ghosts drifting by, and a hairline edge."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.t = 0.0
        self.cache = None
        self.noise = dots()
        rnd = random.Random(7)
        self.gh = [
            dict(
                x=rnd.random(),
                y=rnd.random(),
                w=rnd.choice((22, 30, 40)),
                sp=rnd.uniform(0.25, 0.6),
                ph=rnd.uniform(0, 6.28),
                a=rnd.randint(22, 34),
            )
            for _ in range(3)
        ]
        tm = QTimer(self)
        tm.timeout.connect(self.tick)
        tm.start(50)

    def spot(self, g):
        return QRectF(
            g["x"] * self.width() + math.sin(self.t * g["sp"] + g["ph"]) * 24,
            g["y"] * self.height() + math.cos(self.t * g["sp"] * 0.8 + g["ph"]) * 30,
            g["w"],
            g["w"] * 1.1,
        )

    def tick(self):
        """Repaint only the little patches the ghosts move through, not the whole window."""
        if (
            not self.win.isVisible()
            or self.win.isMinimized()
            or self.win.collapsed
            or self.win.resizing()
            or not motion()
        ):
            return
        if getattr(self.win, "over", None) is not None and self.win.over.isVisible():
            return  # hidden behind the welcome / shortcuts
        old = [self.spot(g) for g in self.gh]
        self.t += 0.05
        for a, g in zip(old, self.gh):
            self.update(a.united(self.spot(g)).adjusted(-2, -2, 2, 2).toAlignedRect())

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
        bg = big_ghost(min(self.height() * 0.95, self.width() * 0.36, 720), dpr)
        bw, bh = bg.width() / dpr, bg.height() / dpr
        p.drawPixmap(QPointF(self.width() - bw * 0.86, self.height() - bh * 0.7), bg)  # peeking up from the lower right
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
        for g in self.gh:
            r = self.spot(g)
            if r.intersects(QRectF(e.rect())):
                p.setOpacity(g["a"] / 255)
                p.drawPixmap(r.topLeft(), sprite(g["w"], PANEL, line=True))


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
        soft(p, path, QColor(0, 0, 0, 150), max(self.width(), self.height()) + 8, 8)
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
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.tick)
        self.state()

    def state(self, live=False, busy=False, lv=0.0, sec=0):
        self.live, self.busy, self.sec = live, busy, sec
        self.lv = self.lv * 0.45 + lv * 0.55 if live else 0.0
        (
            self.tm.start(33)
            if (live or busy) and not self.tm.isActive()
            else self.tm.stop() if not (live or busy) else None
        )
        self.setToolTip(
            f"{tr('Stop')}  ·  {sec // 60}:{sec % 60:02d}"
            if live
            else tr("Thinking…") if busy else f"{tr('Talk to Echo')}  ({MOD}R)"
        )
        self.update()

    def tick(self):
        self.t += 0.033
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
        soft(p, disc, QColor(0, 0, 0, 150), max(self.width(), self.height()) + 8, 8)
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
