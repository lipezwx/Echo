#!/usr/bin/env python3
"""Echo — speak a concept, get a flashcard, the reasoning behind it and three questions. One card a day.
Ghost-themed, frameless, rounded, native dark.
Run:  pip install PySide6 nvidia-riva-client   &&   python echo.py
"""
import sys, json, uuid, time, re, math, random, datetime, urllib.request
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QSettings, QTimer, QRectF, QPointF, QElapsedTimer
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPen, QPixmap, QIcon, QTransform,
                           QLinearGradient, QRadialGradient, QKeySequence, QShortcut)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFrame, QScrollArea, QStackedWidget, QTextEdit, QLineEdit, QButtonGroup, QGraphicsOpacityEffect)
from PySide6.QtMultimedia import QAudioSource, QAudioFormat, QMediaDevices

# ---------- palette (ink + cream, like RainingMD) ----------
BG, PANEL, LINE, CREAM, MUT, TX = "#0e1311", "#121915", "#232d28", "#efe6c4", "#7f8b84", "#e9e4d0"
SANS = '"Inter","SF Pro Text","Segoe UI","Noto Sans","DejaVu Sans",sans-serif'
RADIUS = 16

DATA = Path.home() / ".local/share/echo"; DATA.mkdir(parents=True, exist_ok=True)
CARDS = DATA / "cards.json"
S = QSettings("echo", "echo")
def cfg(k, d=""): return S.value(k, d) or d
def load_cards():
    try: return json.loads(CARDS.read_text())
    except Exception: return []
def save_cards(c): CARDS.write_text(json.dumps(c, ensure_ascii=False, indent=1))

def daily_card(cards, skip=False):
    """Today's card stays fixed for the day; `skip` swaps it for the next least-recently-shown one."""
    if not cards: return None
    today = datetime.date.today().isoformat()
    if S.value("daily_date") == today and not skip:
        c = next((x for x in cards if x["id"] == S.value("daily_id")), None)
        if c: return c
    pool = [x for x in cards if x["id"] != S.value("daily_id")] if skip and len(cards) > 1 else cards
    c = min(pool, key=lambda x: x.get("last", 0))
    c["last"] = time.time(); save_cards(cards)
    S.setValue("daily_date", today); S.setValue("daily_id", c["id"]); return c

# ---------- NVIDIA: LLM (chat completions) + ASR (Riva Parakeet over gRPC) ----------
SYS = ('You turn a spoken thought into study material. Reply ONLY with JSON: {"title":str,"front":str (a question),'
       '"back":str (concise answer),"reasoning":str (full step-by-step reasoning, 120-200 words, plain text, no markdown),'
       '"questions":[{"q":str,"a":str}] (exactly 3 simple questions)}')

def offline_card(text):
    s = [x for x in re.split(r"(?<=[.!?])\s+", text) if x]
    t = " ".join(text.split()[:5]).strip(".,;:")
    return {"title": t, "front": f"What is the core idea of “{t}”?", "back": " ".join(s[:2]) or text,
            "reasoning": "\n".join(f"{i+1}. {x}" for i, x in enumerate(s)) + "\n\nOffline draft. Add an NVIDIA key in Settings for full reasoning.",
            "questions": [{"q": "Explain this in one sentence.", "a": s[0] if s else text},
                          {"q": "Why does it matter?", "a": s[1] if len(s) > 1 else "Revisit your notes."},
                          {"q": "Give one real example.", "a": s[2] if len(s) > 2 else "Think of a situation."}]}

def strip_md(t):
    """Models sometimes answer in Markdown anyway; show plain text."""
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", t, flags=re.M)
    t = re.sub(r"(\*\*|__|`)(.+?)\1", r"\2", t)
    return re.sub(r"^\s*[-*]\s+", "• ", t, flags=re.M)

def llm(text):
    key = cfg("key")
    if not key: return offline_card(text)
    body = json.dumps({"model": cfg("llm", "meta/llama-3.1-70b-instruct"), "temperature": .3, "max_tokens": 900,
                       "messages": [{"role": "system", "content": SYS}, {"role": "user", "content": text}]}).encode()
    base = cfg("base", "https://integrate.api.nvidia.com/v1").rstrip("/")
    r = urllib.request.Request(base + "/chat/completions", body,
                               {"Content-Type": "application/json", "Authorization": "Bearer " + key})
    raw = json.load(urllib.request.urlopen(r, timeout=90))["choices"][0]["message"]["content"]
    o = json.loads(re.sub(r"```json|```", "", raw).strip())
    for k in ("title", "front", "back", "reasoning"): o[k] = strip_md(str(o.get(k, "")))
    o["questions"] = [{"q": strip_md(x["q"]), "a": strip_md(x["a"])} for x in o.get("questions", [])[:3]]; return o

