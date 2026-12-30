"""Your progress: the streak, its freezes, a calendar of the days you showed up, this week's XP, your daily goal,
achievements and the ghost's outfits. Opens from the streak chip in the top bar."""

import datetime
import math
import time

from PySide6.QtCore import QDate, QLocale, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen, QTransform
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QPushButton, QToolTip, QVBoxLayout, QWidget

from echo_app.config import motion
from echo_app.i18n import day_text, tr, ui_lang
from echo_app.progress import ACHIEVEMENTS, COSTUMES, FREEZE_MAX, FREEZE_MAX_PRO, GOALS
from echo_app.ui.art import flame, mascot, snowflake
from echo_app.ui.fx import Ticker, ease_out
from echo_app.ui.overlays import Overlay
from echo_app.ui.streak import freezes, medal
from echo_app.ui.widgets import Col, L, caps


def weekday_letters():
    loc = QLocale({"pt": "pt_BR", "es": "es_ES"}.get(ui_lang(), "en_US"))
    return [loc.dayName(d, QLocale.NarrowFormat) for d in range(1, 8)]  # Monday first


class StreakBlock(QWidget):
    """The big flame and the number of days."""

    def __init__(self, pg):
        super().__init__()
        self.pg, self.t0 = pg, time.monotonic()
        self.setMinimumHeight(164)
        if motion():
            Ticker.get().add(id(self), self._tick, 30)

    def _tick(self, now, dt):
        self.update()

    def hideEvent(self, e):
        Ticker.get().remove(id(self))
        super().hideEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        k = time.monotonic() - self.t0
        lit = self.pg.done_today()
        flame(p, QRectF(4, 10, 78, 100), k if motion() else 0.0, lit=lit or self.pg.streak > 0)
        f = QFont("Instrument Serif")
        f.setPixelSize(84)
        p.setFont(f)
        p.setPen(QColor(255, 255, 255))
        n = self.pg.streak
        shown = round(n * ease_out(k / 0.9)) if motion() else n
        p.drawText(QRectF(100, 0, 260, 96), Qt.AlignLeft | Qt.AlignVCenter, str(shown))
        f = QFont("Inter")
        f.setPixelSize(17)
        f.setWeight(QFont.Bold)
        p.setFont(f)
        p.drawText(
            QRectF(104, 88, 300, 24),
            Qt.AlignLeft | Qt.AlignVCenter,
            tr("day streak") if n != 1 else tr("day streak, day one"),
        )
        f.setPixelSize(14)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor(189, 189, 189))
        line = (
            tr("Today counts. See you tomorrow.")
            if lit
            else tr("Review a card today to keep it going.") if n else tr("Review a card to start a streak.")
        )
        r = QRectF(104, 112, self.width() - 104, 54)
        p.drawText(r, Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, line + "\n" + tr("Best: {n}", n=self.pg.best))


