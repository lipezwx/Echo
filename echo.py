#!/usr/bin/env python3
"""Echo — say something you want to remember and get it back as a flashcard, one a day.
Voice is transcribed on your computer with Whisper (no account needed).
Run:  pip install -r requirements.txt   &&   python echo.py
"""
import sys, os, json, uuid, time, re, math, random, datetime, shutil, threading, unicodedata, urllib.request
from pathlib import Path
from PySide6.QtCore import (QVariantAnimation, QSequentialAnimationGroup, QUrl, QLineF, Qt, QThread, Signal, QSettings, QTimer, QRectF, QPointF, QElapsedTimer, QEvent, QRect, QObject, QPoint,
    QPropertyAnimation, QEasingCurve, QDate, QSize)
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPainterPathStroker, QPen, QBrush, QPixmap, QImage, QIcon, QTransform, QFontDatabase,
                           QLinearGradient, QRadialGradient, QKeySequence, QShortcut, QFont, QGuiApplication, QCursor, QDesktopServices, QFontMetrics, QTextCharFormat)
from PySide6.QtWidgets import (QSizePolicy, QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QPushButton, QFrame, QScrollArea, QStackedWidget, QTextEdit, QLineEdit, QButtonGroup, QGridLayout, QMenu, QInputDialog,
    QSystemTrayIcon, QGraphicsOpacityEffect, QToolTip, QDialog, QCalendarWidget)
from PySide6.QtMultimedia import QAudioSource, QAudioFormat, QMediaDevices

VERSION = "2.4.1"
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))      # bundled files live here in the .exe

# ---------- palette: near-black greys with bright text, high contrast and easy to read ----------
BG, WHITE, MUT, TX = "#0b0b0c", "#f7f7f7", "#bdbdbd", "#ededed"
PANEL = (13, 13, 15)                                                      # the window's own colour: near black, so white reads crisp
SURF, RAISED, WELL = "#1d1d20", "#2a2a2e", "#0e0e10"                     # cards, things you point at, text boxes
LINE, LINE2 = "#3a3a3f", "#6a6a70"
SANS, SERIF = '"Inter","Segoe UI",sans-serif', '"Instrument Serif","Georgia",serif'
HAND = '"Sacramento","Segoe Script","Snell Roundhand",cursive'          # the handwriting: titles, greetings, the brand
RADIUS = 20
MOD = "⌘" if sys.platform == "darwin" else "Ctrl+"                            # Qt maps Ctrl to Cmd on a Mac

DATA = (Path(os.environ["APPDATA"]) / "Echo") if os.name == "nt" and "APPDATA" in os.environ else Path.home() / ".local/share/echo"
DATA.mkdir(parents=True, exist_ok=True)
CARDS = DATA / "cards.json"
S = QSettings("echo", "echo")
def cfg(k, d=""): return S.value(k, d) or d
def load_cards():
    try: return json.loads(CARDS.read_text(encoding="utf-8"))
    except Exception: return []
def save_cards(c): CARDS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")

# ---------- remembering: every card you know comes back twice as late, a card you don't comes back tomorrow ----------
def today_iso(): return datetime.date.today().isoformat()
def is_due(c, today=None): return str(c.get("due", "")) <= (today or today_iso())      # a card with no date yet is due now
def due_cards(cards):
    """Cards to review today, the ones you're closest to forgetting first; brand-new cards after them."""
    t = today_iso()
    return sorted((c for c in cards if is_due(c, t) and c.get("rated") != t),
                  key=lambda c: ("box" not in c, str(c.get("due", "")), c.get("last", 0), -c.get("created", 0)))

def back_in(c):
    """How many days until a card comes back: 0 today, 1 tomorrow. None for a card you haven't rated yet."""
    if "box" not in c: return None
    try: return max(0, (datetime.date.fromisoformat(str(c.get("due"))) - datetime.date.today()).days)
    except ValueError: return 0

def rate(c, knew):
    """You knew it: it comes back in 2, 4, 8 … up to 64 days. Not yet: it comes back tomorrow.
    With an exam ahead for its deck, a card never waits past the day before the exam."""
    box = min(6, c.get("box", 0) + 1) if knew else 0
    days = 2 ** box if knew else 1
    left = exam_in(group_of(c))
    if left is not None and left >= 2: days = min(days, left - 1)
    c.update(box=box, due=(datetime.date.today() + datetime.timedelta(days=days)).isoformat(), rated=today_iso(),
             seen=c.get("seen", 0) + 1, last=time.time())
    return days

def mastery(cs):
    """How well some cards are known, 0 to 1: each card counts by how far it has climbed (64 days apart = fully known)."""
    return sum(min(c.get("box", 0), 6) / 6 for c in cs if "box" in c) / len(cs) if cs else 0.0

def deck_info(cards):
    """For each deck: (cards, due today, mastery 0..1)."""
    t, by = today_iso(), {}
    for c in cards: by.setdefault(group_of(c), []).append(c)
    return {g: (len(cs), sum(1 for c in cs if is_due(c, t) and c.get("rated") != t), mastery(cs)) for g, cs in by.items()}

def exams():
    """Exam dates you set for your courses: {deck: "YYYY-MM-DD"}."""
    try: d = json.loads(cfg("exams", "{}") or "{}")
    except (ValueError, TypeError): d = {}
    return {k: v for k, v in d.items() if isinstance(v, str) and v} if isinstance(d, dict) else {}

def set_exam(g, iso=""):
    d = exams(); d.pop(g, None)
    if iso: d[g] = iso
    S.setValue("exams", json.dumps(d, ensure_ascii=False))

def exam_in(g):
    """Days until this deck's exam (0 = today), or None when there's no exam ahead."""
    try: n = (datetime.date.fromisoformat(exams()[g]) - datetime.date.today()).days
    except (KeyError, ValueError): return None
    return n if n >= 0 else None

def next_exam():
    """The closest exam ahead within a month: (deck, days) or None."""
    ahead = [(n, g) for g in exams() for n in [exam_in(g)] if n is not None and n <= 30]
    return (min(ahead)[1], min(ahead)[0]) if ahead else None

def daily_card(cards, skip=False, extra=False):
    """Today's card: the one you're closest to forgetting. It stays until you say whether you knew it, then the next due card.
    `skip` moves on without rating; `extra` picks the card coming back soonest, for practice once everything is done."""
    if not cards: return None
    today = today_iso()
    cur = next((x for x in cards if x["id"] == S.value("daily_id")), None) if S.value("daily_date") == today else None
    if cur and not skip and not extra and cur.get("rated") != today: return cur
    if extra: pool = sorted((c for c in cards if c.get("rated") != today), key=lambda c: str(c.get("due", "")))
    else:
        pool = due_cards(cards)
        if skip and cur in pool: k = pool.index(cur) + 1; pool = pool[k:] + pool[:k]   # the next one in line, round and round
    if not pool: return None
    c = pool[0]; S.setValue("daily_date", today); S.setValue("daily_id", c["id"]); return c

# ---------- speech to text: Whisper, running locally ----------
LANGS = [("Detect automatically", ""), ("English", "en"), ("Português", "pt"), ("Español", "es")]
_model, _wlock = None, threading.Lock()
def whisper():
    """Load the bundled Whisper model once. Falls back to downloading it when run from source."""
    global _model
    with _wlock:                                                          # the warm-up and a recording can race here
        if _model is None:
            from faster_whisper import WhisperModel
            local = HERE / "models" / "whisper-base"
            _model = WhisperModel(str(local) if local.exists() else "base", device="cpu", compute_type="int8",
                                  download_root=str(DATA / "models"))
    return _model

def transcribe(audio, hint=""):
    """audio: float32 mono numpy array at 16 kHz. hint: a few words from your decks, so Whisper spells your subject's terms right.
    No timestamps: Echo never shows them, and skipping them makes Whisper write the words faster."""
    if len(audio) < 16000 * .4: return ""
    segs, _ = whisper().transcribe(audio, language=cfg("lang") or None, beam_size=5, vad_filter=True, without_timestamps=True,
                                   initial_prompt=hint or None)
    t = " ".join(s.text.strip() for s in segs).strip()
    return "" if hint and len(t.split()) >= 4 and t.strip(" .").lower() in hint.lower() else t   # an echo of the hint on silence isn't speech

def vocab(cards, extra=""):
    """A short glossary of your latest card titles, for Whisper."""
    seen, out = set(), []
    for c in sorted(cards, key=lambda c: -c.get("created", 0)):
        t = c.get("title", "")
        if t and t.lower() not in seen: seen.add(t.lower()); out.append(t)
        if len(out) >= 12: break
    words = ([extra] if extra else []) + out
    return ("Glossary: " + ", ".join(words) + ".")[:240] if words else ""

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

# ---------- smart cards: a built-in AI on this computer, or a bigger one on NVIDIA ----------
LOCAL_MODEL = ("Qwen3 1.7B", "unsloth/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf")       # newer and smarter than Qwen 2.5, same size
NV_MODELS = [("DeepSeek V3.1", "deepseek-ai/deepseek-v3.1"), ("Qwen3 Next 80B", "qwen/qwen3-next-80b-a3b-instruct"),
             ("Llama 3.3 70B", "meta/llama-3.3-70b-instruct")]
NV_DEFAULT, NV_BASE = NV_MODELS[0][1], "https://integrate.api.nvidia.com/v1"

# One card spec for every AI, so cards look the same whichever one wrote them. Short on purpose: a flashcard you can answer
# in your head is the one that sticks. The AI writes the answer before the question: settling the one key fact first is what
# keeps a small model's question precise (Matuschak's rules for good prompts: focused, precise, effortful, context-free).
# The three "go deeper" questions are written afterwards, in the background, so a new card shows up sooner
# (the build's card test times both: about 30% sooner on Linux and 40% on Windows with the built-in AI).
SYS = ("You write flashcards. The user tells you something they want to remember. Make one flashcard for each different topic "
       "they talk about, at most 5: one topic is one card, two unrelated topics are two cards. First list the topics in \"topics\", "
       "then write one card for each. A good card asks about one idea, has exactly one right answer, and makes you think instead of guess. "
       "Write each card in this order:\n"
       "- title: the topic as a short name of 1 to 4 words, like Photosynthesis or Compound interest. Never a sentence or a question.\n"
       "- topic: the broad subject, 1 or 2 words, like Biology, Finance, History or Programming.\n"
       "- back: first decide the one key fact worth remembering and write it as the answer, in one short sentence of at most 20 words.\n"
       "- front: then one clear question whose answer is exactly the back. It must make sense on its own, without the user's words, "
       "and must not give the answer away. Never a yes or no question.\n"
       "- reasoning: why it is true, in 1 or 2 short sentences, at most 40 words.\n"
       "- fix: if the user said something wrong or mixed up, say what was wrong and the right fact in one short sentence. Otherwise \"\".\n"
       "Use the facts the user gave, but never repeat a mistake: the card teaches the right fact. Add only well-known facts that help. "
       "If you are not sure about something, leave it out. Plain text, no markdown. Reply ONLY with JSON, like this example.")
EXAMPLE = {   # finished cards per language, two topics in, two cards out: small models copy an example far better than they follow rules
    "en": ("Compound interest means you earn interest on your interest, so savings grow faster over time. Also, I think the wind is what causes ocean tides.",
           [{"title": "Compound interest", "topic": "Finance", "back": "You also earn interest on the interest you already got, not only on what you saved.",
             "front": "Why does compound interest grow faster than simple interest?",
             "reasoning": "Each year the interest joins the balance, so next year's interest is worked out on a bigger amount.", "fix": ""},
            {"title": "Tides", "topic": "Earth science", "back": "Mostly the Moon's gravity pulling on Earth's oceans.", "front": "What causes ocean tides?",
             "reasoning": "The Moon pulls hardest on the water closest to it, so the ocean bulges toward it as Earth turns.",
             "fix": "Tides aren't caused by the wind: they come from the Moon's gravity."}]),
    "pt": ("Juros compostos são quando você ganha juros sobre os juros, então a poupança cresce mais rápido com o tempo. Além disso, acho que o vento é o que causa as marés.",
           [{"title": "Juros compostos", "topic": "Finanças", "back": "Você ganha juros também sobre os juros que já recebeu, não só sobre o que guardou.",
             "front": "Por que os juros compostos crescem mais rápido que os juros simples?",
             "reasoning": "Todo ano os juros entram no saldo, então os juros do ano seguinte são calculados sobre um valor maior.", "fix": ""},
            {"title": "Marés", "topic": "Ciências da Terra", "back": "Principalmente a gravidade da Lua puxando os oceanos da Terra.", "front": "O que causa as marés do oceano?",
             "reasoning": "A Lua puxa com mais força a água mais próxima dela, então o oceano se eleva na direção dela enquanto a Terra gira.",
             "fix": "As marés não são causadas pelo vento: elas vêm da gravidade da Lua."}]),
    "es": ("El interés compuesto es cuando ganas intereses sobre tus intereses, así que los ahorros crecen más rápido con el tiempo. Además, creo que el viento es lo que causa las mareas.",
           [{"title": "Interés compuesto", "topic": "Finanzas", "back": "También ganas intereses sobre los intereses que ya recibiste, no solo sobre lo que ahorraste.",
             "front": "¿Por qué el interés compuesto crece más rápido que el interés simple?",
             "reasoning": "Cada año los intereses se suman al saldo, así que los del año siguiente se calculan sobre una cantidad mayor.", "fix": ""},
            {"title": "Mareas", "topic": "Ciencias de la Tierra", "back": "Sobre todo la gravedad de la Luna tirando de los océanos de la Tierra.", "front": "¿Qué causa las mareas del océano?",
             "reasoning": "La Luna atrae con más fuerza el agua más cercana, así que el océano se eleva hacia ella mientras la Tierra gira.",
             "fix": "Las mareas no las causa el viento: vienen de la gravedad de la Luna."}])}
SCHEMA = {"type": "object", "required": ["title", "topic", "back", "front", "reasoning", "fix"], "properties": {   # written in this order
    "title": {"type": "string"}, "topic": {"type": "string"}, "back": {"type": "string"}, "front": {"type": "string"},
    "reasoning": {"type": "string"}, "fix": {"type": "string"}}}
QSCHEMA = {"type": "array", "minItems": 3, "maxItems": 3, "items": {"type": "object", "required": ["q", "a"],
           "properties": {"q": {"type": "string"}, "a": {"type": "string"}}}}
# "Go deeper": three questions written right after the card, while you read it
DEEP = ("You help someone study a flashcard. Write exactly 3 short questions with short answers that go deeper than the card: "
        "first recall a related fact, then ask why it is true, then ask how to use it in real life. Each answer is one short sentence. "
        "Plain text, no markdown. Reply ONLY with JSON, like this example.")
DSCHEMA = {"type": "object", "required": ["questions"], "properties": {"questions": QSCHEMA}}
DEEP_EX = {
    "en": [{"q": "Which body causes most of the tides?", "a": "The Moon."},
           {"q": "Why does the ocean bulge toward the Moon?", "a": "Its gravity pulls hardest on the nearest water."},
           {"q": "Why do tide times change from day to day?", "a": "The Moon rises about 50 minutes later each day."}],
    "pt": [{"q": "Qual astro causa a maior parte das marés?", "a": "A Lua."},
           {"q": "Por que o oceano se eleva em direção à Lua?", "a": "A gravidade dela puxa mais forte a água mais próxima."},
           {"q": "Por que o horário das marés muda a cada dia?", "a": "A Lua nasce cerca de 50 minutos mais tarde a cada dia."}],
    "es": [{"q": "¿Qué astro causa la mayor parte de las mareas?", "a": "La Luna."},
           {"q": "¿Por qué el océano se eleva hacia la Luna?", "a": "Su gravedad atrae más fuerte el agua más cercana."},
           {"q": "¿Por qué cambia la hora de las mareas cada día?", "a": "La Luna sale unos 50 minutos más tarde cada día."}]}
# Say or type the answer before flipping: producing it beats reading it (the production effect), and Echo tells you how close you were
GRADE = ("You check a student's answer to a flashcard. The answer may come from speech turned into text, so ignore spelling and small slips. "
         "verdict: \"right\" if it means the same as the correct answer, even in other words or with less detail; \"close\" if it is partly "
         "right or misses the key point; \"wrong\" if it is wrong, empty or about something else. feedback: one short sentence to the student, "
         "in the language of the card: what they got right, or the one thing they missed. Don't repeat the whole answer. Plain text. "
         'Reply ONLY with JSON, like {"verdict": "close", "feedback": "You named the energy, but the key word is ATP."}')
GSCHEMA = {"type": "object", "required": ["verdict", "feedback"], "properties": {
    "verdict": {"type": "string", "enum": ["right", "close", "wrong"]}, "feedback": {"type": "string"}}}
IDK = (r"^(?:i\s+)?(?:don'?t|do not|dunno)\b.*\bknow|^(?:no idea|not sure|pass|skip)\b|^n[aã]o (?:sei|fa[cç]o ideia|lembro)|^sei l[aá]|"
       r"^no (?:s[eé]|lo s[eé]|me acuerdo|tengo idea)|^ni idea")
# Notes, a PDF or a long text: cut into passages, a few cards each
NOTES = ("These are the user's study notes. Make one card for each key idea worth remembering in them: a definition, a cause, a rule, "
         "a formula or a step. Skip examples, stories and filler. At most 5 cards.\n\nNotes:\n")
NOTE_FILES = (".txt", ".md", ".markdown", ".text", ".pdf")

STOP = set("""a an the and or but so of to in on at for with by from as is are was were be been being it its this that these those there
i you we they he she me my your our their what which who how why when where about into than then also just very really can will would
learned learn remember know think today about thing things something way ways
o os um uma uns umas de do da dos das e ou mas em no na nos nas por pelo pela para com que é são foi era ser se eu você nós eles elas ele
ela isso esse essa este esta aquilo como porque quando onde muito mais também aprendi lembrar coisa
el los la las un unos unas y del al en con es son fue era yo tú usted nosotros ellos esto eso este esta cómo porque cuando donde muy
más también aprendí recordar cosa""".split())
STOP_PLAIN = {"".join(ch for ch in unicodedata.normalize("NFKD", w) if not unicodedata.combining(ch)) for w in STOP}
VERB = r"(?:is|are|was|were|means|turns|makes|helps|works|é|são|foi|significa|transforma|faz|ajuda|es|son|fue|convierte|hace)"

def tidy(t):
    t = re.sub(r"^[\s\"'“”‘’«»(]+|[\s\"'“”‘’«».,;:!?)]+$", "", str(t)).strip()
    t = re.sub(r"^(?:the|a|an|o|a|os|as|um|uma|el|la|los|las)\s+", "", t, flags=re.I)
    t = " ".join(t.split()[:4]); return t[:1].upper() + t[1:]

def topic(text):
    """The main topic of a thought, without AI: the subject of the first 'X is ...' sentence, else the most repeated word."""
    m = re.match(r"\s*(?:(?:the|a|an|o|os|as|el|la|los|las)\s+)?([^\W\d_][\w' -]{1,40}?)\s+" + VERB + r"\b", text, re.I)
    if m and len(m.group(1).split()) <= 4 and m.group(1).split()[0].lower() not in STOP: return tidy(m.group(1))
    toks = re.findall(r"[^\W\d_][\w'-]+|[.,;:!?]", text)
    ok = [t if t.lower() not in STOP and len(t) > 2 and t[0].isalpha() else None for t in toks]
    if not any(ok): return tidy(" ".join(text.split()[:3])) or "Note"
    seen = {}                                                             # count words and two-word phrases ("black holes")
    for i, w in enumerate(ok):
        if not w: continue
        for k, v in ((w.lower(), w), ((w + " " + ok[i + 1]).lower(), w + " " + ok[i + 1]) if i + 1 < len(ok) and ok[i + 1] else (None, None)):
            if k: seen.setdefault(k, [0, i, v, len(v.split())]); seen[k][0] += 1
    return tidy(max(seen.values(), key=lambda x: (x[0] + (x[3] - 1) * .5 * (x[0] > 1), -x[1]))[2])

def offline_card(text):
    s = [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x]; t = topic(text)
    return {"title": t, "front": f"What do you remember about {t.lower() if t.split()[0].islower() else t}?", "back": " ".join(s[:2]) or text,
            "reasoning": "\n".join(s) or text,
            "questions": [{"q": f"Can you explain {t} in one sentence?", "a": s[0] if s else text},
                          {"q": "Why does it matter?", "a": s[1] if len(s) > 1 else "Think about where you'd use it."},
                          {"q": "What's one real example?", "a": s[2] if len(s) > 2 else "Think of a situation from your day."}],
            "simple": True, "topic": GENERAL}

# ---------- who it's for: personal study or university, and your main language ----------
def study_mode(): return cfg("mode", "personal")
def cat_word(): return "Course" if study_mode() == "university" else "Category"
LANG_NAMES = {"en": "English", "pt": "Brazilian Portuguese", "es": "Spanish"}
def tune(sys_, cards=True, kind=None):
    """Add who the cards are for and which language to write in to an AI instruction. kind: cards, deep (questions) or plain."""
    kind, extra = kind or ("cards" if cards else "plain"), []
    if study_mode() == "university":
        extra.append("The user is a university student. Be precise and use the correct technical terms" + {
            "cards": ", and put the key definition, formula or rule on the back. For the topic, use the name of the university course, "
                     "like Calculus I, Organic Chemistry or Microeconomics.",
            "deep": ", and make the questions exam-style: one recall, one application, one that asks why or compares."}.get(kind, "."))
    else:
        extra.append("The user studies on their own for fun. Keep it friendly and plain" + (", with an everyday example." if kind != "plain" else "."))
    lang = LANG_NAMES.get(cfg("ui", "en"))
    if lang: extra.append(f"Write everything in {lang}, unless the user clearly speaks another language.")
    return sys_ + "\n" + " ".join(extra)

# ---------- groups: the AI picks a topic for each card, or you sort cards into your own categories ----------
GENERAL, UNSORTED = "General", "Unsorted"
def group_mode(): return cfg("group", "auto")                              # "auto" = AI topics, "manual" = your categories
def group_of(c):
    """Your own category always wins. Otherwise the AI's topic, or Unsorted when you sort by hand."""
    return c.get("cat") or (c.get("topic") or GENERAL if group_mode() == "auto" else UNSORTED)
def groups(cards):
    """Group names with how many cards each has, biggest first; Unsorted / General last."""
    n = {}
    for c in cards: g = group_of(c); n[g] = n.get(g, 0) + 1
    return sorted(n.items(), key=lambda kv: (kv[0] in (GENERAL, UNSORTED), -kv[1], kv[0].lower()))

REGROUP = ("Sort these flashcard titles into broad subjects of 1 or 2 words, like Biology, Finance, History or Programming. "
           "Reuse the same subject for related cards and keep the number of subjects small. "
           'Reply ONLY with JSON: {"topics": [one subject per title, in the same order]}')
RSCHEMA = {"type": "object", "required": ["topics"], "properties": {"topics": {"type": "array", "items": {"type": "string"}}}}
def regroup(cards):
    """Ask the AI for a topic for every card at once. Returns {card id: topic}."""
    titles = [c["title"] for c in cards]
    for name, ask in engines():
        try:
            raw = re.sub(r"<think>.*?</think>", "", ask("\n".join(f"{i + 1}. {x}" for i, x in enumerate(titles)), tune(REGROUP, cards=False), RSCHEMA, 40 + 12 * len(titles)), flags=re.S)
            tops = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))["topics"]
            if len(tops) >= len(titles):
                return {c["id"]: " ".join(tidy(str(x)).split()[:2]) or GENERAL for c, x in zip(cards, tops)}
        except Exception as e: log(f"{name} regroup failed: {e}")
    raise RuntimeError("the AI couldn't sort the cards")

def strip_md(t):
    t = re.sub(r"^\s{0,3}#{1,6}\s*", "", str(t), flags=re.M)
    t = re.sub(r"(\*\*|__|`)(.+?)\1", r"\2", t)
    return re.sub(r"^\s*[-*]\s+", "• ", t, flags=re.M).strip()

def sentences(t, n):
    """The first n sentences of t: small models often write a paragraph where one sentence was asked for."""
    s = [x for x in re.split(r"(?<=[.!?…])\s+(?=[\"'“¿¡(]?[A-ZÀ-ÖØ-Þ0-9])", " ".join(str(t).split())) if x]
    return " ".join(s[:n])

def as_question(t):
    t = t.strip()
    return t + "?" if t and t[-1].isalnum() else t

NOFIX = re.compile(r"^\W*(?:none|n/?a|nothing|no|nada|nenhum\w*|ningun\w*|-+)\W*$|\b(?:no (?:mistakes?|errors?)|nothing (?:was )?wrong|"
                   r"(?:was|is|were) (?:right|correct)|nada (?:de )?errado|sem erros?|estava cert\w*|est[aá] cert\w*|sin errores|"
                   r"era correct\w*|estaba bien|est[aá] bien)\b", re.I)
def clean_fix(t):
    """The AI's note on a mistake you made, or "" when it only says there was none."""
    t = sentences(strip_md(t or ""), 2).strip()
    return "" if len(t) < 12 or NOFIX.search(t) else t

def read_questions(o):
    return [{"q": as_question(strip_md(x.get("q", ""))), "a": sentences(strip_md(x.get("a", "")), 2)}
            for x in (o if isinstance(o, list) else []) if isinstance(x, dict) and x.get("q") and x.get("a")][:3]

def parse(raw, text):
    """Read the card out of a model's reply, check it's complete, and keep it as short as a flashcard should be.
    Its "go deeper" questions usually come later (q_pending); a reply that already has all three keeps them."""
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
    o = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    for k in ("front", "back", "reasoning"): o[k] = strip_md(o.get(k, ""))
    o["front"], o["back"], o["reasoning"] = as_question(o["front"]), sentences(o["back"], 2), sentences(o["reasoning"], 3)
    if not (o["front"] and o["back"]): raise ValueError("the card came back incomplete")
    qs = read_questions(o.get("questions"))
    out = {"title": tidy(strip_md(o.get("title", ""))) or topic(text), "topic": " ".join(tidy(strip_md(o.get("topic") or "")).split()[:2]) or GENERAL,
           "front": o["front"], "back": o["back"], "reasoning": o["reasoning"], "questions": qs if len(qs) == 3 else []}
    if not out["questions"]: out["q_pending"] = True
    fix = clean_fix(o.get("fix"))
    if fix: out["fix"] = fix
    return out

_local, _llock = None, threading.Lock()
def local_file():
    for p in (HERE / "models" / "qwen" / LOCAL_MODEL[2], DATA / "models" / LOCAL_MODEL[2]):
        if p.exists(): return p
    return None

def fetch_local():
    """Only when run from source: the installer already includes the model."""
    dest = DATA / "models" / LOCAL_MODEL[2]; dest.parent.mkdir(parents=True, exist_ok=True); part = dest.with_suffix(".part")
    with urllib.request.urlopen(f"https://huggingface.co/{LOCAL_MODEL[1]}/resolve/main/{LOCAL_MODEL[2]}", timeout=60) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    part.replace(dest); return dest

