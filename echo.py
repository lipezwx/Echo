#!/usr/bin/env python3
"""Echo — say something you want to remember and get it back as a flashcard, one a day.
Voice is transcribed on your computer with Whisper (no account needed).
Run:  pip install -r requirements.txt   &&   python echo.py
"""
import sys, os, json, uuid, time, re, math, random, datetime, urllib.request
from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal, QSettings, QTimer, QRectF, QPointF, QElapsedTimer
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPen, QPixmap, QIcon, QTransform, QFontDatabase,
                           QLinearGradient, QRadialGradient, QKeySequence, QShortcut, QFont)
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QFrame, QScrollArea, QStackedWidget, QTextEdit, QLineEdit, QButtonGroup)
from PySide6.QtMultimedia import QAudioSource, QAudioFormat, QMediaDevices

VERSION = "1.1.0"
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))      # bundled files live here in the .exe

# ---------- palette (ink + cream, like RainingMD) ----------
BG, PANEL, LINE, CREAM, MUT, TX = "#0e1311", "#121915", "#26312b", "#efe6c4", "#8e9a92", "#ece7d4"
SANS, SERIF = '"Inter","Segoe UI",sans-serif', '"Instrument Serif","Georgia",serif'
RADIUS = 18

DATA = (Path(os.environ["APPDATA"]) / "Echo") if os.name == "nt" and "APPDATA" in os.environ else Path.home() / ".local/share/echo"
DATA.mkdir(parents=True, exist_ok=True)
CARDS = DATA / "cards.json"
S = QSettings("echo", "echo")
def cfg(k, d=""): return S.value(k, d) or d
def load_cards():
    try: return json.loads(CARDS.read_text(encoding="utf-8"))
    except Exception: return []
def save_cards(c): CARDS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")

def daily_card(cards, skip=False):
    """Today's card stays the same all day; `skip` swaps it for the next least-recently-seen one."""
    if not cards: return None
    today = datetime.date.today().isoformat()
    if S.value("daily_date") == today and not skip:
        c = next((x for x in cards if x["id"] == S.value("daily_id")), None)
        if c: return c
    pool = [x for x in cards if x["id"] != S.value("daily_id")] if skip and len(cards) > 1 else cards
    c = min(pool, key=lambda x: x.get("last", 0))
    c["last"] = time.time(); save_cards(cards)
    S.setValue("daily_date", today); S.setValue("daily_id", c["id"]); return c

# ---------- speech to text: Whisper, running locally ----------
LANGS = [("Detect automatically", ""), ("English", "en"), ("Português", "pt"), ("Español", "es")]
_model = None
def whisper():
    """Load the bundled Whisper model once. Falls back to downloading it when run from source."""
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        local = HERE / "models" / "whisper-base"
        _model = WhisperModel(str(local) if local.exists() else "base", device="cpu", compute_type="int8",
                              download_root=str(DATA / "models"))
    return _model

def transcribe(audio):
    """audio: float32 mono numpy array at 16 kHz."""
    if len(audio) < 16000 * .4: return ""
    segs, _ = whisper().transcribe(audio, language=cfg("lang") or None, beam_size=5, vad_filter=True)
    return " ".join(s.text.strip() for s in segs).strip()

