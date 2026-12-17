"""Reading and tidying what the AI writes, and making a card without AI when none can answer."""

import json, re, time, unicodedata, uuid
from pathlib import Path
from echo_app.srs import GENERAL

STOP = set(
    """a an the and or but so of to in on at for with by from as is are was were be been being it its this that these those there
i you we they he she me my your our their what which who how why when where about into than then also just very really can will would
learned learn remember know think today about thing things something way ways
o os um uma uns umas de do da dos das e ou mas em no na nos nas por pelo pela para com que é são foi era ser se eu você nós eles elas ele
ela isso esse essa este esta aquilo como porque quando onde muito mais também aprendi lembrar coisa
el los la las un unos unas y del al en con es son fue era yo tú usted nosotros ellos esto eso este esta cómo porque cuando donde muy
más también aprendí recordar cosa""".split()
)
STOP_PLAIN = {"".join(ch for ch in unicodedata.normalize("NFKD", w) if not unicodedata.combining(ch)) for w in STOP}
VERB = r"(?:is|are|was|were|means|turns|makes|helps|works|é|são|foi|significa|transforma|faz|ajuda|es|son|fue|convierte|hace)"


def tidy(t):
    t = re.sub(r"^[\s\"'“”‘’«»(]+|[\s\"'“”‘’«».,;:!?)]+$", "", str(t)).strip()
    t = re.sub(r"^(?:the|a|an|o|a|os|as|um|uma|el|la|los|las)\s+", "", t, flags=re.I)
    t = " ".join(t.split()[:4])
    return t[:1].upper() + t[1:]


def topic(text):
    """The main topic of a thought, without AI: the subject of the first 'X is ...' sentence, else the most repeated word."""
    m = re.match(r"\s*(?:(?:the|a|an|o|os|as|el|la|los|las)\s+)?([^\W\d_][\w' -]{1,40}?)\s+" + VERB + r"\b", text, re.I)
    if m and len(m.group(1).split()) <= 4 and m.group(1).split()[0].lower() not in STOP:
        return tidy(m.group(1))
    toks = re.findall(r"[^\W\d_][\w'-]+|[.,;:!?]", text)
    ok = [t if t.lower() not in STOP and len(t) > 2 and t[0].isalpha() else None for t in toks]
    if not any(ok):
        return tidy(" ".join(text.split()[:3])) or "Note"
    seen = {}  # count words and two-word phrases ("black holes")
    for i, w in enumerate(ok):
        if not w:
            continue
        for k, v in (
            (w.lower(), w),
            ((w + " " + ok[i + 1]).lower(), w + " " + ok[i + 1]) if i + 1 < len(ok) and ok[i + 1] else (None, None),
        ):
            if k:
                seen.setdefault(k, [0, i, v, len(v.split())])
                seen[k][0] += 1
    return tidy(max(seen.values(), key=lambda x: (x[0] + (x[3] - 1) * 0.5 * (x[0] > 1), -x[1]))[2])


def offline_card(text):
    s = [x for x in re.split(r"(?<=[.!?])\s+", text.strip()) if x]
    t = topic(text)
    return {
        "title": t,
        "front": f"What do you remember about {t.lower() if t.split()[0].islower() else t}?",
        "back": " ".join(s[:2]) or text,
        "reasoning": "\n".join(s) or text,
        "questions": [
            {"q": f"Can you explain {t} in one sentence?", "a": s[0] if s else text},
            {"q": "Why does it matter?", "a": s[1] if len(s) > 1 else "Think about where you'd use it."},
            {"q": "What's one real example?", "a": s[2] if len(s) > 2 else "Think of a situation from your day."},
        ],
        "simple": True,
        "topic": GENERAL,
    }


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