def local_llm():
    global _local
    with _llock:
        if _local is None:
            from llama_cpp import Llama
            cores = os.cpu_count() or 4
            kw = dict(model_path=str(local_file() or fetch_local()), n_ctx=3072, n_batch=512, verbose=False, use_mmap=True,
                      chat_format="chatml" if "qwen" in LOCAL_MODEL[2].lower() else None,   # Qwen's own plain format: no template surprises
                      n_threads=max(2, min(12, cores // 2 if cores > 4 else cores)), n_threads_batch=max(2, min(16, cores)))
            # No prompt-lookup draft model: in llama-cpp-python it switches on per-token logits without making room for them,
            # so any answer longer than n_batch tokens crashes ("could not broadcast ... into shape (0,)").
            try: _local = Llama(flash_attn=True, **kw)                        # faster where the CPU build supports it
            except Exception: _local = Llama(**kw)
            try:
                from llama_cpp import LlamaRAMCache
                _local.set_cache(LlamaRAMCache(capacity_bytes=256 << 20))     # the long instructions are only read once
            except Exception as e: log(f"no prompt cache: {e}")
    return _local

def ask_local(text, sys_=SYS, schema=SCHEMA, tokens=560):
    """The built-in AI. With a schema the answer is held to valid JSON as it's written; without one it's plain text."""
    m = local_llm(); user = text + ("\n/no_think" if "qwen3" in LOCAL_MODEL[2].lower() else "")   # Qwen3: answer directly, no long thinking
    msgs = [{"role": "system", "content": sys_}, {"role": "user", "content": user}]
    fmt = {"response_format": {"type": "json_object", "schema": schema}} if schema else {}
    with _llock:                                                          # one request at a time on the same model
        ask = lambda: m.create_chat_completion(messages=msgs, temperature=.2, top_p=.9, max_tokens=tokens, **fmt)
        try: r = ask()
        except Exception as e:
            if getattr(m, "cache", None) is None: raise
            log(f"prompt cache off: {e}"); m.set_cache(None)              # if the saved instructions ever trip it up, carry on without them
            r = ask()
    return r["choices"][0]["message"]["content"]

def prime_local():
    """Load the built-in AI and read its long instructions once, so the first real card is as quick as the rest."""
    m = local_llm()
    with _llock: m.create_chat_completion(messages=[{"role": "system", "content": cards_sys()}, {"role": "user", "content": "ok"}], max_tokens=1)
    return True

def ask_nvidia(text, sys_=SYS, schema=None, tokens=900):
    body = json.dumps({"model": cfg("llm", NV_DEFAULT), "temperature": .3, "max_tokens": tokens,
                       "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}]}).encode()
    r = urllib.request.Request(cfg("base", NV_BASE).rstrip("/") + "/chat/completions", body,
                               {"Content-Type": "application/json", "Authorization": "Bearer " + cfg("key")})
    return json.load(urllib.request.urlopen(r, timeout=60))["choices"][0]["message"]["content"]

# ---------- AI apps already on this computer: Ollama and LM Studio (Windows, macOS and Linux) ----------
AGENT_APPS = {"ollama": ("Ollama", "http://127.0.0.1:11434", "https://ollama.com/download"),
              "lmstudio": ("LM Studio", "http://127.0.0.1:1234", "https://lmstudio.ai")}
PREFER = [r"qwen3", r"qwen2\.5", r"gemma[-_ ]?3", r"llama[-_ ]?3\.[123]", r"mistral", r"phi[-_ ]?4", r"granite", r"llama"]
LOCALNET = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # talk to this computer directly, never via a proxy

def model_rank(name):
    """Higher is better for making cards: a known good family, around 4 to 14 billion parameters."""
    n = name.lower()
    if any(x in n for x in ("embed", "rerank", "whisper", "tts", "clip")): return -1
    fam = next((len(PREFER) - i for i, pat in enumerate(PREFER) if re.search(pat, n)), 0)
    m = re.search(r"(\d+(?:\.\d+)?)\s*b\b", re.sub(r"[:_-]", " ", n)); size = float(m.group(1)) if m else 4.0
    return fam * 10 + 6 - abs(math.log2(max(.5, size) / 7)) - (4 if size > 20 else 0) - (25 if size < 2 else 0)

_AG = {"found": {}, "at": 0.0}
def find_agents(force=False):
    """Which local AI apps are running right now, and their models, best first. Takes a moment; remembered for a minute."""
    if not force and time.time() - _AG["at"] < 60: return _AG["found"]
    found = {}
    for key, (_, base, _) in AGENT_APPS.items():
        try:
            d = json.load(LOCALNET.open(base + ("/api/tags" if key == "ollama" else "/v1/models"), timeout=.8))
            ms = [m["name"] for m in d.get("models", [])] if key == "ollama" else [m["id"] for m in d.get("data", [])]
            ms = sorted((m for m in ms if model_rank(m) >= 0), key=model_rank, reverse=True)
            if ms: found[key] = ms
        except Exception: pass
    _AG.update(found=found, at=time.time()); return found

def agent_model(key):
    ms = find_agents().get(key, []); pick = str(cfg(f"{key}_model") or "")
    return pick if pick in ms else (ms[0] if ms else "")

def ask_ollama(text, sys_=SYS, schema=SCHEMA, tokens=700):
    m = agent_model("ollama")
    body = {"model": m, "stream": False, "keep_alive": "30m", "options": {"temperature": .2, "num_predict": tokens},
            "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}]}
    if schema: body["format"] = schema                                    # held to the card's shape as it's written
    if "qwen3" in m.lower(): body["think"] = False                      # straight to the answer, no long thinking
    r = urllib.request.Request(AGENT_APPS["ollama"][1] + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(LOCALNET.open(r, timeout=120))["message"]["content"]

def ask_lmstudio(text, sys_=SYS, schema=SCHEMA, tokens=700):
    body = {"model": agent_model("lmstudio"), "temperature": .2, "max_tokens": tokens,
            "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}]}
    if schema: body["response_format"] = {"type": "json_schema", "json_schema": {"name": "echo", "strict": True, "schema": schema}}
    r = urllib.request.Request(AGENT_APPS["lmstudio"][1] + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return json.load(LOCALNET.open(r, timeout=120))["choices"][0]["message"]["content"]

# ---------- your AI subscription: Claude, ChatGPT or Gemini ----------
# Pro / Plus / Gemini plans don't come with API keys, but each company's own app (Claude Code, Codex, Gemini CLI)
# signs in with your subscription account. Echo talks to that app. Without it, an API key works too.
CLOUD = {   # key: (name, app command, sign-in command, install page, API key page)
    "claude": ("Claude", "claude", "claude", "https://claude.com/claude-code", "https://console.anthropic.com/settings/keys"),
    "chatgpt": ("ChatGPT", "codex", "codex login", "https://developers.openai.com/codex/cli", "https://platform.openai.com/api-keys"),
    "gemini": ("Gemini", "gemini", "gemini", "https://geminicli.com", "https://aistudio.google.com/apikey")}
NOWIN = 0x08000000 if os.name == "nt" else 0                              # no console window flashing on Windows

def app_dirs():
    """Where these apps usually live; a desktop app doesn't always get the same PATH as a terminal."""
    h = Path.home(); ds = [h / ".local/bin", h / ".claude/local", h / ".npm-global/bin", h / ".bun/bin", h / ".volta/bin", h / ".cargo/bin",
                           Path("/opt/homebrew/bin"), Path("/usr/local/bin"), Path("/usr/bin")]
    if os.name == "nt": ds += [Path(os.environ.get("APPDATA", "")) / "npm", h / "AppData/Local/Programs/claude", h / ".claude/local"]
    return [str(d) for d in ds if d.is_dir()]
def app_env():
    e = dict(os.environ); e["PATH"] = os.pathsep.join([e.get("PATH", "")] + app_dirs()); e.pop("CLAUDECODE", None); return e
def find_app(cmd): return shutil.which(cmd, path=app_env()["PATH"])

def run_app(key, prompt, timeout=180):
    """Ask the provider's own app (signed in with your subscription). The whole request goes in on stdin."""
    import subprocess, tempfile
    exe = find_app(CLOUD[key][1])
    if not exe: raise RuntimeError(f"{CLOUD[key][1]} isn't installed")
    with tempfile.TemporaryDirectory() as tmp:                             # an empty folder: nothing of yours to read
        out = Path(tmp) / "answer.txt"
        args = {"claude": ["-p", "--output-format", "json", "--max-turns", "1"],
                "chatgpt": ["exec", "--skip-git-repo-check", "--sandbox", "read-only", "--ephemeral", "-o", str(out), "-"],
                "gemini": ["-p", "Follow the instructions in the input exactly.", "--output-format", "json"]}[key]
        cmd = ([os.environ.get("COMSPEC", "cmd"), "/c", exe] if exe.lower().endswith((".cmd", ".bat")) else [exe]) + args
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8", timeout=timeout, cwd=tmp,
                           env=app_env(), creationflags=NOWIN)
        if key == "chatgpt": txt = out.read_text(encoding="utf-8") if out.exists() else r.stdout
        else:
            try: d = json.loads(r.stdout); txt = d.get("result") if key == "claude" else d.get("response")
            except Exception: txt = None
        if r.returncode != 0 or not txt: raise RuntimeError((r.stderr or r.stdout or "no answer").strip()[-300:])
        return txt

def http_json(url, body=None, headers=None, timeout=90):
    r = urllib.request.Request(url, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json", **(headers or {})})
    return json.load(urllib.request.urlopen(r, timeout=timeout))

def key_models(key, k):
    """The models this API key can use, best for flashcards first."""
    if key == "claude":
        ids = [m["id"] for m in http_json("https://api.anthropic.com/v1/models", headers={"x-api-key": k, "anthropic-version": "2023-06-01"}, timeout=20)["data"]]
        return sorted(ids, key=lambda m: ("sonnet" not in m, "haiku" not in m))       # newest first already; Sonnet, then Haiku
    if key == "chatgpt":
        ids = [m["id"] for m in http_json("https://api.openai.com/v1/models", headers={"Authorization": "Bearer " + k}, timeout=20)["data"]]
        ids = [m for m in ids if re.match(r"gpt-\d", m) and not re.search(r"audio|realtime|transcribe|tts|image|search|instruct|codex|nano|\d{4}-\d\d-\d\d", m)]
        ver = lambda m: tuple(float(x) for x in re.findall(r"\d+(?:\.\d+)?", m)[:1] or [0])
        return sorted(ids, key=lambda m: (ver(m), "mini" in m), reverse=True)
    ms = http_json(f"https://generativelanguage.googleapis.com/v1beta/models?key={k}", timeout=20)["models"]
    ids = [m["name"].split("/")[-1] for m in ms if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m["name"]]
    ids = [m for m in ids if not re.search(r"tts|image|embedding|live|audio|exp", m)]
    ver = lambda m: float((re.findall(r"gemini-(\d+(?:\.\d+)?)", m) or ["0"])[0])
    return sorted(ids, key=lambda m: (ver(m), "flash" in m and "lite" not in m, "preview" not in m), reverse=True)

def ask_key(key, sys_, text, tokens, as_json=True):
    k, m = str(cfg(f"{key}_key")), str(cfg(f"{key}_model"))
    if key == "claude":
        d = http_json("https://api.anthropic.com/v1/messages", {"model": m, "max_tokens": tokens * 2, "system": sys_, "messages": [{"role": "user", "content": text}]},
                      {"x-api-key": k, "anthropic-version": "2023-06-01"}, timeout=60)
        return "".join(b.get("text", "") for b in d["content"])
    if key == "chatgpt":
        body = {"model": m, "max_completion_tokens": tokens * 4, "messages": [{"role": "system", "content": sys_}, {"role": "user", "content": text}]}
        if as_json: body["response_format"] = {"type": "json_object"}
        if re.match(r"(gpt-5|o\d)", m): body["reasoning_effort"] = "low"    # a flashcard needs little thinking: much quicker
        try: d = http_json("https://api.openai.com/v1/chat/completions", body, {"Authorization": "Bearer " + k}, timeout=60)
        except urllib.error.HTTPError as e:
            if e.code != 400 or "reasoning_effort" not in body: raise
            body.pop("reasoning_effort"); d = http_json("https://api.openai.com/v1/chat/completions", body, {"Authorization": "Bearer " + k}, timeout=60)
        return d["choices"][0]["message"]["content"]
    gen = {"temperature": .2, **({"responseMimeType": "application/json"} if as_json else {})}
    d = http_json(f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
                  {"systemInstruction": {"parts": [{"text": sys_}]}, "contents": [{"role": "user", "parts": [{"text": text}]}],
                   "generationConfig": gen}, timeout=60)
    return "".join(p_.get("text", "") for p_ in d["candidates"][0]["content"]["parts"])

def cloud_asker(key):
    def ask(text, sys_=SYS, schema=SCHEMA, tokens=700):
        if cfg(f"{key}_via") == "key": return ask_key(key, sys_, text, tokens, as_json=bool(schema))
        return run_app(key, f"{sys_}\n\n" + ("Reply with the JSON only.\n\n" if schema else "") + f"The user said:\n{text}", timeout=120)
    return ask

def connect_cloud(key, api_key=""):
    """One step: with a key, check it and pick the best model; otherwise make sure the signed-in app answers."""
    if api_key:
        ms = key_models(key, api_key.strip())
        if not ms: raise RuntimeError("no models for this key")
        S.setValue(f"{key}_key", api_key.strip()); S.setValue(f"{key}_model", ms[0]); S.setValue(f"{key}_via", "key"); return f"{CLOUD[key][0]} · {ms[0]}"
    if not find_app(CLOUD[key][1]): raise FileNotFoundError(CLOUD[key][1])
    ans = run_app(key, 'Reply with exactly this JSON and nothing else: {"ok": true}', timeout=120)
    if "ok" not in ans: raise RuntimeError(ans[:200])
    S.setValue(f"{key}_via", "app"); return CLOUD[key][0]

def open_sign_in(key):
    """Open a terminal running the app's own sign-in, which then opens your browser to sign in with your subscription."""
    import subprocess, shlex
    parts = CLOUD[key][2].split(); exe = find_app(parts[0]) or parts[0]
    if os.name == "nt":
        subprocess.Popen(f'start "Echo sign-in" cmd /k ""{exe}" {" ".join(parts[1:])}"', shell=True, env=app_env()); return True
    line = " ".join([shlex.quote(exe)] + parts[1:])
    if sys.platform == "darwin":
        subprocess.Popen(["osascript", "-e", f'tell application "Terminal" to do script "{line}"', "-e", 'tell application "Terminal" to activate']); return True
    for term in (["x-terminal-emulator", "-e"], ["gnome-terminal", "--"], ["konsole", "-e"], ["xfce4-terminal", "-x"], ["xterm", "-e"]):
        if shutil.which(term[0]): subprocess.Popen(term + ["sh", "-c", line + '; exec "${SHELL:-sh}"'], env=app_env()); return True
    return False

ASK = {"ollama": ask_ollama, "lmstudio": ask_lmstudio, **{k: cloud_asker(k) for k in CLOUD}}
def engine():
    """The AI you picked. The built-in one unless you chose another; the old 'Automatic' means built-in too."""
    e = str(cfg("engine", "local"))
    return "local" if e == "auto" else e

def engines():
    """Which AIs to try, in order: the one you picked (if it's ready), and always the built-in AI after it."""
    e, out = engine(), []
    if e == "nvidia" and cfg("key"): out.append(("nvidia", ask_nvidia))
    if e in CLOUD and cfg(f"{e}_via"): out.append((e, ASK[e]))
    if e in AGENT_APPS and e in find_agents(): out.append((e, ASK[e]))
    return out + [("local", ask_local)]

def engine_name(key):
    if key in CLOUD:
        return CLOUD[key][0] + (f" · {cfg(f'{key}_model')}" if cfg(f"{key}_via") == "key" else f" · {tr('your subscription')}")
    return {"local": f"{LOCAL_MODEL[0]} (built-in)", "nvidia": "NVIDIA"}.get(key) or f"{AGENT_APPS[key][0]} · {agent_model(key)}"

def cards_sys():
    """The instructions for making cards, with a finished example in your language, for your study mode."""
    said, cards = EXAMPLE.get(ui_lang(), EXAMPLE["en"])
    ex = {"topics": [c["title"] for c in cards], "cards": cards}
    return tune(SYS) + f"\n\nExample. The user said: {said}\nYou reply: " + json.dumps(ex, ensure_ascii=False)

# The topics come first: naming them before writing anything is what gets a small model to make two cards for two things
MULTI = {"type": "object", "required": ["topics", "cards"], "properties": {
    "topics": {"type": "array", "minItems": 1, "maxItems": 5, "items": {"type": "string"}},
    "cards": {"type": "array", "minItems": 1, "maxItems": 5, "items": SCHEMA}}}
def exactly(n):
    """A card list held to exactly n cards: a small model can name two topics and then stop after one card."""
    return {"type": "object", "required": ["cards"], "properties": {"cards": {"type": "array", "minItems": n, "maxItems": n, "items": SCHEMA}}}

def read_cards(raw, text, name):
    """Every complete card in a reply; a broken one is dropped, not the whole reply."""
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
    o = json.loads(re.search(r"\{.*\}", raw, re.S).group(0)); out = []
    for c in o.get("cards", [])[:5]:
        try: out.append({**parse(json.dumps(c, ensure_ascii=False), text), "by": name})
        except Exception: pass
    return out, [str(t).strip() for t in o.get("topics", []) if str(t).strip()][:5]

def make_cards(text, notes=False):
    """One AI call that may return several cards: one per topic the user talked about. Never fails.
    The AI names the topics first; any topic it named but didn't write a card for gets one in a second, shorter call.
    notes: the text is a passage of study notes (the instructions stay the same, so the AI's memory of them is reused)."""
    sys_ = cards_sys()
    for name, ask in engines():
        try:
            t0 = time.time(); out, topics = read_cards(ask((NOTES + text) if notes else text, sys_, MULTI, 900), text, name)
            words = lambda t: {w for w in re.findall(r"\w+", t.lower()) if len(w) > 2}
            missing = [t for t in topics if not any(words(t) & words(c["title"] + " " + c["front"]) for c in out)]
            if out and missing:
                more, _ = read_cards(ask(f"Write one card for each of these topics, in this order: {'; '.join(missing)}.\n\n"
                                         f"{'The notes' if notes else 'The user said'}: {text}", sys_, exactly(len(missing)), 260 * len(missing)), text, name)
                out += more
            seen = set(); out = [c for c in out if not (c["title"].lower() in seen or seen.add(c["title"].lower()))]   # no twins
            if out: log(f"{len(out)} card(s) by {name} in {time.time() - t0:.1f}s"); return out
        except Exception as e: log(f"{name} AI failed: {e}")
    return [offline_card(text)]

def card_text(c): return f"{c['title']}. Question: {c['front']} Answer: {c['back']} Why: {c.get('reasoning', '')}"
def deep_sys():
    lang = ui_lang(); ex = EXAMPLE.get(lang, EXAMPLE["en"])[1][1]
    return tune(DEEP, kind="deep") + f"\n\nExample card: {card_text(ex)}\nYou reply: " + json.dumps({"questions": DEEP_EX.get(lang, DEEP_EX["en"])}, ensure_ascii=False)

def deepen(c):
    """The three "go deeper" questions for a card: recall, why, use. [] if no AI could write them."""
    for name, ask in engines():
        try:
            raw = re.sub(r"<think>.*?</think>", "", ask(card_text(c), deep_sys(), DSCHEMA, 320), flags=re.S)
            qs = read_questions(json.loads(re.search(r"\{.*\}", raw, re.S).group(0)).get("questions"))
            if len(qs) == 3: return qs
        except Exception as e: log(f"{name} questions failed: {e}")
    return []

def plain_words(t):
    t = "".join(ch for ch in unicodedata.normalize("NFKD", str(t).lower()) if not unicodedata.combining(ch))
    return [w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 2 and w not in STOP_PLAIN]

def overlap(said, ref):
    """How much of the answer's key words you said, 0 to 1 (a word counts if its first 5 letters match: plurals, verb forms)."""
    want, got = set(plain_words(ref)), {w[:5] for w in plain_words(said)}
    return sum(1 for w in want if w[:5] in got) / len(want) if want else 0.0

def grade(c, said):
    """How a spoken or typed answer compares with the card: right, close or wrong, and one line of feedback.
    Clear cases are decided at once; otherwise one short AI call (about 40 words of output)."""
    said = " ".join(str(said).split()); low = said.lower().strip(" .!?¡¿")
    if not low or re.match(IDK, low): return {"verdict": "wrong", "feedback": "", "said": said}
    cov = overlap(said, c["back"])
    if cov >= .8 and len(set(plain_words(c["back"]))) >= 2: return {"verdict": "right", "feedback": "", "said": said}
    text = f"Card question: {c['front']}\nCorrect answer: {c['back']}\nStudent's answer: {said}"
    for name, ask in engines():
        try:
            raw = re.sub(r"<think>.*?</think>", "", ask(text, tune(GRADE, cards=False), GSCHEMA, 90), flags=re.S)
            o = json.loads(re.search(r"\{.*\}", raw, re.S).group(0)); v = str(o.get("verdict", "")).lower().strip()
            if v in ("right", "close", "wrong"):
                if v == "wrong" and cov >= .6: v = "close"                  # most of the key words are there: never plain wrong
                return {"verdict": v, "feedback": sentences(strip_md(o.get("feedback", "")), 1), "said": said, "by": name}
        except Exception as e: log(f"{name} grading failed: {e}")
    return {"verdict": "right" if cov >= .6 else "close" if cov >= .3 else "wrong", "feedback": "", "said": said}

def split_notes(text, size=900):
    """Long notes in passages of about `size` characters, cut between paragraphs or sentences."""
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n|\n(?=\s*(?:[-*•]|\d+[.)])\s)", str(text)) if p.strip()]
    out, cur = [], ""
    for p in paras:
        while len(p) > size:
            cut = max(p.rfind(". ", 0, size), p.rfind("? ", 0, size), p.rfind("! ", 0, size))
            cut = cut + 1 if cut > size // 3 else size
            if cur: out.append(cur); cur = ""
            out.append(p[:cut].strip()); p = p[cut:].strip()
        if cur and len(cur) + len(p) + 1 > size: out.append(cur); cur = p
        else: cur = (cur + "\n" + p).strip()
    if cur: out.append(cur)
    return [x for x in out if len(x) >= 40][:30]

def read_notes(path):
    """The text of a notes file you dropped in: .txt, .md or .pdf."""
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        t = "\n\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages[:80])
    else: t = p.read_text(encoding="utf-8", errors="ignore")
    return t.strip()[:60000]

def stamp(new, source):
    return [{"id": uuid.uuid4().hex, "created": time.time() + i * 1e-3, "source": source, **c} for i, c in enumerate(new)]

def deepen_all(cards, hold, emit):
    """The "go deeper" questions for each card, one at a time; waits whenever you're waiting on the AI yourself."""
    for c in cards:
        while hold.is_set(): time.sleep(.25)
        emit((c["id"], deepen(c)))
    return len(cards)

def make_from_notes(text, stop, emit):
    """Cards from long notes, a passage at a time; each passage's cards are handed over as soon as they're written."""
    parts, n = split_notes(text), 0
    for i, part in enumerate(parts):
        if stop.is_set(): break
        new = [c for c in make_cards(part, notes=True) if not c.get("simple")]
        n += len(new); emit({"part": i + 1, "of": len(parts), "cards": stamp(new, part[:400]), "total": n})
    return {"action": "notes", "n": n, "parts": len(parts), "stopped": stop.is_set()}

ANSWER = ("You are Echo, a friendly study helper. Answer the user's question in 1 to 3 short sentences, in plain words. "
          "Plain text only, no markdown, no lists. If you are not sure, say so in a few words instead of guessing.")
def answer(text):
    """A short answer to a question. Empty if no AI could answer."""
    for name, ask in engines():
        try:
            t = strip_md(re.sub(r"<think>.*?</think>", "", ask(text, tune(ANSWER, cards=False), None, 180), flags=re.S))
            t = sentences(t.strip().strip('"'), 3)
            if t: return t
        except Exception as e: log(f"{name} answer failed: {e}")
    return ""

# ---------- what you said, and what to do with it: commands instantly by rule, questions answered, everything else becomes cards ----------
# A command has to start with its verb ("delete the card on…", "can you find my cards about…") and is at most 12 words, so a fact
# like "antibodies remove germs" stays a note. Open and delete also need a card that matches, or the word "card" in what you said.
LEAD = (r"^(?:(?:hey|ok|okay|oi|olá|ola|hola)\s+)?(?:echo\W+)?(?:(?:please|por favor|can you|could you|would you|will you|pode|podes|"
        r"você pode|voce pode|puedes|podrías|podrias|i want to|i'd like to|i would like to|let's|quero|queria|gostaria de|quiero|me gustaría)\s+)?")
RULES = [("today", r"(?:show (?:me )?)?(?:today'?s card|the card of the day|card of the day|review(?: my cards)?|let'?s review|(?:o )?card do dia|"
                   r"(?:o )?cart[aã]o de hoje|revisar|revis[aã]o|(?:la )?tarjeta (?:de hoy|del d[ií]a)|repasar)\b"),
         ("delete", r"(?:delete|remove|erase|get rid of|apag\w*|exclu\w*|remov\w*|borr\w*|elimin\w*)\b"),
         ("open", r"(?:open|show me|abr\w*|mostr\w*|mu[eé]strame|ens[eé][nñ]ame)\b"),
         ("search", r"(?:find|search(?: for)?|look for|look up|list|procur\w*|busc\w*|encontr\w*|list\w*)\b")]
CARDS_RE = r"(?:card|cards|flashcards?|cart[aã]o|cart[oõ]es|tarjetas?)"
CARDWORD, PLURAL = r"\b" + CARDS_RE + r"\b", r"\b(?:cards|flashcards|cart[oõ]es|tarjetas)\b"
MAKE = (r"\b(?:make|create|give me|write|cri\w*|fa[cçz]\w*|gera\w*|haz|hac\w*|crea\w*|escrev\w*|escrib\w*)\s+(?:me\s+)?"
        r"(?:a |an |some |one |\d+ |um |uma |uns |umas |alguns |algumas |una |unos |unas )?(?:new |nov[oa]s? |nuev[oa]s? )?" + CARDS_RE + r"\b")
QWORDS = (r"(what|why|how|who|when|where|which|is|are|can|could|does|do|did|should|o que|por ?que|como|quem|quando|onde|qual|quais|"
          r"qu[eé]|c[oó]mo|qui[eé]n|cu[aá]ndo|d[oó]nde|cu[aá]l|por qu[eé])\b")
ASKS = (r"(?:explain|tell me|describe|define|list|find|look up|calculate|solve|translate|explica\w*|me (?:diga|fala|conta|explica)|"
        r"defin\w*|descrev\w*|calcul\w*|resolv\w*|traduz\w*|dime|cu[eé]ntame|describ\w*|traduc\w*)\b")
FILLER = (r"\b(?:the|a|an|my|one|card|cards|flashcards?|about|on|of|called|named|for|o|os|as|meu|meus|minha|minhas|um|uma|cart\w*|"
          r"sobre|de|do|da|dos|das|el|la|los|las|mi|mis|una|tarjetas?)\b")

def lead_off(text):
    """What you said, in lower case, without "hey Echo, can you…" in front."""
    low = " ".join(text.lower().split()).strip(" .!?¡¿")
    return low, low[re.match(LEAD, low).end():]

def command(text, cards=()):
    """Find, open, delete or today's card, worked out without AI so it happens at once. None when it isn't a command."""
    low, rest = lead_off(text)
    if len(low.split()) > 12: return None
    for act, pat in RULES:
        m = re.match(pat, rest)
        if not m: continue
        q = " ".join(re.sub(FILLER, " ", rest[m.end():]).split())
        if act == "today":
            if len(q.split()) <= 2: return {"action": "today", "query": "", "reply": "", "items": []}
            continue
        if not (re.search(CARDWORD, low) or (q and best_match(cards, q))): continue
        if act == "open" and (not q or re.search(PLURAL, low)): act = "search"      # "show me my cards about…" is a list
        return {"action": act, "query": q, "reply": "", "items": []}
    return None

def is_question(text):
    """A question, or a request for an answer ("explain…", "tell me…")."""
    low, rest = lead_off(text)
    return text.strip().endswith("?") or bool(re.match(QWORDS, rest) or re.match(ASKS, rest))

def route(text, cards=()):
    """Decide what to do with what you said, and do the slow part (the AI) here on the worker thread."""
    r = command(text, cards)
    if r: return r
    if is_question(text) and not re.search(MAKE, text.lower()):        # a question: a short answer, and you choose whether to keep it
        return {"action": "answer", "reply": answer(text), "query": "", "items": [text]}
    return {"action": "cards", "items": [text], "reply": "", "query": "", "cards": stamp(make_cards(text), text)}   # a note: one card per topic

def keep(question, reply):
    """Turn a question and its answer into cards."""
    return stamp(make_cards(f"{question.strip()} {reply.strip()}".strip()), question)

def best_match(cards, q):
    """The card whose title and text share the most words with q."""
    words = {w for w in re.findall(r"\w+", q.lower()) if len(w) > 2 and w not in STOP}
    if not words: return None
    def score(c):
        t = set(re.findall(r"\w+", c["title"].lower())); body = set(re.findall(r"\w+", (c["front"] + " " + c.get("source", "")).lower()))
        return 3 * len(words & t) + len(words & body)
    c = max(cards, key=score, default=None)
    return c if c and score(c) > 0 else None

def log(msg):
    """Note problems in echo.log; the packaged app has no console to print to."""
    try:
        with open(DATA / "echo.log", "a", encoding="utf-8") as f: f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    except OSError: pass

JOBS = set()                                                              # keep threads alive until they finish
class Job(QThread):
    """fn(*a) on a worker thread. steps=True also hands fn a function to report progress with (the `step` signal)."""
    ok, fail, step = Signal(object), Signal(str), Signal(object)
    def __init__(self, fn, *a, steps=False):
        super().__init__(); self.fn, self.a, self.steps = fn, a, steps; JOBS.add(self); self.finished.connect(lambda: JOBS.discard(self))
    def run(self):
        try: self.ok.emit(self.fn(*self.a, self.step.emit) if self.steps else self.fn(*self.a))
        except Exception as e: self.fail.emit(str(e) or type(e).__name__)

# ---------- ghost drawing + iOS-style app icon ----------
GP = QPainterPath()
GP.moveTo(0, .88); GP.lineTo(0, .48); GP.cubicTo(0, .14, .22, 0, .5, 0); GP.cubicTo(.78, 0, 1, .14, 1, .48); GP.lineTo(1, .88)
for a_, b_ in ((1, 2 / 3), (2 / 3, 1 / 3), (1 / 3, 0)):                  # the hem: three rounded lobes hanging down, pointed notches between
    GP.cubicTo(a_, 1.02, b_, 1.02, b_, .88)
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

def soft(p, path, col, size, k=10):
    """Paint path as a blurred shape (drawn small, scaled up): soft shadows and glows."""
    sm = QPixmap(max(2, int(size / k)), max(2, int(size / k))); sm.fill(Qt.transparent); q = QPainter(sm)
    q.setRenderHint(QPainter.Antialiasing); q.scale(1 / k, 1 / k); q.fillPath(path, col); q.end()
    p.save(); p.setRenderHint(QPainter.SmoothPixmapTransform); p.drawPixmap(QRectF(0, 0, size, size), sm, QRectF(sm.rect())); p.restore()

_PUPIL = {}
def pupil_path():
    """A pie-cut pupil (old-cartoon style), in thousandths of the ghost. Made once."""
    if not _PUPIL:
        pu = QPainterPath(); pu.addEllipse(QPointF(0, 0), 62, 104); cut = QPainterPath(); cut.moveTo(6, -18)
        for a_ in range(-82, -16, 2): cut.lineTo(6 + 170 * math.cos(math.radians(a_)), -18 + 170 * math.sin(math.radians(a_)))
        cut.closeSubpath(); _PUPIL["p"] = pu.subtracted(cut)
    return _PUPIL["p"]

def mascot(p, t, look=(0.0, 0.0), boo=0.0, body=True):
    """Echo's ghost: one white body, two pie-cut pupils, one open "boo!" mouth.
    t maps the ghost's 0..1 box onto the painter. look (-1..1) moves the pupils; boo (0..1) opens the mouth wider."""
    if body:
        fill = QRadialGradient(t.map(QPointF(.32, .2)), QLineF(t.map(QPointF(0, 0)), t.map(QPointF(1, 1))).length() * .85)
        fill.setColorAt(0, QColor("#ffffff")); fill.setColorAt(.7, QColor("#f7f7f9")); fill.setColorAt(1, QColor("#d6d6dc"))
        p.fillPath(t.map(GP), fill)
    p.save(); p.setTransform(t, True); p.scale(1 / 1000, 1 / 1100); p.setPen(Qt.NoPen)
    if body: p.setBrush(QColor("#000000"))                                 # without the body, the caller's brush colours the face
    lx, ly = max(-1, min(1, look[0])) * 34, max(-1, min(1, look[1])) * 30
    for ex, tilt in ((372, 8), (618, -4)):
        p.save(); p.translate(ex + lx, 360 + ly); p.rotate(tilt); p.scale(1 + .06 * boo, 1 + .12 * boo); p.drawPath(pupil_path()); p.restore()
    p.save(); p.translate(498 + lx * .4, 575 + ly * .3); p.rotate(-6); p.drawEllipse(QPointF(0, 0), 58 * (1 + .35 * boo), 74 * (1 + .55 * boo)); p.restore()
    p.restore()

def logo(size):
    """Echo's icon: a glossy ghost mascot peeking up into a dark iOS-style squircle. Vector, so it's sharp at any size."""
    s = size; pm = QPixmap(s, s); pm.fill(Qt.transparent); p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform); shape = squircle(s)
    bg = QLinearGradient(0, 0, s, s); bg.setColorAt(0, QColor("#2e2e33")); bg.setColorAt(.55, QColor("#141416")); bg.setColorAt(1, QColor("#050506"))
    p.fillPath(shape, bg); p.setClipPath(shape)
    glow = QRadialGradient(QPointF(.3 * s, .18 * s), .7 * s); glow.setColorAt(0, QColor(255, 255, 255, 46)); glow.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillPath(shape, glow)
    # the mascot, leaning in from the lower right and cropped by the icon's edge
    w = .82 * s; t = QTransform(); t.translate(.56 * s, .60 * s); t.rotate(-12); t.translate(-w / 2, -.50 * w * 1.1); t.scale(w, w * 1.1)
    sh = QTransform(); sh.translate(-.04 * s, .03 * s); soft(p, sh.map(t.map(GP)), QColor(0, 0, 0, 170), s)     # soft shadow
    mascot(p, t)
    p.setClipping(False); p.setBrush(Qt.NoBrush)
    edge = QLinearGradient(0, 0, 0, s); edge.setColorAt(0, QColor(255, 255, 255, 60)); edge.setColorAt(1, QColor(255, 255, 255, 10))
    p.setPen(QPen(QBrush(edge), max(1, s * .006))); p.drawPath(squircle(s, inset=s * .003))
    p.end(); return pm

# ---------- frosted glass ----------
def blur_behind(win, on=True):
    """Ask the OS to blur whatever is behind the window: vibrancy on macOS, acrylic on Windows.
    Returns True when the OS is doing the blur. Anywhere else (or on any failure) the window just stays tinted."""
    try:
        if sys.platform == "darwin":
            fx = getattr(win, "_fx", None)
            if fx is None:
                import objc
                from AppKit import NSVisualEffectView, NSColor, NSAppearance
                view = objc.objc_object(c_void_p=int(win.winId())); nsw = view.window()
                nsw.setOpaque_(False); nsw.setBackgroundColor_(NSColor.clearColor())
                fx = NSVisualEffectView.alloc().initWithFrame_(view.frame())
                fx.setAutoresizingMask_(18)                                   # follow the window size (width + height)
                fx.setBlendingMode_(0); fx.setMaterial_(13); fx.setState_(1)  # behind window, HUD material, always active
                fx.setAppearance_(NSAppearance.appearanceNamed_("NSAppearanceNameVibrantDark"))
                fx.setWantsLayer_(True); fx.layer().setCornerRadius_(RADIUS); fx.layer().setMasksToBounds_(True)
                view.superview().addSubview_positioned_relativeTo_(fx, -1, view)   # right underneath the Qt view
                win._fx = fx
            fx.setHidden_(not on); fx.window().invalidateShadow()
            return bool(on)
        if os.name == "nt":
            import ctypes
            class Accent(ctypes.Structure): _fields_ = [("State", ctypes.c_int), ("Flags", ctypes.c_int), ("Color", ctypes.c_uint), ("Anim", ctypes.c_int)]
            class Attr(ctypes.Structure): _fields_ = [("Id", ctypes.c_int), ("Data", ctypes.c_void_p), ("Size", ctypes.c_size_t)]
            a = Accent(4 if on else 0, 2, 0x70101010, 0)                      # acrylic blur, tinted near-black (AABBGGRR)
            d = Attr(19, ctypes.cast(ctypes.byref(a), ctypes.c_void_p), ctypes.sizeof(a))
            hwnd = ctypes.c_void_p(int(win.winId()))
            ctypes.windll.user32.SetWindowCompositionAttribute.argtypes = [ctypes.c_void_p, ctypes.POINTER(Attr)]
            ctypes.windll.user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(d))
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(ctypes.c_int(2)), 4)   # round corners on Windows 11
            return bool(on)
    except Exception:
        pass
    return False

_SPR = {}
def sprite(w, eye=(8, 8, 9), line=False):
    """A ghost drawn once at full screen resolution and reused: much cheaper than drawing the shape every frame.
    line: just its outline and face, for the ghosts drifting behind the pages (they never muddy text)."""
    w = max(6, int(w)); key = (w, eye, line)
    if key not in _SPR:
        dpr = max(1.0, QGuiApplication.primaryScreen().devicePixelRatio() if QGuiApplication.primaryScreen() else 1.0)
        pm = QPixmap(int(w * dpr) + 2, int(w * 1.1 * dpr) + 2); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); m = QTransform(); m.translate(1, 1); m.scale(w - 2, (w - 2) * 1.1)
        if line:
            p.setPen(QPen(QColor(255, 255, 255), max(1.0, w / 34))); p.setBrush(Qt.NoBrush); p.drawPath(m.map(GP))
            p.setBrush(QColor(255, 255, 255)); mascot(p, m, body=False)
        else: mascot(p, m)                                                   # the same face as the icon
        p.end()
        _SPR[key] = pm
    return _SPR[key]

def big_ghost(h, dpr=1.0):
    """The big ghost behind everything, as a crisp line drawing: a fine white outline and its face, nothing grey to sit under text."""
    s_ = max(8.0, h); w = s_ / 1.1; W, H = w * 1.2, s_ * 1.15
    pm = QPixmap(int(W * dpr), int(H * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    x, y = w * .1, s_ * .05; t = QTransform(); t.translate(x, y); t.scale(w, s_); body = t.map(GP)
    p.fillPath(body, QColor(*PANEL, 120))                                  # a touch darker inside, so the outline reads as a shape
    edge = QLinearGradient(0, y, 0, y + s_ * .9); edge.setColorAt(0, QColor(255, 255, 255, 70)); edge.setColorAt(1, QColor(255, 255, 255, 14))
    p.setPen(QPen(QBrush(edge), max(1.2, w * .0035))); p.setBrush(Qt.NoBrush); p.drawPath(body)
    p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 34)); mascot(p, t, body=False)   # its pie-cut eyes and "boo!"
    p.end(); return pm

def dots(n=24, a=11):
    """A tile with one faint dot: a fine, even grid instead of noise."""
    pm = QPixmap(n, n); pm.fill(Qt.transparent); p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, a)); p.drawEllipse(QPointF(n / 2, n / 2), .9, .9); p.end(); return pm

def grain(n=96, a=14):
    """A tiny tile of noise that gives the glass a little texture."""
    img, rnd = QImage(n, n, QImage.Format_ARGB32), random.Random(3)
    for y in range(n):
        for x in range(n): v = rnd.randint(0, 255); img.setPixelColor(x, y, QColor(v, v, v, rnd.randint(0, a)))
    return QPixmap.fromImage(img)

# ---------- window frame ----------
class Frame(QWidget):
    """The window itself: frosted tint, grain, a few faint ghosts drifting by, and a hairline edge."""
    def __init__(s, win):
        super().__init__(); s.win = win; s.t = 0.0; s.cache = None; s.noise = dots()
        rnd = random.Random(7)
        s.gh = [dict(x=rnd.random(), y=rnd.random(), w=rnd.choice((22, 30, 40)), sp=rnd.uniform(.25, .6),
                     ph=rnd.uniform(0, 6.28), a=rnd.randint(22, 34)) for _ in range(3)]
        tm = QTimer(s); tm.timeout.connect(s.tick); tm.start(50)
    def spot(s, g):
        return QRectF(g["x"] * s.width() + math.sin(s.t * g["sp"] + g["ph"]) * 24,
                      g["y"] * s.height() + math.cos(s.t * g["sp"] * .8 + g["ph"]) * 30, g["w"], g["w"] * 1.1)
    def tick(s):
        """Repaint only the little patches the ghosts move through, not the whole window."""
        if not s.win.isVisible() or s.win.isMinimized() or s.win.collapsed or s.win.resizing() or not motion(): return
        if getattr(s.win, "over", None) is not None and s.win.over.isVisible(): return      # hidden behind the welcome / shortcuts
        old = [s.spot(g) for g in s.gh]; s.t += .05
        for a, g in zip(old, s.gh): s.update(a.united(s.spot(g)).adjusted(-2, -2, 2, 2).toAlignedRect())
    def invalidate(s): s.cache = None; s.update()
    def shape(s):
        r = 0 if s.win.isMaximized() else RADIUS
        path = QPainterPath(); path.addRoundedRect(QRectF(s.rect()).adjusted(.5, .5, -.5, -.5), r, r); return path
    def base(s):
        """Everything that doesn't move, drawn once per size and tint."""
        key = (s.width(), s.height(), s.win.tint())
        if s.cache and s.cache[0] == key: return s.cache[1]
        dpr = s.devicePixelRatioF(); pm = QPixmap(max(1, int(s.width() * dpr)), max(1, int(s.height() * dpr)))
        pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); path = s.shape()
        p.fillPath(path, QColor(*PANEL, key[2]))
        sheen = QLinearGradient(0, 0, 0, s.height() * .5); sheen.setColorAt(0, QColor(255, 255, 255, 12)); sheen.setColorAt(1, QColor(255, 255, 255, 0))
        p.fillPath(path, sheen)
        vig = QRadialGradient(QPointF(s.width() * .45, s.height() * .35), max(s.width(), s.height()) * .75)   # edges fall off to black
        vig.setColorAt(0, QColor(0, 0, 0, 0)); vig.setColorAt(.7, QColor(0, 0, 0, 0)); vig.setColorAt(1, QColor(0, 0, 0, 70)); p.fillPath(path, vig)
        p.setClipPath(path)
        bg = big_ghost(min(s.height() * .95, s.width() * .36, 720), dpr); bw, bh = bg.width() / dpr, bg.height() / dpr
        p.drawPixmap(QPointF(s.width() - bw * .86, s.height() - bh * .7), bg)                  # peeking up from the lower right
        p.fillRect(s.rect(), QBrush(s.noise)); p.setClipping(False)
        p.setPen(QPen(QColor(255, 255, 255, 56), 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)
        p.end(); s.cache = (key, pm); return pm
    def paintEvent(s, e):
        p = QPainter(s); p.setClipRect(e.rect()); p.drawPixmap(0, 0, s.base())
        p.setRenderHint(QPainter.Antialiasing); p.setClipPath(s.shape()); p.setClipRect(e.rect(), Qt.IntersectClip)
        for g in s.gh:
            r = s.spot(g)
            if r.intersects(QRectF(e.rect())): p.setOpacity(g["a"] / 255); p.drawPixmap(r.topLeft(), sprite(g["w"], PANEL, line=True))

# ---------- window chrome: window buttons, the floating dock, the record button ----------
class Lights(QWidget):
    """Window buttons that can't be mixed up: each has its own colour and sign. Close is red with ×, minimize amber with −,
    maximize green with two arrows (pointing in once it's maximized), fold graphite with a chevron. Each says what it does."""
    COLS = ("#ff5f57", "#febc2e", "#28c840", "#8e8e93")
    TIPS = ("Close", "Minimize", "Maximize", "Fold the panel")
    STEP, R = 22, 7.0
    def __init__(s, win):
        super().__init__(); s.win = win; s.setFixedSize(4 * s.STEP, 26); s.setMouseTracking(True); s.hot, s.over, s.down = -1, False, -1
    def idx(s, x): return next((i for i in range(4) if abs(x - (s.STEP / 2 + i * s.STEP)) <= s.STEP / 2 - 1), -1)
    def tip(s, i):
        if i == 2 and s.win.isMaximized(): return tr("Restore")
        if i == 3 and s.win.collapsed: return tr("Open the panel")
        return tr(s.TIPS[i])
    def enterEvent(s, e): s.over = True; s.update()
    def leaveEvent(s, e): s.over, s.hot, s.down = False, -1, -1; QToolTip.hideText(); s.update()
    def mouseMoveEvent(s, e):
        i = s.idx(e.position().x())
        if i == s.hot: return
        s.hot = i; s.update()
        if i >= 0: QToolTip.showText(s.mapToGlobal(QPoint(int(s.STEP / 2 + i * s.STEP) - 8, s.height() + 6)), s.tip(i), s)
        else: QToolTip.hideText()
    def mousePressEvent(s, e): s.down = s.idx(e.position().x()); s.update(); e.accept()     # don't let the strip start a window drag
    def mouseReleaseEvent(s, e):
        i = s.idx(e.position().x()); hit = i == s.down; s.down = -1; s.update()
        if not hit: return
        if i == 0: s.win.close()
        elif i == 1: s.win.showMinimized()
        elif i == 2: s.win.toggle_max()
        elif i == 3: s.win.collapse()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); cy = s.height() / 2
        for i in range(4):
            c = QPointF(s.STEP / 2 + i * s.STEP, cy); col = QColor(s.COLS[i])
            col = col.darker(122) if s.down == i else col.lighter(108) if s.hot == i else col
            p.setPen(QPen(QColor(col).darker(150), .8)); p.setBrush(col); p.drawEllipse(c, s.R, s.R)
            ink = QColor(255, 255, 255, 245 if s.over else 200) if i == 3 else QColor(40, 14, 10, 225 if s.over else 120)
            p.setPen(QPen(ink, 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(Qt.NoBrush)
            if i == 0: p.drawLine(c + QPointF(-2.5, -2.5), c + QPointF(2.5, 2.5)); p.drawLine(c + QPointF(-2.5, 2.5), c + QPointF(2.5, -2.5))
            elif i == 1: p.drawLine(c + QPointF(-3, 0), c + QPointF(3, 0))
            elif i == 2:                                                       # arrows out to maximize, in to restore
                p.setPen(Qt.NoPen); p.setBrush(ink); m = s.win.isMaximized()
                for k in (-1, 1):
                    tip_, a_, b_ = ((QPointF(-.5, -.5), QPointF(-3.3, -.5), QPointF(-.5, -3.3)) if m else
                                    (QPointF(-3.3, -3.3), QPointF(.4, -3.3), QPointF(-3.3, .4)))
                    p.drawPolygon([c + QPointF(k * -pt.x(), k * -pt.y()) for pt in (tip_, a_, b_)])
            else:
                k = 1 if s.win.collapsed else -1                               # chevron up when folded, down when open
                p.drawPolyline([c + QPointF(-2.8, k * 1.4), c + QPointF(0, -k * 1.4), c + QPointF(2.8, k * 1.4)])

def glyph(name, px, col):
    """The dock's line icons, drawn in code so they're sharp at any size: today (a sun), new card (a speech bubble with a plus),
    my cards (two cards fanned like a hand), settings (sliders), mic."""
    dpr = 2.0; pm = QPixmap(int(px * dpr), int(px * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.scale(px / 24, px / 24)
    pen = QPen(QColor(col), 1.9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin); p.setPen(pen); p.setBrush(Qt.NoBrush)
    def hole(path):                                                        # erase behind a shape, so overlapping outlines stay clean
        p.setCompositionMode(QPainter.CompositionMode_Clear); p.fillPath(path, Qt.black); p.setCompositionMode(QPainter.CompositionMode_SourceOver)
    if name == "today":
        p.drawEllipse(QPointF(12, 12), 4.3, 4.3)
        for k in range(8):
            a = k * math.pi / 4; p.drawLine(QPointF(12 + 7.2 * math.cos(a), 12 + 7.2 * math.sin(a)), QPointF(12 + 9.6 * math.cos(a), 12 + 9.6 * math.sin(a)))
    elif name == "new":
        b = QPainterPath(); b.addRoundedRect(QRectF(3, 3.5, 18, 14), 5, 5); t = QPainterPath(); t.moveTo(7.5, 16.5); t.lineTo(6, 21.5); t.lineTo(12.5, 17.2)
        p.drawPath(b.united(t)); p.drawLine(QPointF(12, 7.3), QPointF(12, 13.7)); p.drawLine(QPointF(8.8, 10.5), QPointF(15.2, 10.5))
    elif name == "cards":
        for cx, cy, ang in ((10.2, 12.6, -13), (13.8, 11.8, 9)):
            r = QPainterPath(); r.addRoundedRect(QRectF(-5.6, -8, 11.2, 16), 2.4, 2.4); r = QTransform().translate(cx, cy).rotate(ang).map(r)
            hole(r); p.drawPath(r)
    elif name == "settings":
        for y, x in ((6.5, 15.5), (12, 8.5), (17.5, 13.5)):
            p.drawLine(QPointF(3.5, y), QPointF(20.5, y)); k = QPainterPath(); k.addEllipse(QPointF(x, y), 2.6, 2.6); hole(k); p.drawPath(k)
    elif name == "mic":
        p.drawRoundedRect(QRectF(9, 2.8, 6, 11), 3, 3); p.drawArc(QRectF(5.6, 5.6, 12.8, 12.8), 200 * 16, 140 * 16)
        p.drawLine(QPointF(12, 18.6), QPointF(12, 21.2)); p.drawLine(QPointF(8.6, 21.2), QPointF(15.4, 21.2))
    p.end(); return pm

class Lens(QWidget):
    """The bright lens over the chosen tab. It inverts what's under it, so the tab under it is dark on white even while
    it glides from one tab to the next (no moment where a label is white on white)."""
    def __init__(s, dock):
        super().__init__(dock); s.dock = dock; s.setAttribute(Qt.WA_TransparentForMouseEvents)
    def paintEvent(s, e):
        r = s.dock.lens_rect()
        if r is None: return
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); p.setCompositionMode(QPainter.CompositionMode_Difference)
        p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255)); p.drawRoundedRect(r, r.height() / 2, r.height() / 2)

class Dock(QWidget):
    """The tabs, as a floating glass pill at the bottom of the panel (like the tab bars of iOS 26 and macOS Tahoe).
    Icons and names; the lens slides to the tab you pick."""
    NAMES = (("Today", "today"), ("New card", "new"), ("My cards", "cards"), ("Settings", "settings"))
    H, TOP = 76, 6                                                         # widget height; the pill starts 6 px down (room for its shadow below)
    def __init__(s, on_tab):
        super().__init__(); s.setFixedHeight(s.H); s.anim = None; s.cur = 0
        h = QHBoxLayout(s); h.setContentsMargins(18, s.TOP + 6, 18, s.H - s.TOP - 56 + 6); h.setSpacing(2)
        s.g = QButtonGroup(s); s.g.setExclusive(True)
        for i, (n, ic) in enumerate(s.NAMES):
            b = QPushButton(tr(n)); b.setObjectName("dockb"); b.setCheckable(True); b.setChecked(i == 0); b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus); b.setIcon(QIcon(glyph(ic, 20, TX))); b.setIconSize(QSize(20, 20)); b.setFixedHeight(44)
            b.setToolTip(f"{MOD}{i + 1}"); s.g.addButton(b, i); h.addWidget(b)
        s.g.idClicked.connect(on_tab); s.lens = Lens(s)
    def pill(s): return QRectF(12, s.TOP, s.width() - 24, 56)
    def target(s): b = s.g.button(s.cur); return QRectF(b.geometry()) if b else None
    def lens_rect(s):
        if s.anim is not None and s.anim.state() == QVariantAnimation.Running: return s.anim.currentValue()
        return s.target()
    def select(s, i):
        if i == s.cur and s.anim is not None: s.g.button(i).setChecked(True); return
        start = s.lens_rect(); s.cur = i; s.g.button(i).setChecked(True); end = s.target()
        if start is None or not motion() or not s.isVisible() or start == end: s.lens.update(); return
        s.anim = QVariantAnimation(s); s.anim.setDuration(240); s.anim.setEasingCurve(QEasingCurve.OutCubic)
        s.anim.setStartValue(start); s.anim.setEndValue(end); s.anim.valueChanged.connect(lambda _: s.lens.update()); s.anim.start()
    def resizeEvent(s, e): s.lens.setGeometry(s.rect()); super().resizeEvent(e)
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); r = s.pill(); path = QPainterPath(); path.addRoundedRect(r, 28, 28)
        p.save(); p.translate(0, 7); soft(p, path, QColor(0, 0, 0, 150), max(s.width(), s.height()) + 8, 8); p.restore()
        p.fillPath(path, QColor(34, 34, 38, 238))
        sheen = QLinearGradient(0, r.top(), 0, r.bottom()); sheen.setColorAt(0, QColor(255, 255, 255, 22)); sheen.setColorAt(.5, QColor(255, 255, 255, 0))
        p.fillPath(path, sheen); p.setPen(QPen(QColor(255, 255, 255, 44), 1)); p.setBrush(Qt.NoBrush); p.drawPath(path)