def asr(pcm):
    key = cfg("key")
    if not key: raise RuntimeError("Add your NVIDIA key in Settings, or type your thought below.")
    import riva.client                                           # pip install nvidia-riva-client
    auth = riva.client.Auth(use_ssl=True, uri="grpc.nvcf.nvidia.com:443",
                            metadata_args=[["function-id", cfg("asr", "1598d209-5e27-4d3c-8079-4751568b1081")],
                                           ["authorization", "Bearer " + key]])
    c = riva.client.RecognitionConfig(encoding=riva.client.AudioEncoding.LINEAR_PCM, sample_rate_hertz=16000,
                                      language_code=cfg("lang", "en-US"), max_alternatives=1,
                                      enable_automatic_punctuation=True, audio_channel_count=1)
    resp = riva.client.ASRService(auth).offline_recognize(pcm, c)
    return " ".join(r.alternatives[0].transcript for r in resp.results if r.alternatives).strip()

class Job(QThread):
    ok, fail = Signal(object), Signal(str)
    def __init__(self, fn, *a): super().__init__(); self.fn, self.a = fn, a
    def run(self):
        try: self.ok.emit(self.fn(*self.a))
        except Exception as e: self.fail.emit(str(e))

# ---------- ghost drawing + iOS-style app icon ----------
GP = QPainterPath()
GP.moveTo(0, 1); GP.lineTo(0, .5); GP.cubicTo(0, .15, .22, 0, .5, 0); GP.cubicTo(.78, 0, 1, .15, 1, .5); GP.lineTo(1, 1)
for x, y in [(.83, .88), (.67, 1), (.5, .88), (.33, 1), (.17, .88)]: GP.lineTo(x, y)
GP.closeSubpath()

def ghost(p, x, y, w, col, eye=None, look=0.0):
    t = QTransform(); t.translate(x, y); t.scale(w, w * 1.1)
    p.fillPath(t.map(GP), col)
    if eye:
        p.setPen(Qt.NoPen); p.setBrush(eye)
        for ex in (.33, .67): p.drawEllipse(QPointF(x + (ex + look) * w, y + .42 * w * 1.1), w * .06, w * .075)

def squircle(s, n=5.0, inset=0.0):
    """Superellipse — the continuous-corner shape of iOS app icons."""
    path, r, c = QPainterPath(), s / 2 - inset, s / 2
    for i in range(241):
        a = 2 * math.pi * i / 240; ca, sa = math.cos(a), math.sin(a)
        pt = QPointF(c + r * math.copysign(abs(ca) ** (2 / n), ca), c + r * math.copysign(abs(sa) ** (2 / n), sa))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath(); return path

def logo(size, tile=True):
    """iOS-style icon: deep ink squircle, soft top light, a centred cream ghost sending out echo rings."""
    s = size; pm = QPixmap(s, s); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    shape = squircle(s) if tile else QPainterPath()
    if tile:
        g = QLinearGradient(0, 0, 0, s); g.setColorAt(0, QColor("#22302a")); g.setColorAt(1, QColor("#0a0f0d"))
        p.fillPath(shape, g); p.setClipPath(shape)
        glow = QRadialGradient(QPointF(.5 * s, .30 * s), .62 * s)
        glow.setColorAt(0, QColor(239, 230, 196, 60)); glow.setColorAt(1, QColor(239, 230, 196, 0)); p.fillPath(shape, glow)
        p.setPen(QPen(QColor(239, 230, 196, 14), max(1, s * .006)))
        for i in range(-3, 9): x = i * s * .14; p.drawLine(QPointF(x, 0), QPointF(x + s * .3, s))       # soft rain
    cx, cy = .5 * s, .52 * s
    p.setBrush(Qt.NoBrush)
    for i, r in enumerate((.26, .34, .42)):                                                            # echo rings
        p.setPen(QPen(QColor(239, 230, 196, (70, 42, 20)[i]), s * .022, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QPointF(cx, cy), r * s, r * s)
    w = .34 * s
    sh = QColor(0, 0, 0, 90); ghost(p, cx - w / 2, cy - w * .55 + s * .025, w, sh)                       # soft shadow
    gg = QLinearGradient(0, cy - w * .55, 0, cy + w * .55); gg.setColorAt(0, QColor("#fbf5dc")); gg.setColorAt(1, QColor("#e2d6a8"))
    ghost(p, cx - w / 2, cy - w * .55, w, gg, QColor("#0e1311"))
    if tile:
        p.setClipping(False); p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 255, 255, 22), max(1, s * .005))); p.drawPath(squircle(s, inset=s * .003))
    p.end(); return pm