class Calendar(QWidget):
    """The last 16 weeks, a square a day: brighter for more XP, a snowflake where a freeze kept the streak."""

    CELL, GAP, WEEKS = 15, 4, 16

    def __init__(self, pg):
        super().__init__()
        self.pg = pg
        self.days = pg.calendar(self.WEEKS)
        self.setMouseTracking(True)
        self.setFixedSize(26 + self.WEEKS * (self.CELL + self.GAP), 22 + 7 * (self.CELL + self.GAP))

    def cell(self, i):
        col, row = divmod(i, 7)
        return QRectF(26 + col * (self.CELL + self.GAP), 22 + row * (self.CELL + self.GAP), self.CELL, self.CELL)

    def mouseMoveEvent(self, e):
        for i, (d, xp, state) in enumerate(self.days):
            if self.cell(i).contains(e.position()):
                if state == "future":
                    break
                what = (
                    tr("{x} XP", x=xp)
                    if state == "done"
                    else tr("Streak freeze") if state == "frozen" else tr("No review")
                )
                QToolTip.showText(e.globalPosition().toPoint(), f"{day_text(d, True)}  ·  {what}", self)
                return
        QToolTip.hideText()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont("Inter")
        f.setPixelSize(11)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor(150, 150, 156))
        for row, letter in enumerate(weekday_letters()):
            if row % 2 == 0:
                r = self.cell(row)
                p.drawText(QRectF(0, r.top(), 20, r.height()), Qt.AlignLeft | Qt.AlignVCenter, letter)
        last_month, last_x = None, -100.0
        for i, (d, xp, state) in enumerate(self.days):
            r = self.cell(i)
            if (
                i % 7 == 0 and d.month != last_month and r.left() - last_x > 34
            ):  # month names, never on top of each other
                last_month, last_x = d.month, r.left()
                loc = QLocale({"pt": "pt_BR", "es": "es_ES"}.get(ui_lang(), "en_US"))
                p.setPen(QColor(150, 150, 156))
                p.drawText(
                    QRectF(r.left(), 0, 60, 16),
                    Qt.AlignLeft | Qt.AlignVCenter,
                    loc.toString(QDate(d.year, d.month, 1), "MMM"),
                )
            if state == "future":
                continue
            if state == "done":
                k = min(1.0, xp / max(1, self.pg.goal))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, int(80 + 175 * k)))
            elif state == "frozen":
                p.setPen(QPen(QColor(255, 255, 255, 120), 1))
                p.setBrush(QColor(255, 255, 255, 10))
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(r, 4, 4)
            if state == "frozen":
                snowflake(p, r.center(), 5, QColor(255, 255, 255, 200))
            if d == datetime.date.today():
                p.setPen(QPen(QColor(255, 255, 255), 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), 5, 5)


class WeekBars(QWidget):
    """This week's XP, a bar a day, with your daily goal as a line."""

    def __init__(self, pg):
        super().__init__()
        self.pg, self.t0 = pg, time.monotonic()
        self.setMinimumHeight(150)
        if motion():
            Ticker.get().add(id(self), self._tick, 60)

    def _tick(self, now, dt):
        self.update()
        if now - self.t0 > 0.9:
            return False

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        week, goal = self.pg.week(), self.pg.goal
        top = max([goal] + [x for _, x in week]) * 1.15
        W, H = self.width() - 84, self.height() - 26  # room on the right for the goal's label and the scroll bar
        bw = min(46.0, (W - 6 * 12) / 7)
        k = ease_out((time.monotonic() - self.t0) / 0.8) if motion() else 1.0
        f = QFont("Inter")
        f.setPixelSize(12)
        f.setWeight(QFont.Bold)
        p.setFont(f)
        gy = 16 + (H - 16) * (1 - goal / top)
        p.setPen(QPen(QColor(255, 255, 255, 80), 1, Qt.DashLine))
        p.drawLine(QPointF(0, gy), QPointF(W + 8, gy))
        p.setPen(QColor(150, 150, 156))
        p.drawText(QRectF(W + 14, gy - 8, 70, 16), Qt.AlignLeft | Qt.AlignVCenter, tr("goal {g}", g=goal))
        letters = weekday_letters()
        for i, (d, xp) in enumerate(week):
            x = i * (W - bw) / 6
            h = (H - 16) * (xp / top) * k
            today = i == 6
            r = QRectF(x, 16 + (H - 16) - h, bw, max(2.0, h))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255) if today else QColor(255, 255, 255, 150 if xp >= goal else 70))
            p.drawRoundedRect(r, 6, 6)
            if xp:
                p.setPen(QColor(255, 255, 255))
                p.drawText(QRectF(x - 10, r.top() - 16, bw + 20, 14), Qt.AlignCenter, str(xp))
            p.setPen(QColor(255, 255, 255) if today else QColor(150, 150, 156))
            p.drawText(QRectF(x, H + 6, bw, 18), Qt.AlignCenter, letters[d.weekday()])