class RecordButton(QPushButton):
    """Talk to Echo from any page. White with a microphone; while it listens it turns red with a stop square and
    rings swell with your voice; while Echo works on what you said, a ring spins around it."""
    D = 56
    def __init__(s):
        super().__init__(); s.setFixedSize(s.D + 22, Dock.H); s.setCursor(Qt.PointingHandCursor); s.setFocusPolicy(Qt.NoFocus)
        s.live = s.busy = False; s.lv, s.t, s.sec = 0.0, 0.0, 0; s.tm = QTimer(s); s.tm.timeout.connect(s.tick); s.state()
    def state(s, live=False, busy=False, lv=0.0, sec=0):
        s.live, s.busy, s.sec = live, busy, sec; s.lv = s.lv * .45 + lv * .55 if live else 0.0
        s.tm.start(33) if (live or busy) and not s.tm.isActive() else s.tm.stop() if not (live or busy) else None
        s.setToolTip(f"{tr('Stop')}  ·  {sec // 60}:{sec % 60:02d}" if live else tr("Thinking…") if busy else f"{tr('Talk to Echo')}  ({MOD}R)")
        s.update()
    def tick(s): s.t += .033; s.update()
    def enterEvent(s, e): s.update()
    def leaveEvent(s, e): s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); c = QPointF(s.width() / 2, Dock.TOP + 28); R = s.D / 2; hot = s.underMouse()
        disc = QPainterPath(); disc.addEllipse(c, R, R)
        p.save(); p.translate(0, 7); soft(p, disc, QColor(0, 0, 0, 150), max(s.width(), s.height()) + 8, 8); p.restore()
        if s.live:                                                          # rings that swell with your voice
            for i in range(2):
                k = (s.t * .9 + i * .5) % 1; rr = R + 2 + k * 5 + s.lv * 3
                p.setPen(QPen(QColor(255, 90, 80, int(170 * (1 - k) * (.45 + s.lv))), 1.6)); p.setBrush(Qt.NoBrush); p.drawEllipse(c, rr, rr)
            p.setPen(Qt.NoPen); p.setBrush(QColor("#ff5348" if hot else "#ff3b30")); p.drawEllipse(c, R, R)
            p.setBrush(QColor(255, 255, 255)); p.drawRoundedRect(QRectF(c.x() - 8, c.y() - 8, 16, 16), 3.5, 3.5)
            return
        p.setPen(QPen(QColor(255, 255, 255, 44), 1)); p.setBrush(QColor(255, 255, 255) if hot else QColor(WHITE) if not s.busy else QColor(46, 46, 50)); p.drawEllipse(c, R - .5, R - .5)
        if s.busy:
            p.setPen(QPen(QColor(255, 255, 255, 40), 2.4)); p.setBrush(Qt.NoBrush); p.drawEllipse(c, 13, 13)
            p.setPen(QPen(QColor(WHITE), 2.4, Qt.SolidLine, Qt.RoundCap)); p.drawArc(QRectF(c.x() - 13, c.y() - 13, 26, 26), int(-s.t * 5200) % 5760, 100 * 16)
            return
        p.drawPixmap(QPointF(c.x() - 13, c.y() - 13), glyph("mic", 26, BG))

class Toolbar(QWidget):
    """The draggable top strip: window buttons and the name on the left, help and pin on the right. The tabs live in the dock."""
    def __init__(s, win):
        super().__init__(); s.win = win; s.setFixedHeight(56)
        h = QHBoxLayout(s); h.setContentsMargins(18, 0, 14, 0); h.setSpacing(14)
        ic = QLabel(); ic.setPixmap(logo(96).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        t = QLabel("Echo"); t.setObjectName("brand"); h.addWidget(Lights(win)); h.addSpacing(4); h.addWidget(ic); h.addWidget(t); h.addStretch()
        s.pin = Pin(win.pin); s.pin.toggled.connect(win.set_pin)
        hb = QPushButton(tr("?")); hb.setObjectName("open"); hb.setFixedSize(34, 32); hb.setCursor(Qt.PointingHandCursor); hb.setFocusPolicy(Qt.NoFocus)
        hb.setToolTip(tr("Shortcuts and gestures  (?)")); hb.clicked.connect(win.help)
        r = QHBoxLayout(); r.setSpacing(6); r.addWidget(hb); r.addWidget(s.pin); h.addLayout(r)
    def mousePressEvent(s, e):
        if e.button() == Qt.LeftButton and not s.win.isMaximized(): s.win.windowHandle().startSystemMove()
    def mouseDoubleClickEvent(s, e): s.win.toggle_max()

class DockRow(Toolbar):
    """The bottom of the panel: the tab pill with the record button beside it. Folded, it's all that's left of the panel,
    with the window buttons and the name at its left. Drag its empty parts to move the panel."""
    def __init__(s, win):
        QWidget.__init__(s); s.win = win; s.setFixedHeight(Dock.H)
        h = QHBoxLayout(s); h.setContentsMargins(10, 0, 10, 0); h.setSpacing(0)
        s.side = QWidget(); sl = QHBoxLayout(s.side); sl.setContentsMargins(8, 0, 0, Dock.H - Dock.TOP - 56); sl.setSpacing(14)
        ic = QLabel(); ic.setPixmap(logo(96).scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation)); t = QLabel("Echo"); t.setObjectName("brand")
        sl.addWidget(Lights(win)); sl.addWidget(ic); sl.addWidget(t)
        s.tabs = Dock(win.go); s.rec = RecordButton(); s.rec.clicked.connect(win.record)
        h.addWidget(s.side); h.addStretch(); h.addWidget(s.tabs); h.addWidget(s.rec); h.addStretch(); s.fold(False)
    def fold(s, on): s.side.setVisible(on)

class Pin(QPushButton):
    """Keep-on-top switch, drawn as a small pushpin."""
    def __init__(s, on):
        super().__init__(); s.setCheckable(True); s.setChecked(on); s.setFixedSize(30, 28); s.setCursor(Qt.PointingHandCursor)
        s.setFocusPolicy(Qt.NoFocus); s.setToolTip(tr("Keep Echo above other windows"))
    def enterEvent(s, e): s.update()
    def leaveEvent(s, e): s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); on = s.isChecked()
        if s.underMouse(): p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 22)); p.drawRoundedRect(QRectF(s.rect()), 8, 8)
        col = QColor(255, 255, 255, 235 if on else 130); p.translate(s.width() / 2, s.height() / 2); p.rotate(35)
        p.setPen(QPen(col, 1.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)); p.setBrush(QBrush(col) if on else QBrush(Qt.NoBrush))
        p.drawRoundedRect(QRectF(-3, -7, 6, 7), 1.5, 1.5); p.drawLine(QPointF(-5, 0), QPointF(5, 0)); p.drawLine(QPointF(0, 0), QPointF(0, 7))

# ---------- styles ----------
QSS = f"""
* {{ font-family:{SANS}; font-size:18px; color:{TX}; }}
QLabel {{ background:transparent; }}
QToolTip {{ background:{RAISED}; color:{WHITE}; border:1px solid {LINE}; padding:6px 10px; border-radius:8px; font-size:14px; }}
QScrollArea, #page {{ background:transparent; border:0; }}
#brand {{ font-family:{HAND}; font-size:34px; color:{WHITE}; }}
#hand {{ font-family:{HAND}; font-size:48px; color:{WHITE}; }}
#h1 {{ font-family:{SERIF}; font-size:42px; color:{WHITE}; }}
#h2 {{ font-family:{HAND}; font-size:48px; color:{WHITE}; }}
#h2plain {{ font-family:{SANS}; font-size:32px; font-weight:700; color:{WHITE}; }}
#over {{ color:{MUT}; font-size:15px; font-weight:600; }}
#section {{ font-family:{SANS}; color:{MUT}; font-size:14px; font-weight:700; padding:16px 0 2px 2px; }}
#kicker {{ color:{MUT}; font-size:13px; font-weight:700; }}
#num {{ font-family:{SERIF}; font-size:40px; color:{WHITE}; }}
QPushButton#sechead {{ font-family:{SANS}; color:{WHITE}; font-size:24px; font-weight:700; background:transparent; border:0; padding:0 8px 0 0; text-align:left; }}
QPushButton#sechead:hover {{ color:#ffffff; background:transparent; text-decoration:underline; }}
#label {{ color:{MUT}; font-size:15px; font-weight:600; }}
#mut {{ color:{MUT}; font-size:16px; }}
#body {{ font-size:17px; color:{WHITE}; }}
#card {{ background:{SURF}; border:1px solid rgba(255,255,255,16); border-radius:16px; }}
#flip {{ background:{SURF}; border:1px solid rgba(255,255,255,34); border-radius:20px; }}
#flip[back="true"] {{ background:{RAISED}; border-color:rgba(255,255,255,80); }}
#q {{ font-family:{SERIF}; font-size:32px; color:{WHITE}; }}
#ans {{ font-size:24px; color:{WHITE}; }}
#tile[flipping="true"], #flip[flipping="true"] {{ background:transparent; border-color:transparent; }}
#tile {{ background:{SURF}; border:1px solid rgba(255,255,255,18); border-radius:18px; }}
#tile:hover {{ background:{RAISED}; border-color:rgba(255,255,255,46); }}
#tile:focus {{ border:2px solid {WHITE}; }}
#tile[back="true"] {{ background:{RAISED}; border-color:rgba(255,255,255,46); }}
#tile[new="true"] {{ border:2px solid {WHITE}; }}
#tq {{ font-family:{SERIF}; font-size:25px; color:{WHITE}; }}
#ta {{ font-size:18px; color:{WHITE}; }}
QPushButton#open {{ padding:0; border-radius:10px; font-size:17px; background:transparent; border:1px solid transparent; color:{MUT}; }}
QPushButton#open:hover {{ color:{WHITE}; border-color:{LINE}; background:{RAISED}; }}
QPushButton#chip {{ border:1px solid {LINE}; border-radius:14px; padding:6px 16px; font-size:15px; color:{TX}; background:{SURF}; }}
QPushButton#chip:hover {{ color:{WHITE}; border-color:{LINE2}; }}
QPushButton#chip:checked {{ background:{WHITE}; color:{BG}; border-color:{WHITE}; font-weight:700; }}
QMenu {{ background:{RAISED}; border:1px solid {LINE}; border-radius:12px; padding:6px; font-size:16px; }}
QMenu::item {{ padding:9px 28px 9px 14px; border-radius:8px; }}
QMenu::item:selected {{ background:{WHITE}; color:{BG}; }}
QMenu::separator {{ height:1px; background:{LINE}; margin:5px 8px; }}
QScrollBar:horizontal {{ height:8px; background:transparent; }}
QScrollBar::handle:horizontal {{ background:{LINE2}; border-radius:4px; }}
#reply {{ background:{RAISED}; border:1px solid rgba(255,255,255,40); border-radius:16px; }}
#pill {{ color:{WHITE}; background:{LINE}; border-radius:11px; padding:3px 12px; font-size:14px; font-weight:700; }}
#toast {{ background:{WHITE}; border-radius:18px; }}
#toastt {{ color:{BG}; font-weight:700; font-size:16px; }}
QPushButton#toastb {{ background:{BG}; color:{WHITE}; border:0; border-radius:14px; padding:6px 16px; font-size:15px; font-weight:700; }}
QPushButton#toastb:hover {{ background:#333333; }}
#status {{ color:{WHITE}; font-size:17px; font-weight:500; }}
#is {{ font-size:14px; color:{MUT}; }}
#key {{ background:{RAISED}; border:1px solid {LINE2}; border-bottom-width:3px; border-radius:8px; padding:3px 10px; font-size:15px; font-weight:700; color:{WHITE}; }}
#seg {{ background:{SURF}; border:1px solid rgba(255,255,255,18); border-radius:14px; }}
QPushButton#segb {{ border:0; border-radius:10px; padding:9px 20px; color:{TX}; font-weight:500; font-size:16px; background:transparent; }}
QPushButton#segb:hover {{ color:{WHITE}; background:{RAISED}; }}
QPushButton#segb:checked {{ background:{WHITE}; color:{BG}; font-weight:700; }}
QPushButton {{ background:rgba(255,255,255,16); border:1px solid rgba(255,255,255,22); border-radius:12px; padding:11px 20px; font-weight:600; font-size:16px; }}
QPushButton:hover {{ background:rgba(255,255,255,30); border-color:rgba(255,255,255,40); }}
QPushButton:focus {{ border:2px solid {WHITE}; outline:none; }}
QPushButton#pri {{ background:{WHITE}; color:{BG}; border:2px solid {WHITE}; font-weight:700; padding:13px 30px; font-size:17px; border-radius:14px; }}
QPushButton#pri:hover {{ background:#ffffff; }}
QPushButton#pri:focus {{ border:2px solid #8a8a8a; }}
QPushButton#pri:disabled {{ background:{RAISED}; color:{MUT}; border-color:transparent; }}
QPushButton#dockb {{ background:transparent; border:0; border-radius:22px; padding:0 16px; color:{TX}; font-weight:600; font-size:15px; text-align:center; }}
QPushButton#dockb:hover {{ background:rgba(255,255,255,16); }}
QPushButton#dockb:checked, QPushButton#dockb:checked:hover {{ background:transparent; font-weight:700; }}
QPushButton#study {{ background:{WHITE}; color:{BG}; border:0; border-radius:15px; padding:8px 18px; font-size:15px; font-weight:700; }}
QPushButton#study:hover {{ background:#ffffff; }}
QDialog {{ background:{SURF}; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background:{RAISED}; border-radius:10px; min-height:40px; }}
QCalendarWidget QToolButton {{ color:{WHITE}; background:transparent; border:0; font-size:17px; font-weight:700; padding:4px 12px; border-radius:8px; }}
QCalendarWidget QToolButton:hover {{ background:rgba(255,255,255,22); }}
QCalendarWidget QToolButton::menu-indicator {{ image:none; width:0; }}
QCalendarWidget QSpinBox {{ background:{WELL}; color:{WHITE}; border:1px solid {LINE}; border-radius:6px; padding:2px 6px; font-size:16px; }}
QCalendarWidget QAbstractItemView {{ background:{WELL}; color:{TX}; selection-background-color:{WHITE}; selection-color:{BG}; outline:0; font-size:15px; border-radius:10px; }}
QCalendarWidget QAbstractItemView:disabled {{ color:#4a4a50; }}
QPushButton#link {{ border:0; background:transparent; color:{WHITE}; padding:8px 2px; font-size:16px; font-weight:600; text-align:left; }}
QPushButton#link:hover {{ text-decoration:underline; background:transparent; }}
QPushButton#danger {{ color:{TX}; font-size:16px; }}
QPushButton#danger:hover {{ color:{BG}; background:{WHITE}; }}
QPushButton#row {{ border:0; border-top:1px solid {LINE}; border-radius:0; text-align:left; padding:14px 4px; background:transparent; font-size:17px; font-weight:500; }}
QPushButton#row[first="true"] {{ border-top:0; }}
QPushButton#row:hover {{ color:{WHITE}; background:transparent; }}
QPushButton#row:focus {{ border:0; border-top:1px solid {LINE}; text-decoration:underline; }}
QTextEdit, QLineEdit, QComboBox {{ background:{WELL}; border:1px solid rgba(255,255,255,24); border-radius:12px; padding:11px 14px; font-size:17px; color:{WHITE};
  selection-background-color:{WHITE}; selection-color:{BG}; }}
QTextEdit:focus, QLineEdit:focus, QComboBox:focus {{ border:2px solid {WHITE}; }}
QComboBox::drop-down {{ border:0; width:32px; }}
QComboBox QAbstractItemView {{ background:{RAISED}; border:1px solid {LINE}; selection-background-color:{WHITE}; selection-color:{BG}; padding:6px; outline:0; }}
QScrollBar:vertical {{ width:10px; background:transparent; margin:2px; }}
QScrollBar::handle:vertical {{ background:{LINE2}; border-radius:4px; min-height:36px; }}
QScrollBar::handle:vertical:hover {{ background:{MUT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height:0; }}
#hello {{ background:transparent; }}
#dot {{ color:{LINE2}; font-size:14px; }}
#dot[on="true"] {{ color:{WHITE}; }}
QPushButton#choice {{ background:{SURF}; border:2px solid {LINE}; border-radius:16px; padding:0; text-align:left; }}
QPushButton#choice:hover {{ border-color:{LINE2}; background:{RAISED}; }}
QPushButton#choice:checked {{ background:{WHITE}; border-color:{WHITE}; }}
QPushButton#choice:focus {{ border-color:{WHITE}; }}
#ct {{ font-size:19px; font-weight:700; color:{WHITE}; }}
#cs {{ font-size:15px; color:{MUT}; }}
#ct[on="true"] {{ color:{BG}; }}
#cs[on="true"] {{ color:#3a3a3f; }}
"""