# ---------- window frame: rounded, ghosts floating behind everything ----------
class Frame(QWidget):
    def __init__(s, win):
        super().__init__(); s.win = win; s.t = 0.0; s.setMouseTracking(True)
        rnd = random.Random(7)
        s.gh = [dict(x=rnd.random(), y=rnd.random(), w=rnd.choice((46, 70, 110, 160)), sp=rnd.uniform(.25, .6),
                     ph=rnd.uniform(0, 6.28), a=rnd.randint(10, 26)) for _ in range(6)]
        tm = QTimer(s); tm.timeout.connect(s.tick); tm.start(40)
    def tick(s): s.t += .04; s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing)
        r = 0 if s.win.isMaximized() else RADIUS
        path = QPainterPath(); path.addRoundedRect(QRectF(s.rect()).adjusted(.5, .5, -.5, -.5), r, r)
        p.fillPath(path, QColor(BG)); p.setClipPath(path)
        p.setPen(QPen(QColor(138, 190, 160, 9), 1))
        for x in range(-s.height(), s.width(), 46): p.drawLine(x, 0, x + s.height() // 3, s.height())   # rain
        for g in s.gh:
            gx = g["x"] * s.width() + math.sin(s.t * g["sp"] + g["ph"]) * 24
            gy = g["y"] * s.height() + math.cos(s.t * g["sp"] * .8 + g["ph"]) * 30
            ghost(p, gx, gy, g["w"], QColor(239, 230, 196, g["a"]))
        p.setClipping(False); p.setPen(QPen(QColor(LINE), 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)
    def edges(s, pt):
        m, e = 6, Qt.Edge(0)
        if pt.x() < m: e |= Qt.LeftEdge
        if pt.x() > s.width() - m: e |= Qt.RightEdge
        if pt.y() < m: e |= Qt.TopEdge
        if pt.y() > s.height() - m: e |= Qt.BottomEdge
        return e
    def mouseMoveEvent(s, ev):
        e = s.edges(ev.position().toPoint()); L_, R, T, B = Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge
        s.setCursor(Qt.SizeFDiagCursor if e in (L_ | T, R | B) else Qt.SizeBDiagCursor if e in (R | T, L_ | B)
                    else Qt.SizeHorCursor if e in (L_, R) else Qt.SizeVerCursor if e in (T, B) else Qt.ArrowCursor)
    def mousePressEvent(s, ev):
        e = s.edges(ev.position().toPoint())
        if e: s.win.windowHandle().startSystemResize(e)

class TitleBar(QWidget):
    def __init__(s, win):
        super().__init__(); s.win = win; s.setFixedHeight(44)
        h = QHBoxLayout(s); h.setContentsMargins(14, 0, 8, 0); h.setSpacing(8)
        ic = QLabel(); ic.setPixmap(logo(64).scaled(22, 22, Qt.KeepAspectRatio, Qt.SmoothTransformation)); h.addWidget(ic)
        t = QLabel("Echo"); t.setObjectName("brand"); h.addWidget(t); h.addStretch()
        for sym, fn, nm, tip in (("—", win.showMinimized, "wb", "Minimize"), ("▢", s.toggle, "wb", "Maximize"),
                                 ("✕", win.close, "wbx", "Close")):
            b = QPushButton(sym); b.setObjectName(nm); b.setFixedSize(34, 28); b.setToolTip(tip); b.clicked.connect(fn); h.addWidget(b)
    def toggle(s): s.win.showNormal() if s.win.isMaximized() else s.win.showMaximized()
    def mousePressEvent(s, e): s.win.windowHandle().startSystemMove()
    def mouseDoubleClickEvent(s, e): s.toggle()

class TabBar(QFrame):
    """iOS-style segmented control: one pill, the active segment filled cream."""
    def __init__(s, on_tab):
        super().__init__(); s.setObjectName("seg"); h = QHBoxLayout(s); h.setContentsMargins(3, 3, 3, 3); h.setSpacing(2)
        s.g = QButtonGroup(s); s.g.setExclusive(True)
        for i, n in enumerate(["Today", "Capture", "Library", "Settings"]):
            b = QPushButton(n); b.setObjectName("segb"); b.setCheckable(True); b.setChecked(i == 0); b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"{n}  (Ctrl+{i + 1})"); s.g.addButton(b, i); h.addWidget(b)
        s.g.idClicked.connect(on_tab)
    def select(s, i): s.g.button(i).setChecked(True)

# ---------- QSS ----------
QSS = f"""
* {{ font-family:{SANS}; font-size:14px; color:{TX}; }}
QLabel {{ background:transparent; }}
QToolTip {{ background:{PANEL}; color:{TX}; border:1px solid {LINE}; padding:4px 8px; border-radius:6px; }}
QScrollArea, #page {{ background:transparent; border:0; }}
#brand {{ font-weight:600; font-size:14px; color:{CREAM}; }}
#h1 {{ font-size:28px; font-weight:700; letter-spacing:-0.4px; color:{TX}; }}
#over {{ color:{MUT}; font-size:13px; font-weight:500; }}
#section {{ color:{MUT}; font-size:12px; font-weight:600; letter-spacing:0.6px; padding-top:10px; }}
#mut {{ color:{MUT}; }}
#body {{ font-size:15px; line-height:150%; color:{TX}; }}
#card {{ background:rgba(18,25,21,215); border:1px solid {LINE}; border-radius:16px; }}
#flip {{ background:rgba(22,31,26,230); border:1px solid {LINE}; border-radius:20px; }}
#flip[back="true"] {{ border-color:rgba(239,230,196,90); }}
#q {{ font-size:22px; font-weight:600; }}
#ans {{ font-size:17px; }}
#pill {{ color:{CREAM}; background:rgba(239,230,196,22); border-radius:9px; padding:2px 10px; font-size:11px; font-weight:600; }}
#toast {{ background:{CREAM}; color:{BG}; border-radius:14px; padding:8px 16px; font-weight:600; }}
#seg {{ background:rgba(8,12,10,200); border:1px solid {LINE}; border-radius:12px; }}
QPushButton#segb {{ border:0; border-radius:9px; padding:7px 0; color:{MUT}; font-weight:500; background:transparent; }}
QPushButton#segb:hover {{ color:{TX}; }}
QPushButton#segb:checked {{ background:{CREAM}; color:{BG}; font-weight:600; }}
QPushButton {{ background:rgba(255,255,255,8); border:1px solid {LINE}; border-radius:12px; padding:10px 18px; font-weight:500; }}
QPushButton:hover {{ border-color:{MUT}; }}
QPushButton:focus {{ border-color:{CREAM}; outline:none; }}
QPushButton#pri {{ background:{CREAM}; color:{BG}; border-color:{CREAM}; font-weight:700; font-size:15px; padding:13px; }}
QPushButton#pri:hover {{ background:#fbf5dc; }}
QPushButton#pri:disabled {{ background:{LINE}; color:{MUT}; border-color:{LINE}; }}
QPushButton#link {{ border:0; background:transparent; color:{CREAM}; padding:6px 2px; }}
QPushButton#link:hover {{ text-decoration:underline; }}
QPushButton#danger {{ color:#e8a598; }}
QPushButton#danger[armed="true"] {{ background:#c0392b; color:white; border-color:#c0392b; }}
QPushButton#wb, QPushButton#wbx {{ border:0; padding:0; color:{MUT}; border-radius:6px; background:transparent; }}
QPushButton#wb:hover {{ background:rgba(255,255,255,18); color:{TX}; }}
QPushButton#wbx:hover {{ background:#c0392b; color:white; }}
QPushButton#row {{ border:0; border-top:1px solid {LINE}; border-radius:0; text-align:left; padding:10px 2px; min-height:24px; background:transparent; font-size:15px; }}
QPushButton#row:hover {{ color:{CREAM}; }}
QPushButton#title {{ text-align:left; border:0; background:transparent; font-weight:700; font-size:17px; padding:0; }}
QPushButton#title:hover {{ color:{CREAM}; }}
QTextEdit, QLineEdit {{ background:rgba(8,12,10,235); border:1px solid {LINE}; border-radius:12px; padding:12px; font-size:15px;
  selection-background-color:{CREAM}; selection-color:{BG}; }}
QLineEdit {{ padding:10px 12px; }}
QTextEdit:focus, QLineEdit:focus {{ border-color:{CREAM}; }}
QScrollBar:vertical {{ width:8px; background:transparent; }}
QScrollBar::handle:vertical {{ background:{LINE}; border-radius:4px; min-height:30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; }}
"""

def L(t, name=None, wrap=True):
    l = QLabel(t); l.setWordWrap(wrap); l.setTextInteractionFlags(Qt.TextSelectableByMouse) if name in ("body", "ans") else None
    if name: l.setObjectName(name)
    return l

def repolish(w): w.style().unpolish(w); w.style().polish(w)

# ---------- widgets ----------
class QA(QWidget):
    """A question row that reveals its answer, with a chevron that turns."""
    def __init__(s, q, a):
        super().__init__(); v = QVBoxLayout(s); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); s.q = q
        s.b = QPushButton(); s.b.setObjectName("row"); s.b.setCursor(Qt.PointingHandCursor)
        s.a = L(a, "body"); s.a.setStyleSheet(f"color:{MUT}; padding:0 2px 14px 2px;"); s.a.hide()
        v.addWidget(s.b); v.addWidget(s.a); s.b.clicked.connect(s.toggle); s.sync()
    def sync(s): s.b.setText(("⌄   " if s.a.isVisible() else "›   ") + s.q)
    def toggle(s): s.a.setVisible(not s.a.isVisible()); s.sync()