def to_16k_mono(raw, fmt):
    """Convert whatever the microphone gives us into 16 kHz mono float32."""
    import numpy as np
    sf = fmt.sampleFormat()
    if sf == QAudioFormat.Int16: a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    elif sf == QAudioFormat.Int32: a = np.frombuffer(raw, np.int32).astype(np.float32) / 2147483648
    elif sf == QAudioFormat.Float: a = np.frombuffer(raw, np.float32).copy()
    else: a = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128
    ch = max(1, fmt.channelCount()); a = a[: len(a) // ch * ch].reshape(-1, ch).mean(axis=1)
    sr = fmt.sampleRate()
    if sr != 16000 and len(a):
        n = int(len(a) * 16000 / sr); a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    return a

def level(raw, fmt):
    import numpy as np
    try: a = to_16k_mono(raw[-6400:], fmt) if raw else None
    except Exception: return 0.0
    return 0.0 if a is None or not len(a) else float(min(1.0, np.sqrt(np.mean(a * a)) * 8))

# ---------- smart cards (optional NVIDIA key) ----------
SYS = ('You turn a spoken thought into study material. Reply in the same language as the user. Reply ONLY with JSON: '
       '{"title":str (2-5 words),"front":str (a question),"back":str (short answer, 1-2 sentences),'
       '"reasoning":str (why it is true, explained simply step by step, 100-160 words, plain text, no markdown),'
       '"questions":[{"q":str,"a":str}] (exactly 3 simple questions)}')

def offline_card(text):
    s = [x for x in re.split(r"(?<=[.!?])\s+", text) if x]
    t = " ".join(text.split()[:5]).strip(".,;:")
    return {"title": t[:1].upper() + t[1:], "front": f"What do you remember about “{t}”?", "back": " ".join(s[:2]) or text,
            "reasoning": "\n".join(s) or text,
            "questions": [{"q": "Can you say it in one sentence?", "a": s[0] if s else text},
                          {"q": "Why does it matter?", "a": s[1] if len(s) > 1 else "Think about where you'd use it."},
                          {"q": "What's one real example?", "a": s[2] if len(s) > 2 else "Think of a situation from your day."}],
            "simple": True}

def strip_md(t):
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

class Job(QThread):
    ok, fail = Signal(object), Signal(str)
    def __init__(self, fn, *a): super().__init__(); self.fn, self.a = fn, a
    def run(self):
        try: self.ok.emit(self.fn(*self.a))
        except Exception as e: self.fail.emit(str(e) or type(e).__name__)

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
    path, r, c = QPainterPath(), s / 2 - inset, s / 2
    for i in range(241):
        a = 2 * math.pi * i / 240; ca, sa = math.cos(a), math.sin(a)
        pt = QPointF(c + r * math.copysign(abs(ca) ** (2 / n), ca), c + r * math.copysign(abs(sa) ** (2 / n), sa))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath(); return path

def logo(size):
    s = size; pm = QPixmap(s, s); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    shape = squircle(s)
    g = QLinearGradient(0, 0, 0, s); g.setColorAt(0, QColor("#22302a")); g.setColorAt(1, QColor("#0a0f0d"))
    p.fillPath(shape, g); p.setClipPath(shape)
    glow = QRadialGradient(QPointF(.5 * s, .30 * s), .62 * s)
    glow.setColorAt(0, QColor(239, 230, 196, 60)); glow.setColorAt(1, QColor(239, 230, 196, 0)); p.fillPath(shape, glow)
    p.setPen(QPen(QColor(239, 230, 196, 14), max(1, s * .006)))
    for i in range(-3, 9): x = i * s * .14; p.drawLine(QPointF(x, 0), QPointF(x + s * .3, s))
    cx, cy = .5 * s, .52 * s; p.setBrush(Qt.NoBrush)
    for i, r in enumerate((.26, .34, .42)):
        p.setPen(QPen(QColor(239, 230, 196, (70, 42, 20)[i]), s * .022, Qt.SolidLine, Qt.RoundCap))
        p.drawEllipse(QPointF(cx, cy), r * s, r * s)
    w = .34 * s; ghost(p, cx - w / 2, cy - w * .55 + s * .025, w, QColor(0, 0, 0, 90))
    gg = QLinearGradient(0, cy - w * .55, 0, cy + w * .55); gg.setColorAt(0, QColor("#fbf5dc")); gg.setColorAt(1, QColor("#e2d6a8"))
    ghost(p, cx - w / 2, cy - w * .55, w, gg, QColor("#0e1311"))
    p.setClipping(False); p.setBrush(Qt.NoBrush); p.setPen(QPen(QColor(255, 255, 255, 22), max(1, s * .005))); p.drawPath(squircle(s, inset=s * .003))
    p.end(); return pm

# ---------- window frame ----------
class Frame(QWidget):
    def __init__(s, win):
        super().__init__(); s.win = win; s.t = 0.0; s.setMouseTracking(True)
        rnd = random.Random(7)
        s.gh = [dict(x=rnd.random(), y=rnd.random(), w=rnd.choice((46, 70, 110, 160)), sp=rnd.uniform(.25, .6),
                     ph=rnd.uniform(0, 6.28), a=rnd.randint(8, 20)) for _ in range(6)]
        tm = QTimer(s); tm.timeout.connect(s.tick); tm.start(40)
    def tick(s): s.t += .04; s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing)
        r = 0 if s.win.isMaximized() else RADIUS
        path = QPainterPath(); path.addRoundedRect(QRectF(s.rect()).adjusted(.5, .5, -.5, -.5), r, r)
        p.fillPath(path, QColor(BG)); p.setClipPath(path)
        p.setPen(QPen(QColor(138, 190, 160, 8), 1))
        for x in range(-s.height(), s.width(), 46): p.drawLine(x, 0, x + s.height() // 3, s.height())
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
        super().__init__(); s.win = win; s.setFixedHeight(48)
        h = QHBoxLayout(s); h.setContentsMargins(16, 0, 8, 0); h.setSpacing(10)
        ic = QLabel(); ic.setPixmap(logo(96).scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation)); h.addWidget(ic)
        t = QLabel("Echo"); t.setObjectName("brand"); h.addWidget(t); h.addStretch()
        for sym, fn, nm, tip in (("—", win.showMinimized, "wb", "Minimize"), ("▢", s.toggle, "wb", "Maximize"),
                                 ("✕", win.close, "wbx", "Close")):
            b = QPushButton(sym); b.setObjectName(nm); b.setFixedSize(38, 30); b.setToolTip(tip); b.clicked.connect(fn); h.addWidget(b)
    def toggle(s): s.win.showNormal() if s.win.isMaximized() else s.win.showMaximized()
    def mousePressEvent(s, e): s.win.windowHandle().startSystemMove()
    def mouseDoubleClickEvent(s, e): s.toggle()