from i18n import UI_LANGS, TABLES
_UI = {"lang": None}
def ui_lang():
    if _UI["lang"] is None: _UI["lang"] = cfg("ui", "en")
    return _UI["lang"]
def tr(s, **kw):
    """The words in your language (English if there's no translation), with {names} filled in."""
    s = TABLES.get(ui_lang(), {}).get(s, s)
    return s.format(**kw) if kw else s
def day_text(d, weekday=False, year=False):
    """A date written the way your language writes it: Tuesday, December 8 / terça-feira, 8 de dezembro."""
    from PySide6.QtCore import QLocale, QDate
    loc = QLocale({"pt": "pt_BR", "es": "es_ES"}.get(ui_lang(), "en_US")); q = QDate(d.year, d.month, d.day)
    if ui_lang() == "en": f = ("dddd, " if weekday else "") + ("MMMM d, yyyy" if year else "MMMM d" if weekday else "MMM d")
    else: f = ("dddd, " if weekday else "") + ("d 'de' MMMM 'de' yyyy" if year else "d 'de' MMMM" if weekday else "d MMM")
    return loc.toString(q, f)
def count(n): return tr("{n} card" if n == 1 else "{n} cards", n=n)

def L(t, name=None, wrap=True):
    l = QLabel(tr(t)); l.setWordWrap(wrap)
    if name in ("body", "ans"): l.setTextInteractionFlags(Qt.TextSelectableByMouse)
    if name: l.setObjectName(name)
    return l

def caps(t, name="section"):
    """A small, quiet label in capitals with a little air between the letters: section names, Question / Answer."""
    l = QLabel(tr(t).upper()); l.setObjectName(name); f = l.font(); f.setLetterSpacing(QFont.AbsoluteSpacing, 1.4); l.setFont(f); return l

def link(t, fn, tip=None):
    b = QPushButton(tr(t)); b.setObjectName("link"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda _=False: fn())
    if tip: b.setToolTip(tr(tip))
    return b

STEPS = [("Say it", "Tell Echo something you learned. Talk, or type."),
         ("Echo writes the card", "A question on the front, the answer on the back."),
         ("Remember it", "Say or type the answer, then flip the card. What you know comes back less often.")]
def how_it_works(row=False):
    """What a flashcard is and how Echo uses it, in three numbered steps."""
    w = QWidget(); lay = QHBoxLayout(w) if row else QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(40 if row else 20)
    for i, (t, sub) in enumerate(STEPS):
        it = QHBoxLayout(); it.setSpacing(16); n = L(str(i + 1), "num", False); n.setFixedWidth(26)
        col = QVBoxLayout(); col.setSpacing(4); col.addWidget(L(t, "ct", False)); col.addWidget(L(sub, "cs"))
        if row: col.addStretch()
        it.addWidget(n, 0, Qt.AlignTop); it.addLayout(col, 1); lay.addLayout(it, 1 if row else 0)
    return w

def scaled(qss, k):
    """The same styles with every font size multiplied by k."""
    return qss if k == 1 else re.sub(r"font-size:(\d+)px", lambda m: f"font-size:{round(int(m[1]) * k)}px", qss)

def repolish(w): w.style().unpolish(w); w.style().polish(w)

def wipe(lay):
    """Empty a layout and delete what was in it."""
    while lay.count():
        i = lay.takeAt(0)
        if i.widget(): i.widget().hide(); i.widget().deleteLater()
        elif i.layout(): wipe(i.layout())

# ---------- widgets ----------
class QA(QWidget):
    def __init__(s, q, a, first=False):
        super().__init__(); v = QVBoxLayout(s); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0); s.q = q
        s.b = QPushButton(); s.b.setObjectName("row"); s.b.setProperty("first", first); s.b.setCursor(Qt.PointingHandCursor)
        s.a = L(a, "body"); s.a.setStyleSheet(f"color:{MUT}; padding:0 2px 14px 26px;"); s.a.hide()
        v.addWidget(s.b); v.addWidget(s.a); s.b.clicked.connect(s.toggle); s.sync()
    def sync(s): s.b.setText(("–    " if s.a.isVisible() else "+    ") + s.q)
    def toggle(s): s.a.setVisible(not s.a.isVisible()); s.sync()

def motion(): return cfg("motion", "1") != "0"

class FlipFx(QWidget):
    """A card turning over: the old face squeezes to an edge, the new one opens out. Drawn from two snapshots, so it's cheap."""
    def __init__(s, host, before, after, ms=300):
        super().__init__(host); s.a, s.b, s.t0, s.ms = before, after, time.monotonic(), ms / 1000
        s.setAttribute(Qt.WA_TransparentForMouseEvents); s.setGeometry(host.rect()); s.show(); s.raise_()
        s.tm = QTimer(s); s.tm.timeout.connect(s.step); s.tm.start(12)
    def step(s):
        if time.monotonic() - s.t0 >= s.ms: s.tm.stop(); s.done(); return
        s.update()
    def done(s):
        h = s.parentWidget(); s.hide(); s.deleteLater(); h.setProperty("flipping", False); repolish(h)
        for c in h.findChildren(QWidget, options=Qt.FindDirectChildrenOnly):
            if c is not s: c.setVisible(True)
    def paintEvent(s, e):
        k = min(1.0, (time.monotonic() - s.t0) / s.ms); k = k * k * (3 - 2 * k)
        pm = s.a if k < .5 else s.b; sx = abs(math.cos(math.pi * k))
        p = QPainter(s); p.setRenderHint(QPainter.SmoothPixmapTransform); w, h = s.width(), s.height()
        p.translate(w / 2, h / 2); p.scale(max(.02, sx), 1 + .04 * (1 - sx)); p.translate(-w / 2, -h / 2)
        p.drawPixmap(QRectF(0, 0, w, h), pm, QRectF(pm.rect()))

def flip_anim(w, swap):
    """Run swap() (which changes the card's face) with a turn-over animation, or just do it when motion is off."""
    if not motion() or not w.isVisible() or w.width() < 10: swap(); return
    before = w.grab(); swap(); w.ensurePolished(); after = w.grab()
    for c in w.findChildren(QWidget, options=Qt.FindDirectChildrenOnly): c.setVisible(False)
    w.setProperty("flipping", True); repolish(w); FlipFx(w, before, after)

class Flip(QFrame):
    def __init__(s, c, on_seen=None):
        super().__init__(); s.setObjectName("flip"); s.c, s.back, s.on_seen = c, False, on_seen; s.setCursor(Qt.PointingHandCursor)
        s.setFocusPolicy(Qt.StrongFocus); s.setMinimumHeight(170)
        v = QVBoxLayout(s); v.setContentsMargins(28, 24, 28, 16); v.setSpacing(12)
        s.k = caps("Question", "kicker"); v.addWidget(s.k)
        s.t = L(c["front"], "q"); v.addWidget(s.t); v.addStretch()
        s.h = L("Answer first, then click or press Space to flip", "mut"); s.h.setAlignment(Qt.AlignCenter); v.addWidget(s.h)
    def flip(s):
        flip_anim(s, s.swap)
        if s.back and s.on_seen: s.on_seen()
    def swap(s):
        s.back = not s.back; s.setProperty("back", s.back); repolish(s)
        s.k.setText(tr("Answer" if s.back else "Question").upper()); s.t.setText(s.c["back"] if s.back else s.c["front"])
        s.t.setObjectName("ans" if s.back else "q"); repolish(s.t)
        s.h.setText(tr("Click or press Space to see the question" if s.back else "Answer first, then click or press Space to flip"))
    def mousePressEvent(s, e): s.flip()
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter): s.flip()
        else: super().keyPressEvent(e)

class Anim:
    """Mixin: a widget whose animation timer only runs while it's on screen."""
    def animate(s, ms):
        s._tm = QTimer(s); s._tm.setInterval(ms); s._tm.timeout.connect(s.tick)
    def showEvent(s, e): s._tm.start(); super().showEvent(e)
    def hideEvent(s, e): s._tm.stop(); super().hideEvent(e)

class Mic(Anim, QWidget):
    """The ghost button. Rings pulse with your voice while recording; it spins while thinking."""
    pressed, released = Signal(), Signal()
    SZ = 180
    def __init__(s):
        super().__init__(); s.setFixedSize(s.SZ, s.SZ); s.on, s.busy, s.t, s.lv = False, False, 0.0, 0.0
        s.setCursor(Qt.PointingHandCursor); s.setToolTip(f"Click to start or stop, or hold to talk  ({MOD}R)"); s.animate(33)
    def resize_to(s, n): s.SZ = n; s.setFixedSize(n, n); s.update()
    def tick(s):
        s.t += .06
        if s.on or s.busy or motion(): s.update()
    def mousePressEvent(s, e):
        if not s.busy and e.button() == Qt.LeftButton: s.pressed.emit()
    def mouseReleaseEvent(s, e):
        if e.button() == Qt.LeftButton: s.released.emit()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); c = QPointF(s.SZ / 2, s.SZ / 2); R = 46 * s.SZ / 180
        if s.on:
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 40)); p.drawEllipse(c, R + 6 + s.lv * 30, R + 6 + s.lv * 30)
            for i in range(3):
                k = (s.t * .5 + i / 3) % 1; p.setPen(QPen(QColor(255, 255, 255, int(120 * (1 - k))), 1.6)); p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, R + k * 36, R + k * 36)
        if s.busy:
            p.setPen(QPen(QColor(WHITE), 2.6, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(c.x() - R - 8, c.y() - R - 8, 2 * R + 16, 2 * R + 16), int(-s.t * 400) % 5760, 90 * 16)
        p.setPen(QPen(QColor(255, 255, 255, 255 if s.on else 70), 1.4)); p.setBrush(QColor(WHITE) if s.on else QColor(255, 255, 255, 14)); p.drawEllipse(c, R, R)
        bob = math.sin(s.t * 1.5) * 2.5
        g = 46 * s.SZ / 180; m = QTransform(); m.translate(c.x() - g / 2, c.y() - g * .58 + bob); m.scale(g, g * 1.1)
        look = (math.sin(s.t * .7) * .6, -.3) if not s.on else (0, 0)
        if s.on:                                                           # listening: a dark ghost on white, mouth moving with your voice
            p.setPen(Qt.NoPen); p.fillPath(m.map(GP), QColor(BG)); p.setBrush(QColor(WHITE)); mascot(p, m, look, min(1.0, s.lv * 2.2), body=False)
        else: mascot(p, m, look)

class Switch(QPushButton):
    """An on/off switch, like the ones in macOS settings."""
    def __init__(s, on=False):
        super().__init__(); s.setCheckable(True); s.setChecked(on); s.setFixedSize(42, 26); s.setCursor(Qt.PointingHandCursor)
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); on = s.isChecked(); p.setPen(Qt.NoPen)
        p.setBrush(QColor(WHITE) if on else QColor(255, 255, 255, 44)); p.drawRoundedRect(QRectF(1, 1, 40, 24), 12, 12)
        p.setBrush(QColor(BG) if on else QColor(WHITE)); p.drawEllipse(QPointF(29 if on else 13, 13), 9, 9)

class Art(Anim, QWidget):
    """A big ghost for the empty screens."""
    def __init__(s, size=150, h=220):
        super().__init__(); s.setMinimumHeight(h); s.t = 0.0; s.sz = size; s.animate(40)
    def tick(s): s.t += .04; s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); w = min(s.sz, s.width() * .5)
        ghost(p, (s.width() - w) / 2, (s.height() - w * 1.1) / 2 + math.sin(s.t * 1.2) * 5, w, QColor(255, 255, 255, 235), QColor(BG), look=.05 * math.sin(s.t * .7))

class Col(QScrollArea):
    """A column that scrolls. Stack its content in `v`."""
    def __init__(s, m=(0, 0, 8, 0)):
        super().__init__(); s.setWidgetResizable(True); s.setFrameShape(QFrame.NoFrame); s.viewport().setAutoFillBackground(False)
        s.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        w = QWidget(); w.setObjectName("page"); s.setWidget(w)
        s.v = QVBoxLayout(w); s.v.setContentsMargins(*m); s.v.setSpacing(8); s.v.setAlignment(Qt.AlignTop)
    def clear(s): wipe(s.v)
    def section(s, t): s.v.addWidget(caps(t))
    def card(s, *ws, pad=(24, 8, 24, 8)):
        f = QFrame(); f.setObjectName("card"); v = QVBoxLayout(f); v.setContentsMargins(*pad); v.setSpacing(8)
        for w in ws: v.addWidget(w)
        s.v.addWidget(f); return f

class Recorder(QObject):
    """The microphone, for any page: start, a live level while you talk, stop, then the words (written on a worker thread)."""
    tick, stopped, heard, failed = Signal(int), Signal(), Signal(str), Signal(str)
    LIMIT = 120                                                            # stops by itself after 2 minutes
    def __init__(s, parent):
        super().__init__(parent); s.buf, s.src, s.io, s.fmt, s.on, s.lv, s.hint = bytearray(), None, None, None, False, 0.0, ""
        s.clock = QElapsedTimer(); s.tm = QTimer(s); s.tm.timeout.connect(s.poll)
    @staticmethod
    def device():
        want = cfg("mic"); devs = QMediaDevices.audioInputs()
        return next((d for d in devs if d.description() == want), QMediaDevices.defaultAudioInput())
    def start(s, hint=""):
        """Start listening. Returns why it couldn't, or "" when it's listening."""
        dev = s.device()
        if dev.isNull(): return "No microphone found. You can type instead."
        f = QAudioFormat(); f.setSampleRate(16000); f.setChannelCount(1); f.setSampleFormat(QAudioFormat.Int16)
        s.fmt = f if dev.isFormatSupported(f) else dev.preferredFormat()
        s.buf = bytearray(); s.src = QAudioSource(dev, s.fmt); s.io = s.src.start()
        if s.io is None: s.src = None; return "Couldn't open the microphone. Check it in Settings."
        s.on, s.lv, s.hint = True, 0.0, hint; s.clock.start(); s.tm.start(80); s.poll(); return ""
    def poll(s):
        if s.io: s.buf.extend(s.io.readAll().data())
        s.lv = s.lv * .6 + level(bytes(s.buf[-12800:]), s.fmt) * .4
        sec = s.clock.elapsed() // 1000; s.tick.emit(sec)
        if sec >= s.LIMIT: s.stop()
    def halt(s):
        s.tm.stop()
        if s.io: s.buf.extend(s.io.readAll().data())
        if s.src: s.src.stop()
        s.io = s.src = None; s.on = False; s.lv = 0.0
    def stop(s):
        """Stop listening and turn what was said into words in the background: heard(text), or failed(why)."""
        if not s.on: return
        s.halt(); s.stopped.emit()
        try: audio = to_16k_mono(bytes(s.buf), s.fmt)
        except Exception as e: s.failed.emit(f"Couldn't read the recording ({e})."); return
        s.job = Job(transcribe, audio, s.hint); s.job.ok.connect(s.heard.emit)
        s.job.fail.connect(lambda e: s.failed.emit("Couldn't understand the audio. Try again or type it.")); s.job.start()
    def cancel(s):
        if s.on: s.halt()

class MiniMic(QPushButton):
    """A small round microphone for saying an answer: red with a stop square while it listens, a spinning ring while Echo checks."""
    def __init__(s):
        super().__init__(); s.setFixedSize(46, 46); s.setCursor(Qt.PointingHandCursor); s.setFocusPolicy(Qt.NoFocus)
        s.live = s.busy = False; s.lv = s.t = 0.0; s.tm = QTimer(s); s.tm.timeout.connect(lambda: (setattr(s, "t", s.t + .033), s.update()))
        s.setToolTip(tr("Say your answer  ·  S"))
    def state(s, live=False, busy=False, lv=0.0):
        s.live, s.busy, s.lv = live, busy, lv; s.tm.start(33) if (live or busy) and not s.tm.isActive() else s.tm.stop() if not (live or busy) else None; s.update()
    def enterEvent(s, e): s.update()
    def leaveEvent(s, e): s.update()
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); c = QPointF(23, 23); hot = s.underMouse()
        if s.live:
            p.setPen(QPen(QColor(255, 90, 80, int(80 + 175 * min(1.0, s.lv * 1.6))), 2)); p.setBrush(Qt.NoBrush); p.drawEllipse(c, 21.5, 21.5)
            p.setPen(Qt.NoPen); p.setBrush(QColor("#ff3b30")); p.drawEllipse(c, 18, 18)
            p.setBrush(QColor(255, 255, 255)); p.drawRoundedRect(QRectF(17, 17, 12, 12), 3, 3); return
        p.setPen(QPen(QColor(255, 255, 255, 70 if hot else 46), 1)); p.setBrush(QColor(255, 255, 255, 34 if hot else 18)); p.drawEllipse(c, 21.5, 21.5)
        if s.busy:
            p.setPen(QPen(QColor(WHITE), 2.2, Qt.SolidLine, Qt.RoundCap)); p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(13, 13, 20, 20), int(-s.t * 5200) % 5760, 100 * 16); return
        p.drawPixmap(QPointF(12, 12), glyph("mic", 22, WHITE))

VERDICT = {"right": ("✓", "You got it"), "close": ("≈", "Almost"), "wrong": ("✗", "Not quite")}

# ---------- pages ----------
class Today(QWidget):
    """Review. The card you're closest to forgetting: answer it (say it, type it, or in your head), flip it, say whether you knew it.
    Say or type the answer and Echo checks it: producing an answer is what makes it stick. Why it's true and the extra
    questions stay hidden until you flip, so you think before you see the answer. `deck`: study just one deck."""
    def __init__(s, win):
        super().__init__(); s.win = win; s.extra = False; s.c = None; s.shown = False; s.deck = None; s.said = None; s.checking = False
        h = QHBoxLayout(s); h.setContentsMargins(32, 8, 32, 8); h.setSpacing(32)
        s.left = QVBoxLayout(); s.left.setSpacing(8); s.left.setContentsMargins(0, 0, 0, 0); s.right = Col()
        h.addLayout(s.left, 5); h.addWidget(s.right, 6); s.qas = []
        sc = lambda k, f: QShortcut(QKeySequence(k), s, f, context=Qt.WidgetWithChildrenShortcut)
        for k in (Qt.Key_Right, Qt.Key_N): sc(k, s.skip)
        sc(Qt.Key_1, lambda: s.grade(False)); sc(Qt.Key_2, lambda: s.grade(True)); sc(Qt.Key_S, s.listen); sc(Qt.Key_Escape, s.hush)
        s.rec = Recorder(s); s.rec.tick.connect(s.on_tick); s.rec.stopped.connect(s.rec_stopped); s.rec.heard.connect(s.heard); s.rec.failed.connect(s.rec_failed)
    def pool(s, cards): return [c for c in cards if group_of(c) == s.deck] if s.deck else cards
    def pick(s, cards, skip):
        """Today's card; in a deck, the next due card of that deck (the one you're closest to forgetting)."""
        if not s.deck: return daily_card(cards, extra=True) if s.extra else daily_card(cards, skip)
        t = today_iso(); pool = s.pool(cards)
        q = (sorted((c for c in pool if c.get("rated") != t), key=lambda c: str(c.get("due", ""))) if s.extra else due_cards(pool))
        if not q: return None
        cur = next((c for c in q if s.c is not None and c["id"] == s.last), None) if hasattr(s, "last") else None
        if cur and skip: k = q.index(cur) + 1; q = q[k:] + q[:k]
        elif cur: return cur
        return q[0]
    def refresh(s, cards, skip=False):
        if s.rec.on: s.rec.cancel(); s.win.rec_ui(); s.win.hold.clear()
        prev = s.c; wipe(s.left); s.right.clear(); s.qas, s.shown, s.said, s.checking = [], False, None, False; d = day_text(datetime.date.today(), True)
        if s.deck and not s.pool(cards): s.deck = None
        if not cards: s.c = None; s.first_time(d); return
        s.c = prev; c = s.pick(cards, skip); s.c = c
        if not c: s.all_done(cards, d); return
        s.last = c["id"]; pool = s.pool(cards); due = len(due_cards(pool)); hr = datetime.datetime.now().hour
        ex = (s.deck, exam_in(s.deck)) if s.deck else next_exam()           # studying one deck: only its own exam
        exam = [tr("{g} exam {w}", g=tr(ex[0]), w=when(ex[1]))] if ex and ex[1] is not None else []
        if s.deck:
            s.left.addWidget(L(tr("Studying {g}", g=tr(s.deck)), "hand", False))
            row = QHBoxLayout(); row.setSpacing(16)
            row.addWidget(L("  ·  ".join([tr("{n} cards left", n=due) if due != 1 else tr("Last card"), *exam[:1]]) if due or exam else tr("Practice"), "over", False))
            row.addWidget(link("All decks  ↩", s.leave_deck)); row.addStretch(); s.left.addLayout(row)
        else:
            s.left.addWidget(L("Good morning" if hr < 12 else "Good afternoon" if hr < 18 else "Good evening", "hand", False))
            s.left.addWidget(L("  ·  ".join([d, tr("{n} cards to review", n=due) if due > 1 else tr("Card of the day").lower(), *exam]), "over"))
        s.left.addWidget(L(c["title"], "h1"))
        s.flipw = Flip(c, s.reveal); s.left.addWidget(s.flipw, 1)
        foot = QHBoxLayout(); foot.setSpacing(8); foot.setContentsMargins(0, 8, 0, 0)
        s.mm = MiniMic(); s.mm.clicked.connect(s.listen)
        s.ans = QLineEdit(); s.ans.setPlaceholderText(tr("Say or type your answer…")); s.ans.setMinimumHeight(46)
        s.chk = QPushButton(tr("Check")); s.chk.setCursor(Qt.PointingHandCursor); s.chk.setFocusPolicy(Qt.NoFocus); s.chk.setEnabled(False)
        s.ans.textChanged.connect(lambda t: s.chk.setEnabled(bool(t.strip()) and not s.checking)); s.ans.returnPressed.connect(s.check); s.chk.clicked.connect(s.check)
        s.nx = link("Skip  →", s.skip, "→ or N"); s.nx.setVisible(due > 1 and not s.extra)
        s.ask = L("Did you know it?", "status", True)
        s.no = QPushButton(tr("Not yet")); s.no.setToolTip(tr("Comes back tomorrow  ·  1"))
        s.yes = QPushButton(tr("I knew it")); s.yes.setObjectName("pri"); s.yes.setToolTip(tr("Comes back later and later  ·  2"))
        for b, k in ((s.no, False), (s.yes, True)): b.setCursor(Qt.PointingHandCursor); b.setFocusPolicy(Qt.NoFocus); b.clicked.connect(lambda _=False, k=k: s.grade(k))
        foot.addWidget(s.mm); foot.addWidget(s.ans, 1); foot.addWidget(s.chk); foot.addWidget(s.nx); foot.addWidget(s.ask, 1)
        for w in (s.no, s.yes): foot.addWidget(w)
        for w in (s.ask, s.no, s.yes): w.hide()
        s.no.setMinimumHeight(s.yes.sizeHint().height()); s.no.setMinimumWidth(120)
        s.left.addLayout(foot); s.think(); QTimer.singleShot(0, s.flipw.setFocus)
    def think(s):
        """Before the flip: a calm reminder to answer first, instead of the answer's explanation."""
        s.right.v.addSpacing(max(40, s.height() // 2 - 120))
        t = L("Think first", "h2", False); t.setAlignment(Qt.AlignCenter); s.right.v.addWidget(t)
        m = L("Say your answer out loud or type it, and Echo checks it. Saying it helps it stick.", "mut"); m.setAlignment(Qt.AlignCenter); s.right.v.addWidget(m)
    def reveal(s, again=False):
        """After the flip: how your answer went, a mix-up to watch for, why it's true, questions to go deeper, and did you know it?"""
        if (s.shown and not again) or not s.c: return
        s.shown = True; s.right.clear(); c = s.c
        if s.said:
            mark, word = VERDICT[s.said["verdict"]]; said = s.said.get("said") or tr("(nothing)")
            fb = s.said.get("feedback") or ""
            s.right.section("Your answer"); s.right.card(L(f"“{said}”", "body"), *([L(f"{mark}  {fb}", "status")] if fb else []), pad=(24, 16, 24, 16))
        if c.get("fix"): s.right.section("Heads up"); s.right.card(L(c["fix"], "body"), pad=(24, 16, 24, 16))
        if c.get("reasoning"):
            s.right.section("Your notes" if c.get("simple") else "Why it's true"); s.right.card(L(c["reasoning"], "body"), pad=(24, 16, 24, 16))
        if c.get("questions"):
            s.right.section("Go deeper"); s.qas = [QA(x["q"], x["a"], i == 0) for i, x in enumerate(c["questions"])]; s.right.card(*s.qas, pad=(24, 0, 24, 0))
        elif c.get("q_pending"): s.right.section("Go deeper"); s.right.card(L("Writing a few questions to go deeper…", "mut"), pad=(24, 16, 24, 16))
        if again: return
        if s.rec.on: s.rec.cancel(); s.win.rec_ui(); s.win.hold.clear()
        for w in (s.nx, s.mm, s.ans, s.chk): w.hide()
        v = s.said["verdict"] if s.said else None
        s.ask.setText(f"{VERDICT[v][0]}  {tr(VERDICT[v][1])}" if v else tr("Did you know it?"))
        s.no.setObjectName("pri" if v in ("wrong", "close") else ""); s.yes.setObjectName("" if v in ("wrong", "close") else "pri")
        for w in (s.ask, s.no, s.yes): repolish(w); w.show()
    # --- say or type the answer
    def listen(s):
        """S or the mic: start listening for your answer, or stop and check it."""
        if not s.c or s.shown or s.checking: return
        if s.rec.on: s.rec.stop(); return
        err = s.rec.start(vocab([], f"{s.c['title']}, {s.c.get('topic', '')}"))
        if err: s.ans.setPlaceholderText(tr(err)); return
        s.mm.state(live=True); s.ans.clear(); s.win.hold.set()
    def hush(s):
        if s.rec.on: s.rec.cancel(); s.mm.state(); s.win.rec_ui(); s.win.hold.clear(); s.ans.setPlaceholderText(tr("Say or type your answer…"))
    def on_tick(s, sec):
        s.mm.state(live=True, lv=s.rec.lv); s.ans.setPlaceholderText(f"{tr('Listening…')}  {sec // 60}:{sec % 60:02d}   ·   {tr('S or click to stop')}")
        s.win.rec_ui(True, sec, lv=s.rec.lv)
    def rec_stopped(s): s.mm.state(busy=True); s.ans.setPlaceholderText(tr("Writing down what you said…")); s.win.rec_ui(busy=True)
    def rec_failed(s, msg): s.mm.state(); s.win.rec_ui(); s.win.hold.clear(); s.ans.setPlaceholderText(tr(msg))
    def heard(s, t):
        s.win.rec_ui()
        if not s.c or s.shown: s.mm.state(); s.win.hold.clear(); return
        if not t: s.mm.state(); s.win.hold.clear(); s.ans.setPlaceholderText(tr("I didn't hear anything. Try again, a bit closer to the mic.")); return
        s.ans.setText(t); s.check()
    def check(s):
        said = s.ans.text().strip()
        if not said or not s.c or s.shown or s.checking: return
        s.checking = True; s.mm.state(busy=True); s.ans.setReadOnly(True); s.chk.setEnabled(False); s.chk.setText(tr("Checking…")); s.win.hold.set()
        cid = s.c["id"]; s._g = Job(grade, dict(s.c), said)
        s._g.ok.connect(lambda r: s.graded(cid, r)); s._g.fail.connect(lambda e: s.graded(cid, {"verdict": "close", "feedback": "", "said": said})); s._g.start()
    def graded(s, cid, r):
        s.win.hold.clear(); s.checking = False
        if not s.c or s.c["id"] != cid or s.shown: return
        s.said = r; s.mm.state(); s.flipw.flip() if not s.flipw.back else s.reveal()
    def grade(s, knew):
        if s.c and s.shown: s.extra = False; s.win.rate(s.c["id"], knew)
    def skip(s):
        if s.c and not s.extra and len(due_cards(s.pool(s.win.cards))) > 1: s.refresh(s.win.cards, True)
    def more(s): s.extra = True; s.refresh(s.win.cards)
    def leave_deck(s): s.deck = None; s.extra = False; s.refresh(s.win.cards)
    def all_done(s, cards, d):
        """Nothing due: say so, say when the next card comes back, and offer one more for practice."""
        pool = s.pool(cards); nxt = min(pool, key=lambda c: str(c.get("due", ""))); n = back_in(nxt) or 0
        if s.deck:
            s.left.addWidget(L(tr("Studying {g}", g=tr(s.deck)), "hand", False)); s.left.addWidget(L(d, "over"))
            s.left.addWidget(L(tr("You've seen every card in {g} that's due.", g=tr(s.deck)), "h1"))
        else:
            s.left.addWidget(L("All done", "hand", False)); s.left.addWidget(L(d, "over"))
            s.left.addWidget(L("You've seen every card that's due.", "h1"))
        s.left.addWidget(L(tr("Each card you know comes back later, so it sticks. Next up: {t}, {w}.", t=nxt["title"], w=when(n)), "body"))
        row = QHBoxLayout(); row.setSpacing(16); row.setContentsMargins(0, 8, 0, 0)
        b = QPushButton(tr("Make a new card")); b.setObjectName("pri"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda: s.win.go(1))
        row.addWidget(b); row.addWidget(link("Practice one more", s.more))
        if s.deck: row.addWidget(link("All decks  ↩", s.leave_deck))
        row.addStretch(); s.left.addLayout(row); s.left.addStretch()
    def first_time(s, d):
        """No cards yet: what Echo is, in three steps, and the way to start."""
        s.left.addWidget(L(d, "over")); s.left.addWidget(L("Welcome to Echo", "h1"))
        s.left.addWidget(L("Say something you want to remember. Echo turns it into a flashcard, and brings it back just before you'd forget it.", "body"))
        b = QPushButton(tr("Make my first card")); b.setObjectName("pri"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda: s.win.go(1))
        s.left.addSpacing(8); s.left.addWidget(b, 0, Qt.AlignLeft); s.left.addStretch()
        s.right.section("How it works"); s.right.card(how_it_works(), pad=(24, 24, 24, 24))

def when(n):
    return tr("today") if n <= 0 else tr("tomorrow") if n == 1 else tr("in {n} days", n=n)

def back_text(c):
    """When a card comes back, for its tile: New, Today, Back tomorrow, Back in 4 days."""
    n = back_in(c)
    return tr("New") if n is None else tr("Today") if n == 0 else tr("Back tomorrow") if n == 1 else tr("Back in {n} days", n=n)

class Tile(QFrame):
    """One flashcard in the grid. Click to flip it, double-click or ↗ to open it, right-click for more."""
    SIZES = [(240, 184), (288, 224), (352, 264), (432, 320)]             # pinch or Ctrl +/- in My cards
    W, H = SIZES[1]; ui = 1.0
    @classmethod
    def zoom(cls, k):
        cls.W, cls.H = (int(x * cls.ui) for x in cls.SIZES[k])
    def __init__(s, c, lib, new=False):
        super().__init__(); s.setObjectName("tile"); s.c, s.lib, s.back = c, lib, False; s.setProperty("new", new)
        s.setCursor(Qt.PointingHandCursor); s.setFocusPolicy(Qt.StrongFocus); s.setMinimumSize(s.W - 30, s.H); s.setMaximumHeight(s.H)
        s.setToolTip(tr("Click to flip  ·  double-click to open  ·  right-click to move or delete"))
        v = QVBoxLayout(s); v.setContentsMargins(24, 16, 16, 16); v.setSpacing(8)
        top = QHBoxLayout(); top.setSpacing(8); s.k = L(c["title"], "pill", False); s.k.setMaximumWidth(s.W - 80)
        op = QPushButton(tr("↗")); op.setObjectName("open"); op.setCursor(Qt.PointingHandCursor); op.setFixedSize(28, 24)
        op.setToolTip(tr("Open the whole card")); op.clicked.connect(lambda: lib.open(c["id"]))
        top.addWidget(s.k); top.addStretch(); top.addWidget(op); v.addLayout(top)
        s.t = L(c["front"], "tq"); s.t.setAlignment(Qt.AlignLeft | Qt.AlignTop); v.addWidget(s.t, 1)
        s.h = L(back_text(c), "is", False); v.addWidget(s.h)                  # when it comes back to Today: the memory, at a glance
    def flip(s):
        flip_anim(s, s.swap)
        if s.back: s.lib.win.seen(s.c["id"])
    def swap(s):
        s.back = not s.back; s.setProperty("back", s.back); repolish(s)
        s.t.setText(s.c["back"] if s.back else s.c["front"]); s.t.setObjectName("ta" if s.back else "tq"); repolish(s.t)
    def mousePressEvent(s, e):
        if e.button() == Qt.LeftButton: s.flip()
    def mouseDoubleClickEvent(s, e):
        if e.button() == Qt.LeftButton: s.lib.open(s.c["id"])
    def contextMenuEvent(s, e): s.lib.menu(s.c, e.globalPos())
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Space,): s.flip()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter): s.lib.open(s.c["id"])
        elif e.key() in (Qt.Key_Delete, Qt.Key_Backspace): s.lib.win.delete(s.c["id"])
        elif e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down): s.lib.step(s, e.key())
        else: super().keyPressEvent(e)