class Flip(QFrame):
    def __init__(s, c):
        super().__init__(); s.setObjectName("flip"); s.c, s.back = c, False; s.setCursor(Qt.PointingHandCursor)
        s.setFocusPolicy(Qt.StrongFocus); s.setMinimumHeight(240)
        v = QVBoxLayout(s); v.setContentsMargins(26, 22, 26, 20); v.setSpacing(12)
        top = QHBoxLayout(); s.k = L("Question", "pill", False); top.addWidget(s.k); top.addStretch(); v.addLayout(top)
        s.t = L(c["front"], "q"); v.addWidget(s.t); v.addStretch()
        s.h = L("Tap or press Space to see the answer", "mut"); s.h.setAlignment(Qt.AlignCenter); v.addWidget(s.h)
    def flip(s):
        s.back = not s.back; s.setProperty("back", s.back); repolish(s)
        s.k.setText("Answer" if s.back else "Question"); s.t.setText(s.c["back"] if s.back else s.c["front"])
        s.t.setObjectName("ans" if s.back else "q"); repolish(s.t)
        s.h.setText("Tap to see the question again" if s.back else "Tap or press Space to see the answer")
    def mousePressEvent(s, e): s.flip()
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter): s.flip()
        else: super().keyPressEvent(e)

class Mic(QWidget):
    clicked = Signal()
    def __init__(s):
        super().__init__(); s.setFixedSize(190, 190); s.on, s.t = False, 0.0; s.setCursor(Qt.PointingHandCursor)
        s.setToolTip("Start or stop recording  (Ctrl+R)")
        tm = QTimer(s); tm.timeout.connect(s.tick); tm.start(40)
    def tick(s): s.t += .06; s.update()
    def mousePressEvent(s, e): s.clicked.emit()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); c = QPointF(95, 95)
        if s.on:
            for i in range(3):
                k = (s.t * .6 + i / 3) % 1; p.setPen(QPen(QColor(239, 230, 196, int(120 * (1 - k))), 2)); p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, 44 + k * 48, 44 + k * 48)
        p.setPen(QPen(QColor(CREAM if s.on else LINE), 1.5)); p.setBrush(QColor(CREAM if s.on else PANEL)); p.drawEllipse(c, 44, 44)
        bob = math.sin(s.t * 1.5) * 3
        ghost(p, 95 - 19, 95 - 21 + bob, 38, QColor(BG if s.on else CREAM), QColor(CREAM if s.on else BG), look=.04 * math.sin(s.t))

