"""Full-panel overlays: the welcome and the shortcuts sheet."""

import math, random, time
from PySide6.QtCore import QLineF, QPoint, QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPixmap,
    QRadialGradient,
    QTransform,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from echo_app.config import S, motion
from echo_app.translations import UI_LANGS
from echo_app.i18n import _UI, tr, ui_lang
from echo_app.srs import study_mode
from echo_app.ui.art import GP, mascot, sprite
from echo_app.ui.fx import ease
from echo_app.ui.theme import RADIUS
from echo_app.ui.widgets import Choice, KEYMOD, L, how_it_works, keys


class Overlay(QWidget):
    """Something that covers the whole panel and fades in and out."""

    def __init__(self, win):
        super().__init__(win.fr)
        self.win = win
        self.press = QPoint()
        self.setGeometry(win.fr.rect())
        self.setFocusPolicy(Qt.StrongFocus)
        self.alpha, self.goal = 0.0, 1.0
        self.fade = QTimer(self)
        self.fade.timeout.connect(self.step)
        self.fade.start(16)
        self.show()
        self.raise_()
        self.setFocus()

    def step(self):
        self.alpha += (self.goal - self.alpha) * 0.22
        if abs(self.goal - self.alpha) < 0.01:
            self.alpha = self.goal
        self.update()
        self.shade(self.alpha)
        if self.alpha == 0 and self.goal == 0:
            self.fade.stop()
            self.hide()
            self.deleteLater()
            self.win.over = None
            self.gone()
        elif self.alpha == self.goal:
            self.fade.stop()

    def close_(self):
        self.goal = 0
        self.fade.start(16)

    def gone(self):
        pass

    def shade(self, a):
        """Children appear once the cover is mostly there, and leave as it fades."""
        for c in self.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            c.setVisible(a > 0.6 and getattr(c, "wanted", True))

    def base(self, p, col):
        r = 0 if self.win.isMaximized() else RADIUS
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.setOpacity(self.alpha)
        p.fillPath(path, col)
        p.setClipPath(path)
        return path

    def mousePressEvent(self, e):
        self.press = e.globalPosition().toPoint()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton and (e.globalPosition().toPoint() - self.press).manhattanLength() > 6:
            self.win.windowHandle().startSystemMove()