def deal(widgets, dy=36, step=45, ms=320, origin=None):
    """Cards land one after another: each rises into place a moment after the one before.
    origin (a point on screen): they're dealt from there instead, like cards thrown out of the deck you opened."""
    if not motion() or not widgets: return
    def go():
        from shiboken6 import isValid
        live = [w for w in widgets if isValid(w) and w.parentWidget() is not None]   # the view may have been rebuilt meanwhile
        if not live: return
        grids = {w.parentWidget() for w in live}
        for g in grids:                                                    # final places first: the grid may still be re-flowing
            if hasattr(g, "flow"): g.flow()
            g.layout().activate()
        for i, w in enumerate(live):
            end = w.pos()
            start = (w.parentWidget().mapFromGlobal(origin) - QPoint(w.width() // 2, w.height() // 2)) if origin is not None else end + QPoint(0, dy)
            w.move(start); seq = QSequentialAnimationGroup(w); seq.addPause(i * (28 if origin is not None else step)); a = QPropertyAnimation(w, b"pos")
            a.setDuration(ms + (110 if origin is not None else 0)); a.setEasingCurve(QEasingCurve.OutCubic if origin is not None else QEasingCurve.OutBack)
            a.setStartValue(start); a.setEndValue(end)
            seq.addAnimation(a)
            if i == len(live) - 1:                                       # afterwards, let the layout own the places again
                seq.finished.connect(lambda: [g.layout().invalidate() or g.layout().activate() for g in grids if g])
            seq.start(QSequentialAnimationGroup.DeleteWhenStopped)
    QTimer.singleShot(40, go)

class DeckCard(QWidget):
    """A deck as a playing card, after the card games people love (Balatro, Pokémon TCG Pocket): corner marks with how many cards
    it holds and its own ghost in the middle; a real stack under it, thicker for bigger decks; a badge with what's due today
    and a bar for how well you know it. Point at it and it lifts and tilts toward you, catching the light. A deck you've
    mastered gets a silver foil edge. 'All cards' is the back of the deck. Click to deal its cards; right-click for more."""
    PAD = 20
    @staticmethod
    def size():
        w = int(Tile.W * .74); return w, int(w * 1.4)
    def __init__(s, name, n, lib, back=False, due=0, known=0.0, exam=None):
        super().__init__(); s.name, s.n, s.lib, s.back, s.due, s.known, s.exam = name, n, lib, back, due, known, exam
        s.lift = 0.0; s.cache = None; s.flying = False; s.tx = s.ty = s.gx = s.gy = 0.0
        s.t0 = random.uniform(0, 10); s.blink = 0.0; s.setMouseTracking(True)
        s.tm = QTimer(s); s.tm.timeout.connect(s.tick); s.tm.start(33)
        w, h = s.size(); s.setFixedSize(w + 2 * s.PAD, h + 2 * s.PAD); s.setCursor(Qt.PointingHandCursor); s.setFocusPolicy(Qt.StrongFocus)
        tip = [tr("All cards") if back else tr(name), count(n), tr("{n} due today", n=due) if due else tr("Nothing due today"),
               tr("{p}% learned", p=int(round(known * 100)))] + ([tr("Exam {w}", w=when(exam))] if exam is not None else [])
        s.setToolTip("  ·  ".join(tip))
        s.a = QVariantAnimation(s); s.a.setDuration(170); s.a.setEasingCurve(QEasingCurve.OutCubic); s.a.valueChanged.connect(lambda v: (setattr(s, "lift", v), s.update()))
        rnd = random.Random(name)                                          # each category's ghost has its own pose, always the same one
        s.pose = (rnd.choice((-1, 1)) * rnd.uniform(6, 16), rnd.uniform(-1, 1), rnd.uniform(-.8, .6), rnd.choice((0, 0, .4, .9)))
    def mastered(s): return s.known >= .8 and s.n >= 3
    def tick(s):
        moving = abs(s.gx - s.tx) + abs(s.gy - s.ty) > .002
        if moving: s.tx += (s.gx - s.tx) * .22; s.ty += (s.gy - s.ty) * .22
        if not motion() or not s.isVisible() or (not s.window().isActiveWindow() and s.lift == 0 and not moving): return
        if s.blink <= 0 and random.random() < .006: s.blink = 1.0         # now and then, a blink
        s.blink = max(0.0, s.blink - .2); s.update()
    def ghost_box(s):
        """Where the ghost sits on the card, in widget coordinates (for the fly-out)."""
        w, h = s.size(); gw = w * .5; return QRectF(s.PAD + w / 2 - gw / 2, s.PAD + h * .43 - gw * .55 - 8 * s.lift, gw, gw * 1.1)
    def hover(s, on):
        s.a.stop(); s.a.setStartValue(s.lift); s.a.setEndValue(1.0 if on else 0.0); s.a.start()
        if not on: s.gx = s.gy = 0.0
    def enterEvent(s, e): s.hover(True)
    def leaveEvent(s, e): s.hover(False)
    def mouseMoveEvent(s, e):
        if not motion(): return
        w, h = s.size(); pt = e.position()
        s.gx = max(-1.0, min(1.0, (pt.x() - s.width() / 2) / (w / 2))); s.gy = max(-1.0, min(1.0, (pt.y() - s.height() / 2) / (h / 2)))
    def focusInEvent(s, e): s.hover(True); super().focusInEvent(e)
    def focusOutEvent(s, e): s.hover(False); super().focusOutEvent(e)
    def mouseReleaseEvent(s, e):
        if e.button() == Qt.LeftButton and s.rect().contains(e.position().toPoint()): s.lib.fly_open(s)
    def contextMenuEvent(s, e): s.lib.deck_menu(s, e.globalPos())
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space): s.lib.fly_open(s)
        elif e.key() in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down): s.lib.step(s, e.key())
        else: super().keyPressEvent(e)
    def colours(s): return (QColor("#f6f5f1"), QColor("#121214")) if s.back else (QColor("#121214"), QColor("#f6f5f1"))   # ink, paper-ish
    def face(s):
        """The card itself, drawn once per size and contents at full screen resolution."""
        w, h = s.size(); dpr = s.devicePixelRatioF(); key = (w, h, dpr, s.n, s.due, round(s.known, 2), s.exam, ui_lang())
        if s.cache and s.cache[0] == key: return s.cache[1]
        pm = QPixmap(int(w * dpr), int(h * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); r = w * .07
        shape = QPainterPath(); shape.addRoundedRect(QRectF(.5, .5, w - 1, h - 1), r, r)
        ink, paper = QColor("#121214"), QColor("#f6f5f1")
        if s.back:                                                          # the back of the deck: dark, a frame, a white ghost
            g = QLinearGradient(0, 0, w, h); g.setColorAt(0, QColor("#2a2a2f")); g.setColorAt(1, QColor("#0b0b0d")); p.fillPath(shape, g)
            p.setPen(QPen(QColor(255, 255, 255, 70), 1.2)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(w * .06, w * .06, w * .88, h - w * .12), r * .6, r * .6)
            p.setPen(QPen(QColor(255, 255, 255, 16), 1)); p.save(); p.setClipPath(shape)
            for i in range(-12, 24): x = i * w * .09; p.drawLine(QPointF(x, 0), QPointF(x + h * .6, h)); p.drawLine(QPointF(x + h * .6, 0), QPointF(x, h))
            p.restore(); fg = paper
        else:
            g = QLinearGradient(0, 0, 0, h); g.setColorAt(0, QColor("#ffffff")); g.setColorAt(1, paper); p.fillPath(shape, g)
            p.setPen(QPen(QColor(0, 0, 0, 40), 1)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(w * .06, w * .06, w * .88, h - w * .12), r * .6, r * .6)
            fg = ink
        soft_fg = lambda a: QColor(fg.red(), fg.green(), fg.blue(), a)
        # corner marks: the count, and a tiny ghost under it; the same upside down in the other corner
        for flip in (False, True):
            p.save()
            if flip: p.translate(w, h); p.rotate(180)
            f = QFont("Instrument Serif"); f.setPixelSize(int(w * .17)); p.setFont(f); p.setPen(fg)
            p.drawText(QRectF(w * .03, w * .02, w * .2, w * .2), Qt.AlignCenter, str(s.n))
            m = QTransform(); m.translate(w * .075, w * .215); m.scale(w * .1, w * .11)
            p.setPen(Qt.NoPen); p.fillPath(m.map(GP), fg); p.restore()
        if s.due:                                                           # what's due today, as a badge in the free corner
            f = QFont("Inter"); f.setPixelSize(max(10, int(w * .058))); f.setWeight(QFont.Bold); p.setFont(f)
            txt = tr("{n} due", n=s.due); bw = QFontMetrics(f).horizontalAdvance(txt) + w * .09; bh = w * .105
            br = QRectF(w * .93 - bw, w * .085, bw, bh); p.setPen(Qt.NoPen); p.setBrush(fg); p.drawRoundedRect(br, bh / 2, bh / 2)
            p.setPen(paper if not s.back else ink); p.drawText(br, Qt.AlignCenter, txt)
        if s.exam is not None:                                              # an exam coming up, under the badge
            f = QFont("Inter"); f.setPixelSize(max(10, int(w * .052))); f.setWeight(QFont.DemiBold); p.setFont(f); p.setPen(soft_fg(190))
            p.drawText(QRectF(w * .3, w * (.21 if s.due else .1), w * .63, w * .08), Qt.AlignRight | Qt.AlignVCenter, tr("Exam {w}", w=when(s.exam)))
        f = QFont("Inter"); f.setPixelSize(max(11, int(w * .085))); f.setWeight(QFont.Bold); p.setFont(f); p.setPen(fg)
        p.drawText(QRectF(w * .1, h * .68, w * .8, h * .1), Qt.AlignCenter, QFontMetrics(f).elidedText(tr("All cards") if s.back else tr(s.name), Qt.ElideRight, int(w * .8)))
        f.setPixelSize(max(10, int(w * .062))); f.setWeight(QFont.Normal); p.setFont(f); p.setPen(soft_fg(150))
        p.drawText(QRectF(w * .1, h * .77, w * .8, h * .065), Qt.AlignCenter, count(s.n))
        # how well you know it: a thin bar, full when every card comes back 64 days apart
        bw, bh, bx, by = w * .44, max(3.0, w * .02), w * .28, h * .855
        p.setPen(Qt.NoPen); p.setBrush(soft_fg(36)); p.drawRoundedRect(QRectF(bx, by, bw, bh), bh / 2, bh / 2)
        if s.known > 0: p.setBrush(soft_fg(210)); p.drawRoundedRect(QRectF(bx, by, max(bh, bw * s.known), bh), bh / 2, bh / 2)
        p.end(); s.cache = (key, pm); return pm
    def paintEvent(s, e):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        w, h = s.size(); k = s.lift; P = s.PAD
        p.translate(P + w / 2, P + h / 2 - 8 * k); p.rotate((-1.6 if s.name[:1] < "m" else 1.6) * k); p.scale(1 + .03 * k, 1 + .03 * k)
        if s.tx or s.ty:                                                    # tilt toward the pointer, with perspective
            t = QTransform(); t.rotate(-s.ty * 9, Qt.XAxis, 900); t.rotate(s.tx * 9, Qt.YAxis, 900); p.setTransform(t, True)
        p.translate(-w / 2, -h / 2)
        for i in range(4):                                                   # soft shadow, deeper when lifted
            sp = 2 + i * (2 + 3 * k); p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, int(26 - 4 * i)))
            p.drawRoundedRect(QRectF(-sp / 2 - 3 * s.tx * k, 4 + sp / 2 + 6 * k - 3 * s.ty * k, w + sp, h + sp / 2), w * .08, w * .08)
        ink, _ = s.colours(); depth = 0 if s.n < 2 else 1 if s.n < 4 else 2 if s.n < 10 else 3
        for i in range(depth, 0, -1):                                        # the rest of the deck under the top card
            o = i * 2.6; edge = QColor("#1b1b1f") if s.back else QColor(236 - 9 * i, 234 - 9 * i, 228 - 9 * i)
            p.setPen(QPen(QColor(255, 255, 255, 34) if s.back else QColor(0, 0, 0, 46), 1)); p.setBrush(edge)
            p.drawRoundedRect(QRectF(o, o, w, h), w * .07, w * .07)
        p.drawPixmap(0, 0, s.face())
        if not s.flying: s.draw_ghost(p, w, h)
        shape = QPainterPath(); shape.addRoundedRect(QRectF(.5, .5, w - 1, h - 1), w * .07, w * .07)
        if s.mastered(): s.foil(p, w, h)
        if k > .01:                                                         # the light the card catches as it tilts
            p.save(); p.setClipPath(shape); c = QPointF(w * (.5 + .55 * s.tx), h * (.5 + .55 * s.ty))
            g = QRadialGradient(c, w * 1.1)
            if s.back: g.setColorAt(0, QColor(255, 255, 255, int(46 * k))); g.setColorAt(1, QColor(255, 255, 255, 0))
            else: g.setColorAt(0, QColor(255, 255, 255, 0)); g.setColorAt(.55, QColor(0, 0, 0, 0)); g.setColorAt(1, QColor(0, 0, 0, int(34 * k)))
            p.fillRect(QRectF(0, 0, w, h), g); p.restore()
        if s.hasFocus():
            p.setPen(QPen(QColor(WHITE), 2.5)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(QRectF(-4, -4, w + 8, h + 8), w * .09, w * .09)
    def foil(s, p, w, h):
        """A mastered deck: the inner frame turns to silver foil, with a glint that runs along it as the card tilts."""
        r = w * .07; fr = QRectF(w * .06, w * .06, w * .88, h - w * .12); ph = .5 + .45 * s.tx + .25 * s.ty
        g = QLinearGradient(0, 0, w, h)
        for at, c in ((0, "#7c7c84"), (max(0, ph - .2), "#d4d4db"), (min(1, max(.01, ph)), "#ffffff"), (min(1, ph + .2), "#5f5f67"), (1, "#b4b4bc")):
            g.setColorAt(at, QColor(c))
        p.setPen(QPen(QBrush(g), 3.2)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(fr, r * .6, r * .6)
        st = QPainterPath(); cx, cy, a_ = w / 2, h * .925, w * .035                # a small four-point star under the bar
        st.moveTo(cx, cy - a_); st.quadTo(cx, cy, cx + a_, cy); st.quadTo(cx, cy, cx, cy + a_); st.quadTo(cx, cy, cx - a_, cy); st.quadTo(cx, cy, cx, cy - a_)
        p.fillPath(st, QBrush(g))

def _deck_ghost(s, p, w, h):
    """The card's ghost, alive: it bobs, its eyes follow your pointer, it blinks, and says boo when you point at its card."""
    gw = w * .5; tilt, lx, ly, boo = s.pose; e = time.monotonic() + s.t0
    bob = math.sin(e * 1.6) * gw * .025 if motion() else 0
    c = s.mapFromGlobal(QCursor.pos()); d = QPointF(c) - QPointF(s.PAD + w / 2, s.PAD + h * .4); n = max(1.0, QLineF(QPointF(), d).length())
    look = (d.x() / n * min(1, n / 160), d.y() / n * min(1, n / 160)) if s.lift > .05 or s.hasFocus() else (lx, ly)
    m = QTransform(); m.translate(w / 2, h * .43 + bob); m.rotate(tilt * (1 - .6 * s.lift)); m.translate(-gw / 2, -gw * .55); m.scale(gw, gw * 1.1)
    m2 = QTransform(m); m2.translate(0, .36 * (1 - (1 - s.blink * .85))); m2.scale(1, 1 - s.blink * .85)   # squash the eyes shut for a blink
    say = max(boo, .9 * s.lift)
    if s.back: mascot(p, m, look, say)
    else:
        dark = QLinearGradient(m.map(QPointF(.2, 0)), m.map(QPointF(.8, 1))); dark.setColorAt(0, QColor("#3a3a40")); dark.setColorAt(1, QColor("#121214"))
        p.fillPath(m.map(GP), dark); p.setBrush(QColor("#f6f5f1")); mascot(p, m if s.blink == 0 else m2, look, say, body=False)
DeckCard.draw_ghost = _deck_ghost

class GhostZoom(QWidget):
    """Opening a deck: its ghost leaves the card and flies toward you, growing until it fills the view,
    the room dims, the cards change underneath, and it passes by. Drawn on top of everything, ~0.75 s."""
    MS = .78
    def __init__(s, win, box, white, pose, mid):
        super().__init__(win.fr); s.box, s.white, s.pose, s.mid, s.t0, s.done_mid = box, white, pose, mid, time.monotonic(), False
        s.setAttribute(Qt.WA_TransparentForMouseEvents); s.setGeometry(win.fr.rect()); s.show(); s.raise_()
        s.tm = QTimer(s); s.tm.timeout.connect(s.step); s.tm.start(12)
    def step(s):
        k = (time.monotonic() - s.t0) / s.MS
        if k >= .42 and not s.done_mid: s.done_mid = True; s.mid(); s.raise_()
        if k >= 1: s.tm.stop(); s.hide(); s.deleteLater(); return
        s.update()
    def at(s, k):
        """Where the ghost is at moment k: it speeds up as it comes closer (ease in), turning to face you."""
        W, H = s.width(), s.height(); e = k * k * k; c0 = s.box.center(); c1 = QPointF(W / 2, H * .55)
        c = c0 + (c1 - c0) * min(1.0, k * 1.6); size = s.box.width() * (1 + 16 * e)
        t = QTransform(); t.translate(c.x(), c.y()); t.rotate(s.pose[0] * (1 - min(1, k * 2))); t.translate(-size / 2, -size * .55); t.scale(size, size * 1.1)
        return t
    def paintEvent(s, ev):
        k = min(1.0, (time.monotonic() - s.t0) / s.MS); p = QPainter(s); p.setRenderHint(QPainter.Antialiasing)
        veil = math.sin(math.pi * min(1, k * 1.15)); p.fillRect(s.rect(), QColor(*PANEL, int(215 * veil)))
        fade = 1 - ease((k - .55) / .45)
        for back, a in ((.09, .18), (.045, .35), (0, 1)):                  # a short trail behind it: motion blur
            kk = max(0.0, k - back); p.setOpacity(a * fade)
            mascot(p, s.at(kk), (0, 0), min(1.0, kk * 2.2))
        p.setOpacity(fade * .5 * veil); glow = QRadialGradient(s.at(k).map(QPointF(.5, .45)), s.width() * .6)
        glow.setColorAt(0, QColor(255, 255, 255, 40)); glow.setColorAt(1, QColor(255, 255, 255, 0)); p.fillRect(s.rect(), glow)

class Grid(QWidget):
    """Lays its tiles out in as many columns as fit, and re-flows when the window is resized."""
    def __init__(s, tiles=(), item=None, gap=16, stretch=True):
        super().__init__(); s.g = QGridLayout(s); s.g.setContentsMargins(0, 0, 0, 0); s.g.setSpacing(gap); s.tiles, s.cols = list(tiles), 0
        s.item, s.gap, s.stretch = item, gap, stretch
        if not stretch: s.g.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); s.flow()
    def flow(s):
        iw, ih = s.item or (Tile.W, Tile.H)
        cols = max(1, (s.width() + s.gap) // (iw + s.gap)) if s.width() > 50 else 3
        if cols == s.cols and s.g.count() == len(s.tiles): return
        s.cols = cols
        while s.g.count(): s.g.takeAt(0)
        for i, t in enumerate(s.tiles): s.g.addWidget(t, i // cols, i % cols)
        for c in range(12): s.g.setColumnStretch(c, 1 if c < cols and s.stretch else 0)
        rows = (len(s.tiles) + cols - 1) // cols; s.setFixedHeight(max(0, rows * ih + (rows - 1) * s.gap))
    def resizeEvent(s, e): s.flow(); super().resizeEvent(e)

class Library(QWidget):
    """All your cards as flashcards, grouped by topic or by your own categories. Open one to see everything on it."""
    EVERY = "*"                                                            # the 'All cards' deck
    def __init__(s, win):
        super().__init__(); s.win = win; s.sel = None; s.fresh = set(); s.blobs = {}; s.cat = None
        v = QVBoxLayout(s); v.setContentsMargins(32, 8, 32, 24); v.setSpacing(8)
        bar = QHBoxLayout(); bar.setSpacing(16); s.count = L("", "h2", False); bar.addWidget(s.count)
        s.hint = L("Click to flip  ·  right-click for more", "mut", False); s.setFocusPolicy(Qt.StrongFocus); bar.addWidget(s.hint, 0, Qt.AlignBottom); bar.addStretch()
        s.search = QLineEdit(); s.search.setPlaceholderText(tr("Search your cards   /")); s.search.setClearButtonEnabled(True); s.search.setMinimumWidth(220); s.search.setMaximumWidth(340)
        s.deb = QTimer(s); s.deb.setSingleShot(True); s.deb.setInterval(150)       # wait for a pause in typing
        s.deb.timeout.connect(lambda: s.refresh(s.win.cards)); s.search.textChanged.connect(lambda _: s.deb.start())
        s.back = QPushButton(tr("←  All cards")); s.back.setObjectName("link"); s.back.setCursor(Qt.PointingHandCursor); s.back.clicked.connect(s.close_card)
        s.sort = QComboBox(); s.sort.setMinimumWidth(200)
        for n_, k_ in (("Newest first", "new"), ("Oldest first", "old"), ("A to Z", "az"), ("Least reviewed", "seen")): s.sort.addItem(tr(n_), k_)
        s.sort.setCurrentIndex(max(0, s.sort.findData(cfg("sort", "new")))); s.sort.setToolTip(tr("Sort"))
        s.sort.currentIndexChanged.connect(lambda _: (S.setValue("sort", s.sort.currentData()), s.refresh(s.win.cards)))
        s.fold = QPushButton(); s.fold.setObjectName("link"); s.fold.setCursor(Qt.PointingHandCursor); s.fold.clicked.connect(s.fold_all)
        s.up = QPushButton(tr("←  Decks")); s.up.setObjectName("link"); s.up.setCursor(Qt.PointingHandCursor); s.up.clicked.connect(s.decks); s.up.setToolTip(tr("Esc"))
        s.study = QPushButton(); s.study.setObjectName("study"); s.study.setCursor(Qt.PointingHandCursor); s.study.clicked.connect(s.study_here)
        s.examb = QPushButton(); s.examb.setObjectName("link"); s.examb.setCursor(Qt.PointingHandCursor); s.examb.clicked.connect(lambda: s.pick_exam(s.cat))
        s.back.setToolTip(tr("Esc")); bar.insertWidget(0, s.up); bar.addWidget(s.back); bar.addWidget(s.examb); bar.addWidget(s.study); bar.addWidget(s.fold); bar.addWidget(s.sort); bar.addWidget(s.search); v.addLayout(bar)
        s.origin = None
        try: s.folded = set(json.loads(cfg("folded", "[]")))
        except Exception: s.folded = set()
        s.chipbox = QScrollArea(); s.chipbox.setFrameShape(QFrame.NoFrame); s.chipbox.setWidgetResizable(True); s.chipbox.setFixedHeight(48)
        s.chipbox.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff); s.chipbox.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        s.chipbox.viewport().setAutoFillBackground(False); cw = QWidget(); cw.setObjectName("page"); s.chips = QHBoxLayout(cw)
        s.chips.setContentsMargins(0, 0, 0, 0); s.chips.setSpacing(8); s.chipbox.setWidget(cw); v.addWidget(s.chipbox)
        s.pages = QStackedWidget(); s.gridcol = Col(); s.gridcol.v.setSpacing(16); s.detail = Col()
        s.pages.addWidget(s.gridcol); s.pages.addWidget(s.detail); v.addWidget(s.pages, 1)
        QShortcut(QKeySequence(Qt.Key_Escape), s, lambda: s.close_card() if s.sel else s.search.clear() if s.search.text() else s.decks())
    def blob(s, c):
        if c["id"] not in s.blobs: s.blobs[c["id"]] = json.dumps(c, ensure_ascii=False).lower()
        return s.blobs[c["id"]]
    def chip(s, name, n):
        b = QPushButton(f"{tr('All') if name == s.EVERY else tr(name)}  {n}"); b.setObjectName("chip"); b.setCheckable(True); b.setChecked(name == s.cat); b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda _=False: s.pick_cat(name)); s.chips.addWidget(b)
    def pick_cat(s, name): s.cat = name; s.refresh(s.win.cards)
    def refresh(s, cards, open_id=None, fresh=()):
        """Three views: the deck (one playing card per category), one category's flashcards, or all of them."""
        if fresh:
            s.fresh = set(fresh); gs_new = {group_of(c) for c in cards if c["id"] in s.fresh}
            s.cat = gs_new.pop() if len(gs_new) == 1 else s.EVERY             # open where the new cards went
        if open_id: s.sel = open_id
        if s.sel not in {c["id"] for c in cards}: s.sel = None
        gs = groups(cards); names = [g for g, _ in gs]
        if s.cat not in (None, s.EVERY) and s.cat not in names: s.cat = None
        q = s.search.text().strip().lower(); deck = s.cat is None and not q and bool(cards); inside = s.cat is not None and not s.sel
        n = len(cards)
        s.count.setText(tr("My cards") if deck or not cards else count(n) if q else tr("All cards") if s.cat == s.EVERY else tr(s.cat))
        s.count.setObjectName("h2" if deck or not cards else "h2plain"); repolish(s.count)
        s.hint.setText(tr("Pick a deck to see its cards") if deck else tr("Click to flip  ·  right-click for more"))
        s.search.setVisible(bool(cards) and not s.sel); s.back.setVisible(bool(s.sel)); s.hint.setVisible(bool(cards) and not s.sel and (deck or s.width() > 1500))
        s.up.setVisible(inside); s.chipbox.setVisible(inside and bool(cards)); s.sort.setVisible(bool(cards) and not s.sel and not deck)
        info = deck_info(cards); pool = cards if s.cat == s.EVERY else [c for c in cards if group_of(c) == s.cat]
        ndue = len(due_cards(pool)) if inside else 0
        s.study.setText(tr("Study  ·  {n} due", n=ndue) if ndue else tr("Practice")); s.study.setVisible(inside and bool(pool) and not q)
        s.study.setToolTip(tr("Review this deck's cards on Today"))
        uni = study_mode() == "university" and inside and s.cat not in (None, s.EVERY)
        if uni:
            ex = exams().get(s.cat); n_ = exam_in(s.cat)
            s.examb.setText(tr("Exam {d}  ·  {w}", d=day_text(datetime.date.fromisoformat(ex)), w=when(n_)) if ex and n_ is not None else tr("Set exam date"))
        s.examb.setVisible(uni)
        view = (s.cat, bool(q), bool(s.sel)); dealt = view != getattr(s, "view", None); s.view = view
        if s.sel:
            s.detail.clear(); s.show_card(next(c for c in cards if c["id"] == s.sel)); s.pages.setCurrentIndex(1); return
        wipe(s.chips); s.chip(s.EVERY, n)
        for g, k in gs: s.chip(g, k)
        s.chips.addStretch()
        s.pages.setCurrentIndex(0); s.gridcol.clear(); s.flat = []; s.fold.setVisible(False)
        if not cards:
            s.gridcol.v.addWidget(L("Nothing here yet. Talk to Echo in New card and your flashcards show up here.", "mut"))
            b = QPushButton(tr("Make a card")); b.setObjectName("pri"); b.setCursor(Qt.PointingHandCursor); b.clicked.connect(lambda: s.win.go(1))
            s.gridcol.v.addWidget(b, 0, Qt.AlignLeft); s.gridcol.v.addWidget(Art()); return
        if deck:                                                           # the deck: All cards first, then one card per category
            alld = len(due_cards(cards))
            s.flat = [DeckCard(s.EVERY, n, s, back=True, due=alld, known=mastery(cards))] + [
                DeckCard(g, k, s, due=info[g][1], known=info[g][2], exam=exam_in(g) if study_mode() == "university" else None) for g, k in gs]
            w, h = DeckCard.size(); s.gridcol.v.addWidget(Grid(s.flat, item=(w + 2 * DeckCard.PAD, h + 2 * DeckCard.PAD), gap=8, stretch=False))
            if dealt: deal(s.flat, dy=-40)
            return
        shown = [c for c in cards if (not q or q in s.blob(c)) and (s.cat in (None, s.EVERY) or group_of(c) == s.cat)]
        how = s.sort.currentData()
        shown.sort(key={"new": lambda c: -c.get("created", 0), "old": lambda c: c.get("created", 0), "az": lambda c: c["title"].lower(),
                        "seen": lambda c: (c.get("seen", 0), -c.get("created", 0))}[how])
        def tile(c): x = Tile(c, s, c["id"] in s.fresh); s.flat.append(x); return x
        sectioned = s.cat == s.EVERY and not q and len(gs) > 1
        s.fold.setVisible(sectioned); s.fold.setText(tr("Open all" if s.folded >= set(names) else "Fold all"))
        if sectioned:                                                      # all cards: one section per group; click its name to fold it
            for g, k in gs:
                hb = QPushButton(("▸  " if g in s.folded else "▾  ") + tr(g)); hb.setObjectName("sechead"); hb.setCursor(Qt.PointingHandCursor)
                hb.clicked.connect(lambda _=False, g=g: s.toggle_fold(g)); hb.setFocusPolicy(Qt.NoFocus)
                hd = QHBoxLayout(); hd.setSpacing(16); hd.addWidget(hb); hd.addWidget(L(count(k), "mut", False), 0, Qt.AlignVCenter); hd.addStretch()
                s.gridcol.v.addLayout(hd)
                if g not in s.folded: s.gridcol.v.addWidget(Grid(tile(c) for c in shown if group_of(c) == g))
        elif shown: s.gridcol.v.addWidget(Grid(tile(c) for c in shown))
        else: s.gridcol.v.addWidget(L("Nothing found. Try another word.", "mut"))
        if dealt: deal(s.flat[:30], origin=s.origin)
        s.origin = None
    def open_deck(s, name, origin=None):
        s.cat = name; s.sel = None; s.origin = origin; s.refresh(s.win.cards)
        if s.flat: s.flat[0].setFocus()
    def fly_open(s, card):
        """Its ghost flies toward you, the deck opens while it passes, and its cards are dealt out from where the deck was."""
        origin = card.mapToGlobal(card.rect().center())
        if not motion() or getattr(s, "_zoom", None) is not None: s.open_deck(card.name, origin); return
        box = card.ghost_box(); tl = card.mapTo(s.win.fr, box.topLeft().toPoint()); box.moveTopLeft(QPointF(tl))
        card.flying = True; card.update()
        def mid(): s._zoom = None; s.open_deck(card.name, origin)
        s._zoom = GhostZoom(s.win, box, card.back, card.pose, mid)
    def decks(s):
        s.cat = None; s.sel = None; s.search.clear(); s.refresh(s.win.cards)
    def study_here(s): s.study_deck(s.cat)
    def study_deck(s, g):
        pool = s.win.cards if g in (None, s.EVERY) else [c for c in s.win.cards if group_of(c) == g]
        s.win.study(None if g in (None, s.EVERY) else g, extra=not due_cards(pool))
    def deck_menu(s, card, at):
        """Right-click on a deck: study it, set its exam date, rename it."""
        g = card.name; m = QMenu(s)
        m.addAction(tr("Study  ·  {n} due", n=card.due) if card.due else tr("Practice"), lambda: s.study_deck(g))
        m.addAction(tr("Open"), lambda: s.fly_open(card))
        if g != s.EVERY:
            if study_mode() == "university": m.addAction(tr("Exam date…"), lambda: s.pick_exam(g))
            if g not in (GENERAL, UNSORTED): m.addAction(tr("Rename…"), lambda: s.rename(g))
        m.exec(at)
    def pick_exam(s, g):
        if g in (None, s.EVERY): return
        d = pick_date(s, tr("When is the {g} exam?", g=tr(g)), exams().get(g, ""))
        if d is None: return
        set_exam(g, d); s.refresh(s.win.cards); s.win.toast(tr("Exam set: {g}, {w}", g=tr(g), w=when(exam_in(g))) if d else "Exam date removed")
    def rename(s, g):
        name, ok = QInputDialog.getText(s, tr("Rename…").rstrip("…"), tr("New name:"), text=tr(g))
        name = " ".join(name.split())[:30]
        if not ok or not name or name == g: return
        for c in s.win.cards:
            if group_of(c) == g: c["cat"] = name
        ex = exams().get(g)
        if ex: set_exam(g); set_exam(name, ex)
        if g in s.folded: s.folded ^= {g, name}; S.setValue("folded", json.dumps(sorted(s.folded)))
        save_cards(s.win.cards); s.blobs.clear(); s.cat = name if s.cat == g else s.cat; s.refresh(s.win.cards); s.win.toast(tr("Renamed to {g}", g=name))
    def toggle_fold(s, g):
        s.folded ^= {g}; S.setValue("folded", json.dumps(sorted(s.folded))); s.refresh(s.win.cards)
    def fold_all(s):
        names = {g for g, _ in groups(s.win.cards)}; s.folded = set() if s.folded >= names else names
        S.setValue("folded", json.dumps(sorted(s.folded))); s.refresh(s.win.cards)
    def step(s, tile, key):
        """Arrow keys: left/right walk the cards in order, up/down jump a row."""
        if tile not in s.flat: return
        grid = tile.parentWidget(); cols = getattr(grid, "cols", 1) or 1
        d = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -cols, Qt.Key_Down: cols}[key]
        j = max(0, min(len(s.flat) - 1, s.flat.index(tile) + d)); s.flat[j].setFocus(); s.gridcol.ensureWidgetVisible(s.flat[j], 0, 40)
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Down, Qt.Key_Right) and s.flat and not s.sel: s.flat[0].setFocus()
        elif e.key() == Qt.Key_Slash and not s.sel: s.search.setFocus()
        else: super().keyPressEvent(e)
    def open(s, i): s.sel = i; s.win.seen(i); s.refresh(s.win.cards)
    def close_card(s): s.sel = None; s.refresh(s.win.cards)
    def find(s, q): s.sel = None; s.cat = None; s.search.setText(q); s.refresh(s.win.cards)
    def menu(s, c, at):
        """Right-click on a card: open, move to a category, delete."""
        m = QMenu(s); m.addAction(tr("Open"), lambda: s.open(c["id"]))
        mv = m.addMenu(tr("Move to"))
        for g, _ in groups(s.win.cards):
            if g != group_of(c): mv.addAction(tr(g), lambda g=g: s.win.set_cat(c["id"], g))
        mv.addSeparator(); mv.addAction(tr("New course…" if study_mode() == "university" else "New category…"), lambda: s.new_cat(c["id"]))
        if c.get("cat") and group_mode() == "auto": m.addAction(tr("Back to AI topic ({g})", g=tr(c.get('topic') or GENERAL)), lambda: s.win.set_cat(c["id"], ""))
        m.addSeparator(); m.addAction(tr("Delete"), lambda: s.win.delete(c["id"])); m.exec(at)
    def new_cat(s, i):
        uni = study_mode() == "university"
        name, ok = QInputDialog.getText(s, tr("New course…" if uni else "New category…").rstrip("…"), tr("Name of the course:" if uni else "Name of the category:"))
        if ok and name.strip(): s.win.set_cat(i, " ".join(name.split())[:30])
    def show_card(s, c):
        d = s.detail; top = QHBoxLayout(); top.addWidget(L(c["title"], "h2"), 1)
        box = QComboBox(); box.setEditable(True); box.setInsertPolicy(QComboBox.NoInsert); box.setMinimumWidth(190)
        box.setToolTip(tr("Pick a course, or type a new one and press Enter" if study_mode() == "university" else "Pick a category, or type a new one and press Enter"))
        gs = [g for g, _ in groups(s.win.cards)]
        for g in gs: box.addItem(tr(g), g)
        box.setCurrentText(tr(group_of(c))); box.lineEdit().setPlaceholderText(tr(cat_word()))
        key = lambda txt: next((g for g in gs if tr(g) == txt), " ".join(txt.split())[:30])
        box.textActivated.connect(lambda t, i=c["id"]: s.win.set_cat(i, key(t)) if t.strip() and key(t) != group_of(c) else None)
        top.addWidget(L(cat_word(), "label", False), 0, Qt.AlignVCenter); top.addWidget(box, 0, Qt.AlignVCenter)
        d.v.addLayout(top)
        meta = [tr("Made on {d}", d=day_text(datetime.date.fromtimestamp(c["created"]), year=True))] if c.get("created") else []
        d.v.addWidget(L("  ·  ".join(meta + [back_text(c)]), "is", False))
        f = QFrame(); f.setObjectName("card"); fv = QVBoxLayout(f); fv.setContentsMargins(28, 24, 28, 24); fv.setSpacing(10)   # the card itself, both sides
        fv.addWidget(caps("Question", "kicker")); fv.addWidget(L(c["front"], "q")); fv.addSpacing(10)
        fv.addWidget(caps("Answer", "kicker")); fv.addWidget(L(c["back"], "ans")); d.v.addSpacing(8); d.v.addWidget(f)
        if c.get("fix"): d.section("Heads up"); d.card(L(c["fix"], "body"), pad=(24, 16, 24, 16))
        if c.get("reasoning"): d.section("Your notes" if c.get("simple") else "Why it's true"); d.card(L(c["reasoning"], "body"), pad=(24, 16, 24, 16))
        if c.get("questions"): d.section("Go deeper"); d.card(*[QA(x["q"], x["a"], i == 0) for i, x in enumerate(c["questions"])], pad=(24, 0, 24, 0))
        elif c.get("q_pending"): d.section("Go deeper"); d.card(L("Writing a few questions to go deeper…", "mut"), pad=(24, 16, 24, 16))
        dl = QPushButton(tr("Delete card")); dl.setObjectName("danger"); dl.setCursor(Qt.PointingHandCursor); dl.setToolTip(tr("You can undo this"))
        dl.clicked.connect(lambda _=False, i=c["id"]: s.win.delete(i)); r = QHBoxLayout(); r.addStretch(); r.addWidget(dl); d.v.addSpacing(4); d.v.addLayout(r)