class Page(QScrollArea):
    def __init__(s):
        super().__init__(); s.setWidgetResizable(True); s.setFrameShape(QFrame.NoFrame); s.viewport().setAutoFillBackground(False)
        s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget(); w.setObjectName("page"); s.setWidget(w)
        s.v = QVBoxLayout(w); s.v.setContentsMargins(28, 10, 28, 24); s.v.setSpacing(10); s.v.setAlignment(Qt.AlignTop)
    def clear(s):
        while s.v.count():
            i = s.v.takeAt(0)
            if i.widget():
                if i.widget() is not getattr(s, "search", None): i.widget().deleteLater()
            elif i.layout():
                while i.layout().count():
                    j = i.layout().takeAt(0)
                    if j.widget(): j.widget().deleteLater()
    def head(s, over, title):
        if over: s.v.addWidget(L(over, "over"))
        s.v.addWidget(L(title, "h1"))
    def section(s, t): s.v.addWidget(L(t.upper(), "section"))
    def card(s, *ws, pad=(18, 6, 18, 6)):
        f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(*pad); v.setSpacing(6)
        for w in ws: v.addWidget(w)
        s.v.addWidget(f); return f

class Today(Page):
    def __init__(s, win): super().__init__(); s.win = win
    def refresh(s, cards, skip=False):
        s.clear(); t = datetime.date.today(); d = f"{t:%A}, {t:%B} {t.day}"
        c = daily_card(cards, skip)
        if not c:
            s.head(d, "Nothing to recall yet")
            s.v.addWidget(L("Say or type something you want to remember. Echo turns it into a card and brings one back each day.", "body"))
            b = QPushButton("Capture your first thought"); b.setObjectName("pri"); b.clicked.connect(lambda: s.win.go(1)); s.v.addWidget(b); return
        s.head(d, c["title"]); s.flipw = Flip(c); s.v.addWidget(s.flipw)
        s.section("Check yourself"); s.card(*[QA(x["q"], x["a"]) for x in c["questions"]], pad=(18, 0, 18, 0))
        s.section("Why it works"); s.card(L(c["reasoning"], "body"), pad=(20, 16, 20, 16))
        row = QHBoxLayout(); nx = QPushButton("Show a different card"); nx.setObjectName("link"); nx.setCursor(Qt.PointingHandCursor)
        nx.setVisible(len(cards) > 1); nx.clicked.connect(lambda: s.refresh(s.win.cards, True)); row.addStretch(); row.addWidget(nx); row.addStretch()
        s.v.addLayout(row); QTimer.singleShot(0, s.flipw.setFocus)