class TabBar(QFrame):
    def __init__(s, on_tab):
        super().__init__(); s.setObjectName("seg"); h = QHBoxLayout(s); h.setContentsMargins(4, 4, 4, 4); h.setSpacing(2)
        s.g = QButtonGroup(s); s.g.setExclusive(True)
        for i, n in enumerate(["Today", "New card", "My cards", "Settings"]):
            b = QPushButton(n); b.setObjectName("segb"); b.setCheckable(True); b.setChecked(i == 0); b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(f"Ctrl+{i + 1}"); s.g.addButton(b, i); h.addWidget(b)
        s.g.idClicked.connect(on_tab)
    def select(s, i): s.g.button(i).setChecked(True)

# ---------- styles ----------
QSS = f"""
* {{ font-family:{SANS}; font-size:16px; color:{TX}; }}
QLabel {{ background:transparent; }}
QToolTip {{ background:{PANEL}; color:{TX}; border:1px solid {LINE}; padding:5px 9px; border-radius:6px; font-size:13px; }}
QScrollArea, #page {{ background:transparent; border:0; }}
#brand {{ font-family:{SERIF}; font-size:24px; color:{CREAM}; }}
#h1 {{ font-family:{SERIF}; font-size:42px; color:{TX}; }}
#over {{ color:{MUT}; font-size:15px; }}
#section {{ font-family:{SERIF}; font-style:italic; color:{CREAM}; font-size:24px; padding-top:14px; }}
#label {{ color:{MUT}; font-size:14px; font-weight:500; }}
#mut {{ color:{MUT}; font-size:15px; }}
#body {{ font-size:17px; color:{TX}; }}
#card {{ background:rgba(18,25,21,215); border:1px solid {LINE}; border-radius:18px; }}
#flip {{ background:rgba(22,31,26,232); border:1px solid {LINE}; border-radius:22px; }}
#flip[back="true"] {{ border-color:rgba(239,230,196,110); }}
#q {{ font-family:{SERIF}; font-size:32px; }}
#ans {{ font-size:19px; }}
#pill {{ color:{CREAM}; background:rgba(239,230,196,22); border-radius:11px; padding:3px 12px; font-size:13px; font-weight:600; }}
#toast {{ background:{CREAM}; color:{BG}; border-radius:16px; padding:10px 20px; font-weight:600; font-size:15px; }}
#status {{ color:{CREAM}; font-size:17px; }}
#seg {{ background:rgba(8,12,10,200); border:1px solid {LINE}; border-radius:14px; }}
QPushButton#segb {{ border:0; border-radius:10px; padding:9px 0; color:{MUT}; font-weight:500; font-size:15px; background:transparent; }}
QPushButton#segb:hover {{ color:{TX}; }}
QPushButton#segb:checked {{ background:{CREAM}; color:{BG}; font-weight:600; }}
QPushButton {{ background:rgba(255,255,255,8); border:1px solid {LINE}; border-radius:14px; padding:11px 20px; font-weight:500; }}
QPushButton:hover {{ border-color:{MUT}; }}
QPushButton:focus {{ border-color:{CREAM}; outline:none; }}
QPushButton#pri {{ background:{CREAM}; color:{BG}; border-color:{CREAM}; font-weight:700; font-size:17px; padding:15px; }}
QPushButton#pri:hover {{ background:#fbf5dc; }}
QPushButton#pri:disabled {{ background:{LINE}; color:{MUT}; border-color:{LINE}; }}
QPushButton#link {{ border:0; background:transparent; color:{CREAM}; padding:8px 2px; font-size:15px; }}
QPushButton#link:hover {{ text-decoration:underline; }}
QPushButton#danger {{ color:#e8a598; font-size:15px; }}
QPushButton#danger[armed="true"] {{ background:#c0392b; color:white; border-color:#c0392b; }}
QPushButton#wb, QPushButton#wbx {{ border:0; padding:0; color:{MUT}; border-radius:8px; background:transparent; font-size:15px; }}
QPushButton#wb:hover {{ background:rgba(255,255,255,18); color:{TX}; }}
QPushButton#wbx:hover {{ background:#c0392b; color:white; }}
QPushButton#row {{ border:0; border-top:1px solid {LINE}; border-radius:0; text-align:left; padding:14px 2px; background:transparent; font-size:17px; }}
QPushButton#row:hover {{ color:{CREAM}; }}
QPushButton#title {{ text-align:left; border:0; background:transparent; font-family:{SERIF}; font-size:28px; padding:0; }}
QPushButton#title:hover {{ color:{CREAM}; }}
QTextEdit, QLineEdit, QComboBox {{ background:rgba(8,12,10,235); border:1px solid {LINE}; border-radius:14px; padding:12px 14px; font-size:17px;
  selection-background-color:{CREAM}; selection-color:{BG}; }}
QTextEdit:focus, QLineEdit:focus, QComboBox:focus {{ border-color:{CREAM}; }}
QComboBox::drop-down {{ border:0; width:30px; }}
QComboBox QAbstractItemView {{ background:{PANEL}; border:1px solid {LINE}; selection-background-color:{CREAM}; selection-color:{BG}; padding:4px; outline:0; }}
QScrollBar:vertical {{ width:8px; background:transparent; }}
QScrollBar::handle:vertical {{ background:{LINE}; border-radius:4px; min-height:30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; }}
"""