def pick_date(parent, title, current=""):
    """A small calendar. Returns "YYYY-MM-DD", "" to remove the date, or None if you cancelled."""
    d = QDialog(parent); d.setWindowTitle(title); v = QVBoxLayout(d); v.setContentsMargins(22, 20, 22, 18); v.setSpacing(14)
    v.addWidget(L(title, "h2plain", False))
    cal = QCalendarWidget(); cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader); cal.setGridVisible(False); cal.setMinimumDate(QDate.currentDate())
    plain = QTextCharFormat(); plain.setForeground(QColor(TX)); head = QTextCharFormat(); head.setForeground(QColor(MUT)); head.setBackground(QColor(WELL))
    for day in (Qt.Saturday, Qt.Sunday): cal.setWeekdayTextFormat(day, plain)
    cal.setHeaderTextFormat(head); past = QTextCharFormat(); past.setForeground(QColor("#4a4a50")); today = QDate.currentDate()
    for k in range(1, 43): cal.setDateTextFormat(today.addDays(-k), past)  # days gone by look switched off
    for nm, txt in (("qt_calendar_prevmonth", "‹"), ("qt_calendar_nextmonth", "›")):
        b = cal.findChild(QWidget, nm)
        if b is not None: b.setIcon(QIcon()); b.setText(txt)
    try: cal.setSelectedDate(QDate(*map(int, current.split("-"))) if current else QDate.currentDate().addDays(14))
    except (TypeError, ValueError): pass
    v.addWidget(cal); out = {"v": None}
    row = QHBoxLayout(); row.setSpacing(8)
    if current: row.addWidget(link("Remove the date", lambda: (out.update(v=""), d.accept())))
    row.addStretch(); no = QPushButton(tr("Cancel")); no.clicked.connect(d.reject); ok = QPushButton(tr("Save")); ok.setObjectName("pri")
    ok.clicked.connect(lambda: (out.update(v=cal.selectedDate().toString("yyyy-MM-dd")), d.accept())); row.addWidget(no); row.addWidget(ok); v.addLayout(row)
    d.exec(); return out["v"]

class NotesEdit(QTextEdit):
    """The text box on New card. Drop (or paste) a .txt, .md or .pdf file on it and its text comes in, ready to become cards."""
    files = Signal(list)
    def canInsertFromMimeData(s, m): return m.hasUrls() or super().canInsertFromMimeData(m)
    def insertFromMimeData(s, m):
        paths = [u.toLocalFile() for u in m.urls() if u.isLocalFile() and u.toLocalFile().lower().endswith(NOTE_FILES)] if m.hasUrls() else []
        if paths: s.files.emit(paths)
        elif m.hasText(): super().insertFromMimeData(m)

LONG = 1200                                                               # longer than this, what you send is read as notes: a few cards per passage

class Capture(QWidget):
    """The ghost on the left, your words on the right. Long notes (pasted, or a dropped .txt / .md / .pdf) become many cards."""
    def __init__(s, win):
        super().__init__(); s.win = win; s.notes = False; s.stop_ev = threading.Event()
        h = QHBoxLayout(s); h.setContentsMargins(32, 8, 32, 24); h.setSpacing(30)
        lv = QVBoxLayout(); lv.setSpacing(8); lv.addStretch()
        s.mic = Mic(); lv.addWidget(s.mic, 0, Qt.AlignHCenter)
        s.st = L("Click the ghost or hold Space to talk", "status"); s.st.setAlignment(Qt.AlignCenter); s.st.setFixedWidth(280); lv.addWidget(s.st, 0, Qt.AlignHCenter); lv.addStretch()
        rv = QVBoxLayout(); rv.setSpacing(8)
        rv.addWidget(L("Talk to Echo", "h2"))
        rv.addWidget(L("Say what you want to remember, even a few things at once, and Echo writes the flashcards. "
                       "Ask a question and it answers. Say find, open or delete to work with your cards.", "mut"))
        s.tx = NotesEdit(); s.tx.setAcceptRichText(False); s.tx.setPlaceholderText(tr("What you say appears here. You can also type, paste your notes, or drop a .txt, .md or .pdf file."))
        s.tx.textChanged.connect(s.sync); s.tx.files.connect(s.load_files); rv.addWidget(s.tx, 1)
        s.rep = QFrame(); s.rep.setObjectName("reply"); rv_ = QVBoxLayout(s.rep); rv_.setContentsMargins(16, 12, 8, 12); rv_.setSpacing(8)
        rl = QHBoxLayout(); s.rept = L("", "body"); rl.addWidget(s.rept, 1); x = QPushButton(tr("✕")); x.setObjectName("open"); x.setFixedSize(28, 24)
        x.setCursor(Qt.PointingHandCursor); x.clicked.connect(s.rep.hide); rl.addWidget(x, 0, Qt.AlignTop); rv_.addLayout(rl)
        s.keepb = QPushButton(tr("Keep as a card")); s.keepb.setCursor(Qt.PointingHandCursor); s.keepb.clicked.connect(s.keep_it)
        kr = QHBoxLayout(); kr.addWidget(s.keepb); kr.addStretch(); rv_.addLayout(kr); s.asked = None; s.rep.hide(); rv.addWidget(s.rep)
        s.go = QPushButton(tr("Send")); s.go.setObjectName("pri"); s.go.setCursor(Qt.PointingHandCursor); s.go.clicked.connect(s.make)
        s.go.setToolTip(f"{MOD}Enter"); bot = QHBoxLayout(); bot.addWidget(L(f"{MOD}Enter sends", "mut", False)); bot.addStretch(); bot.addWidget(s.go); rv.addLayout(bot)
        h.addLayout(lv, 0); h.addLayout(rv, 1)
        s.rec = Recorder(s); s.rec.tick.connect(s.on_tick); s.rec.stopped.connect(s.rec_stopped); s.rec.heard.connect(s.heard)
        s.rec.failed.connect(lambda m: s.set_busy(False, m))
        QShortcut(QKeySequence("Ctrl+Return"), s.tx, s.make); QShortcut(QKeySequence("Ctrl+Enter"), s.tx, s.make)
        s.busy = False; s.sync(); s.setFocusPolicy(Qt.StrongFocus); s.held = None
        s.mic.pressed.connect(s.hold); s.mic.released.connect(s.let_go)
    def hold(s):
        """Press: start (or stop) talking. Remember when, so a long press can be push-to-talk."""
        s.held = (time.monotonic(), s.mic.on); s.toggle()
    def let_go(s):
        if s.held and not s.held[1] and s.mic.on and time.monotonic() - s.held[0] > .45: s.toggle()   # held down: stop on release
        s.held = None
    def keyPressEvent(s, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat(): s.hold()
        elif e.key() == Qt.Key_Escape and s.mic.on: s.toggle()
        elif e.text() and e.text().isprintable() and not e.modifiers() & (Qt.ControlModifier | Qt.MetaModifier) and not s.tx.isReadOnly():
            s.tx.setFocus(); s.tx.insertPlainText(e.text())                # just start typing
        else: super().keyPressEvent(e)
    def keyReleaseEvent(s, e):
        if e.key() == Qt.Key_Space and not e.isAutoRepeat(): s.let_go()
        else: super().keyReleaseEvent(e)
    def sync(s): s.go.setEnabled(s.notes or (bool(s.tx.toPlainText().strip()) and not s.busy and not s.mic.on))
    def on_tick(s, sec):
        s.mic.lv = s.rec.lv; s.win.rec_ui(True, sec, lv=s.rec.lv)
        s.st.setText(tr("Listening…") + f"  {sec // 60}:{sec % 60:02d}\n" + tr("let go to stop" if s.held else "click or press Space to stop"))
    def toggle(s):
        if s.busy: return
        if not s.rec.on:
            err = s.rec.start(vocab(s.win.cards))                          # your card titles help Whisper spell your subject's words
            if err: s.st.setText(tr(err)); return
            s.mic.on = True; s.sync()
        else: s.rec.stop()
    def rec_stopped(s): s.mic.on = False; s.mic.lv = 0; s.set_busy(True, "Writing down what you said…")
    def set_busy(s, on, msg):
        s.busy = on; s.mic.busy = on; s.st.setText(tr(msg or "Click the ghost or hold Space to talk")); s.sync(); s.win.rec_ui(False, busy=on)
        (s.win.hold.set() if on else s.win.hold.clear()) if not s.notes else None
    def load_files(s, paths):
        """A notes file was dropped or pasted: read it in the background, then it's ready to send."""
        if s.busy: return
        s.set_busy(True, "Reading your notes…"); s.tx.setReadOnly(True)
        s.job = Job(lambda ps: "\n\n".join(read_notes(x) for x in ps), paths)
        def ok(t):
            s.tx.setReadOnly(False); cur = s.tx.toPlainText().strip(); s.tx.setPlainText((cur + "\n\n" + t).strip() if cur else t); s.set_busy(False, "")
            s.st.setText(tr("Notes ready: about {n} cards' worth. Press Send.", n=max(1, len(split_notes(t)) * 3)) if t else tr("That file has no text I can read."))
        s.job.ok.connect(ok)
        s.job.fail.connect(lambda e: (s.tx.setReadOnly(False), s.set_busy(False, "Reading PDFs needs pypdf. Copy the text in instead." if "pypdf" in e else "Couldn't read that file.")))
        s.job.start()
    def heard(s, t):
        if not t: s.set_busy(False, "I didn't hear anything. Try again, a bit closer to the mic."); return
        cur = s.tx.toPlainText().strip(); s.tx.setPlainText((cur + " " + t).strip() if cur else t)
        s.set_busy(False, ""); s.make()                                    # Echo takes it from here
    def make(s):
        if s.notes: s.stop_ev.set(); s.go.setEnabled(False); s.go.setText(tr("Stopping…")); return
        t = s.tx.toPlainText().strip()
        if not t or not s.go.isEnabled(): return
        if len(t) > LONG and not command(t): s.read_notes(t); return
        s.rep.hide(); s.go.setText(tr("Thinking…")); s.set_busy(True, "Thinking about what you said…"); s.tx.setReadOnly(True)
        s.job = Job(route, t, list(s.win.cards)); s.job.ok.connect(s.done)
        s.job.fail.connect(lambda e: s.done({"action": "cards", "cards": [{"id": uuid.uuid4().hex, "created": time.time(), "source": t, **offline_card(t)}]}))
        s.job.start()
    def read_notes(s, t):
        """Long notes: a passage at a time, each passage's cards saved as soon as they're written. Send turns into Stop."""
        s.rep.hide(); s.stop_ev = threading.Event(); s.got = []; s.set_busy(True, "Reading your notes…"); s.notes = True; s.win.hold.set()
        s.tx.setReadOnly(True); s.go.setText(tr("Stop")); s.sync()
        s.job = Job(make_from_notes, t, s.stop_ev, steps=True); s.job.step.connect(s.notes_step); s.job.ok.connect(s.notes_done)
        s.job.fail.connect(lambda e: s.notes_done({"action": "notes", "n": len(s.got), "stopped": True})); s.job.start()
    def notes_step(s, d):
        s.got += [c["id"] for c in d["cards"]]; s.win.add_cards(d["cards"])
        s.st.setText(tr("Reading your notes: part {i} of {n}", i=d["part"], n=d["of"]) + "\n" + count(d["total"]))
    def notes_done(s, r):
        s.notes = False; s.win.hold.clear(); s.go.setText(tr("Send")); s.tx.setReadOnly(False); s.set_busy(False, "")
        if not r.get("stopped"): s.tx.clear()
        s.win.handle({"action": "notes", "ids": list(s.got), "stopped": r.get("stopped")})
    def say(s, msg, asked=None):
        """A reply under the text box. For an answered question, a button keeps question and answer as a card."""
        s.rept.setText(tr(msg)); s.rep.setVisible(bool(msg)); s.asked = (asked, msg) if asked else None
        s.keepb.setVisible(bool(asked)); s.keepb.setEnabled(True); s.keepb.setText(tr("Keep as a card"))
    def keep_it(s):
        if not s.asked or s.busy: return
        q, a = s.asked; s.keepb.setEnabled(False); s.keepb.setText(tr("Writing the card…")); s.set_busy(True, "Writing the card…")
        s.job = Job(keep, q, a); s.job.ok.connect(lambda cs: (s.rep.hide(), s.set_busy(False, ""), s.win.handle({"action": "cards", "cards": cs})))
        s.job.fail.connect(lambda e: s.set_busy(False, "Couldn't make the card. Try again.")); s.job.start()
    def done(s, r):
        s.go.setText(tr("Send")); s.tx.setReadOnly(False); s.set_busy(False, "")
        if r["action"] != "answer" or r.get("reply"): s.tx.clear()
        s.win.handle(r)
class CloudRow(QWidget):
    """One AI subscription: its name, where it stands, and a single Connect button. The key field only shows when it's needed."""
    def __init__(s, key, setup):
        super().__init__(); s.key, s.setup = key, setup; name, app, _, install, keypage = CLOUD[key]
        v = QVBoxLayout(s); v.setContentsMargins(0, 8, 0, 8); v.setSpacing(8)
        top = QHBoxLayout(); top.setSpacing(16); s.dot = L("●", "dot", False); top.addWidget(s.dot)
        col = QVBoxLayout(); col.setSpacing(0); col.addWidget(L(name, "body", False)); s.st = L("", "is"); col.addWidget(s.st); top.addLayout(col, 1)
        s.btn = QPushButton(); s.btn.setCursor(Qt.PointingHandCursor); s.btn.setMinimumWidth(144); s.btn.clicked.connect(s.go); top.addWidget(s.btn)
        v.addLayout(top)
        s.more = QWidget(); mv = QGridLayout(s.more); mv.setContentsMargins(32, 0, 0, 0); mv.setHorizontalSpacing(8); mv.setVerticalSpacing(8)
        s.k = QLineEdit(); s.k.setEchoMode(QLineEdit.Password); s.k.setPlaceholderText(tr("Or paste an API key")); s.k.returnPressed.connect(s.use_key)
        uk = QPushButton(tr("Use key")); uk.setCursor(Qt.PointingHandCursor); uk.clicked.connect(s.use_key)
        gk = QPushButton(tr("Get a key")); gk.setObjectName("link"); gk.setCursor(Qt.PointingHandCursor); gk.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(keypage)))
        gi = QPushButton(tr("Get the app")); gi.setObjectName("link"); gi.setCursor(Qt.PointingHandCursor); gi.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(install)))
        mv.addWidget(s.k, 0, 0, 1, 3); mv.addWidget(uk, 0, 3); mv.addWidget(gk, 1, 0); mv.addWidget(gi, 1, 1); mv.setColumnStretch(2, 1); s.more.hide(); v.addWidget(s.more); s.show_state()
    def show_state(s, msg=None):
        via = cfg(f"{s.key}_via"); on = bool(via); s.dot.setProperty("on", on); repolish(s.dot)
        s.btn.setObjectName("" if on else "pri"); repolish(s.btn); s.btn.setEnabled(True)
        s.btn.setText(tr("Disconnect") if on else tr("Connect"))
        s.st.setText(msg or (tr("Connected · your subscription") if via == "app" else tr("Connected · API key, {m}", m=cfg(f"{s.key}_model")) if via == "key"
                             else tr("Not connected")))
    def go(s):
        if cfg(f"{s.key}_via"):                                            # disconnect
            for x in ("via", "key", "model"): S.remove(f"{s.key}_{x}")
            if engine() == s.key: s.setup.engine.setCurrentIndex(s.setup.engine.findData("local"))
            s.show_state(); s.setup.sync(); return
        s.btn.setEnabled(False); s.btn.setText(tr("Connecting…")); s.st.setText(tr("Checking {a} on this computer…", a=CLOUD[s.key][1]))
        s.job = Job(connect_cloud, s.key); s.job.ok.connect(s.done); s.job.fail.connect(s.failed); s.job.start()
    def use_key(s):
        if not s.k.text().strip(): s.k.setFocus(); return
        s.btn.setEnabled(False); s.st.setText(tr("Checking the key…"))
        s.job = Job(connect_cloud, s.key, s.k.text()); s.job.ok.connect(s.done); s.job.fail.connect(lambda e: (s.show_state(tr("That key didn't work. Check it and try again."))))
        s.job.start()
    def done(s, what):
        s.more.hide(); s.k.clear(); s.setup.engine.setCurrentIndex(s.setup.engine.findData(s.key)); S.setValue("engine", s.key)
        s.show_state(); s.setup.win.toast(tr("Connected to {n}", n=CLOUD[s.key][0])); s.setup.scan()
    def failed(s, err):
        s.more.show()
        if "isn't installed" in err or "FileNotFound" in err or err.strip() == CLOUD[s.key][1]:
            s.show_state(tr("{a} isn't on this computer. Paste an API key, or get the app and click Connect again.", a=CLOUD[s.key][1])); return
        opened = open_sign_in(s.key)                                       # installed but not signed in: open its sign-in
        s.show_state(tr("Sign in with your {n} account in the window that opened, then click Connect again.", n=CLOUD[s.key][0]) if opened
                     else tr("Sign in by running “{c}” in a terminal, then click Connect again.", c=CLOUD[s.key][2]))