class Library(Page):
    def __init__(s, win):
        super().__init__(); s.win = win; s.open_id = None
        s.search = QLineEdit(); s.search.setPlaceholderText("Search cards"); s.search.setClearButtonEnabled(True)
        s.search.textChanged.connect(lambda _: s.refresh(s.win.cards))
    def refresh(s, cards, open_id=None):
        if open_id: s.open_id = open_id
        s.clear()
        n = len(cards); s.head(f"{n} card{'s' if n != 1 else ''}", "Library")
        if not cards:
            s.v.addWidget(L("Your cards will show up here.", "mut")); return
        s.v.addWidget(s.search)
        q = s.search.text().strip().lower()
        shown = [c for c in cards if not q or q in json.dumps(c, ensure_ascii=False).lower()]
        if not shown: s.v.addWidget(L("No cards match your search.", "mut"))
        for c in shown: s.v.addWidget(s.item(c))
    def item(s, c):
        f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(18, 14, 18, 14); v.setSpacing(4)
        top = QHBoxLayout(); t = QPushButton(c["title"]); t.setObjectName("title"); t.setCursor(Qt.PointingHandCursor); top.addWidget(t, 1)
        if c.get("created"): top.addWidget(L(datetime.date.fromtimestamp(c["created"]).strftime("%b %d"), "mut", False))
        v.addLayout(top); v.addWidget(L(c["front"], "mut"))
        body = QWidget(); bv = QVBoxLayout(body); bv.setContentsMargins(0, 10, 0, 0); bv.setSpacing(6)
        bv.addWidget(L("ANSWER", "section")); bv.addWidget(L(c["back"], "body"))
        bv.addWidget(L("CHECK YOURSELF", "section"))
        for x in c["questions"]: bv.addWidget(QA(x["q"], x["a"]))
        bv.addWidget(L("WHY IT WORKS", "section")); bv.addWidget(L(c["reasoning"], "body"))
        dl = QPushButton("Delete card"); dl.setObjectName("danger"); dl.setCursor(Qt.PointingHandCursor)
        dl.clicked.connect(lambda _, b=dl, i=c["id"]: s.arm(b, i)); r = QHBoxLayout(); r.addStretch(); r.addWidget(dl); bv.addLayout(r)
        body.setVisible(c["id"] == s.open_id)
        t.clicked.connect(lambda _, b=body, i=c["id"]: (b.setVisible(not b.isVisible()), setattr(s, "open_id", i if b.isVisible() else None)))
        v.addWidget(body); return f
    def arm(s, b, i):
        """Two-step delete: first click arms the button, a second within 3 s confirms."""
        if b.property("armed"): s.win.delete(i); return
        b.setProperty("armed", True); b.setText("Tap again to delete"); repolish(b)
        QTimer.singleShot(3000, lambda: (b.setProperty("armed", False), b.setText("Delete card"), repolish(b)) if b and not b.isHidden() else None)

