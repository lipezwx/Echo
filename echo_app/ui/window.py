"""The window: a wide floating panel at the bottom of the screen."""

import datetime
import threading
import time

from PySide6.QtCore import QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRect, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor, QDesktopServices, QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)
from echo_app import pro
from echo_app.ai.cards import deepen_all, regroup
from echo_app.ai.engines import engine, local_file, prime_local
from echo_app.ai.router import best_match
from echo_app.config import S, cfg, log, motion
from echo_app.i18n import _UI, tr
from echo_app.jobs import Job
from echo_app.progress import ACHIEVEMENTS, COSTUMES, Progress
from echo_app.speech import whisper
from echo_app.srs import daily_card, deck_info, group_of, rate
from echo_app.store import load_cards, save_cards
from echo_app.ui.art import logo
from echo_app.ui.capture import Capture
from echo_app.ui.chrome import Dock, DockRow, Frame, Lights, Toolbar
from echo_app.ui.fx import FxLayer
from echo_app.ui.gestures import Gestures
from echo_app.ui.library import Library, Tile
from echo_app.ui.overlays import Hello, Sheet
from echo_app.ui.platform import blur_behind, notify
from echo_app.ui.settings import Setup
from echo_app.ui.streak import Banner
from echo_app.ui.theme import QSS, scaled
from echo_app.ui.today import Today
from echo_app.ui.widgets import Mic


