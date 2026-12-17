"""What you said and what to do with it: commands by rule, questions answered, the rest becomes cards."""

import re
from echo_app.ai.cards import answer, make_cards
from echo_app.ai.text import STOP, stamp

# ---------- what you said, and what to do with it: commands instantly by rule, questions answered, everything else becomes cards ----------
# A command has to start with its verb ("delete the card on…", "can you find my cards about…") and is at most 12 words, so a fact
# like "antibodies remove germs" stays a note. Open and delete also need a card that matches, or the word "card" in what you said.
LEAD = (
    r"^(?:(?:hey|ok|okay|oi|olá|ola|hola)\s+)?(?:echo\W+)?(?:(?:please|por favor|can you|could you|would you|will you|pode|podes|"
    r"você pode|voce pode|puedes|podrías|podrias|i want to|i'd like to|i would like to|let's|quero|queria|gostaria de|quiero|me gustaría)\s+)?"
)
RULES = [
    (
        "today",
        r"(?:show (?:me )?)?(?:today'?s card|the card of the day|card of the day|review(?: my cards)?|let'?s review|(?:o )?card do dia|"
        r"(?:o )?cart[aã]o de hoje|revisar|revis[aã]o|(?:la )?tarjeta (?:de hoy|del d[ií]a)|repasar)\b",
    ),
    ("delete", r"(?:delete|remove|erase|get rid of|apag\w*|exclu\w*|remov\w*|borr\w*|elimin\w*)\b"),
    ("open", r"(?:open|show me|abr\w*|mostr\w*|mu[eé]strame|ens[eé][nñ]ame)\b"),
    ("search", r"(?:find|search(?: for)?|look for|look up|list|procur\w*|busc\w*|encontr\w*|list\w*)\b"),
]
CARDS_RE = r"(?:card|cards|flashcards?|cart[aã]o|cart[oõ]es|tarjetas?)"
CARDWORD, PLURAL = r"\b" + CARDS_RE + r"\b", r"\b(?:cards|flashcards|cart[oõ]es|tarjetas)\b"
MAKE = (
    r"\b(?:make|create|give me|write|cri\w*|fa[cçz]\w*|gera\w*|haz|hac\w*|crea\w*|escrev\w*|escrib\w*)\s+(?:me\s+)?"
    r"(?:a |an |some |one |\d+ |um |uma |uns |umas |alguns |algumas |una |unos |unas )?(?:new |nov[oa]s? |nuev[oa]s? )?"
    + CARDS_RE
    + r"\b"
)
QWORDS = (
    r"(what|why|how|who|when|where|which|is|are|can|could|does|do|did|should|o que|por ?que|como|quem|quando|onde|qual|quais|"
    r"qu[eé]|c[oó]mo|qui[eé]n|cu[aá]ndo|d[oó]nde|cu[aá]l|por qu[eé])\b"
)
ASKS = (
    r"(?:explain|tell me|describe|define|list|find|look up|calculate|solve|translate|explica\w*|me (?:diga|fala|conta|explica)|"
    r"defin\w*|descrev\w*|calcul\w*|resolv\w*|traduz\w*|dime|cu[eé]ntame|describ\w*|traduc\w*)\b"
)
FILLER = (
    r"\b(?:the|a|an|my|one|card|cards|flashcards?|about|on|of|called|named|for|o|os|as|meu|meus|minha|minhas|um|uma|cart\w*|"
    r"sobre|de|do|da|dos|das|el|la|los|las|mi|mis|una|tarjetas?)\b"
)


def lead_off(text):
    """What you said, in lower case, without "hey Echo, can you…" in front."""
    low = " ".join(text.lower().split()).strip(" .!?¡¿")
    return low, low[re.match(LEAD, low).end() :]


def command(text, cards=()):
    """Find, open, delete or today's card, worked out without AI so it happens at once. None when it isn't a command."""
    low, rest = lead_off(text)
    if len(low.split()) > 12:
        return None
    for act, pat in RULES:
        m = re.match(pat, rest)
        if not m:
            continue
        q = " ".join(re.sub(FILLER, " ", rest[m.end() :]).split())
        if act == "today":
            if len(q.split()) <= 2:
                return {"action": "today", "query": "", "reply": "", "items": []}
            continue
        if not (re.search(CARDWORD, low) or (q and best_match(cards, q))):
            continue
        if act == "open" and (not q or re.search(PLURAL, low)):
            act = "search"  # "show me my cards about…" is a list
        return {"action": act, "query": q, "reply": "", "items": []}
    return None


def is_question(text):
    """A question, or a request for an answer ("explain…", "tell me…")."""
    low, rest = lead_off(text)
    return text.strip().endswith("?") or bool(re.match(QWORDS, rest) or re.match(ASKS, rest))


def route(text, cards=()):
    """Decide what to do with what you said, and do the slow part (the AI) here on the worker thread."""
    r = command(text, cards)
    if r:
        return r
    if is_question(text) and not re.search(
        MAKE, text.lower()
    ):  # a question: a short answer, and you choose whether to keep it
        return {"action": "answer", "reply": answer(text), "query": "", "items": [text]}
    return {
        "action": "cards",
        "items": [text],
        "reply": "",
        "query": "",
        "cards": stamp(make_cards(text), text),
    }  # a note: one card per topic


def best_match(cards, q):
    """The card whose title and text share the most words with q."""
    words = {w for w in re.findall(r"\w+", q.lower()) if len(w) > 2 and w not in STOP}
    if not words:
        return None

    def score(c):
        t = set(re.findall(r"\w+", c["title"].lower()))
        body = set(re.findall(r"\w+", (c["front"] + " " + c.get("source", "")).lower()))
        return 3 * len(words & t) + len(words & body)

    c = max(cards, key=score, default=None)
    return c if c and score(c) > 0 else None