class Medals(QWidget):
    """Every achievement: lit once earned, an outline until then. Point at one to see how to get it."""

    COLS, CW, CH = 6, 96, 92

    def __init__(self, pg):
        super().__init__()
        self.pg = pg
        self.setMouseTracking(True)
        rows = math.ceil(len(ACHIEVEMENTS) / self.COLS)
        self.setMinimumSize(self.COLS * self.CW, rows * self.CH)

    def spot(self, i):
        cw = max(self.CW, self.width() / self.COLS)
        col, row = i % self.COLS, i // self.COLS
        return QRectF(col * cw, row * self.CH, cw, self.CH)

    def mouseMoveEvent(self, e):
        for i, (aid, title, how) in enumerate(ACHIEVEMENTS):
            if self.spot(i).contains(e.position()):
                when = self.pg.d["achievements"].get(aid)
                tip = f"{tr(title)}  ·  {tr(how)}" + (
                    f"  ·  {day_text(datetime.date.fromisoformat(when), year=True)}" if when else ""
                )
                QToolTip.showText(e.globalPosition().toPoint(), tip, self)
                return
        QToolTip.hideText()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont("Inter")
        f.setPixelSize(12)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        fm = QFontMetrics(f)
        for i, (aid, title, _) in enumerate(ACHIEVEMENTS):
            r = self.spot(i)
            got = self.pg.unlocked(aid)
            medal(p, QPointF(r.center().x(), r.top() + 30), 24, aid, lit=got)
            p.setPen(QColor(255, 255, 255) if got else QColor(130, 130, 136))
            p.drawText(
                QRectF(r.left() + 2, r.top() + 60, r.width() - 4, 18),
                Qt.AlignCenter,
                fm.elidedText(tr(title), Qt.ElideRight, int(r.width() - 6)),
            )


class Wardrobe(QWidget):
    """The ghost's outfits. Each one unlocks with an achievement (or all at once with Echo Pro)."""

    TW, TH = 104, 118

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(self.TH + 4)
        self.setMinimumWidth(len(self.items()) * (72 + 8) - 8)

    def items(self):
        return COSTUMES

    def spot(self, i):
        w = min(self.TW, (self.width() + 8) / len(self.items()) - 8)  # narrower when the column is
        return QRectF(i * (w + 8), 2, w, self.TH)

    def why_locked(self, rule):
        title, how = next(((t, h) for a, t, h in ACHIEVEMENTS if a == rule), ("", ""))
        line = tr("Unlock: {how}", how=tr(how))
        if self.win.pro_available():
            line += "  ·  " + tr("or get Echo Pro")
        return line

    def mouseMoveEvent(self, e):
        for i, (cid, name, rule) in enumerate(self.items()):
            if self.spot(i).contains(e.position()):
                ok = self.win.progress.costume_ok(cid, self.win.is_pro())
                QToolTip.showText(
                    e.globalPosition().toPoint(), tr(name) + ("" if ok else "  ·  " + self.why_locked(rule)), self
                )
                return
        QToolTip.hideText()

    def mouseReleaseEvent(self, e):
        for i, (cid, name, rule) in enumerate(self.items()):
            if self.spot(i).contains(e.position()):
                if self.win.progress.set_costume(cid, self.win.is_pro()):
                    self.win.costume_changed()
                    self.update()
                else:
                    QToolTip.showText(e.globalPosition().toPoint(), self.why_locked(rule), self)
                return

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pg, pro = self.win.progress, self.win.is_pro()
        f = QFont("Inter")
        f.setPixelSize(12)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        fm = QFontMetrics(f)
        for i, (cid, name, rule) in enumerate(self.items()):
            r = self.spot(i)
            ok, on = pg.costume_ok(cid, pro), pg.costume == cid
            p.setPen(QPen(QColor(255, 255, 255) if on else QColor(255, 255, 255, 30), 2 if on else 1))
            p.setBrush(QColor(42, 42, 46) if on else QColor(29, 29, 32))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 16, 16)
            p.setOpacity(1.0 if ok else 0.35)
            gw = 46
            t = QTransform()
            t.translate(r.center().x() - gw / 2, r.top() + 32)
            t.scale(gw, gw * 1.1)
            mascot(p, t, costume=cid)
            p.setOpacity(1.0)
            p.setPen(QColor(255, 255, 255) if ok else QColor(130, 130, 136))
            p.drawText(
                QRectF(r.left() + 4, r.bottom() - 24, r.width() - 8, 18),
                Qt.AlignCenter,
                fm.elidedText(tr(name), Qt.ElideRight, int(r.width() - 8)),
            )
            if not ok:  # a small lock
                c = QPointF(r.right() - 18, r.top() + 18)
                p.setPen(QPen(QColor(255, 255, 255, 170), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(c.x() - 5, c.y() - 10, 10, 12), 0, 180 * 16)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 170))
                p.drawRoundedRect(QRectF(c.x() - 7, c.y() - 4, 14, 10), 2, 2)


