"""Settings, saved the moment you change them."""

import sys
from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtMultimedia import QMediaDevices
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget
from echo_app import VERSION, pro
from echo_app.ai.engines import (
    AGENT_APPS,
    CLOUD,
    LOCAL_MODEL,
    NV_BASE,
    NV_DEFAULT,
    NV_MODELS,
    agent_model,
    connect_cloud,
    engine,
    engine_name,
    engines,
    find_agents,
    open_sign_in,
)
from echo_app.config import S, cfg, log, motion
from echo_app.translations import UI_LANGS
from echo_app.i18n import tr, ui_lang
from echo_app.jobs import Job
from echo_app.progress import GOALS
from echo_app.speech import LANGS
from echo_app.srs import group_mode, study_mode
from echo_app.ui.platform import DAILY, autostart
from echo_app.ui.widgets import Col, L, Switch, caps, link
from echo_app.ui.util import repolish, wipe


class CloudRow(QWidget):
    """One AI subscription: its name, where it stands, and a single Connect button. The key field only shows when it's needed."""

    def __init__(self, key, setup):
        super().__init__()
        self.key, self.setup = key, setup
        name, app, _, install, keypage = CLOUD[key]
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 8, 0, 8)
        v.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(16)
        self.dot = L("●", "dot", False)
        top.addWidget(self.dot)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(L(name, "body", False))
        self.st = L("", "is")
        col.addWidget(self.st)
        top.addLayout(col, 1)
        self.btn = QPushButton()
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setMinimumWidth(144)
        self.btn.clicked.connect(self.go)
        top.addWidget(self.btn)
        v.addLayout(top)
        self.more = QWidget()
        mv = QGridLayout(self.more)
        mv.setContentsMargins(32, 0, 0, 0)
        mv.setHorizontalSpacing(8)
        mv.setVerticalSpacing(8)
        self.k = QLineEdit()
        self.k.setEchoMode(QLineEdit.Password)
        self.k.setPlaceholderText(tr("Or paste an API key"))
        self.k.returnPressed.connect(self.use_key)
        uk = QPushButton(tr("Use key"))
        uk.setCursor(Qt.PointingHandCursor)
        uk.clicked.connect(self.use_key)
        gk = QPushButton(tr("Get a key"))
        gk.setObjectName("link")
        gk.setCursor(Qt.PointingHandCursor)
        gk.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(keypage)))
        gi = QPushButton(tr("Get the app"))
        gi.setObjectName("link")
        gi.setCursor(Qt.PointingHandCursor)
        gi.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(install)))
        mv.addWidget(self.k, 0, 0, 1, 3)
        mv.addWidget(uk, 0, 3)
        mv.addWidget(gk, 1, 0)
        mv.addWidget(gi, 1, 1)
        mv.setColumnStretch(2, 1)
        self.more.hide()
        v.addWidget(self.more)
        self.show_state()

    def show_state(self, msg=None):
        via = cfg(f"{self.key}_via")
        on = bool(via)
        self.dot.setProperty("on", on)
        repolish(self.dot)
        self.btn.setObjectName("" if on else "pri")
        repolish(self.btn)
        self.btn.setEnabled(True)
        self.btn.setText(tr("Disconnect") if on else tr("Connect"))
        self.st.setText(
            msg
            or (
                tr("Connected · your subscription")
                if via == "app"
                else tr("Connected · API key, {m}", m=cfg(f"{self.key}_model")) if via == "key" else tr("Not connected")
            )
        )

    def go(self):
        if cfg(f"{self.key}_via"):  # disconnect
            for x in ("via", "key", "model"):
                S.remove(f"{self.key}_{x}")
            if engine() == self.key:
                self.setup.engine.setCurrentIndex(self.setup.engine.findData("local"))
            self.show_state()
            self.setup.sync()
            return
        self.btn.setEnabled(False)
        self.btn.setText(tr("Connecting…"))
        self.st.setText(tr("Checking {a} on this computer…", a=CLOUD[self.key][1]))
        self.job = Job(connect_cloud, self.key)
        self.job.ok.connect(self.done)
        self.job.fail.connect(self.failed)
        self.job.start()

    def use_key(self):
        if not self.k.text().strip():
            self.k.setFocus()
            return
        self.btn.setEnabled(False)
        self.st.setText(tr("Checking the key…"))
        self.job = Job(connect_cloud, self.key, self.k.text())
        self.job.ok.connect(self.done)
        self.job.fail.connect(lambda e: (self.show_state(tr("That key didn't work. Check it and try again."))))
        self.job.start()

    def done(self, what):
        self.more.hide()
        self.k.clear()
        self.setup.engine.setCurrentIndex(self.setup.engine.findData(self.key))
        S.setValue("engine", self.key)
        self.show_state()
        self.setup.win.toast(tr("Connected to {n}", n=CLOUD[self.key][0]))
        self.setup.scan()

    def failed(self, err):
        self.more.show()
        if "isn't installed" in err or "FileNotFound" in err or err.strip() == CLOUD[self.key][1]:
            self.show_state(
                tr(
                    "{a} isn't on this computer. Paste an API key, or get the app and click Connect again.",
                    a=CLOUD[self.key][1],
                )
            )
            return
        opened = open_sign_in(self.key)  # installed but not signed in: open its sign-in
        self.show_state(
            tr(
                "Sign in with your {n} account in the window that opened, then click Connect again.",
                n=CLOUD[self.key][0],
            )
            if opened
            else tr("Sign in by running “{c}” in a terminal, then click Connect again.", c=CLOUD[self.key][2])
        )