class Capture(Page):
    def __init__(s, win):
        super().__init__(); s.win, s.buf, s.src, s.io = win, bytearray(), None, None; s.clock = QElapsedTimer()
        s.head("", "What's on your mind?")
        s.v.addWidget(L("Tap the ghost and say it out loud, or type it below. Echo turns it into a flashcard.", "mut"))
        s.mic = Mic(); s.mic.clicked.connect(s.toggle); s.v.addSpacing(6); s.v.addWidget(s.mic, 0, Qt.AlignHCenter)
        s.st = L("Tap to record", "over"); s.st.setAlignment(Qt.AlignCenter); s.v.addWidget(s.st)
        s.tick = QTimer(s); s.tick.timeout.connect(lambda: s.st.setText(f"Listening…  {s.clock.elapsed() // 1000 // 60}:{s.clock.elapsed() // 1000 % 60:02d}   ·   tap to stop"))
        s.tx = QTextEdit(); s.tx.setAcceptRichText(False); s.tx.setPlaceholderText("Type a concept you want to remember…")
        s.tx.setMinimumHeight(130); s.tx.textChanged.connect(s.sync); s.v.addWidget(s.tx)
        s.go = QPushButton("Make flashcard"); s.go.setObjectName("pri"); s.go.setCursor(Qt.PointingHandCursor); s.go.clicked.connect(s.make)
        s.v.addWidget(s.go); s.hint = L("Ctrl+Enter to make the card", "mut"); s.hint.setAlignment(Qt.AlignCenter); s.v.addWidget(s.hint)
        QShortcut(QKeySequence("Ctrl+Return"), s.tx, s.make); QShortcut(QKeySequence("Ctrl+Enter"), s.tx, s.make)
        s.sync()
    def sync(s): s.go.setEnabled(bool(s.tx.toPlainText().strip()) and s.go.text() == "Make flashcard")
    def toggle(s):
        if not s.mic.on:
            f = QAudioFormat(); f.setSampleRate(16000); f.setChannelCount(1); f.setSampleFormat(QAudioFormat.Int16)
            dev = QMediaDevices.defaultAudioInput()
            if dev.isNull(): s.st.setText("No microphone found. You can type instead."); return
            s.mic.on = True; s.buf = bytearray(); s.src = QAudioSource(dev, f); s.io = s.src.start()
            s.io.readyRead.connect(lambda: s.buf.extend(s.io.readAll().data())); s.clock.start(); s.tick.start(250); s.tick.timeout.emit()
        else:
            s.mic.on = False; s.tick.stop(); s.src.stop(); s.buf.extend(s.io.readAll().data()); s.st.setText("Transcribing…")
            s.job = Job(asr, bytes(s.buf)); s.job.ok.connect(s.heard); s.job.fail.connect(lambda e: s.st.setText(e[:140])); s.job.start()
    def heard(s, t):
        if t: s.tx.append(t)
        s.st.setText("Got it. Edit if needed, then make the card." if t else "Didn't catch that. Try again or type it.")
    def make(s):
        t = s.tx.toPlainText().strip()
        if not t or not s.go.isEnabled(): return
        s.go.setText("Thinking…"); s.go.setEnabled(False); s.tx.setReadOnly(True); s.job = Job(llm, t)
        s.job.ok.connect(lambda o: s.done(o, t)); s.job.fail.connect(lambda e: s.done(offline_card(t), t, e)); s.job.start()
    def done(s, o, t, err=None):
        s.go.setText("Make flashcard"); s.tx.setReadOnly(False); s.tx.clear(); s.st.setText("Tap to record")
        s.win.add({"id": uuid.uuid4().hex, "created": time.time(), "source": t, **o},
                  "Couldn't reach NVIDIA, so this is an offline draft" if err else "Card saved")