class ProgressSheet(Overlay):
    """Your progress, over the whole panel. Esc or Close goes back."""

    def __init__(self, win):
        super().__init__(win)
        pg = win.progress
        pg.settle()
        v = QVBoxLayout(self)
        v.setContentsMargins(48, 28, 48, 24)
        v.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(L("Your progress", "h2", False))
        lv, into, need = pg.level()
        top.addWidget(
            L(
                tr("Level {n}", n=lv) + "  ·  " + tr("{a} of {b} XP to level {c}", a=into, b=need, c=lv + 1),
                "mut",
                False,
            ),
            0,
            Qt.AlignBottom,
        )
        top.addStretch()
        share = QPushButton(tr("Share my streak"))
        share.setCursor(Qt.PointingHandCursor)
        share.clicked.connect(win.share_streak)
        x = QPushButton(tr("Close  ·  Esc"))
        x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(self.close_)
        top.addWidget(share)
        top.addWidget(x)
        v.addLayout(top)
        cols = QHBoxLayout()
        cols.setSpacing(40)
        v.addLayout(cols, 1)
        # left: the streak, its freezes, the calendar
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addWidget(StreakBlock(pg))
        cap = FREEZE_MAX_PRO if win.is_pro() else FREEZE_MAX
        flakes = QWidget()
        flakes.setFixedSize(cap * 24 + 4, 30)

        def paint_flakes(e, w=flakes):
            p = QPainter(w)
            p.setRenderHint(QPainter.Antialiasing)
            freezes(p, QPointF(10, 15), cap, pg.freezes, 8)

        flakes.paintEvent = paint_flakes
        fr = QWidget()
        fl = QHBoxLayout(fr)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(10)
        fl.addWidget(flakes, 0, Qt.AlignTop)
        fl.addWidget(
            L(
                tr("{n} of {m} streak freezes. A missed day uses one; you earn one every 7 days.", n=pg.freezes, m=cap),
                "is",
            ),
            1,
        )
        fr.setMaximumWidth(Calendar.WEEKS * (Calendar.CELL + Calendar.GAP) + 26)
        left.addWidget(fr)
        if pg.can_repair() and win.pro_available():
            rep = QPushButton(
                tr("Repair my {n}-day streak", n=pg.d["streak"]["lost"]) + ("" if win.is_pro() else "  ·  Pro")
            )
            rep.setObjectName("pri")
            rep.setCursor(Qt.PointingHandCursor)
            rep.clicked.connect(win.repair_streak)
            left.addWidget(rep, 0, Qt.AlignLeft)
        left.addSpacing(8)
        left.addWidget(caps("Last 16 weeks", "kicker"))
        left.addWidget(Calendar(pg))
        left.addStretch()
        cols.addLayout(left, 0)
        # right: goal, this week, achievements, outfits
        right = Col()
        right.v.setSpacing(8)
        right.section("Daily goal")
        gl = QHBoxLayout()
        gl.setSpacing(8)
        grp = QButtonGroup(self)
        for name, xp in GOALS:
            b = QPushButton(f"{tr(name)}  ·  {xp} XP")
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setChecked(pg.goal == xp)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, xp=xp: win.set_goal(xp))
            grp.addButton(b)
            gl.addWidget(b)
        gl.addStretch()
        gw = QWidget()
        gw.setLayout(gl)
        right.v.addWidget(gw)
        right.section("This week")
        right.v.addWidget(WeekBars(pg))
        right.section("Achievements")
        right.v.addWidget(Medals(pg))
        right.section("Your ghost")
        right.v.addWidget(Wardrobe(win))
        cols.addWidget(right, 1)
        QTimer.singleShot(0, self.setFocus)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape,):
            self.close_()
        else:
            super().keyPressEvent(e)

    def mouseMoveEvent(self, e):
        pass  # clicks and drags here are for the controls, not for moving the window

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.base(p, QColor(9, 9, 10))