def L(t, name=None, wrap=True):
    l = QLabel(t); l.setWordWrap(wrap)
    if name in ("body", "ans"): l.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if name: l.setObjectName(name)
    return l

def repolish(w): w.style().unpolish(w); w.style().polish(w)

# ---------- widgets ----------
class QA(QWidget):
    def __init__(s, q, a):
        super().__init__(); v = QVBoxLayout(s); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); s.q = q
        s.b = QPushButton(); s.b.setObjectName("row"); s.b.setCursor(Qt.PointingHandCursor)
        s.a = L(a, "body"); s.a.setStyleSheet(f"color:{MUT}; padding:0 2px 16px 28px;"); s.a.hide()
        v.addWidget(s.b); v.addWidget(s.a); s.b.clicked.connect(s.toggle); s.sync()
    def sync(s): s.b.setText(("–    " if s.a.isVisible() else "+    ") + s.q)
    def toggle(s): s.a.setVisible(not s.a.isVisible()); s.sync()

class Flip(QFrame):
    def __init__(s, c):
        super().__init__(); s.setObjectName("flip"); s.c, s.back = c, False; s.setCursor(Qt.PointingHandCursor)
        s.setFocusPolicy(Qt.StrongFocus); s.setMinimumHeight(260)
        v = QVBoxLayout(s); v.setContentsMargins(28, 24, 28, 22); v.setSpacing(14)
        top = QHBoxLayout(); s.k = L("Question", "pill", False); top.addWidget(s.k); top.addStretch(); v.addLayout(top)
        s.t = L(c["front"], "q"); v.addWidget(s.t); v.addStretch()
        s.h = L("Click to see the answer", "mut"); s.h.setAlignment(Qt.AlignCenter); v.addWidget(s.h)
    def flip(s):
        s.back = not s.back; s.setProperty("back", s.back); repolish(s)
        s.k.setText("Answer" if s.back else "Question"); s.t.setText(s.c["back"] if s.back else s.c["front"])
        s.t.setObjectName("ans" if s.back else "q"); repolish(s.t)
        s.h.setText("Click to see the question" if s.back else "Click to see the answer")
    def mousePressEvent(s, e): s.flip()
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter): s.flip()
        else: super().keyPressEvent(e)