class Setup(QWidget):
    """Settings, saved the moment you change them. You on the left; the AI and your cards on the right.
    The built-in AI needs nothing; other AIs are optional and stay folded away until you want one."""
    def __init__(s, win):
        super().__init__(); s.win = win
        v = QVBoxLayout(s); v.setContentsMargins(32, 8, 32, 16); v.setSpacing(8)
        cols = QHBoxLayout(); cols.setSpacing(32); a, b = Col(), Col(); cols.addWidget(a, 1); cols.addWidget(b, 1); v.addLayout(cols, 1)
        row = lambda title, sub, sw: s.row(title, sub, sw)
        # --- you
        a.section("You and Echo")
        s.mode = QComboBox(); s.mode.addItem(tr("Personal study"), "personal"); s.mode.addItem(tr("University"), "university")
        s.mode.setCurrentIndex(max(0, s.mode.findData(study_mode()))); s.mode.currentIndexChanged.connect(lambda _: s.win.set_profile(mode=s.mode.currentData()))
        s.ui = QComboBox()
        for n, code in UI_LANGS: s.ui.addItem(n, code)
        s.ui.setCurrentIndex(max(0, s.ui.findData(ui_lang()))); s.ui.currentIndexChanged.connect(lambda _: s.win.set_profile(lang=s.ui.currentData()))
        s.mic = QComboBox(); s.lang = QComboBox()
        for n, code in LANGS: s.lang.addItem(tr(n), code)
        s.lang.setCurrentIndex(max(0, s.lang.findData(cfg("lang"))))
        s.mic.activated.connect(lambda _: S.setValue("mic", s.mic.currentData() or "")); s.lang.activated.connect(lambda _: S.setValue("lang", s.lang.currentData() or ""))
        pr = QWidget(); pg = QGridLayout(pr); pg.setContentsMargins(0, 0, 0, 0); pg.setHorizontalSpacing(16); pg.setVerticalSpacing(4)
        for i, (lab, box) in enumerate((("Echo is for", s.mode), ("Language", s.ui), ("Microphone", s.mic), ("Language you speak", s.lang))):
            box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon); box.setMinimumContentsLength(8)
            pg.addWidget(L(lab, "label"), (i // 2) * 2, i % 2); pg.addWidget(box, (i // 2) * 2 + 1, i % 2)
        pg.setRowMinimumHeight(2, 28)
        a.card(pr, L("Echo writes your cards in your language and listens for it. Voice works offline, right on this computer.", "mut"), pad=(24, 16, 24, 16))
        # --- the daily card
        a.section("Daily card")
        s.daily = QComboBox()
        for n, k in DAILY: s.daily.addItem(tr(n), k)
        s.daily.setCurrentIndex(max(0, s.daily.findData(cfg("daily", "off")))); s.daily.currentIndexChanged.connect(s.set_daily)
        s.remind = Switch(cfg("remind", "1") != "0"); s.remind.toggled.connect(lambda on: (S.setValue("remind", "1" if on else "0"), s.win.tray_sync()))
        a.card(L("When you log in", "label"), s.daily,
               row("Keep Echo in the menu bar" if sys.platform == "darwin" else "Keep Echo in the tray",
                   "Closing the window keeps Echo running quietly, so it can show each new day's card.", s.remind),
               link("Show the notification now", lambda: s.win.notify_today(force=True)), pad=(24, 16, 24, 8))
        # --- look and feel
        a.section("Look and feel")
        s.glass = Switch(cfg("glass", "1") != "0"); s.glass.toggled.connect(s.set_glass)
        s.mo = Switch(motion()); s.mo.toggled.connect(lambda on: (S.setValue("motion", "1" if on else "0"), s.win.toast("Saved")))
        a.card(row("Frosted glass", "Blurs what's behind Echo.", s.glass),
               row("Motion effects", "Card flips, page slides and drifting ghosts. Turn off for a calmer, lighter Echo.", s.mo), pad=(24, 16, 24, 16))
        # --- the AI: built in and ready; everything else is optional
        b.section("AI")
        sr = QWidget(); sh = QHBoxLayout(sr); sh.setContentsMargins(0, 0, 0, 0); sh.setSpacing(16)
        s.dot = L("●", "dot", False); s.dot.setProperty("on", True); repolish(s.dot); sh.addWidget(s.dot, 0, Qt.AlignTop)
        st = QVBoxLayout(); st.setSpacing(2); s.ai_t = L("", "body", False); s.ai_s = L("", "mut"); st.addWidget(s.ai_t); st.addWidget(s.ai_s); sh.addLayout(st, 1)
        s.more_b = link("", s.toggle_more)
        s.more = QWidget(); mv = QVBoxLayout(s.more); mv.setContentsMargins(0, 0, 0, 0); mv.setSpacing(8)
        s.engine = QComboBox(); s.engine.addItem(tr("Built-in AI  ·  {m}, works offline", m=LOCAL_MODEL[0]), "local")
        s.engine.addItem("Ollama", "ollama"); s.engine.addItem("LM Studio", "lmstudio")
        for k_, c_ in CLOUD.items(): s.engine.addItem(tr("{n}  ·  your subscription", n=c_[0]), k_)
        s.engine.addItem(tr("NVIDIA  ·  bigger models, needs a free key"), "nvidia")
        s.engine.setCurrentIndex(max(0, s.engine.findData(engine())))
        s.apps = QWidget(); s.apps.setObjectName("page"); s.appv = QVBoxLayout(s.apps); s.appv.setContentsMargins(0, 8, 0, 0); s.appv.setSpacing(8)
        s.nv = QWidget(); nv = QVBoxLayout(s.nv); nv.setContentsMargins(0, 8, 0, 0); nv.setSpacing(8)
        s.key = QLineEdit(str(cfg("key"))); s.key.setEchoMode(QLineEdit.Password); s.key.setPlaceholderText(tr("Paste your NVIDIA key"))
        s.key.editingFinished.connect(lambda: S.setValue("key", s.key.text().strip()) or s.sync())
        s.model = QComboBox()
        for n, mid in NV_MODELS: s.model.addItem(tr(n), mid)
        s.model.addItem(tr("Your own model…"), "")
        s.own = QLineEdit(); s.own.setPlaceholderText(tr("Model name from build.nvidia.com, like mistralai/mistral-large"))
        cur = str(cfg("llm", NV_DEFAULT)); i = s.model.findData(cur)
        if i < 0: s.model.setCurrentIndex(s.model.count() - 1); s.own.setText(cur)
        else: s.model.setCurrentIndex(i)
        s.model.currentIndexChanged.connect(lambda _: (S.setValue("llm", s.model.currentData() or s.own.text().strip() or NV_DEFAULT), s.sync()))
        s.own.editingFinished.connect(lambda: S.setValue("llm", s.own.text().strip() or NV_DEFAULT) if s.model.currentData() == "" else None)
        s.base = QLineEdit(str(cfg("base", NV_BASE))); s.base.setPlaceholderText(NV_BASE)
        s.base.editingFinished.connect(lambda: S.setValue("base", s.base.text().strip() or NV_BASE))
        for w in (L("Key", "label"), s.key, L("Get a free key at <a style='color:#ffffff' href='https://build.nvidia.com'>build.nvidia.com</a>", "mut"),
                  L("Model", "label"), s.model, s.own, L("Server address", "label"), s.base): nv.addWidget(w)
        s.engine.currentIndexChanged.connect(s.pick_engine)
        s.clouds = {k: CloudRow(k, s) for k in CLOUD}
        for w in (L("Engine", "label"), s.engine, s.apps, s.nv, caps("Your AI subscription", "kicker"),
                  L("Use Claude, ChatGPT or Gemini with the plan you already pay for. Click Connect: if the app is on this computer and signed in, "
                    "that's it. If not, Echo opens the sign-in for you, or you can paste an API key.", "mut"), *s.clouds.values()): mv.addWidget(w)
        s.more.setVisible(engine() != "local")
        b.card(sr, s.more_b, s.more, pad=(24, 16, 24, 8))
        # --- your cards
        b.section("Your cards")
        uni = study_mode() == "university"
        s.org = QComboBox(); s.org.addItem(tr("The AI groups them by course" if uni else "The AI groups them by topic"), "auto")
        s.org.addItem(tr("I sort them into my own courses" if uni else "I sort them into my own categories"), "manual")
        s.org.setCurrentIndex(max(0, s.org.findData(group_mode()))); s.org.currentIndexChanged.connect(s.set_org)
        s.regroup = link("Sort all my cards with AI now", s.win.regroup)
        b.card(L("Organize", "label"), s.org, L("Either way, right-click a card in My cards to move it. Categories you pick yourself always stay.", "mut"),
               s.regroup, pad=(24, 16, 24, 8))
        s.sync()
        for lbl in s.findChildren(QLabel):
            if "href" in lbl.text(): lbl.setOpenExternalLinks(True); lbl.setTextFormat(Qt.RichText)
        bar = QHBoxLayout(); bar.setSpacing(24); bar.addWidget(L(tr("Echo {v}  ·  saved as you go", v=VERSION), "is", False)); bar.addStretch()
        bar.addWidget(link("Shortcuts and gestures", s.win.help)); bar.addWidget(link("Show the welcome again", s.win.welcome)); v.addLayout(bar)
    def row(s, title, sub, sw):
        """A setting with a name, a line saying what it does, and a switch."""
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 4, 0, 4); t = QVBoxLayout(); t.setSpacing(2)
        t.addWidget(L(title, "body")); t.addWidget(L(sub, "mut")); h.addLayout(t, 1); h.addWidget(sw, 0, Qt.AlignTop); return w
    def toggle_more(s): s.more.setVisible(not s.more.isVisible()); s.sync(); s.scan() if s.more.isVisible() else None
    def pick_engine(s, _=None):
        S.setValue("engine", s.engine.currentData()); s.scan()
        if engine() == "local": s.win.warm_ai()
    def scan(s):
        """Look for AI apps in the background, then show what's there."""
        s.sync()
        if s.more.isVisible() or engine() in AGENT_APPS: s._scan = Job(find_agents, True); s._scan.ok.connect(s.fill_apps); s._scan.start()
    def fill_apps(s, found):
        wipe(s.appv)
        for key, (name, _, url) in AGENT_APPS.items():
            row = QWidget(); h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(16)
            on = key in found; dot = L("●", "dot", False); dot.setProperty("on", on); repolish(dot); h.addWidget(dot)
            h.addWidget(L(name, "body", False)); h.addStretch()
            if on:
                box = QComboBox(); box.setMinimumWidth(220)
                for m in found[key]: box.addItem(m, m)
                box.setCurrentIndex(max(0, box.findData(agent_model(key))))
                box.currentIndexChanged.connect(lambda _, k=key, b=box: S.setValue(f"{k}_model", b.currentData())); h.addWidget(box)
            else:
                h.addWidget(L("Not running", "mut", False))
                g = QPushButton(tr("Get {n}", n=name)); g.setObjectName("link"); g.setCursor(Qt.PointingHandCursor)
                g.clicked.connect(lambda _=False, u=url: QDesktopServices.openUrl(QUrl(u))); h.addWidget(g)
            s.appv.addWidget(row)
        s.sync()
    def refresh(s):
        s.scan()
        s.mic.clear(); s.mic.addItem(tr("System default"), "")
        for d in QMediaDevices.audioInputs(): s.mic.addItem(d.description(), d.description())
        s.mic.setCurrentIndex(max(0, s.mic.findData(cfg("mic"))))
    def sync(s):
        e = s.engine.currentData(); s.nv.setVisible(e == "nvidia"); s.own.setVisible(s.model.currentData() == "")
        s.apps.setVisible(e in AGENT_APPS); s.regroup.setVisible(s.org.currentData() == "auto")
        first = engines()[0][0]
        if first == "local":
            s.ai_t.setText(tr("Built-in AI  ·  {m}", m=LOCAL_MODEL[0]))
            s.ai_s.setText(tr("Runs on this computer: private, works offline, nothing to set up." if e == "local"
                              else "Your pick isn't ready yet, so the built-in AI is making your cards."))
        else:
            s.ai_t.setText(engine_name(first)); s.ai_s.setText(tr("If it doesn't answer, the built-in AI steps in."))
        s.more_b.setText(tr("Hide other AIs  ▴" if s.more.isVisible() else "Use another AI (optional)  ▾"))
    def set_org(s):
        S.setValue("group", s.org.currentData()); s.sync()
        s.win.toast("Cards grouped by AI topic" if s.org.currentData() == "auto" else "Sort cards yourself: right-click a card, then Move to")
    def set_daily(s):
        k = s.daily.currentData(); S.setValue("daily", k)
        try: autostart(k != "off"); s.win.toast({"off": "Daily card is off", "open": "Echo will open with today's card when you log in",
                                                   "notify": "You'll get today's card as a notification when you log in"}[k])
        except Exception as e: log(f"autostart failed: {e}"); s.win.toast("Couldn't set Echo to start at login")
        s.win.tray_sync()
    def set_glass(s, on): S.setValue("glass", "1" if on else "0"); s.win.glass_apply()

# ---------- welcome: "hello" written by hand, ghosts drifting up ----------
KEYMOD = "⌘" if sys.platform == "darwin" else "Ctrl"
def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)

def keys(*ks):
    """Little keyboard keys, side by side."""
    w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(5)
    for k in ks: h.addWidget(L(k, "key", False))
    h.addStretch(); return w

class Overlay(QWidget):
    """Something that covers the whole panel and fades in and out."""
    def __init__(s, win):
        super().__init__(win.fr); s.win = win; s.press = QPoint()
        s.setGeometry(win.fr.rect()); s.setFocusPolicy(Qt.StrongFocus); s.alpha, s.goal = 0.0, 1.0
        s.fade = QTimer(s); s.fade.timeout.connect(s.step); s.fade.start(16); s.show(); s.raise_(); s.setFocus()
    def step(s):
        s.alpha += (s.goal - s.alpha) * .22
        if abs(s.goal - s.alpha) < .01: s.alpha = s.goal
        s.update(); s.shade(s.alpha)
        if s.alpha == 0 and s.goal == 0: s.fade.stop(); s.hide(); s.deleteLater(); s.win.over = None; s.gone()
        elif s.alpha == s.goal: s.fade.stop()
    def close_(s): s.goal = 0; s.fade.start(16)
    def gone(s): pass
    def shade(s, a):
        """Children appear once the cover is mostly there, and leave as it fades."""
        for c in s.findChildren(QWidget, options=Qt.FindDirectChildrenOnly): c.setVisible(a > .6 and getattr(c, "wanted", True))
    def base(s, p, col):
        r = 0 if s.win.isMaximized() else RADIUS; path = QPainterPath(); path.addRoundedRect(QRectF(s.rect()).adjusted(.5, .5, -.5, -.5), r, r)
        p.setOpacity(s.alpha); p.fillPath(path, col); p.setClipPath(path); return path
    def mousePressEvent(s, e):
        s.press = e.globalPosition().toPoint()
    def mouseMoveEvent(s, e):
        if e.buttons() & Qt.LeftButton and (e.globalPosition().toPoint() - s.press).manhattanLength() > 6: s.win.windowHandle().startSystemMove()

class Choice(QPushButton):
    """A big, clear option: a title and a line underneath. Checkable, so it stays lit when picked."""
    def __init__(s, title, sub=""):
        super().__init__(); s.setObjectName("choice"); s.setCheckable(True); s.setCursor(Qt.PointingHandCursor)
        v = QVBoxLayout(s); v.setContentsMargins(24, 16, 24, 16); v.setSpacing(4)
        s.a = L(title, "ct", False); s.a.setAttribute(Qt.WA_TransparentForMouseEvents); v.addWidget(s.a)
        if sub: s.b = L(sub, "cs"); s.b.setAttribute(Qt.WA_TransparentForMouseEvents); v.addWidget(s.b)
        s.toggled.connect(s.lit); s.lit(False)
    def lit(s, on=None):
        for x in (s.a, getattr(s, "b", s.a)): x.setProperty("on", s.isChecked()); repolish(x)
    def sizeHint(s): return s.layout().sizeHint()

class Hello(Overlay):
    """Welcome: hello written by hand while ghosts float up, then pick your language and what you study for."""
    WORDS = ["hello", "olá", "hola", "bonjour", "ciao", "hallo"]
    CYCLE = 4.4
    def __init__(s, win):
        super().__init__(win); s.t0 = time.monotonic(); s.m = QPointF(0, 0); s.setMouseTracking(True); s.cache = (None, None)
        s.stage, s.t1, s.bgc = 0, None, None
        s.pos, s.vel, s.aim = QPointF(-200, 200), QPointF(0, 0), None   # the mascot flies in from the left
        s.moved, s.boo, s.puffs, s.trail, s.last = -9.0, 0.0, [], [], time.monotonic()
        rnd = random.Random(11)
        s.gh = [dict(x=rnd.random(), sp=rnd.uniform(.035, .075), ph=rnd.random(), d=rnd.uniform(.25, 1), sw=rnd.uniform(.6, 1.5)) for _ in range(12)]
        s.gh.sort(key=lambda g: g["d"])                                   # far ghosts first, near ones on top
        s.v = QVBoxLayout(s); s.v.setContentsMargins(48, 32, 48, 32); s.v.setSpacing(8); s.v.addStretch(14)
        s.low = QWidget(); s.low.wanted = True; s.v.addWidget(s.low); s.step2 = None; s.v.addStretch(1)
        s.fill0(); s.tm = QTimer(s); s.tm.timeout.connect(s.tick); s.tm.start(16)
    def fill0(s):
        lv = QVBoxLayout(s.low); lv.setContentsMargins(0, 0, 0, 0); lv.setSpacing(16)
        t1 = L("Welcome to Echo", "h2", False); t1.setAlignment(Qt.AlignCenter)
        steps = how_it_works(row=True); steps.setMaximumWidth(960)              # what a flashcard is, before anything else
        s.go = QPushButton(tr("Get started")); s.go.setObjectName("pri"); s.go.setCursor(Qt.PointingHandCursor); s.go.clicked.connect(s.next)
        s.go.setMinimumWidth(220); hint = L("or press Enter", "is", False); hint.setAlignment(Qt.AlignCenter)
        lv.addWidget(t1); lv.addSpacing(8); lv.addWidget(steps, 0, Qt.AlignHCenter); lv.addSpacing(12); lv.addWidget(s.go, 0, Qt.AlignHCenter); lv.addWidget(hint)
        s.lfx = QGraphicsOpacityEffect(s.low); s.lfx.setOpacity(0); s.low.setGraphicsEffect(s.lfx)
    def fill1(s):
        """Step two: main language, and personal study or university. Changing the language redraws this step in it."""
        old = s.step2; s.step2 = QWidget(); s.step2.wanted = True
        if old: s.v.replaceWidget(old, s.step2); old.hide(); old.deleteLater()
        else: s.v.insertWidget(2, s.step2)
        lv = QVBoxLayout(s.step2); lv.setContentsMargins(0, 0, 0, 0); lv.setSpacing(8)
        h = L("Make Echo yours", "h2", False); h.setAlignment(Qt.AlignCenter); lv.addWidget(h)
        box = QWidget(); box.setMaximumWidth(860); bv = QVBoxLayout(box); bv.setContentsMargins(0, 0, 0, 0); bv.setSpacing(8)
        bv.addWidget(L("Your main language", "label", False))
        lr = QHBoxLayout(); lr.setSpacing(8); s.langs = QButtonGroup(s.step2)
        for n, code in UI_LANGS:
            b = Choice(n); b.setChecked(code == ui_lang()); s.langs.addButton(b); lr.addWidget(b, 1)
            b.clicked.connect(lambda _=False, c=code: s.pick_lang(c))
        bv.addLayout(lr); bv.addWidget(L("Echo speaks it, listens for it and writes your cards in it.", "is"))
        bv.addSpacing(8); bv.addWidget(L("What are you studying for?", "label", False))
        mr = QHBoxLayout(); mr.setSpacing(8); s.modes = QButtonGroup(s.step2)
        for title, sub, k in (("Personal study", "Anything you're curious about. Friendly cards in plain words, with everyday examples.", "personal"),
                              ("University", "Classes and exams. Precise cards grouped by course, with exam-style questions.", "university")):
            b = Choice(tr(title), tr(sub)); b.setChecked(k == study_mode()); s.modes.addButton(b); mr.addWidget(b, 1)
            b.clicked.connect(lambda _=False, m=k: S.setValue("mode", m))
        bv.addLayout(mr); lv.addWidget(box, 0, Qt.AlignHCenter); lv.addSpacing(8)
        s.go = QPushButton(tr("Start using Echo")); s.go.setObjectName("pri"); s.go.setCursor(Qt.PointingHandCursor); s.go.clicked.connect(s.done)
        s.go.setMinimumWidth(240); lv.addWidget(s.go, 0, Qt.AlignHCenter)
        n = L("You can change both later in Settings.", "is", False); n.setAlignment(Qt.AlignCenter); lv.addWidget(n)
        s.sfx = QGraphicsOpacityEffect(s.step2); s.sfx.setOpacity(1 if old else 0); s.step2.setGraphicsEffect(s.sfx)
        s.step2.show(); s.go.setFocus()
    def pick_lang(s, code):
        S.setValue("ui", code); S.setValue("lang", code); _UI["lang"] = None
        s.fill1(); s.win.rebuild(); s.raise_()                             # the app behind switches language too
    def next(s):
        if s.stage: return
        s.stage, s.t1 = 1, time.monotonic(); s.low.wanted = False; s.low.hide(); s.v.setStretch(0, 5); s.fill1()
    def size(s): return max(70.0, min(s.width(), s.height()) * .2)
    def fly(s, now):
        """Springy flight: toward your pointer while you move it, otherwise a lazy loop around the screen."""
        dt = min(.05, now - s.last); s.last = now; e = now - s.t0; W, H = s.width(), s.height()
        if s.aim is not None and now - s.moved < 2.6: goal = s.aim
        else: goal = QPointF(W * (.5 + .36 * math.sin(e * .37)), H * (.55 + .22 * math.sin(e * .61 + 1)))
        k, d = (14.0, 5.2) if s.aim is not None and now - s.moved < 2.6 else (5.0, 3.2)
        acc = (goal - s.pos) * k - s.vel * d; s.vel += acc * dt; s.pos += s.vel * dt
        s.boo = max(0.0, s.boo - dt * 1.6)
        s.trail.append((QPointF(s.pos), now)); s.trail = [x for x in s.trail if now - x[1] < .45][-24:]
        s.puffs = [q for q in s.puffs if now - q[3] < 1.1]
    def hit(s, pt): return QLineF(pt, s.pos).length() < s.size() * .55
    def tick(s):
        now = time.monotonic(); e = now - s.t0; s.lfx.setOpacity(ease((e - 1.9) / .9))
        if motion(): s.fly(now)
        else: s.pos = QPointF(s.width() * .5, s.height() * .62)
        if s.stage and s.step2 is not None: s.sfx.setOpacity(ease((time.monotonic() - s.t1 - .15) / .5))
        s.update()
    def mouseMoveEvent(s, e):
        pt = e.position(); s.m = QPointF(pt.x() / max(1, s.width()) - .5, pt.y() / max(1, s.height()) - .5)
        s.ptr = QPointF(pt)
        s.aim, s.moved = QPointF(pt.x() + s.size() * .9, pt.y() + s.size() * .35), time.monotonic()   # keeps beside your pointer, not under it
        s.setCursor(Qt.PointingHandCursor if s.hit(pt) else Qt.ArrowCursor); super().mouseMoveEvent(e)
    def mousePressEvent(s, e):
        super().mousePressEvent(e)
        if e.button() == Qt.LeftButton and s.hit(e.position()): s.spook()
    def spook(s):
        """Boo! The mouth opens wide, he hops, and little ghosts puff out."""
        now = time.monotonic(); s.boo = 1.0; s.vel += QPointF(0, -620)
        for i in range(7):
            a = math.radians(-90 + (i - 3) * 30 + random.uniform(-8, 8))
            s.puffs.append((QPointF(s.pos), QPointF(math.cos(a), math.sin(a)) * random.uniform(160, 260), random.uniform(.12, .2), now))
    def keyPressEvent(s, e):
        if e.key() == Qt.Key_B: s.spook()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) or (e.key() == Qt.Key_Space and not s.stage): s.done() if s.stage else s.next()
        elif e.key() == Qt.Key_Escape: s.done()
        else: super().keyPressEvent(e)
    def done(s):
        S.setValue("welcomed", "1"); s.win.rebuild(); s.raise_(); s.close_()
    def gone(s):
        s.tm.stop(); s.win.go(0 if s.win.cards else 1)
    def draw_mascot(s, p, e):
        now = time.monotonic(); z = s.size()
        for pt, t_ in s.trail[::3]:                                       # a faint wake behind him
            a = 1 - (now - t_) / .45; p.setOpacity(s.alpha * .10 * a); p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255))
            p.drawEllipse(pt + QPointF(0, z * .38), z * .22 * a, z * .08 * a)
        for o, v, sz, t_ in s.puffs:                                      # puffs from a "boo!"
            k = (now - t_) / 1.1; pt = o + v * k * (1 - .4 * k); w = z * sz * (1 + .4 * k)
            p.setOpacity(s.alpha * .8 * (1 - k)); p.drawPixmap(QPointF(pt.x() - w / 2, pt.y() - w * .55), sprite(w))
        p.setOpacity(s.alpha)
        tilt = max(-22.0, min(22.0, s.vel.x() * .035)); bob = math.sin(e * 2.2) * z * .03
        st = max(-.12, min(.12, -s.vel.y() * .00018)) + .08 * s.boo * math.sin((1 - s.boo) * 18)   # stretch when rising, wobble on boo
        t = QTransform(); t.translate(s.pos.x(), s.pos.y() + bob); t.rotate(tilt); t.scale(1 - st * .6, 1 + st)
        t.translate(-z / 2, -z * .55); t.scale(z, z * 1.1)
        shadow = QTransform(); shadow.translate(-z * .04, z * .05); p.setOpacity(s.alpha * .35); p.fillPath(shadow.map(t.map(GP)), QColor(0, 0, 0))
        p.setOpacity(s.alpha)
        aim = s.ptr if s.aim is not None and now - s.moved < 2.6 else s.pos + s.vel * .3
        d = aim - s.pos; n = max(1.0, QLineF(QPointF(0, 0), d).length())
        mascot(p, t, (d.x() / n * min(1, n / 120), d.y() / n * min(1, n / 120)), s.boo)
    def backdrop(s):
        """The dark cover and its soft light, drawn once per size."""
        key = (s.width(), s.height(), s.win.isMaximized())
        if s.bgc and s.bgc[0] == key: return s.bgc[1]
        dpr = s.devicePixelRatioF(); pm = QPixmap(int(s.width() * dpr), int(s.height() * dpr)); pm.setDevicePixelRatio(dpr); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); W, H = s.width(), s.height()
        r = 0 if s.win.isMaximized() else RADIUS; path = QPainterPath(); path.addRoundedRect(QRectF(0, 0, W, H).adjusted(.5, .5, -.5, -.5), r, r)
        p.fillPath(path, QColor(8, 8, 9)); glow = QRadialGradient(QPointF(W / 2, H * .34), max(W, H) * .55)
        glow.setColorAt(0, QColor(255, 255, 255, 18)); glow.setColorAt(1, QColor(255, 255, 255, 0)); p.fillPath(path, glow); p.end()
        s.bgc = (key, pm); return pm
    def paintEvent(s, ev):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.SmoothPixmapTransform)
        W, H = s.width(), s.height(); e = time.monotonic() - s.t0
        p.setOpacity(s.alpha); p.drawPixmap(0, 0, s.backdrop())
        r = 0 if s.win.isMaximized() else RADIUS; clip = QPainterPath(); clip.addRoundedRect(QRectF(s.rect()), r, r); p.setClipPath(clip)
        big = max(1.0, min(W / 1160, H / 560))                              # bigger ghosts on a bigger window
        for g in s.gh:                                                     # ghosts rising, swaying, nearer ones bigger and brighter
            d = g["d"]; k = (e * g["sp"] + g["ph"]) % 1; w = (24 + 70 * d) * big
            x = g["x"] * W + math.sin(e * g["sw"] + g["ph"] * 6) * 26 * d - s.m.x() * 40 * d
            y = H + w - k * (H + w * 2.4) - s.m.y() * 24 * d
            p.setOpacity(s.alpha * (.08 + .26 * d) * math.sin(math.pi * k)); p.drawPixmap(QPointF(x - w / 2, y), sprite(w))
        s.draw_mascot(p, e)
        p.setOpacity(s.alpha)
        k2 = ease((time.monotonic() - s.t1) / .7) if s.stage else 0.0      # step two: the word shrinks up out of the way
        i = int(e // s.CYCLE) % len(s.WORDS); le = e % s.CYCLE                  # the word being written right now
        f = QFont("Sacramento"); f.setPixelSize(int(min(H * .34, W * .16) * (1 - .55 * k2)))
        path = QPainterPath(); path.addText(0, 0, f, s.WORDS[i]); br = path.boundingRect()
        p.translate(W / 2 - br.center().x(), H * (.29 - .17 * k2) - br.center().y())
        x = br.left() - 40 + ease(le / 2.3) * (br.width() + 80)               # the pen moves left to right
        a = 1 - ease((le - 3.7) / .6)                                       # then the word fades for the next one
        ink = QLinearGradient(x - 40, 0, x, 0); ink.setColorAt(0, QColor(255, 255, 255, int(255 * a))); ink.setColorAt(1, QColor(255, 255, 255, 0))
        if s.cache[0] != (i, f.pixelSize()):                               # thicken the thin script once per word, like a felt pen
            k = QPainterPathStroker(); k.setWidth(max(1.5, f.pixelSize() * .02)); k.setCapStyle(Qt.RoundCap); k.setJoinStyle(Qt.RoundJoin)
            s.cache = ((i, f.pixelSize()), path.united(k.createStroke(path)).simplified())
        p.fillPath(s.cache[1], QBrush(ink))

SHORTCUTS = [
    ("Everywhere", [([KEYMOD, "1–4"], "Go to a tab"), ([KEYMOD, "Tab"], "Next tab"), ([KEYMOD, "R"], "Talk / stop"),
                    ([KEYMOD, "F"], "Search cards"), ([KEYMOD, "Z"], "Undo delete"), ([KEYMOD, "."], "Fold / open the panel"),
                    ([KEYMOD, "W"], "Hide Echo"), (["?"], "This list")]),
    ("Cards", [(["Space"], "Flip"), (["1", "2"], "Not yet / I knew it"), (["→"], "Skip (Today)"),
               (["← → ↑ ↓"], "Move between cards"), (["Enter"], "Open"), (["Delete"], "Delete (undo-able)"),
               (["Esc"], "Back"), ([KEYMOD, "+  −"], "Card size"), (["F11"], "Maximize / restore")]),
    ("Talking", [(["Hold Space"], "Talk while held"), ([KEYMOD, "Enter"], "Send"), (["S"], "Say your answer (Today)"), (["Esc"], "Stop listening")]),
    ("Mouse and trackpad", [(["Hold ghost"], "Talk while held"), (["Swipe ⇆"], "Change tab"), (["Pinch"], "Card size"), (["Right-click deck"], "Study, exam date, rename"),
                            (["Side buttons"], "Back / forward"), (["Double-click bar"], "Maximize / restore")]),
]

class Sheet(Overlay):
    """Every keyboard shortcut and gesture on one page."""
    def __init__(s, win):
        super().__init__(win)
        v = QVBoxLayout(s); v.setContentsMargins(48, 32, 48, 32); v.setSpacing(8)
        top = QHBoxLayout(); top.addWidget(L("Shortcuts and gestures", "h2", False)); top.addStretch()
        x = QPushButton(tr("Close  ·  Esc")); x.setCursor(Qt.PointingHandCursor); x.clicked.connect(s.close_); top.addWidget(x); v.addLayout(top)
        g = QGridLayout(); g.setHorizontalSpacing(16); g.setVerticalSpacing(8); v.addLayout(g); v.addStretch()
        for c in (1, 3, 5): g.setColumnStretch(c, 1); g.setColumnMinimumWidth(c, 150)
        for c in (2, 4): g.setColumnMinimumWidth(c, 140)
        for col, (title, rows) in enumerate((SHORTCUTS[0], SHORTCUTS[1])):  # three columns of keys and what they do
            g.addWidget(L(title, "section", False), 0, col * 2, 1, 2)
            for r, (ks, what) in enumerate(rows): g.addWidget(keys(*ks), r + 1, col * 2); g.addWidget(L(what, "body", False), r + 1, col * 2 + 1)
        g.addWidget(L(SHORTCUTS[2][0], "section", False), 0, 4, 1, 2)
        n = 1
        for title, rows in SHORTCUTS[2:]:
            if n > 1: g.addWidget(L(title, "section", False), n, 4, 1, 2); n += 1
            for ks, what in rows: g.addWidget(keys(*ks), n, 4); g.addWidget(L(what, "body", False), n, 5); n += 1
    def keyPressEvent(s, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Question, Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space): s.close_()
        else: super().keyPressEvent(e)
    def mouseReleaseEvent(s, e):
        if (e.globalPosition().toPoint() - s.press).manhattanLength() <= 6: s.close_()
    def paintEvent(s, ev):
        p = QPainter(s); p.setRenderHint(QPainter.Antialiasing); s.base(p, QColor(9, 9, 10))

class Gestures(QObject):
    """Trackpad and mouse: swipe sideways to change tab, pinch or Ctrl+scroll to resize cards, side buttons to go back."""
    def __init__(s, win):
        super().__init__(win); s.win, s.acc, s.last, s.cool, s.pinch = win, 0.0, None, 0.0, 0.0
    def ours(s, obj): return isinstance(obj, QWidget) and obj.window() is s.win
    def eventFilter(s, obj, ev):
        t = ev.type()
        if t not in (QEvent.Wheel, QEvent.NativeGesture, QEvent.MouseButtonPress) or not s.ours(obj): return False
        key = (int(t), ev.timestamp())
        if key == s.last: return False                                    # the same event bubbling up to a parent
        s.last = key; now = time.monotonic()
        if t == QEvent.MouseButtonPress:
            if ev.button() == Qt.BackButton: s.win.back(); return True
            if ev.button() == Qt.ForwardButton: s.win.next_tab(1); return True
            return False
        if t == QEvent.NativeGesture:
            g = ev.gestureType()
            if g == Qt.ZoomNativeGesture and s.win.st.currentIndex() == 2:
                s.pinch += ev.value()
                if abs(s.pinch) > .18: s.win.zoom_cards(1 if s.pinch > 0 else -1); s.pinch = 0
                return True
            if g == Qt.SwipeNativeGesture and now > s.cool: s.cool = now + .5; s.win.next_tab(1 if ev.value() < 0 else -1); return True
            return False
        d, px = ev.angleDelta(), ev.pixelDelta()
        if ev.modifiers() & Qt.ControlModifier and s.win.st.currentIndex() == 2:   # Ctrl+scroll, and pinch on Windows / Linux
            if now > s.cool and d.y(): s.cool = now + .18; s.win.zoom_cards(1 if d.y() > 0 else -1)
            return True
        dx, dy = (px.x(), px.y()) if not px.isNull() else (d.x() / 3, d.y() / 3)
        if abs(dx) <= abs(dy) * 1.6 or not dx: return False
        w = obj
        while w is not None:                                              # leave sideways-scrolling things alone
            if isinstance(w, QScrollArea) and w.horizontalScrollBar().maximum() > 0: return False
            w = w.parentWidget()
        if now < s.cool: return True
        s.acc = s.acc + dx if abs(dx) > 0 else 0
        if abs(s.acc) > 140: s.win.next_tab(-1 if s.acc > 0 else 1); s.acc = 0; s.cool = now + .55
        return True

# ---------- the daily card outside the app: start at login, notifications, one copy running ----------
DAILY = [("Off", "off"), ("Open Echo on today's card", "open"), ("Send today's card as a notification", "notify")]
AUTOSTART_WHERE = ("Echo adds itself to your startup apps." if os.name == "nt" else
                   "Echo adds a login item for you." if sys.platform == "darwin" else "Echo adds itself to ~/.config/autostart.")
MAC_AGENT = Path.home() / "Library/LaunchAgents/io.github.lipezwx.echo.plist"
LINUX_AUTO = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "autostart/echo-app.desktop"

def launch_cmd():
    base = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve())]
    return base + ["--daily"]