# ---------- the window ----------
class Win(QMainWindow):
    """A wide floating panel that sits at the bottom of the screen."""

    TOP, GRIP, MIN_W, MIN_H = Dock.H + 16, 8, 900, 480  # folded height (just the dock), resize grip, smallest size

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Echo")
        self.cards = load_cards()
        self.progress = Progress()  # the streak, the daily goal, XP and achievements
        self.dress()
        self.pin, self.collapsed, self.blurred, self.full_h = cfg("pin", "1") != "0", False, False, 620
        self.drag, self.cur, self.hooked, self.ai_warm = None, None, None, False
        self.hold = threading.Event()  # set while you wait on the AI: background work pauses
        fl = Qt.FramelessWindowHint | Qt.Window
        if self.pin:
            fl |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(fl)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(1160, self.full_h)
        self.setMinimumSize(self.MIN_W, self.MIN_H)
        self.fr = Frame(self)
        self.setCentralWidget(self.fr)
        self.lay = QVBoxLayout(self.fr)
        self.lay.setContentsMargins(8, 8, 8, 8)
        self.lay.setSpacing(0)
        self.bar = self.st = self.dk = None
        self.scale = 1.0
        self.build()
        self.fxl = FxLayer(self.fr)  # sparks, confetti and "+10 XP", over everything
        self.banner = Banner(self)  # "Daily goal reached", achievements
        self.tl = QFrame(self.fr)
        self.tl.setObjectName("toast")
        self.tl.setAttribute(Qt.WA_StyledBackground)
        self.tl.setMinimumHeight(42)
        th = QHBoxLayout(self.tl)
        th.setContentsMargins(18, 7, 8, 7)
        th.setSpacing(8)
        self.tlt = QLabel()
        self.tlt.setObjectName("toastt")
        self.tlb = QPushButton(tr("Undo"))
        self.tlb.setObjectName("toastb")
        self.tlb.setCursor(Qt.PointingHandCursor)
        self.toast_fn = self.undo
        self.tlb.clicked.connect(lambda: self.toast_fn())
        th.addWidget(self.tlt)
        th.addWidget(self.tlb)
        self.tl.hide()
        self.undo_buf = None
        self.tlh = QTimer(self)
        self.tlh.setSingleShot(True)
        self.tlh.timeout.connect(self.tl.hide)
        self.tray = None
        self.quitting = False
        self.tray_sync()
        self._fit = QTimer(self)
        self._fit.setSingleShot(True)
        self._fit.setInterval(120)
        self._fit.timeout.connect(self.fit)  # after resizing settles
        self.day = QTimer(self)
        self.day.timeout.connect(self.daily_tick)
        self.day.start(10 * 60 * 1000)  # a new day while running, the evening streak reminder
        self.badges()
        QShortcut(QKeySequence("Ctrl+Z"), self, self.undo)
        for i in range(4):
            QShortcut(QKeySequence(f"Ctrl+{i + 1}"), self, lambda i=i: self.go(i))
        QShortcut(QKeySequence("Ctrl+R"), self, self.record)
        QShortcut(QKeySequence("Ctrl+N"), self, lambda: self.go(1))
        QShortcut(QKeySequence("Ctrl+F"), self, self.find)
        QShortcut(QKeySequence("Ctrl+."), self, self.collapse)
        QShortcut(QKeySequence("Ctrl+Tab"), self, lambda: self.next_tab(1))
        QShortcut(QKeySequence("Ctrl+Shift+Tab"), self, lambda: self.next_tab(-1))
        QShortcut(QKeySequence("Ctrl+W"), self, self.hide_win)
        QShortcut(QKeySequence("Ctrl+Q"), self, self.quit_all)
        for k in ("?", "F1", "Ctrl+/"):
            QShortcut(QKeySequence(k), self, self.help)
        for k, d in (("Ctrl+=", 1), ("Ctrl++", 1), ("Ctrl+-", -1)):
            QShortcut(QKeySequence(k), self, lambda d=d: self.zoom_cards(d))
        QShortcut(QKeySequence("Ctrl+0"), self, lambda: self.zoom_cards(0, reset=True))
        for k in ("F11", "Ctrl+Shift+M"):
            QShortcut(QKeySequence(k), self, self.toggle_max)
        Tile.zoom(int(cfg("tile", "1")))
        self.gest = Gestures(self)
        QApplication.instance().installEventFilter(self.gest)
        self.over = None
        self.go(0)
        QTimer.singleShot(
            1500, lambda: setattr(self, "_warm", Job(whisper)) or self._warm.start()
        )  # load voice model in the background
        QTimer.singleShot(6000, lambda: self.warm_ai() if engine() == "local" else None)  # and the built-in AI
        QTimer.singleShot(9000, self.enrich)  # questions a card was still waiting for last time
        QTimer.singleShot(12000, self.check_pro)  # an Echo Pro key is re-checked about once a week

    def build(self):
        """Make the top strip, the four pages and the dock. Run again to switch language or study mode on the spot."""
        at = self.st.currentIndex() if self.st else 0
        for w in (self.bar, self.st, self.dk):
            if w:
                self.lay.removeWidget(w)
                w.hide()
                w.deleteLater()
        self.st = QStackedWidget()
        self.pages = [Today(self), Capture(self), Library(self), QWidget()]  # Settings is built when you first open it
        for p in self.pages:
            self.st.addWidget(p)
        self.bar = Toolbar(self)
        self.dk = DockRow(self)
        self.tabs = self.dk.tabs
        self.lay.addWidget(self.bar)
        self.lay.addWidget(self.st, 1)
        self.lay.addWidget(self.dk)
        for w in ("fxl", "banner", "tl"):
            if hasattr(self, w):
                getattr(self, w).raise_()
        if self.over is not None if hasattr(self, "over") else False:
            self.over.raise_()
        self.fit()
        self.go(at, slide=False)

    def rebuild(self):
        _UI["lang"] = None
        self.build()

    def fit(self):
        """Make text and controls bigger on big windows (like maximized), and keep lines from getting too long."""
        h, w = self.height(), self.width()
        k = 1.0 if h < 680 else 1.12 if h < 860 else 1.24
        if w > 2200:
            k = max(k, 1.3)
        if self.st:
            self.st.setContentsMargins(max(0, (w - 1900) // 2), 0, max(0, (w - 1900) // 2), 0)
        if k == self.scale:
            return
        self.scale = k
        Tile.ui = k
        Tile.zoom(int(cfg("tile", "1")))
        QApplication.instance().setStyleSheet(scaled(QSS, k))
        if self.st:
            self.pages[1].mic.resize_to(int(Mic.SZ * k))
            if self.st.currentIndex() == 2:
                self.pages[2].refresh(self.cards)

    def set_profile(self, mode=None, lang=None):
        """Personal or university, and the main language: saved, then the whole window is rebuilt in place."""
        if mode:
            S.setValue("mode", mode)
        if lang:
            S.setValue("ui", lang)
            S.setValue("lang", lang)  # Echo also listens for this language
        self.rebuild()

    def toggle_max(self):
        if self.collapsed:
            self.collapse(False)
        self.showNormal() if self.isMaximized() else self.showMaximized()
        S.setValue("max", "1" if self.isMaximized() else "0")
        QTimer.singleShot(60, lambda: (self.glass_apply(), [l.update() for l in self.findChildren(Lights)]))

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange:
            self.fr.invalidate()

    def tint(self):
        """How see-through the panel is: very when the OS blurs behind it, a little when it can't, not at all with glass off."""
        return 255 if cfg("glass", "1") == "0" else 222 if self.blurred else 246

    def glass_apply(self):
        self.blurred = blur_behind(self, cfg("glass", "1") != "0")
        self.fr.invalidate()

    def dock(self):
        """Where you left it last time; otherwise bottom-centre on the screen."""
        try:
            x, y, w, h = (int(n) for n in str(cfg("geo")).split(","))
        except ValueError:
            x = None
        if x is not None and QGuiApplication.screenAt(QRect(x, y, w, h).center()):
            self.resize(max(w, self.MIN_W), max(h, self.MIN_H))
            self.move(x, y)
            return
        g = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        w = min(self.width(), g.width() - 48)
        self.resize(w, self.height())
        self.move(g.x() + (g.width() - w) // 2, g.y() + g.height() - self.height() - 22)

    def closeEvent(self, e):
        if not self.isMaximized():
            S.setValue(
                "geo", f"{self.x()},{self.y()},{self.width()},{self.full_h if self.collapsed else self.height()}"
            )
        if self.tray and not self.quitting:  # keep running in the tray for tomorrow's card
            e.ignore()
            self.hide()
            if not S.value("tray_told"):
                S.setValue("tray_told", "1")
                self.notify(
                    tr("Echo is still here"),
                    tr("It keeps running in the tray to show each day's card. Quit it from the tray icon."),
                )
            return
        super().closeEvent(e)
        QApplication.quit()

    def quit_all(self):
        self.quitting = True
        self.close()

    def bring(self, page=None):
        """Show the window and put it in front, optionally on a page."""
        self.showMaximized() if self.isMaximized() or cfg("max") == "1" else self.showNormal()
        self.raise_()
        self.activateWindow()
        self.hook()
        if page is not None:
            self.go(page)
        QTimer.singleShot(80, self.glass_apply)

    def tray_sync(self):
        """A tray / menu bar icon when Echo should stay running: with daily reminders on."""
        want = cfg("remind", "1") != "0" and QSystemTrayIcon.isSystemTrayAvailable()
        if want and not self.tray:
            self.tray = QSystemTrayIcon(QIcon(logo(64)), self)
            self.tray.setToolTip(tr("Echo"))
            m = QMenu()
            m.addAction(tr("Today's card"), lambda: self.bring(0))
            m.addAction(tr("Talk to Echo"), lambda: (self.bring(), self.record()))
            m.addAction(tr("My cards"), lambda: self.bring(2))
            m.addSeparator()
            m.addAction(tr("Quit Echo"), self.quit_all)
            self.tray.setContextMenu(m)
            self._tm = m
            self.tray.activated.connect(
                lambda r: self.bring(0) if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None
            )
            self.tray.messageClicked.connect(lambda: self.bring(0))
            self.tray.show()
        elif not want and self.tray:
            self.tray.hide()
            self.tray.deleteLater()
            self.tray = None

    def notify(self, title, body):
        notify(title, body, self.tray, lambda: self.bring(0))

    def notify_today(self, force=False):
        """Once a day: today's card as a notification, unless the window is already showing it."""
        today = datetime.date.today().isoformat()
        if not force and (
            S.value("notified") == today or cfg("daily", "off") == "off" or (self.isVisible() and self.isActiveWindow())
        ):
            return False
        c = daily_card(self.cards)
        if not c:
            return False
        S.setValue("notified", today)
        self.notify(f"Echo · {c['title']}", f"{c['front']}\n" + tr("Open Echo to see the answer."))
        return True

    def regroup(self):
        if not self.cards:
            self.toast("No cards to sort yet")
            return
        self.toast("Sorting your cards…")
        self._rg = Job(regroup, [dict(c) for c in self.cards])

        def done(m):
            for c in self.cards:
                if c["id"] in m:
                    c["topic"] = m[c["id"]]
            save_cards(self.cards)
            self.pages[2].blobs.clear()
            self.toast(tr("Sorted into {n} topics", n=len(set(m.values()))))
            self.go(2)

        self._rg.ok.connect(done)
        self._rg.fail.connect(lambda e: self.toast("The AI couldn't sort them. Try again later"))
        self._rg.start()

    def rate(self, i, knew, said=False, at=None):
        """You said whether you knew a card: schedule when it comes back, count it for your streak and goal,
        celebrate what it earned, then on to the next card. said: you said or typed the answer first.
        at: where on the panel to celebrate (the button you pressed)."""
        c = next((c for c in self.cards if c["id"] == i), None)
        if not c:
            return
        n = rate(c, knew)
        save_cards(self.cards)
        gain = self.progress.review(knew, said=said, pro=self.is_pro(), ctx=self.achievement_ctx())
        self.pages[2].blobs.pop(i, None)
        self.pages[0].refresh(self.cards, entering=True)
        self.celebrate(gain, at, knew)
        back = tr("Back in {n} days", n=n) if knew else tr("Back tomorrow")
        self.toast(back if motion() else f"+{gain.xp} XP  ·  {back}")  # with motion on, the XP floats up instead

    # --- the daily loop
    def is_pro(self):
        return pro.active()

    def pro_available(self):
        return pro.available()

    def achievement_ctx(self):
        """What the achievements need to know about your cards. The deck pass only runs until "Mastered" is won."""
        if self.progress.unlocked("mastered"):
            return {"cards": len(self.cards), "mastered": 1}
        info = deck_info(self.cards)
        return {"cards": len(self.cards), "mastered": sum(1 for n, _, k in info.values() if n >= 3 and k >= 0.8)}

    def celebrate(self, gain, at=None, knew=None):
        """Show what an action earned: XP floating up, sparks, the ghosts hopping, the streak flaring, the goal bar
        filling, and a banner for a goal reached, an achievement, a freeze or a level."""
        fx, fr = self.fxl, self.fr.rect()
        at = at if at is not None else QPointF(fr.width() / 2, fr.height() * 0.45)
        if gain.xp:
            fx.text(at + QPointF(0, -24), f"+{gain.xp} XP", 30)
        if knew:
            fx.burst(at, "spark", 16, speed=380)
            self.fr.cheer(big=gain.combo >= 5)
            if gain.combo >= 3:
                fx.ring(at, 70 + 6 * min(gain.combo, 10))
        chip = self.bar.streak if self.bar else None
        if chip is not None:
            chip.refresh()
            if gain.extended:
                chip.flare()
                fx.burst(fx.at(chip, QPointF(22, 17)), "spark", 10, speed=220)
        today = self.pages[0]
        if getattr(today, "goalbar", None) is not None:
            from shiboken6 import isValid

            if isValid(today.goalbar):
                today.goalbar.refresh(combo=gain.combo)
                if gain.goal_reached:
                    today.goalbar.flash()
        if gain.goal_reached:
            fx.confetti(90)
            self.fr.cheer(big=True)
            self.banner.say(
                tr("Daily goal reached!"),
                tr("{x} XP today. Your ghost is proud of you.", x=self.progress.xp_today()),
                "goal",
            )
        if gain.extended and gain.streak in (3, 7, 14, 30, 50, 100, 200, 365, 500, 1000):
            self.banner.say(
                tr("{n}-day streak!", n=gain.streak), tr("You've shown up {n} days in a row.", n=gain.streak), "streak"
            )
        if gain.freeze_earned:
            self.banner.say(tr("Streak freeze earned"), tr("Miss a day and it keeps your streak going."), "freeze")
        for a in gain.unlocked:
            title, how = next(((ti, h) for aid, ti, h in ACHIEVEMENTS if aid == a), (a, ""))
            outfit = next((name for cid, name, rule in COSTUMES if rule == a), None)
            line = tr(how) + ("  ·  " + tr("New outfit: {o}", o=tr(outfit)) if outfit else "")
            self.banner.say(tr(title), line, a)
        if gain.level_up:
            self.banner.say(tr("Level {n}", n=gain.level_up), tr("Keep going: every card counts."), "level")
        self.badges()
        self.dress()

    def badges(self):
        """A dot on Today while today's card still waits (and the streak with it)."""
        if self.dk:
            self.dk.tabs.badge(0, bool(self.cards) and not self.progress.done_today())

    def dress(self):
        """The ghost's outfit and mood everywhere it appears."""
        pg, hour = self.progress, datetime.datetime.now().hour
        Mic.costume = pg.costume if pg.costume_ok(pg.costume, self.is_pro()) else "none"
        Mic.mood = "happy" if pg.goal_done() else "worried" if pg.at_risk() and hour >= 18 else None
        if getattr(self, "st", None) and self.pages:
            self.pages[1].mic.update()

    def costume_changed(self):
        self.dress()
        self.toast("Your ghost has a new look")

    def set_goal(self, xp):
        self.progress.set_goal(xp)
        if self.bar:
            self.bar.streak.refresh()
        if self.st and self.st.currentIndex() == 0:
            self.pages[0].refresh(self.cards)
        self.toast(tr("Daily goal: {x} XP", x=xp))

    def show_progress(self):
        from echo_app.ui.progress_view import ProgressSheet

        self.overlay(ProgressSheet)

    def share_streak(self):
        from echo_app.ui.share import save_and_copy

        try:
            path = save_and_copy(self.progress)
        except Exception as e:  # noqa: BLE001 - a picture that can't be saved shouldn't take Echo down
            log(f"share failed: {e}")
            self.toast("Couldn't make the picture")
            return
        self.toast(
            "Copied, and saved in Pictures. Paste it anywhere",
            action=(tr("Show"), lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))),
        )

    def repair_streak(self):
        if not self.is_pro():
            QDesktopServices.openUrl(QUrl(pro.CHECKOUT_URL))
            return
        if self.progress.repair():
            self.bar.streak.refresh()
            self.bar.streak.flare()
            self.fxl.confetti(60)
            self.toast(tr("Streak repaired: {n} days", n=self.progress.streak))
            if self.over is not None:
                self.over.close_()

    def check_pro(self):
        if pro.available() and pro.due_for_check():
            self._pro = Job(pro.validate)
            self._pro.ok.connect(lambda ok: self.dress())
            self._pro.start()

    def daily_tick(self):
        """Every few minutes: a new day settles the streak; in the evening, a reminder if the streak is at risk."""
        self.progress.settle()
        if self.bar:
            self.bar.streak.refresh(animate=False)
        self.badges()
        self.dress()
        self.notify_today()
        self.remind_streak()

    def remind_streak(self, force=False):
        """One evening nudge, like Duolingo's, when you have a streak and haven't reviewed today."""
        now, pg = datetime.datetime.now(), self.progress
        today = now.date().isoformat()
        hour = int(cfg("streak_hour", "19") or 19)
        if not force and (
            cfg("streak_remind", "1") == "0"
            or not pg.at_risk()
            or now.hour < hour
            or S.value("streak_nudged") == today
            or (self.isVisible() and self.isActiveWindow())
        ):
            return False
        S.setValue("streak_nudged", today)
        n = max(1, pg.streak)
        self.notify(tr("Your {n}-day streak ends at midnight", n=n), tr("One card keeps it going. It takes a minute."))
        return True

    def seen(self, i):
        """Count a review (flipped to the answer, or opened), for 'Least reviewed'."""
        c = next((c for c in self.cards if c["id"] == i), None)
        if c:
            c["seen"] = c.get("seen", 0) + 1
            c["last"] = time.time()
            self.pages[2].blobs.pop(i, None)
            save_cards(self.cards)

    def set_cat(self, i, name):
        c = next((c for c in self.cards if c["id"] == i), None)
        if not c:
            return
        if name:
            c["cat"] = name
        else:
            c.pop("cat", None)
        save_cards(self.cards)
        self.pages[2].blobs.pop(i, None)
        self.pages[2].refresh(self.cards)
        self.toast(tr("Moved to {g}", g=tr(group_of(c))))

    def set_pin(self, on):
        self.pin = on
        S.setValue("pin", "1" if on else "0")
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self._fx = None
        self.show()
        self.hook()
        QTimer.singleShot(80, self.glass_apply)  # changing a window flag re-creates the native window

    # --- resizing from any edge or corner. Watching the native window sees the mouse even over buttons and text.
    def hook(self):
        wh = self.windowHandle()
        if wh is not None and wh is not self.hooked:
            wh.installEventFilter(self)
            self.hooked = wh

    def resizing(self):
        return self.drag is not None

    def edges_at(self, p):
        if self.isMaximized() or self.isFullScreen():
            return Qt.Edge(0)
        e, g = Qt.Edge(0), self.GRIP
        if p.x() < g:
            e |= Qt.LeftEdge
        if p.x() >= self.width() - g:
            e |= Qt.RightEdge
        if not self.collapsed:
            if p.y() < g:
                e |= Qt.TopEdge
            if p.y() >= self.height() - g:
                e |= Qt.BottomEdge
        return e

    def hover(self, e):
        L_, R, T, B = Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge
        shape = (
            Qt.SizeFDiagCursor
            if e in (L_ | T, R | B)
            else (
                Qt.SizeBDiagCursor
                if e in (R | T, L_ | B)
                else Qt.SizeHorCursor if e in (L_, R) else Qt.SizeVerCursor if e in (T, B) else None
            )
        )
        if shape == self.cur:
            return
        if self.cur is not None:
            QApplication.restoreOverrideCursor()
        if shape is not None:
            QApplication.setOverrideCursor(QCursor(shape))
        self.cur = shape

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.MouseMove:
            if self.drag:
                self.drag_to(ev.globalPosition().toPoint())
                return True
            if not ev.buttons():
                self.hover(self.edges_at(ev.position().toPoint()))
        elif t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
            e = self.edges_at(ev.position().toPoint())
            if e:
                if not self.windowHandle().startSystemResize(e):  # macOS and some Linux setups say no: resize by hand
                    self.drag = (e, ev.globalPosition().toPoint(), self.geometry())
                return True
        elif t == QEvent.MouseButtonRelease and self.drag:
            self.drag = None
            self.fr.update()
            return True
        elif t == QEvent.Leave and not self.drag:
            self.hover(Qt.Edge(0))
        return False

    def drag_to(self, gp):
        e, g0, r0 = self.drag
        d = gp - g0
        r = QRect(r0)
        mw, mh = self.minimumWidth(), self.minimumHeight()
        if e & Qt.LeftEdge:
            r.setLeft(min(r0.left() + d.x(), r0.right() - mw + 1))
        if e & Qt.RightEdge:
            r.setRight(max(r0.right() + d.x(), r0.left() + mw - 1))
        if e & Qt.TopEdge:
            r.setTop(min(r0.top() + d.y(), r0.bottom() - mh + 1))
        if e & Qt.BottomEdge:
            r.setBottom(max(r0.bottom() + d.y(), r0.top() + mh - 1))
        self.setGeometry(r)

    def collapse(self, on=None):
        """Fold the panel down to just its dock (and back), keeping its bottom edge where it is."""
        on = (not self.collapsed) if on is None else on
        if on == self.collapsed:
            return
        if on and self.isMaximized():
            self.showNormal()
            S.setValue("max", "0")
        bottom = self.y() + self.height()
        self.collapsed = on
        if on:
            self.full_h = self.height()
            self.st.hide()
            self.bar.hide()
            self.dk.fold(True)
            self.setMinimumHeight(0)
            self.setFixedHeight(self.TOP)
            self.move(self.x(), bottom - self.TOP)
        else:
            self.dk.fold(False)
            self.setMinimumHeight(self.MIN_H)
            self.setMaximumHeight(16777215)
            self.bar.show()
            self.st.show()
            self.resize(self.width(), self.full_h)
            self.move(self.x(), bottom - self.full_h)
        self.tl.hide()
        for l in self.findChildren(Lights):
            l.update()

    def warm_ai(self):
        """Load the built-in AI in the background the first time it might be needed, so the first card is quick."""
        if self.ai_warm or not local_file():
            return  # from source, the first card downloads it instead
        self.ai_warm = True
        self._ai = Job(prime_local)
        self._ai.fail.connect(lambda e: setattr(self, "ai_warm", False))
        self._ai.start()

    def rec_ui(self, live=False, sec=0, busy=False, lv=0.0):
        self.dk.rec.state(live=live, busy=busy, lv=lv, sec=sec)
        self.fr.set_mode("listen" if live else "think" if busy else "idle", lv)  # the ghosts listen and think with you

    def record(self):
        """The record button: on Today, while Echo is listening to your answer, it stops that; everywhere else it talks to Echo."""
        t = self.pages[0]
        if t.rec.on and not self.collapsed and self.st.currentIndex() == 0:
            t.listen()
            return
        if self.pages[1].busy:
            return
        self.go(1)
        self.pages[1].toggle()

    def find(self):
        self.go(2)
        self.pages[2].close_card()
        self.pages[2].search.setFocus()
        self.pages[2].search.selectAll()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "over", None) is not None:
            self.over.setGeometry(self.fr.rect())
        if getattr(self, "fxl", None) is not None:
            self.fxl.fit()
        if self.st:
            self._fit.start() if hasattr(self, "_fit") else None

    def overlay(self, kind):
        if self.over is not None and self.over.isVisible():
            self.over.close_()
            return
        if self.collapsed:
            self.collapse(False)
        self.over = kind(self)

    def welcome(self):
        self.overlay(Hello)

    def help(self):
        self.overlay(Sheet)

    def next_tab(self, d):
        self.go((self.st.currentIndex() + d) % 4)

    def back(self):
        """Mouse back button / Esc-like: close the open card, else the previous tab."""
        if self.over is not None and self.over.isVisible():
            self.over.close_()
        elif self.st.currentIndex() == 2 and self.pages[2].sel:
            self.pages[2].close_card()
        else:
            self.next_tab(-1)

    def zoom_cards(self, d, reset=False):
        k = 1 if reset else max(0, min(len(Tile.SIZES) - 1, int(cfg("tile", "1")) + d))
        S.setValue("tile", str(k))
        Tile.zoom(k)
        if self.st.currentIndex() != 2:
            self.go(2)
        else:
            self.pages[2].refresh(self.cards)
        self.toast(["Small cards", "Medium cards", "Large cards", "Extra large cards"][k])

    def hide_win(self):
        if self.tray:
            self.hide()
        else:
            self.showMinimized()

    def go(self, i, open_id=None, slide=True):
        if self.collapsed:
            self.collapse(False)
        was = self.st.currentIndex()
        if i == 3:
            self.settings_page()
        self.tabs.select(i)
        self.st.setCurrentIndex(i)
        if i == 0:
            self.pages[0].extra = False
            self.pages[0].deck = None
            self.pages[0].refresh(self.cards)
        if i == 1:  # empty box: keys go to the page, so Space talks
            cap = self.pages[1]
            if cap.tx.toPlainText().strip() and not cap.tx.isReadOnly():
                cap.tx.setFocus()
            else:
                cap.setFocus()
            if engine() == "local":
                self.warm_ai()
        if i == 2:
            if not open_id:
                self.pages[2].sel = None
                self.pages[2].fresh = set()
                self.pages[2].cat = None
            self.pages[2].refresh(self.cards, open_id)
        if i == 3:
            self.pages[3].refresh()
        if slide and i != was and motion() and self.isVisible():  # the new page glides in from the side it's on
            pg = self.st.widget(i)
            a = QPropertyAnimation(pg, b"pos", self)
            a.setDuration(240)
            a.setEasingCurve(QEasingCurve.OutCubic)
            a.setStartValue(QPoint(36 if i > was else -36, 0))
            a.setEndValue(QPoint(0, 0))
            a.start()
            self._slide = a

    def settings_page(self):
        """Settings, made the first time it's needed: a quicker start for a page you open now and then."""
        if not isinstance(self.pages[3], Setup):
            old, page = self.pages[3], Setup(self)
            self.st.insertWidget(3, page)
            self.st.removeWidget(old)
            old.deleteLater()
            self.pages[3] = page
        return self.pages[3]

    def toast(self, msg, undo=False, action=None):
        """A short message above the dock. undo: with an Undo button. action: (label, fn) for another button."""
        self.tlt.setText(tr(msg))
        self.toast_fn = action[1] if action else self.undo
        self.tlb.setText(action[0] if action else tr("Undo"))
        undo = undo or bool(action)
        self.tlb.setVisible(undo)
        self.tl.layout().setContentsMargins(18, 7, 8 if undo else 18, 7)
        self.tl.adjustSize()
        end = QPoint(
            (self.fr.width() - self.tl.width()) // 2, self.dk.y() + Dock.TOP - self.tl.height() - 12
        )  # just above the dock
        if motion() and not self.tl.isVisible():  # slides up into place
            a = QPropertyAnimation(self.tl, b"pos", self)
            a.setDuration(220)
            a.setEasingCurve(QEasingCurve.OutCubic)
            a.setStartValue(end + QPoint(0, 18))
            a.setEndValue(end)
            self.tl.move(end + QPoint(0, 18))
            a.start()
            self._ta = a
        else:
            self.tl.move(end)
        self.tl.show()
        self.tl.raise_()
        self.tlh.start(6000 if undo else 2600)

    def add(self, c, msg="Card saved"):
        self.cards.insert(0, c)
        save_cards(self.cards)
        self.go(2, c["id"])
        self.toast(msg)

    def add_cards(self, new):
        """Save new cards without leaving the page (cards from notes arrive a few at a time)."""
        for c in reversed(new):
            self.cards.insert(0, c)
        if new:
            save_cards(self.cards)

    def study(self, deck, extra=False):
        """Review one deck on Today (or everything, with deck None)."""
        self.go(0)
        t = self.pages[0]
        t.deck, t.extra = deck, extra
        t.refresh(self.cards)

    def enrich(self):
        """Write the "go deeper" questions for new cards in the background, a card at a time, pausing while you wait on the AI."""
        if getattr(self, "_deep", None) is not None and self._deep.isRunning():
            return
        todo = [dict(c) for c in self.cards if c.get("q_pending")]
        if not todo:
            return
        self._deep = Job(deepen_all, todo, self.hold, steps=True)
        self._deep.step.connect(self.deepened)
        self._deep.ok.connect(lambda _: QTimer.singleShot(800, self.enrich))
        self._deep.fail.connect(lambda e: log(f"questions: {e}"))
        self._deep.start()

    def deepened(self, r):
        i, qs = r
        c = next((c for c in self.cards if c["id"] == i), None)
        if not c:
            return
        c.pop("q_pending", None)
        if qs:
            c["questions"] = qs
        save_cards(self.cards)
        self.pages[2].blobs.pop(i, None)
        t, lib = self.pages[0], self.pages[2]
        if t.c and t.c["id"] == i and t.shown:
            t.c = c
            t.reveal(again=True)
        if lib.sel == i and self.st.currentIndex() == 2:
            lib.refresh(self.cards)

    def handle(self, r):
        """Do what the broker decided."""
        a, q, cap = r["action"], r.get("query", ""), self.pages[1]
        if a == "cards":
            new = r.get("cards") or []
            self.add_cards(new)
            n = len(new)
            simple = all(c.get("simple") for c in new)
            fixed = any(c.get("fix") for c in new)
            if n == 1:
                self.go(2, new[0]["id"])
            else:
                self.go(2)
                self.pages[2].refresh(self.cards, fresh=[c["id"] for c in new])
            self.made(new)
            self.toast(
                "The AI couldn't answer, so I made a simple card"
                if simple and n == 1
                else (
                    "Saved. Echo spotted a mix-up: see “Heads up”"
                    if fixed
                    else tr("{n} cards saved", n=n) if n > 1 else tr("Card saved in {g}", g=tr(group_of(new[0])))
                )
            )
            self.enrich()
        elif a == "notes":
            ids = r.get("ids") or []
            if not ids:
                cap.say("I couldn't find anything to make cards from in those notes.")
                return
            self.go(2)
            self.pages[2].refresh(self.cards, fresh=ids)
            self.made(ids, notes=True)
            self.toast(tr("{n} cards from your notes", n=len(ids)))
            self.enrich()
        elif a == "search":
            self.go(2)
            self.pages[2].find(q)
            self.toast(tr("Cards about “{q}”", q=q) if q else "All your cards")
        elif a in ("open", "delete"):
            c = best_match(self.cards, q)
            if not c:
                cap.say(tr("I couldn't find a card about “{q}”.", q=q) if q else "I couldn't find that card.")
                return
            if a == "delete":
                self.delete(c["id"])  # Undo is right there in the message
            else:
                self.go(2, c["id"])
        elif a == "today":
            self.go(0)
        else:
            cap.say(
                r.get("reply") or "I couldn't answer that just now. You can still keep it as a card.",
                asked=(r.get("items") or [""])[0],
            )

    def made(self, new, notes=False):
        """New cards: XP for them, and a puff of little ghosts where they landed."""
        gain = self.progress.cards_made(len(new), notes=notes, ctx=self.achievement_ctx())
        lib = self.pages[2]

        def puff():
            tiles = [t for t in getattr(lib, "flat", []) if getattr(t, "new", False)][:3] or getattr(lib, "flat", [])[
                :1
            ]
            for w in tiles:
                try:
                    self.fxl.burst(self.fxl.at(w), "ghost", 5, speed=200)
                except RuntimeError:
                    pass

        QTimer.singleShot(480, puff)
        self.celebrate(gain, QPointF(self.fr.width() / 2, self.fr.height() * 0.3))

    def delete(self, i):
        k = next((n for n, c in enumerate(self.cards) if c["id"] == i), None)
        if k is None:
            return
        self.undo_buf = (k, self.cards.pop(k))
        save_cards(self.cards)
        lib = self.pages[2]
        lib.sel = None
        self.go(2) if self.st.currentIndex() != 2 else lib.refresh(self.cards)
        self.toast(tr("Deleted “{t}”", t=self.undo_buf[1]["title"]), undo=True)

    def undo(self):
        if not self.undo_buf:
            return
        k, c = self.undo_buf
        self.undo_buf = None
        self.cards.insert(min(k, len(self.cards)), c)
        save_cards(self.cards)
        self.go(2, c["id"])
        self.toast("Card is back")