class Mic(QWidget):
    """The ghost button. Rings pulse with your voice while recording; it spins while thinking."""
    clicked = Signal()
    def __init__(s):
        super().__init__(); s.setFixedSize(220, 220); s.on, s.busy, s.t, s.lv = False, False, 0.0, 0.0
        s.setCursor(Qt.PointingHandCursor); s.setToolTip("Click to start or stop  (Ctrl+R)")
        tm = QTimer(s); tm.timeout.connect(s.tick); tm.start(33)
    def tick(s): s.t += .06; s.update()
    def mousePressEvent(s, e):
        if not s.busy: s.clicked.emit()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); c = QPointF(110, 110); R = 52
        if s.on:
            p.setPen(Qt.NoPen); p.setBrush(QColor(239, 230, 196, 40)); p.drawEllipse(c, R + 8 + s.lv * 44, R + 8 + s.lv * 44)
            for i in range(3):
                k = (s.t * .5 + i / 3) % 1; p.setPen(QPen(QColor(239, 230, 196, int(110 * (1 - k))), 2)); p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, R + k * 52, R + k * 52)
        if s.busy:
            p.setPen(QPen(QColor(CREAM), 3, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(c.x() - R - 10, c.y() - R - 10, 2 * R + 20, 2 * R + 20), int(-s.t * 400) % 5760, 90 * 16)
        p.setPen(QPen(QColor(CREAM if s.on else LINE), 1.5)); p.setBrush(QColor(CREAM if s.on else PANEL)); p.drawEllipse(c, R, R)
        bob = math.sin(s.t * 1.5) * 3
        ghost(p, 110 - 23, 110 - 25 + bob, 46, QColor(BG if s.on else CREAM), QColor(CREAM if s.on else BG), look=.04 * math.sin(s.t))

class Page(QScrollArea):
    def __init__(s):
        super().__init__(); s.setWidgetResizable(True); s.setFrameShape(QFrame.NoFrame); s.viewport().setAutoFillBackground(False)
        s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget(); w.setObjectName("page"); s.setWidget(w)
        s.v = QVBoxLayout(w); s.v.setContentsMargins(32, 8, 32, 28); s.v.setSpacing(12); s.v.setAlignment(Qt.AlignTop)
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
    def section(s, t): s.v.addWidget(L(t, "section"))
    def card(s, *ws, pad=(20, 6, 20, 6)):
        f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(*pad); v.setSpacing(8)
        for w in ws: v.addWidget(w)
        s.v.addWidget(f); return f

class Today(Page):
    def __init__(s, win): super().__init__(); s.win = win
    def refresh(s, cards, skip=False):
        s.clear(); t = datetime.date.today(); d = f"{t:%A}, {t:%B} {t.day}"
        c = daily_card(cards, skip)
        if not c:
            s.head(d, "Welcome to Echo")
            s.v.addWidget(L("Say something you want to remember. Echo turns it into a flashcard, and shows you one card every day so it sticks.", "body"))
            b = QPushButton("Make my first card"); b.setObjectName("pri"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda: s.win.go(1)); s.v.addSpacing(8); s.v.addWidget(b); return
        s.head(d + "  ·  today's card", c["title"]); s.flipw = Flip(c); s.v.addWidget(s.flipw)
        s.section("Test yourself"); s.v.addWidget(L("Answer in your head, then click to check.", "mut"))
        s.card(*[QA(x["q"], x["a"]) for x in c["questions"]], pad=(20, 0, 20, 0))
        s.section("Why it's true" if not c.get("simple") else "Your notes"); s.card(L(c["reasoning"], "body"), pad=(22, 18, 22, 18))
        row = QHBoxLayout(); nx = QPushButton("Show me another card"); nx.setObjectName("link"); nx.setCursor(Qt.PointingHandCursor)
        nx.setVisible(len(cards) > 1); nx.clicked.connect(lambda: s.refresh(s.win.cards, True)); row.addStretch(); row.addWidget(nx); row.addStretch()
        s.v.addLayout(row); QTimer.singleShot(0, s.flipw.setFocus)

class Library(Page):
    def __init__(s, win):
        super().__init__(); s.win = win; s.open_id = None
        s.search = QLineEdit(); s.search.setPlaceholderText("Search your cards"); s.search.setClearButtonEnabled(True)
        s.search.textChanged.connect(lambda _: s.refresh(s.win.cards))
    def refresh(s, cards, open_id=None):
        if open_id: s.open_id = open_id
        s.clear(); n = len(cards); s.head(f"{n} card{'s' if n != 1 else ''}", "My cards")
        if not cards:
            s.v.addWidget(L("No cards yet. Make one in New card.", "mut")); return
        s.v.addWidget(s.search)
        q = s.search.text().strip().lower()
        shown = [c for c in cards if not q or q in json.dumps(c, ensure_ascii=False).lower()]
        if not shown: s.v.addWidget(L("Nothing found. Try another word.", "mut"))
        for c in shown: s.v.addWidget(s.item(c))
    def item(s, c):
        f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(22, 16, 22, 16); v.setSpacing(4)
        top = QHBoxLayout(); t = QPushButton(c["title"]); t.setObjectName("title"); t.setCursor(Qt.PointingHandCursor); top.addWidget(t, 1)
        if c.get("created"): top.addWidget(L(datetime.date.fromtimestamp(c["created"]).strftime("%b %d"), "mut", False))
        v.addLayout(top); v.addWidget(L(c["front"], "mut"))
        body = QWidget(); bv = QVBoxLayout(body); bv.setContentsMargins(0, 8, 0, 0); bv.setSpacing(8)
        bv.addWidget(L("Answer", "section")); bv.addWidget(L(c["back"], "body"))
        bv.addWidget(L("Test yourself", "section"))
        for x in c["questions"]: bv.addWidget(QA(x["q"], x["a"]))
        bv.addWidget(L("Your notes" if c.get("simple") else "Why it's true", "section")); bv.addWidget(L(c["reasoning"], "body"))
        dl = QPushButton("Delete"); dl.setObjectName("danger"); dl.setCursor(Qt.PointingHandCursor)
        dl.clicked.connect(lambda _, b=dl, i=c["id"]: s.arm(b, i)); r = QHBoxLayout(); r.addStretch(); r.addWidget(dl); bv.addSpacing(6); bv.addLayout(r)
        body.setVisible(c["id"] == s.open_id)
        t.clicked.connect(lambda _, b=body, i=c["id"]: (b.setVisible(not b.isVisible()), setattr(s, "open_id", i if b.isVisible() else None)))
        v.addWidget(body); return f
    def arm(s, b, i):
        if b.property("armed"): s.win.delete(i); return
        b.setProperty("armed", True); b.setText("Click again to delete"); repolish(b)
        QTimer.singleShot(3000, lambda: (b.setProperty("armed", False), b.setText("Delete"), repolish(b)) if b and not b.isHidden() else None)

class Capture(Page):
    def __init__(s, win):
        super().__init__(); s.win, s.buf, s.src, s.io, s.fmt = win, bytearray(), None, None, None; s.clock = QElapsedTimer()
        s.head("", "What do you want to remember?")
        s.v.addWidget(L("Click the ghost and say it out loud. Click again when you're done.", "mut"))
        s.mic = Mic(); s.mic.clicked.connect(s.toggle); s.v.addSpacing(4); s.v.addWidget(s.mic, 0, Qt.AlignHCenter)
        s.st = L("Click to talk", "status"); s.st.setAlignment(Qt.AlignCenter); s.v.addWidget(s.st)
        s.tick = QTimer(s); s.tick.timeout.connect(s.on_tick)
        s.v.addSpacing(6); s.v.addWidget(L("Your words", "label"))
        s.tx = QTextEdit(); s.tx.setAcceptRichText(False); s.tx.setPlaceholderText("What you say appears here. You can also type.")
        s.tx.setMinimumHeight(140); s.tx.textChanged.connect(s.sync); s.v.addWidget(s.tx)
        s.go = QPushButton("Make card"); s.go.setObjectName("pri"); s.go.setCursor(Qt.PointingHandCursor); s.go.clicked.connect(s.make)
        s.go.setToolTip("Ctrl+Enter"); s.v.addWidget(s.go)
        QShortcut(QKeySequence("Ctrl+Return"), s.tx, s.make); QShortcut(QKeySequence("Ctrl+Enter"), s.tx, s.make)
        s.busy = False; s.sync()
    def sync(s): s.go.setEnabled(bool(s.tx.toPlainText().strip()) and not s.busy and not s.mic.on)
    def on_tick(s):
        if s.io: s.buf.extend(s.io.readAll().data())
        s.mic.lv = s.mic.lv * .6 + level(bytes(s.buf[-12800:]), s.fmt) * .4
        sec = s.clock.elapsed() // 1000; s.st.setText(f"Listening…  {sec // 60}:{sec % 60:02d}   ·   click to stop")
        if sec >= 120: s.toggle()                                         # stop automatically after 2 minutes
    def device(s):
        want = cfg("mic"); devs = QMediaDevices.audioInputs()
        return next((d for d in devs if d.description() == want), QMediaDevices.defaultAudioInput())
    def toggle(s):
        if s.busy: return
        if not s.mic.on:
            dev = s.device()
            if dev.isNull(): s.st.setText("No microphone found. You can type instead."); return
            f = QAudioFormat(); f.setSampleRate(16000); f.setChannelCount(1); f.setSampleFormat(QAudioFormat.Int16)
            s.fmt = f if dev.isFormatSupported(f) else dev.preferredFormat()
            s.buf = bytearray(); s.src = QAudioSource(dev, s.fmt); s.io = s.src.start()
            if s.io is None: s.st.setText("Couldn't open the microphone. Check it in Settings."); return
            s.mic.on = True; s.clock.start(); s.tick.start(80); s.on_tick(); s.sync()
        else:
            s.tick.stop(); s.buf.extend(s.io.readAll().data()); s.src.stop(); s.io = None; s.mic.on = False; s.mic.lv = 0
            s.set_busy(True, "Writing down what you said…")
            try: audio = to_16k_mono(bytes(s.buf), s.fmt)
            except Exception as e: s.set_busy(False, f"Couldn't read the recording ({e})."); return
            s.job = Job(transcribe, audio); s.job.ok.connect(s.heard)
            s.job.fail.connect(lambda e: s.set_busy(False, "Couldn't understand the audio. Try again or type it.")); s.job.start()
    def set_busy(s, on, msg):
        s.busy = on; s.mic.busy = on; s.st.setText(msg); s.sync()
    def heard(s, t):
        if t:
            cur = s.tx.toPlainText().strip(); s.tx.setPlainText((cur + " " + t).strip() if cur else t)
            s.set_busy(False, "Got it! Fix anything if needed, then press Make card.")
        else: s.set_busy(False, "I didn't hear anything. Try again, a bit closer to the mic.")
    def make(s):
        t = s.tx.toPlainText().strip()
        if not t or not s.go.isEnabled(): return
        s.go.setText("Making your card…"); s.set_busy(True, "Making your card…"); s.tx.setReadOnly(True); s.job = Job(llm, t)
        s.job.ok.connect(lambda o: s.done(o, t)); s.job.fail.connect(lambda e: s.done(offline_card(t), t, e)); s.job.start()
    def done(s, o, t, err=None):
        s.go.setText("Make card"); s.tx.setReadOnly(False); s.tx.clear(); s.set_busy(False, "Click to talk")
        s.win.add({"id": uuid.uuid4().hex, "created": time.time(), "source": t, **o},
                  "No internet, so I made a simple card" if err else "Card saved")

class Setup(Page):
    def __init__(s, win):
        super().__init__(); s.win = win; s.head("", "Settings")
        s.section("Voice")
        s.mic = QComboBox(); s.lang = QComboBox()
        for n, code in LANGS: s.lang.addItem(n, code)
        s.lang.setCurrentIndex(max(0, s.lang.findData(cfg("lang"))))
        s.card(L("Microphone", "label"), s.mic, L("Language you speak", "label"), s.lang,
               L("Voice works offline, right on this computer.", "mut"), pad=(20, 16, 20, 18))
        s.section("Smarter cards  (optional)")
        s.key = QLineEdit(str(cfg("key"))); s.key.setEchoMode(QLineEdit.Password); s.key.setPlaceholderText("Paste your NVIDIA key")
        eye = QPushButton("Show"); eye.setCheckable(True); eye.setFixedWidth(84)
        eye.toggled.connect(lambda on: (s.key.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password), eye.setText("Hide" if on else "Show")))
        kr = QWidget(); kh = QHBoxLayout(kr); kh.setContentsMargins(0, 0, 0, 0); kh.addWidget(s.key, 1); kh.addWidget(eye)
        s.adv = QWidget(); av = QVBoxLayout(s.adv); av.setContentsMargins(0, 6, 0, 0); av.setSpacing(8); s.f = {}
        for k, lab, d in [("base", "Server address", "https://integrate.api.nvidia.com/v1"), ("llm", "AI model", "meta/llama-3.1-70b-instruct")]:
            e = QLineEdit(str(cfg(k, d))); s.f[k] = (e, d); av.addWidget(L(lab, "label")); av.addWidget(e)
        s.adv.hide(); ab = QPushButton("Advanced"); ab.setObjectName("link"); ab.setCursor(Qt.PointingHandCursor)
        ab.clicked.connect(lambda: (s.adv.setVisible(not s.adv.isVisible()), ab.setText("Hide advanced" if s.adv.isVisible() else "Advanced")))
        s.card(L("Without a key, Echo makes simple cards from your own words. With a free key, AI writes the answer, the reasoning and the test questions.", "mut"),
               kr, L("Get a free key at <a style='color:#efe6c4' href='https://build.nvidia.com'>build.nvidia.com</a>", "mut"), ab, s.adv, pad=(20, 16, 20, 18))
        for lbl in s.findChildren(QLabel):
            if "href" in lbl.text(): lbl.setOpenExternalLinks(True); lbl.setTextFormat(Qt.RichText)
        b = QPushButton("Save"); b.setObjectName("pri"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(s.save); s.v.addSpacing(8); s.v.addWidget(b)
        s.v.addWidget(L(f"Echo {VERSION}", "mut"), 0, Qt.AlignHCenter)
    def refresh(s):
        s.mic.clear(); s.mic.addItem("System default", "")
        for d in QMediaDevices.audioInputs(): s.mic.addItem(d.description(), d.description())
        s.mic.setCurrentIndex(max(0, s.mic.findData(cfg("mic"))))
    def save(s):
        S.setValue("mic", s.mic.currentData() or ""); S.setValue("lang", s.lang.currentData() or ""); S.setValue("key", s.key.text().strip())
        for k, (e, d) in s.f.items(): S.setValue(k, e.text().strip() or d)
        s.win.toast("Saved")

class Win(QMainWindow):
    def __init__(s):
        super().__init__(); s.setWindowTitle("Echo"); s.resize(560, 880); s.setMinimumSize(460, 600); s.cards = load_cards()
        s.setWindowFlags(Qt.FramelessWindowHint | Qt.Window); s.setAttribute(Qt.WA_TranslucentBackground)
        s.fr = Frame(s); s.setCentralWidget(s.fr)
        v = QVBoxLayout(s.fr); v.setContentsMargins(1, 1, 1, 1); v.setSpacing(0)
        s.st = QStackedWidget(); s.pages = [Today(s), Capture(s), Library(s), Setup(s)]
        for p in s.pages: s.st.addWidget(p)
        s.tabs = TabBar(s.go); tw = QWidget(); th = QHBoxLayout(tw); th.setContentsMargins(26, 2, 26, 10); th.addWidget(s.tabs)
        v.addWidget(TitleBar(s)); v.addWidget(tw); v.addWidget(s.st, 1)
        s.tl = L("", "toast", False); s.tl.setParent(s.fr); s.tl.hide()
        for i in range(4): QShortcut(QKeySequence(f"Ctrl+{i + 1}"), s, lambda i=i: s.go(i))
        QShortcut(QKeySequence("Ctrl+R"), s, lambda: (s.go(1), s.pages[1].toggle()))
        s.go(0)
        QTimer.singleShot(1500, lambda: setattr(s, "_warm", Job(whisper)) or s._warm.start())   # load voice model in the background
    def go(s, i, open_id=None):
        s.tabs.select(i); s.st.setCurrentIndex(i)
        if i == 0: s.pages[0].refresh(s.cards)
        if i == 1 and not s.pages[1].tx.isReadOnly(): s.pages[1].tx.setFocus()
        if i == 2: s.pages[2].refresh(s.cards, open_id)
        if i == 3: s.pages[3].refresh()
    def toast(s, msg):
        s.tl.setText(msg); s.tl.adjustSize(); s.tl.move((s.fr.width() - s.tl.width()) // 2, s.fr.height() - s.tl.height() - 32)
        s.tl.show(); s.tl.raise_(); QTimer.singleShot(2600, s.tl.hide)
    def add(s, c, msg="Card saved"): s.cards.insert(0, c); save_cards(s.cards); s.go(2, c["id"]); s.toast(msg)
    def delete(s, i): s.cards = [c for c in s.cards if c["id"] != i]; save_cards(s.cards); s.go(2); s.toast("Deleted")

def load_fonts():
    for f in (HERE / "fonts").glob("*.ttf"): QFontDatabase.addApplicationFont(str(f))

def selftest(wav, out):
    """Used by the build: transcribe a WAV file and write the text, so CI proves voice works inside the .exe."""
    import wave, numpy as np
    with wave.open(wav) as w:
        f = QAudioFormat(); f.setSampleRate(w.getframerate()); f.setChannelCount(w.getnchannels()); f.setSampleFormat(QAudioFormat.Int16)
        a = to_16k_mono(w.readframes(w.getnframes()), f)
    Path(out).write_text(transcribe(a), encoding="utf-8")

if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--selftest": selftest(sys.argv[2], sys.argv[3]); sys.exit(0)
    app = QApplication(sys.argv); app.setApplicationName("Echo"); load_fonts()
    app.setFont(QFont("Inter", 12)); app.setStyleSheet(QSS); app.setWindowIcon(QIcon(logo(256)))
    w = Win(); w.show(); sys.exit(app.exec())