def autostart(on):
    """Start Echo when you log in (with --daily), using each system's own way of doing it."""
    cmd = launch_cmd()
    if os.name == "nt":
        import winreg, subprocess
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
            if on: winreg.SetValueEx(k, "Echo", 0, winreg.REG_SZ, subprocess.list2cmdline(cmd))
            else:
                try: winreg.DeleteValue(k, "Echo")
                except FileNotFoundError: pass
    elif sys.platform == "darwin":
        import plistlib
        if on:
            MAC_AGENT.parent.mkdir(parents=True, exist_ok=True)
            MAC_AGENT.write_bytes(plistlib.dumps({"Label": "io.github.lipezwx.echo", "ProgramArguments": cmd, "RunAtLoad": True,
                                                  "ProcessType": "Interactive", "LimitLoadToSessionType": "Aqua"}))
        else: MAC_AGENT.unlink(missing_ok=True)
    else:
        if on:
            import shlex
            LINUX_AUTO.parent.mkdir(parents=True, exist_ok=True)
            LINUX_AUTO.write_text("[Desktop Entry]\nType=Application\nName=Echo\nComment=Today's flashcard\nIcon=echo-app\n"
                                  f"Exec={shlex.join(cmd)}\nX-GNOME-Autostart-enabled=true\nTerminal=false\n", encoding="utf-8")
        else: LINUX_AUTO.unlink(missing_ok=True)

def notify(title, body, tray=None, on_click=None):
    """A native notification: Notification Center on macOS, the tray balloon / toast on Windows, notify-send on Linux."""
    import subprocess
    try:
        if sys.platform == "darwin":
            q = lambda x: '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"'
            subprocess.Popen(["osascript", "-e", f"display notification {q(body)} with title {q(title)}"]); return
        if tray is None and QSystemTrayIcon.isSystemTrayAvailable():         # a short-lived icon just for this message
            tray = QSystemTrayIcon(QIcon(logo(64)), QApplication.instance()); tray.show()
            if on_click: tray.messageClicked.connect(on_click)
            QTimer.singleShot(60000, tray.deleteLater)
        if tray is not None and tray.supportsMessages(): tray.showMessage(title, body, QIcon(logo(64)), 15000); return
        if sys.platform.startswith("linux") and shutil.which("notify-send"): subprocess.Popen(["notify-send", "-a", "Echo", title, body])
    except Exception as e: log(f"notification failed: {e}")

PIPE = "echo-app-" + re.sub(r"\W", "", os.environ.get("USER") or os.environ.get("USERNAME") or "me")
def already_running(msg):
    """If Echo is already open, hand it the message (show / daily) and say so."""
    from PySide6.QtNetwork import QLocalSocket
    k = QLocalSocket(); k.connectToServer(PIPE)
    if not k.waitForConnected(300): return False
    k.write(msg.encode()); k.flush(); k.waitForBytesWritten(300); k.disconnectFromServer(); return True

def listen(w):
    from PySide6.QtNetwork import QLocalServer
    QLocalServer.removeServer(PIPE); srv = QLocalServer(w); srv.listen(PIPE)
    def got():
        c = srv.nextPendingConnection(); c.waitForReadyRead(300); m = bytes(c.readAll()).decode(errors="ignore")
        if m == "daily": w.notify_today() if cfg("daily", "off") == "notify" else w.bring(0)
        else: w.bring()
    srv.newConnection.connect(got); w._srv = srv

# ---------- the window ----------
class Win(QMainWindow):
    """A wide floating panel that sits at the bottom of the screen."""
    TOP, GRIP, MIN_W, MIN_H = Dock.H + 16, 8, 900, 480                   # folded height (just the dock), resize grip, smallest size
    def __init__(s):
        super().__init__(); s.setWindowTitle("Echo"); s.cards = load_cards()
        s.pin, s.collapsed, s.blurred, s.full_h = cfg("pin", "1") != "0", False, False, 620
        s.drag, s.cur, s.hooked, s.ai_warm = None, None, None, False
        s.hold = threading.Event()                                       # set while you wait on the AI: background work pauses
        fl = Qt.FramelessWindowHint | Qt.Window
        if s.pin: fl |= Qt.WindowStaysOnTopHint
        s.setWindowFlags(fl); s.setAttribute(Qt.WA_TranslucentBackground); s.resize(1160, s.full_h); s.setMinimumSize(s.MIN_W, s.MIN_H)
        s.fr = Frame(s); s.setCentralWidget(s.fr)
        s.lay = QVBoxLayout(s.fr); s.lay.setContentsMargins(8, 8, 8, 8); s.lay.setSpacing(0); s.bar = s.st = s.dk = None; s.scale = 1.0
        s.build()
        s.tl = QFrame(s.fr); s.tl.setObjectName("toast"); s.tl.setAttribute(Qt.WA_StyledBackground); s.tl.setMinimumHeight(42); th = QHBoxLayout(s.tl); th.setContentsMargins(18, 7, 8, 7); th.setSpacing(8)
        s.tlt = QLabel(); s.tlt.setObjectName("toastt"); s.tlb = QPushButton(tr("Undo")); s.tlb.setObjectName("toastb"); s.tlb.setCursor(Qt.PointingHandCursor)
        s.tlb.clicked.connect(s.undo); th.addWidget(s.tlt); th.addWidget(s.tlb); s.tl.hide(); s.undo_buf = None
        s.tlh = QTimer(s); s.tlh.setSingleShot(True); s.tlh.timeout.connect(s.tl.hide)
        s.tray = None; s.quitting = False; s.tray_sync()
        s._fit = QTimer(s); s._fit.setSingleShot(True); s._fit.setInterval(120); s._fit.timeout.connect(s.fit)   # after resizing settles
        s.day = QTimer(s); s.day.timeout.connect(lambda: s.notify_today()); s.day.start(10 * 60 * 1000)   # a new day while running
        QShortcut(QKeySequence("Ctrl+Z"), s, s.undo)
        for i in range(4): QShortcut(QKeySequence(f"Ctrl+{i + 1}"), s, lambda i=i: s.go(i))
        QShortcut(QKeySequence("Ctrl+R"), s, s.record); QShortcut(QKeySequence("Ctrl+N"), s, lambda: s.go(1))
        QShortcut(QKeySequence("Ctrl+F"), s, s.find); QShortcut(QKeySequence("Ctrl+."), s, s.collapse)
        QShortcut(QKeySequence("Ctrl+Tab"), s, lambda: s.next_tab(1)); QShortcut(QKeySequence("Ctrl+Shift+Tab"), s, lambda: s.next_tab(-1))
        QShortcut(QKeySequence("Ctrl+W"), s, s.hide_win); QShortcut(QKeySequence("Ctrl+Q"), s, s.quit_all)
        for k in ("?", "F1", "Ctrl+/"): QShortcut(QKeySequence(k), s, s.help)
        for k, d in (("Ctrl+=", 1), ("Ctrl++", 1), ("Ctrl+-", -1)): QShortcut(QKeySequence(k), s, lambda d=d: s.zoom_cards(d))
        QShortcut(QKeySequence("Ctrl+0"), s, lambda: s.zoom_cards(0, reset=True))
        for k in ("F11", "Ctrl+Shift+M"): QShortcut(QKeySequence(k), s, s.toggle_max)
        Tile.zoom(int(cfg("tile", "1"))); s.gest = Gestures(s); QApplication.instance().installEventFilter(s.gest); s.over = None
        s.go(0)
        QTimer.singleShot(1500, lambda: setattr(s, "_warm", Job(whisper)) or s._warm.start())   # load voice model in the background
        QTimer.singleShot(6000, lambda: s.warm_ai() if engine() == "local" else None)   # and the built-in AI
        QTimer.singleShot(9000, s.enrich)                                  # questions a card was still waiting for last time
    def build(s):
        """Make the top strip, the four pages and the dock. Run again to switch language or study mode on the spot."""
        at = s.st.currentIndex() if s.st else 0
        for w in (s.bar, s.st, s.dk):
            if w: s.lay.removeWidget(w); w.hide(); w.deleteLater()
        s.st = QStackedWidget(); s.pages = [Today(s), Capture(s), Library(s), Setup(s)]
        for p in s.pages: s.st.addWidget(p)
        s.bar = Toolbar(s); s.dk = DockRow(s); s.tabs = s.dk.tabs
        s.lay.addWidget(s.bar); s.lay.addWidget(s.st, 1); s.lay.addWidget(s.dk)
        if hasattr(s, "tl"): s.tl.raise_()
        if s.over is not None if hasattr(s, "over") else False: s.over.raise_()
        s.fit(); s.go(at, slide=False)
    def rebuild(s):
        _UI["lang"] = None; s.build()
    def fit(s):
        """Make text and controls bigger on big windows (like maximized), and keep lines from getting too long."""
        h, w = s.height(), s.width()
        k = 1.0 if h < 680 else 1.12 if h < 860 else 1.24
        if w > 2200: k = max(k, 1.3)
        if s.st: s.st.setContentsMargins(max(0, (w - 1900) // 2), 0, max(0, (w - 1900) // 2), 0)
        if k == s.scale: return
        s.scale = k; Tile.ui = k; Tile.zoom(int(cfg("tile", "1")))
        QApplication.instance().setStyleSheet(scaled(QSS, k))
        if s.st:
            s.pages[1].mic.resize_to(int(Mic.SZ * k))
            if s.st.currentIndex() == 2: s.pages[2].refresh(s.cards)
    def set_profile(s, mode=None, lang=None):
        """Personal or university, and the main language: saved, then the whole window is rebuilt in place."""
        if mode: S.setValue("mode", mode)
        if lang:
            S.setValue("ui", lang); S.setValue("lang", lang)                 # Echo also listens for this language
        s.rebuild()
    def toggle_max(s):
        if s.collapsed: s.collapse(False)
        s.showNormal() if s.isMaximized() else s.showMaximized()
        S.setValue("max", "1" if s.isMaximized() else "0")
        QTimer.singleShot(60, lambda: (s.glass_apply(), [l.update() for l in s.findChildren(Lights)]))
    def changeEvent(s, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange: s.fr.invalidate()
    def tint(s):
        """How see-through the panel is: very when the OS blurs behind it, a little when it can't, not at all with glass off."""
        return 255 if cfg("glass", "1") == "0" else 222 if s.blurred else 246
    def glass_apply(s): s.blurred = blur_behind(s, cfg("glass", "1") != "0"); s.fr.invalidate()
    def dock(s):
        """Where you left it last time; otherwise bottom-centre on the screen."""
        try: x, y, w, h = (int(n) for n in str(cfg("geo")).split(","))
        except ValueError: x = None
        if x is not None and QGuiApplication.screenAt(QRect(x, y, w, h).center()):
            s.resize(max(w, s.MIN_W), max(h, s.MIN_H)); s.move(x, y); return
        g = (s.screen() or QGuiApplication.primaryScreen()).availableGeometry(); w = min(s.width(), g.width() - 48)
        s.resize(w, s.height()); s.move(g.x() + (g.width() - w) // 2, g.y() + g.height() - s.height() - 22)
    def closeEvent(s, e):
        if not s.isMaximized(): S.setValue("geo", f"{s.x()},{s.y()},{s.width()},{s.full_h if s.collapsed else s.height()}")
        if s.tray and not s.quitting:                                     # keep running in the tray for tomorrow's card
            e.ignore(); s.hide()
            if not S.value("tray_told"): S.setValue("tray_told", "1"); s.notify(tr("Echo is still here"), tr("It keeps running in the tray to show each day's card. Quit it from the tray icon."))
            return
        super().closeEvent(e); QApplication.quit()
    def quit_all(s): s.quitting = True; s.close()
    def bring(s, page=None):
        """Show the window and put it in front, optionally on a page."""
        s.showMaximized() if s.isMaximized() or cfg("max") == "1" else s.showNormal(); s.raise_(); s.activateWindow(); s.hook()
        if page is not None: s.go(page)
        QTimer.singleShot(80, s.glass_apply)
    def tray_sync(s):
        """A tray / menu bar icon when Echo should stay running: with daily reminders on."""
        want = cfg("remind", "1") != "0" and QSystemTrayIcon.isSystemTrayAvailable()
        if want and not s.tray:
            s.tray = QSystemTrayIcon(QIcon(logo(64)), s); s.tray.setToolTip(tr("Echo"))
            m = QMenu(); m.addAction(tr("Today's card"), lambda: s.bring(0)); m.addAction(tr("Talk to Echo"), lambda: (s.bring(), s.record()))
            m.addAction(tr("My cards"), lambda: s.bring(2)); m.addSeparator(); m.addAction(tr("Quit Echo"), s.quit_all); s.tray.setContextMenu(m); s._tm = m
            s.tray.activated.connect(lambda r: s.bring(0) if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
            s.tray.messageClicked.connect(lambda: s.bring(0)); s.tray.show()
        elif not want and s.tray: s.tray.hide(); s.tray.deleteLater(); s.tray = None
    def notify(s, title, body):
        notify(title, body, s.tray, lambda: s.bring(0))
    def notify_today(s, force=False):
        """Once a day: today's card as a notification, unless the window is already showing it."""
        today = datetime.date.today().isoformat()
        if not force and (S.value("notified") == today or cfg("daily", "off") == "off" or (s.isVisible() and s.isActiveWindow())): return False
        c = daily_card(s.cards)
        if not c: return False
        S.setValue("notified", today); s.notify(f"Echo · {c['title']}", f"{c['front']}\n" + tr("Open Echo to see the answer.")); return True
    def regroup(s):
        if not s.cards: s.toast("No cards to sort yet"); return
        s.toast("Sorting your cards…"); s._rg = Job(regroup, [dict(c) for c in s.cards])
        def done(m):
            for c in s.cards:
                if c["id"] in m: c["topic"] = m[c["id"]]
            save_cards(s.cards); s.pages[2].blobs.clear(); s.toast(tr("Sorted into {n} topics", n=len(set(m.values())))); s.go(2)
        s._rg.ok.connect(done); s._rg.fail.connect(lambda e: s.toast("The AI couldn't sort them. Try again later")); s._rg.start()
    def rate(s, i, knew):
        """You said whether you knew a card: schedule when it comes back, then on to the next one."""
        c = next((c for c in s.cards if c["id"] == i), None)
        if not c: return
        n = rate(c, knew); save_cards(s.cards); s.pages[2].blobs.pop(i, None); s.pages[0].refresh(s.cards)
        s.toast(tr("Nice. Back in {n} days", n=n) if knew else "No problem. It comes back tomorrow")
    def seen(s, i):
        """Count a review (flipped to the answer, or opened), for 'Least reviewed'."""
        c = next((c for c in s.cards if c["id"] == i), None)
        if c: c["seen"] = c.get("seen", 0) + 1; c["last"] = time.time(); s.pages[2].blobs.pop(i, None); save_cards(s.cards)
    def set_cat(s, i, name):
        c = next((c for c in s.cards if c["id"] == i), None)
        if not c: return
        if name: c["cat"] = name
        else: c.pop("cat", None)
        save_cards(s.cards); s.pages[2].blobs.pop(i, None); s.pages[2].refresh(s.cards); s.toast(tr("Moved to {g}", g=tr(group_of(c))))
    def set_pin(s, on):
        s.pin = on; S.setValue("pin", "1" if on else "0"); s.setWindowFlag(Qt.WindowStaysOnTopHint, on); s._fx = None
        s.show(); s.hook(); QTimer.singleShot(80, s.glass_apply)          # changing a window flag re-creates the native window

    # --- resizing from any edge or corner. Watching the native window sees the mouse even over buttons and text.
    def hook(s):
        wh = s.windowHandle()
        if wh is not None and wh is not s.hooked: wh.installEventFilter(s); s.hooked = wh
    def resizing(s): return s.drag is not None
    def edges_at(s, p):
        if s.isMaximized() or s.isFullScreen(): return Qt.Edge(0)
        e, g = Qt.Edge(0), s.GRIP
        if p.x() < g: e |= Qt.LeftEdge
        if p.x() >= s.width() - g: e |= Qt.RightEdge
        if not s.collapsed:
            if p.y() < g: e |= Qt.TopEdge
            if p.y() >= s.height() - g: e |= Qt.BottomEdge
        return e
    def hover(s, e):
        L_, R, T, B = Qt.LeftEdge, Qt.RightEdge, Qt.TopEdge, Qt.BottomEdge
        shape = (Qt.SizeFDiagCursor if e in (L_ | T, R | B) else Qt.SizeBDiagCursor if e in (R | T, L_ | B)
                 else Qt.SizeHorCursor if e in (L_, R) else Qt.SizeVerCursor if e in (T, B) else None)
        if shape == s.cur: return
        if s.cur is not None: QApplication.restoreOverrideCursor()
        if shape is not None: QApplication.setOverrideCursor(QCursor(shape))
        s.cur = shape
    def eventFilter(s, obj, ev):
        t = ev.type()
        if t == QEvent.MouseMove:
            if s.drag: s.drag_to(ev.globalPosition().toPoint()); return True
            if not ev.buttons(): s.hover(s.edges_at(ev.position().toPoint()))
        elif t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
            e = s.edges_at(ev.position().toPoint())
            if e:
                if not s.windowHandle().startSystemResize(e):               # macOS and some Linux setups say no: resize by hand
                    s.drag = (e, ev.globalPosition().toPoint(), s.geometry())
                return True
        elif t == QEvent.MouseButtonRelease and s.drag:
            s.drag = None; s.fr.update(); return True
        elif t == QEvent.Leave and not s.drag: s.hover(Qt.Edge(0))
        return False
    def drag_to(s, gp):
        e, g0, r0 = s.drag; d = gp - g0; r = QRect(r0); mw, mh = s.minimumWidth(), s.minimumHeight()
        if e & Qt.LeftEdge: r.setLeft(min(r0.left() + d.x(), r0.right() - mw + 1))
        if e & Qt.RightEdge: r.setRight(max(r0.right() + d.x(), r0.left() + mw - 1))
        if e & Qt.TopEdge: r.setTop(min(r0.top() + d.y(), r0.bottom() - mh + 1))
        if e & Qt.BottomEdge: r.setBottom(max(r0.bottom() + d.y(), r0.top() + mh - 1))
        s.setGeometry(r)

    def collapse(s, on=None):
        """Fold the panel down to just its dock (and back), keeping its bottom edge where it is."""
        on = (not s.collapsed) if on is None else on
        if on == s.collapsed: return
        if on and s.isMaximized(): s.showNormal(); S.setValue("max", "0")
        bottom = s.y() + s.height(); s.collapsed = on
        if on: s.full_h = s.height(); s.st.hide(); s.bar.hide(); s.dk.fold(True); s.setMinimumHeight(0); s.setFixedHeight(s.TOP); s.move(s.x(), bottom - s.TOP)
        else:
            s.dk.fold(False); s.setMinimumHeight(s.MIN_H); s.setMaximumHeight(16777215); s.bar.show(); s.st.show(); s.resize(s.width(), s.full_h); s.move(s.x(), bottom - s.full_h)
        s.tl.hide()
        for l in s.findChildren(Lights): l.update()
    def warm_ai(s):
        """Load the built-in AI in the background the first time it might be needed, so the first card is quick."""
        if s.ai_warm or not local_file(): return                         # from source, the first card downloads it instead
        s.ai_warm = True; s._ai = Job(prime_local); s._ai.fail.connect(lambda e: setattr(s, "ai_warm", False)); s._ai.start()
    def rec_ui(s, live=False, sec=0, busy=False, lv=0.0):
        s.dk.rec.state(live=live, busy=busy, lv=lv, sec=sec)
    def record(s):
        """The record button: on Today, while Echo is listening to your answer, it stops that; everywhere else it talks to Echo."""
        t = s.pages[0]
        if t.rec.on and not s.collapsed and s.st.currentIndex() == 0: t.listen(); return
        if s.pages[1].busy: return
        s.go(1); s.pages[1].toggle()
    def find(s): s.go(2); s.pages[2].close_card(); s.pages[2].search.setFocus(); s.pages[2].search.selectAll()
    def resizeEvent(s, e):
        super().resizeEvent(e)
        if getattr(s, "over", None) is not None: s.over.setGeometry(s.fr.rect())
        if s.st: s._fit.start() if hasattr(s, "_fit") else None
    def overlay(s, kind):
        if s.over is not None and s.over.isVisible(): s.over.close_(); return
        if s.collapsed: s.collapse(False)
        s.over = kind(s)
    def welcome(s): s.overlay(Hello)
    def help(s): s.overlay(Sheet)
    def next_tab(s, d): s.go((s.st.currentIndex() + d) % 4)
    def back(s):
        """Mouse back button / Esc-like: close the open card, else the previous tab."""
        if s.over is not None and s.over.isVisible(): s.over.close_()
        elif s.st.currentIndex() == 2 and s.pages[2].sel: s.pages[2].close_card()
        else: s.next_tab(-1)
    def zoom_cards(s, d, reset=False):
        k = 1 if reset else max(0, min(len(Tile.SIZES) - 1, int(cfg("tile", "1")) + d))
        S.setValue("tile", str(k)); Tile.zoom(k)
        if s.st.currentIndex() != 2: s.go(2)
        else: s.pages[2].refresh(s.cards)
        s.toast(["Small cards", "Medium cards", "Large cards", "Extra large cards"][k])
    def hide_win(s):
        if s.tray: s.hide()
        else: s.showMinimized()
    def go(s, i, open_id=None, slide=True):
        if s.collapsed: s.collapse(False)
        was = s.st.currentIndex()
        s.tabs.select(i); s.st.setCurrentIndex(i)
        if i == 0: s.pages[0].extra = False; s.pages[0].deck = None; s.pages[0].refresh(s.cards)
        if i == 1:                                                         # empty box: keys go to the page, so Space talks
            cap = s.pages[1]
            if cap.tx.toPlainText().strip() and not cap.tx.isReadOnly(): cap.tx.setFocus()
            else: cap.setFocus()
            if engine() == "local": s.warm_ai()
        if i == 2:
            if not open_id: s.pages[2].sel = None; s.pages[2].fresh = set(); s.pages[2].cat = None
            s.pages[2].refresh(s.cards, open_id)
        if i == 3: s.pages[3].refresh()
        if slide and i != was and motion() and s.isVisible():                # the new page glides in from the side it's on
            pg = s.st.widget(i); a = QPropertyAnimation(pg, b"pos", s); a.setDuration(240); a.setEasingCurve(QEasingCurve.OutCubic)
            a.setStartValue(QPoint(36 if i > was else -36, 0)); a.setEndValue(QPoint(0, 0)); a.start(); s._slide = a
    def toast(s, msg, undo=False):
        s.tlt.setText(tr(msg)); s.tlb.setVisible(undo); s.tl.layout().setContentsMargins(18, 7, 8 if undo else 18, 7); s.tl.adjustSize()
        end = QPoint((s.fr.width() - s.tl.width()) // 2, s.dk.y() + Dock.TOP - s.tl.height() - 12)   # just above the dock
        if motion() and not s.tl.isVisible():                               # slides up into place
            a = QPropertyAnimation(s.tl, b"pos", s); a.setDuration(220); a.setEasingCurve(QEasingCurve.OutCubic)
            a.setStartValue(end + QPoint(0, 18)); a.setEndValue(end); s.tl.move(end + QPoint(0, 18)); a.start(); s._ta = a
        else: s.tl.move(end)
        s.tl.show(); s.tl.raise_(); s.tlh.start(6000 if undo else 2600)
    def add(s, c, msg="Card saved"): s.cards.insert(0, c); save_cards(s.cards); s.go(2, c["id"]); s.toast(msg)
    def add_cards(s, new):
        """Save new cards without leaving the page (cards from notes arrive a few at a time)."""
        for c in reversed(new): s.cards.insert(0, c)
        if new: save_cards(s.cards)
    def study(s, deck, extra=False):
        """Review one deck on Today (or everything, with deck None)."""
        s.go(0); t = s.pages[0]; t.deck, t.extra = deck, extra; t.refresh(s.cards)
    def enrich(s):
        """Write the "go deeper" questions for new cards in the background, a card at a time, pausing while you wait on the AI."""
        if getattr(s, "_deep", None) is not None and s._deep.isRunning(): return
        todo = [dict(c) for c in s.cards if c.get("q_pending")]
        if not todo: return
        s._deep = Job(deepen_all, todo, s.hold, steps=True); s._deep.step.connect(s.deepened)
        s._deep.ok.connect(lambda _: QTimer.singleShot(800, s.enrich)); s._deep.fail.connect(lambda e: log(f"questions: {e}")); s._deep.start()
    def deepened(s, r):
        i, qs = r; c = next((c for c in s.cards if c["id"] == i), None)
        if not c: return
        c.pop("q_pending", None)
        if qs: c["questions"] = qs
        save_cards(s.cards); s.pages[2].blobs.pop(i, None); t, lib = s.pages[0], s.pages[2]
        if t.c and t.c["id"] == i and t.shown: t.c = c; t.reveal(again=True)
        if lib.sel == i and s.st.currentIndex() == 2: lib.refresh(s.cards)
    def handle(s, r):
        """Do what the broker decided."""
        a, q, cap = r["action"], r.get("query", ""), s.pages[1]
        if a == "cards":
            new = r.get("cards") or []
            s.add_cards(new); n = len(new)
            simple = all(c.get("simple") for c in new); fixed = any(c.get("fix") for c in new)
            if n == 1: s.go(2, new[0]["id"])
            else: s.go(2); s.pages[2].refresh(s.cards, fresh=[c["id"] for c in new])
            s.toast("The AI couldn't answer, so I made a simple card" if simple and n == 1 else
                    "Saved. Echo spotted a mix-up: see “Heads up”" if fixed else
                    tr("{n} cards saved", n=n) if n > 1 else tr("Card saved in {g}", g=tr(group_of(new[0]))))
            s.enrich()
        elif a == "notes":
            ids = r.get("ids") or []
            if not ids: cap.say("I couldn't find anything to make cards from in those notes."); return
            s.go(2); s.pages[2].refresh(s.cards, fresh=ids); s.toast(tr("{n} cards from your notes", n=len(ids))); s.enrich()
        elif a == "search": s.go(2); s.pages[2].find(q); s.toast(tr("Cards about “{q}”", q=q) if q else "All your cards")
        elif a in ("open", "delete"):
            c = best_match(s.cards, q)
            if not c: cap.say(tr("I couldn't find a card about “{q}”.", q=q) if q else "I couldn't find that card."); return
            if a == "delete": s.delete(c["id"])                             # Undo is right there in the message
            else: s.go(2, c["id"])
        elif a == "today": s.go(0)
        else: cap.say(r.get("reply") or "I couldn't answer that just now. You can still keep it as a card.", asked=(r.get("items") or [""])[0])
    def delete(s, i):
        k = next((n for n, c in enumerate(s.cards) if c["id"] == i), None)
        if k is None: return
        s.undo_buf = (k, s.cards.pop(k)); save_cards(s.cards); lib = s.pages[2]; lib.sel = None
        s.go(2) if s.st.currentIndex() != 2 else lib.refresh(s.cards); s.toast(tr("Deleted “{t}”", t=s.undo_buf[1]['title']), undo=True)
    def undo(s):
        if not s.undo_buf: return
        k, c = s.undo_buf; s.undo_buf = None; s.cards.insert(min(k, len(s.cards)), c); save_cards(s.cards)
        s.go(2, c["id"]); s.toast("Card is back")

def load_fonts():
    for f in (HERE / "fonts").glob("*.ttf"): QFontDatabase.addApplicationFont(str(f))

def selftest(wav, out):
    """Used by the build: transcribe a WAV file and write the text, so CI proves voice works inside the .exe."""
    import wave, numpy as np
    with wave.open(wav) as w:
        f = QAudioFormat(); f.setSampleRate(w.getframerate()); f.setChannelCount(w.getnchannels()); f.setSampleFormat(QAudioFormat.Int16)
        a = to_16k_mono(w.readframes(w.getnframes()), f)
    Path(out).write_text(transcribe(a), encoding="utf-8")

def cardtest(out):
    """Used by the build: make a card with the built-in AI inside the packaged app, and time it.
    Writes what happened, including any error and the end of the log, so a failure is easy to read."""
    import traceback
    said = "Photosynthesis is how plants turn sunlight, water and carbon dioxide into sugar and oxygen."
    res, errs = {}, []
    t0 = time.time()
    try: prime_local()
    except Exception: errs.append("prime: " + traceback.format_exc()[-1500:])
    res["load_seconds"] = round(time.time() - t0, 1)
    t1 = time.time()
    try: raw = ask_local(said, cards_sys(), MULTI, 900); res["raw"] = raw[:1500]
    except Exception: errs.append("ask: " + traceback.format_exc()[-1500:])
    res["raw_seconds"] = round(time.time() - t1, 1)
    t2 = time.time(); cs = make_cards(said); res["card_seconds"] = round(time.time() - t2, 1)
    res.update({k: v for k, v in cs[0].items()}); res["n_cards"] = len(cs)
    t5 = time.time()                                                       # the "go deeper" questions, written after the card
    try: res["questions"] = cs[0].get("questions") or deepen(cs[0])
    except Exception: errs.append("deepen: " + traceback.format_exc()[-1500:])
    res["questions_seconds"] = round(time.time() - t5, 1)
    t6 = time.time()                                                       # checking a spoken answer said in other words, and a wrong one
    try:
        res["grade_right"] = grade(cs[0], "plants use light to make their own food, sugar, and they give off oxygen")
        res["grade_wrong"] = grade(cs[0], "it is when animals sleep through the winter")
    except Exception: errs.append("grade: " + traceback.format_exc()[-1500:])
    res["grade_seconds"] = round(time.time() - t6, 1)
    t7 = time.time(); mix = make_cards("Summer is hot because the Earth gets much closer to the Sun in summer.")   # a mistake to catch, unlike the example's
    res["fix"] = mix[0].get("fix", ""); res["fix_back"] = mix[0].get("back", ""); res["fix_seconds"] = round(time.time() - t7, 1)
    res["fix_on_correct"] = cs[0].get("fix", "")                           # should stay empty: that note was right
    try: res["broker"] = route("Delete my card about black holes", [{"id": "x", "title": "Black holes", "front": "", "source": ""}])["action"]
    except Exception: errs.append("router: " + traceback.format_exc()[-1500:])
    t3 = time.time()
    try: res["answer"] = answer("What is the capital of France?")
    except Exception: errs.append("answer: " + traceback.format_exc()[-1500:])
    res["answer_seconds"] = round(time.time() - t3, 1)
    t4 = time.time(); two = make_cards("Mitochondria make ATP, the energy cells run on. Separately, the French Revolution began in 1789.")
    res["two_topics"] = [c["title"] for c in two]; res["two_seconds"] = round(time.time() - t4, 1)
    try: res["log"] = (DATA / "echo.log").read_text(encoding="utf-8")[-2000:]
    except OSError: res["log"] = ""
    res["errors"] = errs
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")

if __name__ == "__main__":
    for flag, n, fn in (("--selftest", 4, selftest), ("--cardtest", 3, cardtest)):   # build checks: never show an error dialog
        if len(sys.argv) == n and sys.argv[1] == flag:
            try: fn(*sys.argv[2:]); sys.exit(0)
            except Exception as e:
                Path(sys.argv[-1]).write_text(f"error: {e!r}", encoding="utf-8"); sys.exit(1)
    daily = "--daily" in sys.argv
    app = QApplication(sys.argv); app.setApplicationName("Echo"); app.setQuitOnLastWindowClosed(False)
    if already_running("daily" if daily else "show"): sys.exit(0)
    load_fonts(); app.setFont(QFont("Inter", 12)); app.setStyleSheet(QSS); app.setWindowIcon(QIcon(logo(256)))
    w = Win(); w.dock(); listen(w); mode = cfg("daily", "off")
    if daily and mode == "notify":                                         # started at login: just the notification
        def first():
            sent = w.notify_today(force=True)
            if not w.tray: QTimer.singleShot(60000 if sent else 0, lambda: None if w.isVisible() else app.quit())
        QTimer.singleShot(3000, first)                                     # give the desktop a moment to finish logging in
    elif daily and mode == "off": sys.exit(0)                              # a leftover login item: do nothing
    else:
        w.bring(0 if daily else None)
        if cfg("welcomed") != "1": QTimer.singleShot(250, w.welcome)
    sys.exit(app.exec())