class Setup(Page):
    def __init__(s, win):
        super().__init__(); s.win = win; s.head("", "Settings"); s.f = {}
        s.v.addWidget(L("Echo uses NVIDIA's hosted models. Without a key it still works, with simpler offline cards and no voice.", "mut"))
        groups = [("Account", [("key", "API key", "", 1)]),
                  ("Models", [("base", "LLM base URL", "https://integrate.api.nvidia.com/v1", 0), ("llm", "LLM model", "meta/llama-3.1-70b-instruct", 0),
                              ("asr", "Speech function ID", "1598d209-5e27-4d3c-8079-4751568b1081", 0), ("lang", "Speech language", "en-US", 0)])]
        for g, items in groups:
            s.section(g); f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(18, 14, 18, 16); v.setSpacing(6)
            for k, lab, d, pw in items:
                v.addWidget(L(lab, "over")); e = QLineEdit(str(cfg(k, d))); e.setPlaceholderText(d or "Paste your key")
                if pw:
                    e.setEchoMode(QLineEdit.Password); row = QHBoxLayout(); row.addWidget(e, 1)
                    eye = QPushButton("Show"); eye.setCheckable(True); eye.setFixedWidth(74)
                    eye.toggled.connect(lambda on, e=e, b=eye: (e.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password), b.setText("Hide" if on else "Show")))
                    row.addWidget(eye); v.addLayout(row)
                    v.addWidget(L("Get a free key at build.nvidia.com", "mut"))
                else: v.addWidget(e)
                s.f[k] = (e, d)
            s.v.addWidget(f)
        b = QPushButton("Save"); b.setObjectName("pri"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(s.save); s.v.addSpacing(6); s.v.addWidget(b)
    def save(s):
        for k, (e, d) in s.f.items(): S.setValue(k, e.text().strip() or d)
        s.win.toast("Settings saved")

class Win(QMainWindow):
    def __init__(s):
        super().__init__(); s.setWindowTitle("Echo"); s.resize(520, 820); s.setMinimumSize(420, 560); s.cards = load_cards()
        s.setWindowFlags(Qt.FramelessWindowHint | Qt.Window); s.setAttribute(Qt.WA_TranslucentBackground)
        s.fr = Frame(s); s.setCentralWidget(s.fr)
        v = QVBoxLayout(s.fr); v.setContentsMargins(1, 1, 1, 1); v.setSpacing(0)
        s.st = QStackedWidget(); s.pages = [Today(s), Capture(s), Library(s), Setup(s)]
        for p in s.pages: s.st.addWidget(p)
        s.tabs = TabBar(s.go); tw = QWidget(); th = QHBoxLayout(tw); th.setContentsMargins(24, 2, 24, 8); th.addWidget(s.tabs)
        s.bar = L("", "mut"); s.bar.setAlignment(Qt.AlignCenter); s.bar.setContentsMargins(20, 4, 20, 10); s.bar.setStyleSheet("font-size:12px;")
        v.addWidget(TitleBar(s)); v.addWidget(tw); v.addWidget(s.st, 1); v.addWidget(s.bar)
        s.tl = L("", "toast", False); s.tl.setParent(s.fr); s.tl.hide(); s.fx = QGraphicsOpacityEffect(s.tl); s.tl.setGraphicsEffect(s.fx)
        for i in range(4): QShortcut(QKeySequence(f"Ctrl+{i + 1}"), s, lambda i=i: s.go(i))
        QShortcut(QKeySequence("Ctrl+R"), s, lambda: (s.go(1), s.pages[1].toggle()))
        QShortcut(QKeySequence("Ctrl+N"), s, lambda: (s.go(1), s.pages[1].tx.setFocus()))
        s.go(0)
    def go(s, i, open_id=None):
        s.tabs.select(i); s.st.setCurrentIndex(i)
        if i == 0: s.pages[0].refresh(s.cards)
        if i == 1: s.pages[1].tx.setFocus()
        if i == 2: s.pages[2].refresh(s.cards, open_id)
        n = len(s.cards); s.bar.setText(f"{n} card{'s' if n != 1 else ''}  ·  one echo a day  ·  saved on this computer")
    def toast(s, msg):
        s.tl.setText(msg); s.tl.adjustSize(); s.tl.move((s.fr.width() - s.tl.width()) // 2, s.fr.height() - s.tl.height() - 40)
        s.fx.setOpacity(1); s.tl.show(); s.tl.raise_(); QTimer.singleShot(2600, s.tl.hide)
    def add(s, c, msg="Card saved"): s.cards.insert(0, c); save_cards(s.cards); s.go(2, c["id"]); s.toast(msg)
    def delete(s, i): s.cards = [c for c in s.cards if c["id"] != i]; save_cards(s.cards); s.go(2); s.toast("Card deleted")

if __name__ == "__main__":
    app = QApplication(sys.argv); app.setApplicationName("Echo"); app.setStyleSheet(QSS); app.setWindowIcon(QIcon(logo(256)))
    w = Win(); w.show(); sys.exit(app.exec())