NOFIX = re.compile(
    r"^\W*(?:none|n/?a|nothing|no|nada|nenhum\w*|ningun\w*|-+)\W*$|\b(?:no (?:mistakes?|errors?)|nothing (?:was )?wrong|"
    r"(?:was|is|were) (?:right|correct)|nada (?:de )?errado|sem erros?|estava cert\w*|est[aá] cert\w*|sin errores|"
    r"era correct\w*|estaba bien|est[aá] bien)\b",
    re.I,
)


def clean_fix(t):
    """The AI's note on a mistake you made, or "" when it only says there was none."""
    t = sentences(strip_md(t or ""), 2).strip()
    return "" if len(t) < 12 or NOFIX.search(t) else t


def read_questions(o):
    return [
        {"q": as_question(strip_md(x.get("q", ""))), "a": sentences(strip_md(x.get("a", "")), 2)}
        for x in (o if isinstance(o, list) else [])
        if isinstance(x, dict) and x.get("q") and x.get("a")
    ][:3]


def parse(raw, text):
    """Read the card out of a model's reply, check it's complete, and keep it as short as a flashcard should be.
    Its "go deeper" questions usually come later (q_pending); a reply that already has all three keeps them."""
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
    o = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    for k in ("front", "back", "reasoning"):
        o[k] = strip_md(o.get(k, ""))
    o["front"], o["back"], o["reasoning"] = (
        as_question(o["front"]),
        sentences(o["back"], 2),
        sentences(o["reasoning"], 3),
    )
    if not (o["front"] and o["back"]):
        raise ValueError("the card came back incomplete")
    qs = read_questions(o.get("questions"))
    out = {
        "title": tidy(strip_md(o.get("title", ""))) or topic(text),
        "topic": " ".join(tidy(strip_md(o.get("topic") or "")).split()[:2]) or GENERAL,
        "front": o["front"],
        "back": o["back"],
        "reasoning": o["reasoning"],
        "questions": qs if len(qs) == 3 else [],
    }
    if not out["questions"]:
        out["q_pending"] = True
    fix = clean_fix(o.get("fix"))
    if fix:
        out["fix"] = fix
    return out


def plain_words(t):
    t = "".join(ch for ch in unicodedata.normalize("NFKD", str(t).lower()) if not unicodedata.combining(ch))
    return [w for w in re.findall(r"[a-z0-9]+", t) if len(w) > 2 and w not in STOP_PLAIN]


def overlap(said, ref):
    """How much of the answer's key words you said, 0 to 1 (a word counts if its first 5 letters match: plurals, verb forms)."""
    want, got = set(plain_words(ref)), {w[:5] for w in plain_words(said)}
    return sum(1 for w in want if w[:5] in got) / len(want) if want else 0.0


def split_notes(text, size=900):
    """Long notes in passages of about `size` characters, cut between paragraphs or sentences."""
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n|\n(?=\s*(?:[-*•]|\d+[.)])\s)", str(text)) if p.strip()]
    out, cur = [], ""
    for p in paras:
        while len(p) > size:
            cut = max(p.rfind(". ", 0, size), p.rfind("? ", 0, size), p.rfind("! ", 0, size))
            cut = cut + 1 if cut > size // 3 else size
            if cur:
                out.append(cur)
                cur = ""
            out.append(p[:cut].strip())
            p = p[cut:].strip()
        if cur and len(cur) + len(p) + 1 > size:
            out.append(cur)
            cur = p
        else:
            cur = (cur + "\n" + p).strip()
    if cur:
        out.append(cur)
    return [x for x in out if len(x) >= 40][:30]


def read_notes(path):
    """The text of a notes file you dropped in: .txt, .md or .pdf."""
    p = Path(path)
    if p.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        t = "\n\n".join((pg.extract_text() or "") for pg in PdfReader(str(p)).pages[:80])
    else:
        t = p.read_text(encoding="utf-8", errors="ignore")
    return t.strip()[:60000]


def stamp(new, source):
    return [
        {"id": uuid.uuid4().hex, "created": time.time() + i * 1e-3, "source": source, **c} for i, c in enumerate(new)
    ]
