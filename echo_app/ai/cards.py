"""Making cards, the go-deeper questions, checking a spoken answer, and short answers to questions."""

import json, re, time
from echo_app.ai.engines import engines
from echo_app.ai.prompts import (
    ANSWER,
    DSCHEMA,
    GRADE,
    GSCHEMA,
    IDK,
    MULTI,
    NOTES,
    REGROUP,
    RSCHEMA,
    card_text,
    cards_sys,
    deep_sys,
    exactly,
    tune,
)
from echo_app.ai.text import (
    offline_card,
    overlap,
    parse,
    plain_words,
    read_questions,
    sentences,
    split_notes,
    stamp,
    strip_md,
    tidy,
)
from echo_app.config import log
from echo_app.srs import GENERAL


def regroup(cards):
    """Ask the AI for a topic for every card at once. Returns {card id: topic}."""
    titles = [c["title"] for c in cards]
    for name, ask in engines():
        try:
            raw = re.sub(
                r"<think>.*?</think>",
                "",
                ask(
                    "\n".join(f"{i + 1}. {x}" for i, x in enumerate(titles)),
                    tune(REGROUP, cards=False),
                    RSCHEMA,
                    40 + 12 * len(titles),
                ),
                flags=re.S,
            )
            tops = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))["topics"]
            if len(tops) >= len(titles):
                return {c["id"]: " ".join(tidy(str(x)).split()[:2]) or GENERAL for c, x in zip(cards, tops)}
        except Exception as e:
            log(f"{name} regroup failed: {e}")
    raise RuntimeError("the AI couldn't sort the cards")


def read_cards(raw, text, name):
    """Every complete card in a reply; a broken one is dropped, not the whole reply."""
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
    o = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
    out = []
    for c in o.get("cards", [])[:5]:
        try:
            out.append({**parse(json.dumps(c, ensure_ascii=False), text), "by": name})
        except Exception:
            pass
    return out, [str(t).strip() for t in o.get("topics", []) if str(t).strip()][:5]


def make_cards(text, notes=False):
    """One AI call that may return several cards: one per topic the user talked about. Never fails.
    The AI names the topics first; any topic it named but didn't write a card for gets one in a second, shorter call.
    notes: the text is a passage of study notes (the instructions stay the same, so the AI's memory of them is reused).
    """
    sys_ = cards_sys()
    for name, ask in engines():
        try:
            t0 = time.time()
            out, topics = read_cards(ask((NOTES + text) if notes else text, sys_, MULTI, 900), text, name)
            words = lambda t: {w for w in re.findall(r"\w+", t.lower()) if len(w) > 2}
            missing = [t for t in topics if not any(words(t) & words(c["title"] + " " + c["front"]) for c in out)]
            if out and missing:
                more, _ = read_cards(
                    ask(
                        f"Write one card for each of these topics, in this order: {'; '.join(missing)}.\n\n"
                        f"{'The notes' if notes else 'The user said'}: {text}",
                        sys_,
                        exactly(len(missing)),
                        260 * len(missing),
                    ),
                    text,
                    name,
                )
                out += more
            seen = set()
            out = [c for c in out if not (c["title"].lower() in seen or seen.add(c["title"].lower()))]  # no twins
            if out:
                log(f"{len(out)} card(s) by {name} in {time.time() - t0:.1f}s")
                return out
        except Exception as e:
            log(f"{name} AI failed: {e}")
    return [offline_card(text)]


def deepen(c):
    """The three "go deeper" questions for a card: recall, why, use. [] if no AI could write them."""
    for name, ask in engines():
        try:
            raw = re.sub(r"<think>.*?</think>", "", ask(card_text(c), deep_sys(), DSCHEMA, 320), flags=re.S)
            qs = read_questions(json.loads(re.search(r"\{.*\}", raw, re.S).group(0)).get("questions"))
            if len(qs) == 3:
                return qs
        except Exception as e:
            log(f"{name} questions failed: {e}")
    return []


def grade(c, said):
    """How a spoken or typed answer compares with the card: right, close or wrong, and one line of feedback.
    Clear cases are decided at once; otherwise one short AI call (about 40 words of output)."""
    said = " ".join(str(said).split())
    low = said.lower().strip(" .!?¡¿")
    if not low or re.match(IDK, low):
        return {"verdict": "wrong", "feedback": "", "said": said}
    cov = overlap(said, c["back"])
    if cov >= 0.8 and len(set(plain_words(c["back"]))) >= 2:
        return {"verdict": "right", "feedback": "", "said": said}
    text = f"Card question: {c['front']}\nCorrect answer: {c['back']}\nStudent's answer: {said}"
    for name, ask in engines():
        try:
            raw = re.sub(r"<think>.*?</think>", "", ask(text, tune(GRADE, cards=False), GSCHEMA, 90), flags=re.S)
            o = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
            v = str(o.get("verdict", "")).lower().strip()
            if v in ("right", "close", "wrong"):
                if v == "wrong" and cov >= 0.6:
                    v = "close"  # most of the key words are there: never plain wrong
                return {
                    "verdict": v,
                    "feedback": sentences(strip_md(o.get("feedback", "")), 1),
                    "said": said,
                    "by": name,
                }
        except Exception as e:
            log(f"{name} grading failed: {e}")
    return {"verdict": "right" if cov >= 0.6 else "close" if cov >= 0.3 else "wrong", "feedback": "", "said": said}


def deepen_all(cards, hold, emit):
    """The "go deeper" questions for each card, one at a time; waits whenever you're waiting on the AI yourself."""
    for c in cards:
        while hold.is_set():
            time.sleep(0.25)
        emit((c["id"], deepen(c)))
    return len(cards)


def make_from_notes(text, stop, emit):
    """Cards from long notes, a passage at a time; each passage's cards are handed over as soon as they're written."""
    parts, n = split_notes(text), 0
    for i, part in enumerate(parts):
        if stop.is_set():
            break
        new = [c for c in make_cards(part, notes=True) if not c.get("simple")]
        n += len(new)
        emit({"part": i + 1, "of": len(parts), "cards": stamp(new, part[:400]), "total": n})
    return {"action": "notes", "n": n, "parts": len(parts), "stopped": stop.is_set()}


def answer(text):
    """A short answer to a question. Empty if no AI could answer."""
    for name, ask in engines():
        try:
            t = strip_md(re.sub(r"<think>.*?</think>", "", ask(text, tune(ANSWER, cards=False), None, 180), flags=re.S))
            t = sentences(t.strip().strip('"'), 3)
            if t:
                return t
        except Exception as e:
            log(f"{name} answer failed: {e}")
    return ""


def keep(question, reply):
    """Turn a question and its answer into cards."""
    return stamp(make_cards(f"{question.strip()} {reply.strip()}".strip()), question)