class Setup(QWidget):
    """Settings, saved the moment you change them. You on the left; the AI and your cards on the right.
    The built-in AI needs nothing; other AIs are optional and stay folded away until you want one."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(32, 8, 32, 16)
        v.setSpacing(8)
        cols = QHBoxLayout()
        cols.setSpacing(32)
        a, b = Col(), Col()
        cols.addWidget(a, 1)
        cols.addWidget(b, 1)
        v.addLayout(cols, 1)
        row = lambda title, sub, sw: self.row(title, sub, sw)
        # --- you
        a.section("You and Echo")
        self.mode = QComboBox()
        self.mode.addItem(tr("Personal study"), "personal")
        self.mode.addItem(tr("University"), "university")
        self.mode.setCurrentIndex(max(0, self.mode.findData(study_mode())))
        self.mode.currentIndexChanged.connect(lambda _: self.win.set_profile(mode=self.mode.currentData()))
        self.ui = QComboBox()
        for n, code in UI_LANGS:
            self.ui.addItem(n, code)
        self.ui.setCurrentIndex(max(0, self.ui.findData(ui_lang())))
        self.ui.currentIndexChanged.connect(lambda _: self.win.set_profile(lang=self.ui.currentData()))
        self.mic = QComboBox()
        self.lang = QComboBox()
        for n, code in LANGS:
            self.lang.addItem(tr(n), code)
        self.lang.setCurrentIndex(max(0, self.lang.findData(cfg("lang"))))
        self.mic.activated.connect(lambda _: S.setValue("mic", self.mic.currentData() or ""))
        self.lang.activated.connect(lambda _: S.setValue("lang", self.lang.currentData() or ""))
        pr = QWidget()
        pg = QGridLayout(pr)
        pg.setContentsMargins(0, 0, 0, 0)
        pg.setHorizontalSpacing(16)
        pg.setVerticalSpacing(4)
        for i, (lab, box) in enumerate(
            (
                ("Echo is for", self.mode),
                ("Language", self.ui),
                ("Microphone", self.mic),
                ("Language you speak", self.lang),
            )
        ):
            box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            box.setMinimumContentsLength(8)
            pg.addWidget(L(lab, "label"), (i // 2) * 2, i % 2)
            pg.addWidget(box, (i // 2) * 2 + 1, i % 2)
        pg.setRowMinimumHeight(2, 28)
        a.card(
            pr,
            L(
                "Echo writes your cards in your language and listens for it. Voice works offline, right on this computer.",
                "mut",
            ),
            pad=(24, 16, 24, 16),
        )
        # --- the daily card
        a.section("Daily card")
        self.daily = QComboBox()
        for n, k in DAILY:
            self.daily.addItem(tr(n), k)
        self.daily.setCurrentIndex(max(0, self.daily.findData(cfg("daily", "off"))))
        self.daily.currentIndexChanged.connect(self.set_daily)
        self.remind = Switch(cfg("remind", "1") != "0")
        self.remind.toggled.connect(lambda on: (S.setValue("remind", "1" if on else "0"), self.win.tray_sync()))
        a.card(
            L("When you log in", "label"),
            self.daily,
            row(
                "Keep Echo in the menu bar" if sys.platform == "darwin" else "Keep Echo in the tray",
                "Closing the window keeps Echo running quietly, so it can show each new day's card.",
                self.remind,
            ),
            link("Show the notification now", lambda: self.win.notify_today(force=True)),
            pad=(24, 16, 24, 8),
        )
        # --- the daily goal and the streak
        a.section("Daily goal and streak")
        self.goal = QComboBox()
        for name, xp in GOALS:
            self.goal.addItem(f"{tr(name)}  ·  {xp} XP", xp)
        self.goal.setCurrentIndex(max(0, self.goal.findData(self.win.progress.goal)))
        self.goal.currentIndexChanged.connect(lambda _: self.win.set_goal(self.goal.currentData()))
        self.nudge = Switch(cfg("streak_remind", "1") != "0")
        self.nudge.toggled.connect(lambda on: S.setValue("streak_remind", "1" if on else "0"))
        self.hour = QComboBox()
        for h in range(17, 23):
            self.hour.addItem(f"{h}:00", h)
        self.hour.setCurrentIndex(max(0, self.hour.findData(int(cfg("streak_hour", "19") or 19))))
        self.hour.currentIndexChanged.connect(lambda _: S.setValue("streak_hour", str(self.hour.currentData())))
        hr = QWidget()
        hl = QHBoxLayout(hr)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(L("Remind me from", "label", False))
        hl.addWidget(self.hour)
        hl.addStretch()
        a.card(
            L("XP to earn each day", "label"),
            self.goal,
            row(
                "Streak reminder",
                "In the evening, if you haven't reviewed a card yet, Echo reminds you so your streak keeps going. "
                "Needs Echo in the tray.",
                self.nudge,
            ),
            hr,
            link("See your progress", self.win.show_progress),
            pad=(24, 16, 24, 8),
        )
        # --- look and feel
        a.section("Look and feel")
        self.glass = Switch(cfg("glass", "1") != "0")
        self.glass.toggled.connect(self.set_glass)
        self.mo = Switch(motion())
        self.mo.toggled.connect(lambda on: (S.setValue("motion", "1" if on else "0"), self.win.toast("Saved")))
        a.card(
            row("Frosted glass", "Blurs what's behind Echo.", self.glass),
            row(
                "Motion effects",
                "Card flips, page slides and drifting ghosts. Turn off for a calmer, lighter Echo.",
                self.mo,
            ),
            pad=(24, 16, 24, 16),
        )
        # --- the AI: built in and ready; everything else is optional
        b.section("AI")
        sr = QWidget()
        sh = QHBoxLayout(sr)
        sh.setContentsMargins(0, 0, 0, 0)
        sh.setSpacing(16)
        self.dot = L("●", "dot", False)
        self.dot.setProperty("on", True)
        repolish(self.dot)
        sh.addWidget(self.dot, 0, Qt.AlignTop)
        st = QVBoxLayout()
        st.setSpacing(2)
        self.ai_t = L("", "body", False)
        self.ai_s = L("", "mut")
        st.addWidget(self.ai_t)
        st.addWidget(self.ai_s)
        sh.addLayout(st, 1)
        self.more_b = link("", self.toggle_more)
        self.more = QWidget()
        mv = QVBoxLayout(self.more)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(8)
        self.engine = QComboBox()
        self.engine.addItem(tr("Built-in AI  ·  {m}, works offline", m=LOCAL_MODEL[0]), "local")
        self.engine.addItem("Ollama", "ollama")
        self.engine.addItem("LM Studio", "lmstudio")
        for k_, c_ in CLOUD.items():
            self.engine.addItem(tr("{n}  ·  your subscription", n=c_[0]), k_)
        self.engine.addItem(tr("NVIDIA  ·  bigger models, needs a free key"), "nvidia")
        self.engine.setCurrentIndex(max(0, self.engine.findData(engine())))
        self.apps = QWidget()
        self.apps.setObjectName("page")
        self.appv = QVBoxLayout(self.apps)
        self.appv.setContentsMargins(0, 8, 0, 0)
        self.appv.setSpacing(8)
        self.nv = QWidget()
        nv = QVBoxLayout(self.nv)
        nv.setContentsMargins(0, 8, 0, 0)
        nv.setSpacing(8)
        self.key = QLineEdit(str(cfg("key")))
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText(tr("Paste your NVIDIA key"))
        self.key.editingFinished.connect(lambda: S.setValue("key", self.key.text().strip()) or self.sync())
        self.model = QComboBox()
        for n, mid in NV_MODELS:
            self.model.addItem(tr(n), mid)
        self.model.addItem(tr("Your own model…"), "")
        self.own = QLineEdit()
        self.own.setPlaceholderText(tr("Model name from build.nvidia.com, like mistralai/mistral-large"))
        cur = str(cfg("llm", NV_DEFAULT))
        i = self.model.findData(cur)
        if i < 0:
            self.model.setCurrentIndex(self.model.count() - 1)
            self.own.setText(cur)
        else:
            self.model.setCurrentIndex(i)
        self.model.currentIndexChanged.connect(
            lambda _: (
                S.setValue("llm", self.model.currentData() or self.own.text().strip() or NV_DEFAULT),
                self.sync(),
            )
        )
        self.own.editingFinished.connect(
            lambda: S.setValue("llm", self.own.text().strip() or NV_DEFAULT) if self.model.currentData() == "" else None
        )
        self.base = QLineEdit(str(cfg("base", NV_BASE)))
        self.base.setPlaceholderText(NV_BASE)
        self.base.editingFinished.connect(lambda: S.setValue("base", self.base.text().strip() or NV_BASE))
        for w in (
            L("Key", "label"),
            self.key,
            L("Get a free key at <a style='color:#ffffff' href='https://build.nvidia.com'>build.nvidia.com</a>", "mut"),
            L("Model", "label"),
            self.model,
            self.own,
            L("Server address", "label"),
            self.base,
        ):
            nv.addWidget(w)
        self.engine.currentIndexChanged.connect(self.pick_engine)
        self.clouds = {k: CloudRow(k, self) for k in CLOUD}
        for w in (
            L("Engine", "label"),
            self.engine,
            self.apps,
            self.nv,
            caps("Your AI subscription", "kicker"),
            L(
                "Use Claude, ChatGPT or Gemini with the plan you already pay for. Click Connect: if the app is on this computer and signed in, "
                "that's it. If not, Echo opens the sign-in for you, or you can paste an API key.",
                "mut",
            ),
            *self.clouds.values(),
        ):
            mv.addWidget(w)
        self.more.setVisible(engine() != "local")
        b.card(sr, self.more_b, self.more, pad=(24, 16, 24, 8))
        # --- your cards
        b.section("Your cards")
        uni = study_mode() == "university"
        self.org = QComboBox()
        self.org.addItem(tr("The AI groups them by course" if uni else "The AI groups them by topic"), "auto")
        self.org.addItem(
            tr("I sort them into my own courses" if uni else "I sort them into my own categories"), "manual"
        )
        self.org.setCurrentIndex(max(0, self.org.findData(group_mode())))
        self.org.currentIndexChanged.connect(self.set_org)
        self.regroup = link("Sort all my cards with AI now", self.win.regroup)
        b.card(
            L("Organize", "label"),
            self.org,
            L(
                "Either way, right-click a card in My cards to move it. Categories you pick yourself always stay.",
                "mut",
            ),
            self.regroup,
            pad=(24, 16, 24, 8),
        )
        # --- Echo Pro: only once there's a store to buy it from
        if pro.available():
            b.section("Echo Pro")
            self.pro_box = QWidget()
            self.pro_v = QVBoxLayout(self.pro_box)
            self.pro_v.setContentsMargins(0, 0, 0, 0)
            self.pro_v.setSpacing(8)
            b.card(self.pro_box, pad=(24, 16, 24, 16))
            self.fill_pro()
        self.sync()
        for lbl in self.findChildren(QLabel):
            if "href" in lbl.text():
                lbl.setOpenExternalLinks(True)
                lbl.setTextFormat(Qt.RichText)
        bar = QHBoxLayout()
        bar.setSpacing(24)
        bar.addWidget(L(tr("Echo {v}  ·  saved as you go", v=VERSION), "is", False))
        bar.addStretch()
        bar.addWidget(link("Shortcuts and gestures", self.win.help))
        bar.addWidget(link("Show the welcome again", self.win.welcome))
        v.addLayout(bar)

    def fill_pro(self, msg=""):
        """Echo Pro's card: what it adds and how to get it, or that it's on."""
        wipe(self.pro_v)
        if pro.active():
            self.pro_v.addWidget(L("Echo Pro is on. Thank you for keeping Echo going.", "body"))
            self.pro_v.addWidget(L("Every outfit for your ghost, up to 5 streak freezes, and streak repair.", "mut"))
            self.pro_v.addWidget(link("Turn off Pro on this computer (to move it to another one)", self.pro_off))
            return
        self.pro_v.addWidget(L("Everything you use today stays free. Pro adds extras and keeps Echo going:", "body"))
        for line in (
            "Every outfit for your ghost, right away",
            "Up to 5 streak freezes instead of 2",
            "Repair a streak you lost in the last 3 days",
        ):
            self.pro_v.addWidget(L("•  " + tr(line), "mut"))
        get = QPushButton(tr("Get Echo Pro"))
        get.setObjectName("pri")
        get.setCursor(Qt.PointingHandCursor)
        get.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(pro.CHECKOUT_URL)))
        self.pro_key = QLineEdit()
        self.pro_key.setEchoMode(QLineEdit.Password)
        self.pro_key.setPlaceholderText(tr("Paste your license key"))
        self.pro_key.returnPressed.connect(self.pro_on)
        act = QPushButton(tr("Activate"))
        act.setCursor(Qt.PointingHandCursor)
        act.clicked.connect(self.pro_on)
        r = QHBoxLayout()
        r.setSpacing(8)
        r.addWidget(self.pro_key, 1)
        r.addWidget(act)
        self.pro_v.addWidget(get, 0, Qt.AlignLeft)
        self.pro_v.addLayout(r)
        self.pro_msg = L(msg, "is")
        self.pro_msg.setVisible(bool(msg))
        self.pro_v.addWidget(self.pro_msg)

    def pro_on(self):
        key = self.pro_key.text()
        self.pro_msg.setText(tr("Checking the key…"))
        self.pro_msg.show()
        self._pj = Job(pro.activate, key)

        def done(r):
            ok, why = r
            if ok:
                self.win.toast("Echo Pro is on. Thank you!")
                self.win.fxl.confetti(80)
                self.win.dress()
            self.fill_pro("" if ok else tr(why))

        self._pj.ok.connect(done)
        self._pj.fail.connect(
            lambda e: self.fill_pro(tr("Couldn't reach the store. Check your internet and try again."))
        )
        self._pj.start()

    def pro_off(self):
        self._pj = Job(pro.deactivate)
        self._pj.ok.connect(
            lambda _: (self.fill_pro(), self.win.dress(), self.win.toast("Echo Pro is off on this computer"))
        )
        self._pj.start()

    def row(self, title, sub, sw):
        """A setting with a name, a line saying what it does, and a switch."""
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 4, 0, 4)
        t = QVBoxLayout()
        t.setSpacing(2)
        t.addWidget(L(title, "body"))
        t.addWidget(L(sub, "mut"))
        h.addLayout(t, 1)
        h.addWidget(sw, 0, Qt.AlignTop)
        return w

    def toggle_more(self):
        self.more.setVisible(not self.more.isVisible())
        self.sync()
        self.scan() if self.more.isVisible() else None

    def pick_engine(self, _=None):
        S.setValue("engine", self.engine.currentData())
        self.scan()
        if engine() == "local":
            self.win.warm_ai()

    def scan(self):
        """Look for AI apps in the background, then show what's there."""
        self.sync()
        if self.more.isVisible() or engine() in AGENT_APPS:
            self._scan = Job(find_agents, True)
            self._scan.ok.connect(self.fill_apps)
            self._scan.start()

    def fill_apps(self, found):
        wipe(self.appv)
        for key, (name, _, url) in AGENT_APPS.items():
            row = QWidget()
            h = QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(16)
            on = key in found
            dot = L("●", "dot", False)
            dot.setProperty("on", on)
            repolish(dot)
            h.addWidget(dot)
            h.addWidget(L(name, "body", False))
            h.addStretch()
            if on:
                box = QComboBox()
                box.setMinimumWidth(220)
                for m in found[key]:
                    box.addItem(m, m)
                box.setCurrentIndex(max(0, box.findData(agent_model(key))))
                box.currentIndexChanged.connect(lambda _, k=key, b=box: S.setValue(f"{k}_model", b.currentData()))
                h.addWidget(box)
            else:
                h.addWidget(L("Not running", "mut", False))
                g = QPushButton(tr("Get {n}", n=name))
                g.setObjectName("link")
                g.setCursor(Qt.PointingHandCursor)
                g.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u)))
                h.addWidget(g)
            self.appv.addWidget(row)
        self.sync()

    def refresh(self):
        self.scan()
        self.mic.clear()
        self.mic.addItem(tr("System default"), "")
        for d in QMediaDevices.audioInputs():
            self.mic.addItem(d.description(), d.description())
        self.mic.setCurrentIndex(max(0, self.mic.findData(cfg("mic"))))

    def sync(self):
        e = self.engine.currentData()
        self.nv.setVisible(e == "nvidia")
        self.own.setVisible(self.model.currentData() == "")
        self.apps.setVisible(e in AGENT_APPS)
        self.regroup.setVisible(self.org.currentData() == "auto")
        first = engines()[0][0]
        if first == "local":
            self.ai_t.setText(tr("Built-in AI  ·  {m}", m=LOCAL_MODEL[0]))
            self.ai_s.setText(
                tr(
                    "Runs on this computer: private, works offline, nothing to set up."
                    if e == "local"
                    else "Your pick isn't ready yet, so the built-in AI is making your cards."
                )
            )
        else:
            self.ai_t.setText(engine_name(first))
            self.ai_s.setText(tr("If it doesn't answer, the built-in AI steps in."))
        self.more_b.setText(tr("Hide other AIs  ▴" if self.more.isVisible() else "Use another AI (optional)  ▾"))

    def set_org(self):
        S.setValue("group", self.org.currentData())
        self.sync()
        self.win.toast(
            "Cards grouped by AI topic"
            if self.org.currentData() == "auto"
            else "Sort cards yourself: right-click a card, then Move to"
        )

    def set_daily(self):
        k = self.daily.currentData()
        S.setValue("daily", k)
        try:
            autostart(k != "off")
            self.win.toast(
                {
                    "off": "Daily card is off",
                    "open": "Echo will open with today's card when you log in",
                    "notify": "You'll get today's card as a notification when you log in",
                }[k]
            )
        except Exception as e:
            log(f"autostart failed: {e}")
            self.win.toast("Couldn't set Echo to start at login")
        self.win.tray_sync()

    def set_glass(self, on):
        S.setValue("glass", "1" if on else "0")
        self.win.glass_apply()