class Hello(Overlay):
    """Welcome: hello written by hand while ghosts float up, then pick your language and what you study for."""

    WORDS = ["hello", "olá", "hola", "bonjour", "ciao", "hallo"]
    CYCLE = 4.4

    def __init__(self, win):
        super().__init__(win)
        self.t0 = time.monotonic()
        self.m = QPointF(0, 0)
        self.setMouseTracking(True)
        self.cache = (None, None)
        self.stage, self.t1, self.bgc = 0, None, None
        self.pos, self.vel, self.aim = QPointF(-200, 200), QPointF(0, 0), None  # the mascot flies in from the left
        self.moved, self.boo, self.puffs, self.trail, self.last = -9.0, 0.0, [], [], time.monotonic()
        rnd = random.Random(11)
        self.gh = [
            dict(
                x=rnd.random(),
                sp=rnd.uniform(0.035, 0.075),
                ph=rnd.random(),
                d=rnd.uniform(0.25, 1),
                sw=rnd.uniform(0.6, 1.5),
            )
            for _ in range(12)
        ]
        self.gh.sort(key=lambda g: g["d"])  # far ghosts first, near ones on top
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(48, 32, 48, 32)
        self.v.setSpacing(8)
        self.v.addStretch(14)
        self.low = QWidget()
        self.low.wanted = True
        self.v.addWidget(self.low)
        self.step2 = None
        self.v.addStretch(1)
        self.fill0()
        self.tm = QTimer(self)
        self.tm.timeout.connect(self.tick)
        self.tm.start(16)

    def fill0(self):
        lv = QVBoxLayout(self.low)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(16)
        t1 = L("Welcome to Echo", "h2", False)
        t1.setAlignment(Qt.AlignCenter)
        steps = how_it_works(row=True)
        steps.setMaximumWidth(960)  # what a flashcard is, before anything else
        self.go = QPushButton(tr("Get started"))
        self.go.setObjectName("pri")
        self.go.setCursor(Qt.PointingHandCursor)
        self.go.clicked.connect(self.next)
        self.go.setMinimumWidth(220)
        hint = L("or press Enter", "is", False)
        hint.setAlignment(Qt.AlignCenter)
        lv.addWidget(t1)
        lv.addSpacing(8)
        lv.addWidget(steps, 0, Qt.AlignHCenter)
        lv.addSpacing(12)
        lv.addWidget(self.go, 0, Qt.AlignHCenter)
        lv.addWidget(hint)
        self.lfx = QGraphicsOpacityEffect(self.low)
        self.lfx.setOpacity(0)
        self.low.setGraphicsEffect(self.lfx)

    def fill1(self):
        """Step two: main language, and personal study or university. Changing the language redraws this step in it."""
        old = self.step2
        self.step2 = QWidget()
        self.step2.wanted = True
        if old:
            self.v.replaceWidget(old, self.step2)
            old.hide()
            old.deleteLater()
        else:
            self.v.insertWidget(2, self.step2)
        lv = QVBoxLayout(self.step2)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(8)
        h = L("Make Echo yours", "h2", False)
        h.setAlignment(Qt.AlignCenter)
        lv.addWidget(h)
        box = QWidget()
        box.setMaximumWidth(860)
        bv = QVBoxLayout(box)
        bv.setContentsMargins(0, 0, 0, 0)
        bv.setSpacing(8)
        bv.addWidget(L("Your main language", "label", False))
        lr = QHBoxLayout()
        lr.setSpacing(8)
        self.langs = QButtonGroup(self.step2)
        for n, code in UI_LANGS:
            b = Choice(n)
            b.setChecked(code == ui_lang())
            self.langs.addButton(b)
            lr.addWidget(b, 1)
            b.clicked.connect(lambda _=False, c=code: self.pick_lang(c))
        bv.addLayout(lr)
        bv.addWidget(L("Echo speaks it, listens for it and writes your cards in it.", "is"))
        bv.addSpacing(8)
        bv.addWidget(L("What are you studying for?", "label", False))
        mr = QHBoxLayout()
        mr.setSpacing(8)
        self.modes = QButtonGroup(self.step2)
        for title, sub, k in (
            (
                "Personal study",
                "Anything you're curious about. Friendly cards in plain words, with everyday examples.",
                "personal",
            ),
            (
                "University",
                "Classes and exams. Precise cards grouped by course, with exam-style questions.",
                "university",
            ),
        ):
            b = Choice(tr(title), tr(sub))
            b.setChecked(k == study_mode())
            self.modes.addButton(b)
            mr.addWidget(b, 1)
            b.clicked.connect(lambda _=False, m=k: S.setValue("mode", m))
        bv.addLayout(mr)
        bv.addSpacing(8)
        bv.addWidget(L("Your daily goal", "label", False))
        gr = QHBoxLayout()
        gr.setSpacing(8)
        self.goals = QButtonGroup(self.step2)
        for name, xp, about in (
            ("Casual", 10, "1 card a day"),
            ("Regular", 30, "3 cards a day"),
            ("Serious", 50, "5 cards a day"),
            ("Intense", 100, "10 cards a day"),
        ):
            b = QPushButton(f"{tr(name)}  ·  {tr(about)}")
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(self.win.progress.goal == xp)
            b.clicked.connect(lambda _=False, xp=xp: self.win.progress.set_goal(xp))
            self.goals.addButton(b)
            gr.addWidget(b)
        gr.addStretch()
        bv.addLayout(gr)
        bv.addWidget(L("Review one card a day to keep your streak. The goal is how much you'd like to do.", "is"))
        lv.addWidget(box, 0, Qt.AlignHCenter)
        lv.addSpacing(8)
        self.go = QPushButton(tr("Start using Echo"))
        self.go.setObjectName("pri")
        self.go.setCursor(Qt.PointingHandCursor)
        self.go.clicked.connect(self.done)
        self.go.setMinimumWidth(240)
        lv.addWidget(self.go, 0, Qt.AlignHCenter)
        n = L("You can change all of this later in Settings.", "is", False)
        n.setAlignment(Qt.AlignCenter)
        lv.addWidget(n)
        self.sfx = QGraphicsOpacityEffect(self.step2)
        self.sfx.setOpacity(1 if old else 0)
        self.step2.setGraphicsEffect(self.sfx)
        self.step2.show()
        self.go.setFocus()

    def pick_lang(self, code):
        S.setValue("ui", code)
        S.setValue("lang", code)
        _UI["lang"] = None
        self.fill1()
        self.win.rebuild()
        self.raise_()  # the app behind switches language too

    def next(self):
        if self.stage:
            return
        self.stage, self.t1 = 1, time.monotonic()
        self.low.wanted = False
        self.low.hide()
        self.v.setStretch(0, 5)
        self.fill1()

    def size(self):
        return max(70.0, min(self.width(), self.height()) * 0.2)

    def fly(self, now):
        """Springy flight: toward your pointer while you move it, otherwise a lazy loop around the screen."""
        dt = min(0.05, now - self.last)
        self.last = now
        e = now - self.t0
        W, H = self.width(), self.height()
        if self.aim is not None and now - self.moved < 2.6:
            goal = self.aim
        else:
            goal = QPointF(W * (0.5 + 0.36 * math.sin(e * 0.37)), H * (0.55 + 0.22 * math.sin(e * 0.61 + 1)))
        k, d = (14.0, 5.2) if self.aim is not None and now - self.moved < 2.6 else (5.0, 3.2)
        acc = (goal - self.pos) * k - self.vel * d
        self.vel += acc * dt
        self.pos += self.vel * dt
        self.boo = max(0.0, self.boo - dt * 1.6)
        self.trail.append((QPointF(self.pos), now))
        self.trail = [x for x in self.trail if now - x[1] < 0.45][-24:]
        self.puffs = [q for q in self.puffs if now - q[3] < 1.1]

    def hit(self, pt):
        return QLineF(pt, self.pos).length() < self.size() * 0.55

    def tick(self):
        now = time.monotonic()
        e = now - self.t0
        self.lfx.setOpacity(ease((e - 1.9) / 0.9))
        if motion():
            self.fly(now)
        else:
            self.pos = QPointF(self.width() * 0.5, self.height() * 0.62)
        if self.stage and self.step2 is not None:
            self.sfx.setOpacity(ease((time.monotonic() - self.t1 - 0.15) / 0.5))
        self.update()

    def mouseMoveEvent(self, e):
        pt = e.position()
        self.m = QPointF(pt.x() / max(1, self.width()) - 0.5, pt.y() / max(1, self.height()) - 0.5)
        self.ptr = QPointF(pt)
        self.aim, self.moved = (
            QPointF(pt.x() + self.size() * 0.9, pt.y() + self.size() * 0.35),
            time.monotonic(),
        )  # keeps beside your pointer, not under it
        self.setCursor(Qt.PointingHandCursor if self.hit(pt) else Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    def mousePressEvent(self, e):
        super().mousePressEvent(e)
        if e.button() == Qt.LeftButton and self.hit(e.position()):
            self.spook()

    def spook(self):
        """Boo! The mouth opens wide, he hops, and little ghosts puff out."""
        now = time.monotonic()
        self.boo = 1.0
        self.vel += QPointF(0, -620)
        for i in range(7):
            a = math.radians(-90 + (i - 3) * 30 + random.uniform(-8, 8))
            self.puffs.append(
                (
                    QPointF(self.pos),
                    QPointF(math.cos(a), math.sin(a)) * random.uniform(160, 260),
                    random.uniform(0.12, 0.2),
                    now,
                )
            )

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_B:
            self.spook()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) or (e.key() == Qt.Key_Space and not self.stage):
            self.done() if self.stage else self.next()
        elif e.key() == Qt.Key_Escape:
            self.done()
        else:
            super().keyPressEvent(e)

    def done(self):
        S.setValue("welcomed", "1")
        self.win.rebuild()
        self.raise_()
        self.close_()

    def gone(self):
        self.tm.stop()
        self.win.go(0 if self.win.cards else 1)

    def draw_mascot(self, p, e):
        now = time.monotonic()
        z = self.size()
        for pt, t_ in self.trail[::3]:  # a faint wake behind him
            a = 1 - (now - t_) / 0.45
            p.setOpacity(self.alpha * 0.10 * a)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(pt + QPointF(0, z * 0.38), z * 0.22 * a, z * 0.08 * a)
        for o, v, sz, t_ in self.puffs:  # puffs from a "boo!"
            k = (now - t_) / 1.1
            pt = o + v * k * (1 - 0.4 * k)
            w = z * sz * (1 + 0.4 * k)
            p.setOpacity(self.alpha * 0.8 * (1 - k))
            p.drawPixmap(QPointF(pt.x() - w / 2, pt.y() - w * 0.55), sprite(w))
        p.setOpacity(self.alpha)
        tilt = max(-22.0, min(22.0, self.vel.x() * 0.035))
        bob = math.sin(e * 2.2) * z * 0.03
        st = max(-0.12, min(0.12, -self.vel.y() * 0.00018)) + 0.08 * self.boo * math.sin(
            (1 - self.boo) * 18
        )  # stretch when rising, wobble on boo
        t = QTransform()
        t.translate(self.pos.x(), self.pos.y() + bob)
        t.rotate(tilt)
        t.scale(1 - st * 0.6, 1 + st)
        t.translate(-z / 2, -z * 0.55)
        t.scale(z, z * 1.1)
        shadow = QTransform()
        shadow.translate(-z * 0.04, z * 0.05)
        p.setOpacity(self.alpha * 0.35)
        p.fillPath(shadow.map(t.map(GP)), QColor(0, 0, 0))
        p.setOpacity(self.alpha)
        aim = self.ptr if self.aim is not None and now - self.moved < 2.6 else self.pos + self.vel * 0.3
        d = aim - self.pos
        n = max(1.0, QLineF(QPointF(0, 0), d).length())
        mascot(
            p,
            t,
            (d.x() / n * min(1, n / 120), d.y() / n * min(1, n / 120)),
            self.boo,
            costume=(
                self.win.progress.costume
                if self.win.progress.costume_ok(self.win.progress.costume, self.win.is_pro())
                else None
            ),
        )

    def backdrop(self):
        """The dark cover and its soft light, drawn once per size."""
        key = (self.width(), self.height(), self.win.isMaximized())
        if self.bgc and self.bgc[0] == key:
            return self.bgc[1]
        dpr = self.devicePixelRatioF()
        pm = QPixmap(int(self.width() * dpr), int(self.height() * dpr))
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        r = 0 if self.win.isMaximized() else RADIUS
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, W, H).adjusted(0.5, 0.5, -0.5, -0.5), r, r)
        p.fillPath(path, QColor(8, 8, 9))
        glow = QRadialGradient(QPointF(W / 2, H * 0.34), max(W, H) * 0.55)
        glow.setColorAt(0, QColor(255, 255, 255, 18))
        glow.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(path, glow)
        p.end()
        self.bgc = (key, pm)
        return pm

    def away(self):
        """0 to 1: in step two the greeting shrinks up out of the way."""
        return ease((time.monotonic() - self.t1) / 0.7) if self.stage else 0.0

    def word_size(self):
        return int(min(self.height() * 0.34, self.width() * 0.16) * (1 - 0.55 * self.away()))

    def greeting(self, le):
        """The greeting's middle, and how solid it is `le` seconds in: it fades for the next word, and for good when
        step two's title needs the place (any window that isn't tall)."""
        k = self.away()
        mid, solid = self.height() * (0.29 - 0.17 * k), 1 - ease((le - 3.7) / 0.6)
        if self.step2 is not None and mid + self.word_size() * 0.5 > self.step2.y():
            solid *= 1 - k
        return mid, solid

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        W, H = self.width(), self.height()
        e = time.monotonic() - self.t0
        p.setOpacity(self.alpha)
        p.drawPixmap(0, 0, self.backdrop())
        r = 0 if self.win.isMaximized() else RADIUS
        clip = QPainterPath()
        clip.addRoundedRect(QRectF(self.rect()), r, r)
        p.setClipPath(clip)
        big = max(1.0, min(W / 1160, H / 560))  # bigger ghosts on a bigger window
        for g in self.gh:  # ghosts rising, swaying, nearer ones bigger and brighter
            d = g["d"]
            k = (e * g["sp"] + g["ph"]) % 1
            w = (24 + 70 * d) * big
            x = g["x"] * W + math.sin(e * g["sw"] + g["ph"] * 6) * 26 * d - self.m.x() * 40 * d
            y = H + w - k * (H + w * 2.4) - self.m.y() * 24 * d
            p.setOpacity(self.alpha * (0.08 + 0.26 * d) * math.sin(math.pi * k))
            p.drawPixmap(QPointF(x - w / 2, y), sprite(w))
        self.draw_mascot(p, e)
        p.setOpacity(self.alpha)
        i = int(e // self.CYCLE) % len(self.WORDS)
        le = e % self.CYCLE  # the word being written right now
        f = QFont("Sacramento")
        f.setPixelSize(self.word_size())
        mid, a = self.greeting(le)
        path = QPainterPath()
        path.addText(0, 0, f, self.WORDS[i])
        br = path.boundingRect()
        p.translate(W / 2 - br.center().x(), mid - br.center().y())
        x = br.left() - 40 + ease(le / 2.3) * (br.width() + 80)  # the pen moves left to right
        ink = QLinearGradient(x - 40, 0, x, 0)
        ink.setColorAt(0, QColor(255, 255, 255, int(255 * a)))
        ink.setColorAt(1, QColor(255, 255, 255, 0))
        if self.cache[0] != (i, f.pixelSize()):  # thicken the thin script once per word, like a felt pen
            k = QPainterPathStroker()
            k.setWidth(max(1.5, f.pixelSize() * 0.02))
            k.setCapStyle(Qt.RoundCap)
            k.setJoinStyle(Qt.RoundJoin)
            self.cache = ((i, f.pixelSize()), path.united(k.createStroke(path)).simplified())
        p.fillPath(self.cache[1], QBrush(ink))


SHORTCUTS = [
    (
        "Everywhere",
        [
            ([KEYMOD, "1–4"], "Go to a tab"),
            ([KEYMOD, "Tab"], "Next tab"),
            ([KEYMOD, "R"], "Talk / stop"),
            ([KEYMOD, "F"], "Search cards"),
            ([KEYMOD, "Z"], "Undo delete"),
            ([KEYMOD, "."], "Fold / open the panel"),
            ([KEYMOD, "W"], "Hide Echo"),
            (["?"], "This list"),
        ],
    ),
    (
        "Cards",
        [
            (["Space"], "Flip"),
            (["1", "2"], "Not yet / I knew it"),
            (["→"], "Skip (Today)"),
            (["← → ↑ ↓"], "Move between cards"),
            (["Enter"], "Open"),
            (["Delete"], "Delete (undo-able)"),
            (["Esc"], "Back"),
            ([KEYMOD, "+  −"], "Card size"),
            (["F11"], "Maximize / restore"),
        ],
    ),
    (
        "Talking",
        [
            (["Hold Space"], "Talk while held"),
            ([KEYMOD, "Enter"], "Send"),
            (["S"], "Say your answer (Today)"),
            (["Esc"], "Stop listening"),
        ],
    ),
    (
        "Mouse and trackpad",
        [
            (["Hold ghost"], "Talk while held"),
            (["Swipe ⇆"], "Change tab"),
            (["Pinch"], "Card size"),
            (["Right-click deck"], "Study, exam date, rename"),
            (["Side buttons"], "Back / forward"),
            (["Double-click bar"], "Maximize / restore"),
        ],
    ),
]


class Sheet(Overlay):
    """Every keyboard shortcut and gesture on one page."""

    def __init__(self, win):
        super().__init__(win)
        v = QVBoxLayout(self)
        v.setContentsMargins(48, 32, 48, 32)
        v.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(L("Shortcuts and gestures", "h2", False))
        top.addStretch()
        x = QPushButton(tr("Close  ·  Esc"))
        x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(self.close_)
        top.addWidget(x)
        v.addLayout(top)
        g = QGridLayout()
        g.setHorizontalSpacing(16)
        g.setVerticalSpacing(8)
        v.addLayout(g)
        v.addStretch()
        for c in (1, 3, 5):
            g.setColumnStretch(c, 1)
            g.setColumnMinimumWidth(c, 150)
        for c in (2, 4):
            g.setColumnMinimumWidth(c, 140)
        for col, (title, rows) in enumerate((SHORTCUTS[0], SHORTCUTS[1])):  # three columns of keys and what they do
            g.addWidget(L(title, "section", False), 0, col * 2, 1, 2)
            for r, (ks, what) in enumerate(rows):
                g.addWidget(keys(*ks), r + 1, col * 2)
                g.addWidget(L(what, "body", False), r + 1, col * 2 + 1)
        g.addWidget(L(SHORTCUTS[2][0], "section", False), 0, 4, 1, 2)
        n = 1
        for title, rows in SHORTCUTS[2:]:
            if n > 1:
                g.addWidget(L(title, "section", False), n, 4, 1, 2)
                n += 1
            for ks, what in rows:
                g.addWidget(keys(*ks), n, 4)
                g.addWidget(L(what, "body", False), n, 5)
                n += 1

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Question, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.close_()
        else:
            super().keyPressEvent(e)

    def mouseReleaseEvent(self, e):
        if (e.globalPosition().toPoint() - self.press).manhattanLength() <= 6:
            self.close_()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.base(p, QColor(9, 9, 10))
