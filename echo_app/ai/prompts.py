"""What Echo asks the AI: one card spec for every AI, with finished examples per language."""

import json
from echo_app.config import cfg
from echo_app.i18n import ui_lang
from echo_app.srs import study_mode

# One card spec for every AI, so cards look the same whichever one wrote them. Short on purpose: a flashcard you can answer
# in your head is the one that sticks. The AI writes the answer before the question: settling the one key fact first is what
# keeps a small model's question precise (Matuschak's rules for good prompts: focused, precise, effortful, context-free).
# The three "go deeper" questions are written afterwards, in the background, so a new card shows up sooner
# (the build's card test times both: about 30% sooner on Linux and 40% on Windows with the built-in AI).
SYS = (
    "You write flashcards. The user tells you something they want to remember. Make one flashcard for each different topic "
    'they talk about, at most 5: one topic is one card, two unrelated topics are two cards. First list the topics in "topics", '
    "then write one card for each. A good card asks about one idea, has exactly one right answer, and makes you think instead of guess. "
    "Write each card in this order:\n"
    "- title: the topic as a short name of 1 to 4 words, like Photosynthesis or Compound interest. Never a sentence or a question.\n"
    "- topic: the broad subject, 1 or 2 words, like Biology, Finance, History or Programming.\n"
    "- back: first decide the one key fact worth remembering and write it as the answer, in one short sentence of at most 20 words.\n"
    "- front: then one clear question whose answer is exactly the back. It must make sense on its own, without the user's words, "
    "and must not give the answer away. Never a yes or no question.\n"
    "- reasoning: why it is true, in 1 or 2 short sentences, at most 40 words.\n"
    '- fix: if the user said something wrong or mixed up, say what was wrong and the right fact in one short sentence. Otherwise "".\n'
    "Use the facts the user gave, but never repeat a mistake: the card teaches the right fact. Add only well-known facts that help. "
    "If you are not sure about something, leave it out. Plain text, no markdown. Reply ONLY with JSON, like this example."
)
EXAMPLE = {  # finished cards per language, two topics in, two cards out: small models copy an example far better than they follow rules
    "en": (
        "Compound interest means you earn interest on your interest, so savings grow faster over time. Also, I think the wind is what causes ocean tides.",
        [
            {
                "title": "Compound interest",
                "topic": "Finance",
                "back": "You also earn interest on the interest you already got, not only on what you saved.",
                "front": "Why does compound interest grow faster than simple interest?",
                "reasoning": "Each year the interest joins the balance, so next year's interest is worked out on a bigger amount.",
                "fix": "",
            },
            {
                "title": "Tides",
                "topic": "Earth science",
                "back": "Mostly the Moon's gravity pulling on Earth's oceans.",
                "front": "What causes ocean tides?",
                "reasoning": "The Moon pulls hardest on the water closest to it, so the ocean bulges toward it as Earth turns.",
                "fix": "Tides aren't caused by the wind: they come from the Moon's gravity.",
            },
        ],
    ),
    "pt": (
        "Juros compostos são quando você ganha juros sobre os juros, então a poupança cresce mais rápido com o tempo. Além disso, acho que o vento é o que causa as marés.",
        [
            {
                "title": "Juros compostos",
                "topic": "Finanças",
                "back": "Você ganha juros também sobre os juros que já recebeu, não só sobre o que guardou.",
                "front": "Por que os juros compostos crescem mais rápido que os juros simples?",
                "reasoning": "Todo ano os juros entram no saldo, então os juros do ano seguinte são calculados sobre um valor maior.",
                "fix": "",
            },
            {
                "title": "Marés",
                "topic": "Ciências da Terra",
                "back": "Principalmente a gravidade da Lua puxando os oceanos da Terra.",
                "front": "O que causa as marés do oceano?",
                "reasoning": "A Lua puxa com mais força a água mais próxima dela, então o oceano se eleva na direção dela enquanto a Terra gira.",
                "fix": "As marés não são causadas pelo vento: elas vêm da gravidade da Lua.",
            },
        ],
    ),
    "es": (
        "El interés compuesto es cuando ganas intereses sobre tus intereses, así que los ahorros crecen más rápido con el tiempo. Además, creo que el viento es lo que causa las mareas.",
        [
            {
                "title": "Interés compuesto",
                "topic": "Finanzas",
                "back": "También ganas intereses sobre los intereses que ya recibiste, no solo sobre lo que ahorraste.",
                "front": "¿Por qué el interés compuesto crece más rápido que el interés simple?",
                "reasoning": "Cada año los intereses se suman al saldo, así que los del año siguiente se calculan sobre una cantidad mayor.",
                "fix": "",
            },
            {
                "title": "Mareas",
                "topic": "Ciencias de la Tierra",
                "back": "Sobre todo la gravedad de la Luna tirando de los océanos de la Tierra.",
                "front": "¿Qué causa las mareas del océano?",
                "reasoning": "La Luna atrae con más fuerza el agua más cercana, así que el océano se eleva hacia ella mientras la Tierra gira.",
                "fix": "Las mareas no las causa el viento: vienen de la gravedad de la Luna.",
            },
        ],
    ),
}
SCHEMA = {
    "type": "object",
    "required": ["title", "topic", "back", "front", "reasoning", "fix"],
    "properties": {  # written in this order
        "title": {"type": "string"},
        "topic": {"type": "string"},
        "back": {"type": "string"},
        "front": {"type": "string"},
        "reasoning": {"type": "string"},
        "fix": {"type": "string"},
    },
}
QSCHEMA = {
    "type": "array",
    "minItems": 3,
    "maxItems": 3,
    "items": {
        "type": "object",
        "required": ["q", "a"],
        "properties": {"q": {"type": "string"}, "a": {"type": "string"}},
    },
}
# "Go deeper": three questions written right after the card, while you read it
DEEP = (
    "You help someone study a flashcard. Write exactly 3 short questions with short answers that go deeper than the card: "
    "first recall a related fact, then ask why it is true, then ask how to use it in real life. Each answer is one short sentence. "
    "Plain text, no markdown. Reply ONLY with JSON, like this example."
)
DSCHEMA = {"type": "object", "required": ["questions"], "properties": {"questions": QSCHEMA}}
DEEP_EX = {
    "en": [
        {"q": "Which body causes most of the tides?", "a": "The Moon."},
        {"q": "Why does the ocean bulge toward the Moon?", "a": "Its gravity pulls hardest on the nearest water."},
        {"q": "Why do tide times change from day to day?", "a": "The Moon rises about 50 minutes later each day."},
    ],
    "pt": [
        {"q": "Qual astro causa a maior parte das marés?", "a": "A Lua."},
        {
            "q": "Por que o oceano se eleva em direção à Lua?",
            "a": "A gravidade dela puxa mais forte a água mais próxima.",
        },
        {
            "q": "Por que o horário das marés muda a cada dia?",
            "a": "A Lua nasce cerca de 50 minutos mais tarde a cada dia.",
        },
    ],
    "es": [
        {"q": "¿Qué astro causa la mayor parte de las mareas?", "a": "La Luna."},
        {"q": "¿Por qué el océano se eleva hacia la Luna?", "a": "Su gravedad atrae más fuerte el agua más cercana."},
        {
            "q": "¿Por qué cambia la hora de las mareas cada día?",
            "a": "La Luna sale unos 50 minutos más tarde cada día.",
        },
    ],
}
# Say or type the answer before flipping: producing it beats reading it (the production effect), and Echo tells you how close you were
GRADE = (
    "You check a student's answer to a flashcard. The answer may come from speech turned into text, so ignore spelling and small slips. "
    'verdict: "right" if it means the same as the correct answer, even in other words or with less detail; "close" if it is partly '
    'right or misses the key point; "wrong" if it is wrong, empty or about something else. feedback: one short sentence to the student, '
    "in the language of the card: what they got right, or the one thing they missed. Don't repeat the whole answer. Plain text. "
    'Reply ONLY with JSON, like {"verdict": "close", "feedback": "You named the energy, but the key word is ATP."}'
)
GSCHEMA = {
    "type": "object",
    "required": ["verdict", "feedback"],
    "properties": {"verdict": {"type": "string", "enum": ["right", "close", "wrong"]}, "feedback": {"type": "string"}},
}
IDK = (
    r"^(?:i\s+)?(?:don'?t|do not|dunno)\b.*\bknow|^(?:no idea|not sure|pass|skip)\b|^n[aã]o (?:sei|fa[cç]o ideia|lembro)|^sei l[aá]|"
    r"^no (?:s[eé]|lo s[eé]|me acuerdo|tengo idea)|^ni idea"
)
# Notes, a PDF or a long text: cut into passages, a few cards each
NOTES = (
    "These are the user's study notes. Make one card for each key idea worth remembering in them: a definition, a cause, a rule, "
    "a formula or a step. Skip examples, stories and filler. At most 5 cards.\n\nNotes:\n"
)
NOTE_FILES = (".txt", ".md", ".markdown", ".text", ".pdf")
LANG_NAMES = {"en": "English", "pt": "Brazilian Portuguese", "es": "Spanish"}


def tune(sys_, cards=True, kind=None):
    """Add who the cards are for and which language to write in to an AI instruction. kind: cards, deep (questions) or plain."""
    kind, extra = kind or ("cards" if cards else "plain"), []
    if study_mode() == "university":
        extra.append(
            "The user is a university student. Be precise and use the correct technical terms"
            + {
                "cards": ", and put the key definition, formula or rule on the back. For the topic, use the name of the university course, "
                "like Calculus I, Organic Chemistry or Microeconomics.",
                "deep": ", and make the questions exam-style: one recall, one application, one that asks why or compares.",
            }.get(kind, ".")
        )
    else:
        extra.append(
            "The user studies on their own for fun. Keep it friendly and plain"
            + (", with an everyday example." if kind != "plain" else ".")
        )
    lang = LANG_NAMES.get(cfg("ui", "en"))
    if lang:
        extra.append(f"Write everything in {lang}, unless the user clearly speaks another language.")
    return sys_ + "\n" + " ".join(extra)


REGROUP = (
    "Sort these flashcard titles into broad subjects of 1 or 2 words, like Biology, Finance, History or Programming. "
    "Reuse the same subject for related cards and keep the number of subjects small. "
    'Reply ONLY with JSON: {"topics": [one subject per title, in the same order]}'
)
RSCHEMA = {
    "type": "object",
    "required": ["topics"],
    "properties": {"topics": {"type": "array", "items": {"type": "string"}}},
}


def cards_sys():
    """The instructions for making cards, with a finished example in your language, for your study mode."""
    said, cards = EXAMPLE.get(ui_lang(), EXAMPLE["en"])
    ex = {"topics": [c["title"] for c in cards], "cards": cards}
    return tune(SYS) + f"\n\nExample. The user said: {said}\nYou reply: " + json.dumps(ex, ensure_ascii=False)


# The topics come first: naming them before writing anything is what gets a small model to make two cards for two things
MULTI = {
    "type": "object",
    "required": ["topics", "cards"],
    "properties": {
        "topics": {"type": "array", "minItems": 1, "maxItems": 5, "items": {"type": "string"}},
        "cards": {"type": "array", "minItems": 1, "maxItems": 5, "items": SCHEMA},
    },
}


def exactly(n):
    """A card list held to exactly n cards: a small model can name two topics and then stop after one card."""
    return {
        "type": "object",
        "required": ["cards"],
        "properties": {"cards": {"type": "array", "minItems": n, "maxItems": n, "items": SCHEMA}},
    }


def card_text(c):
    return f"{c['title']}. Question: {c['front']} Answer: {c['back']} Why: {c.get('reasoning', '')}"


def deep_sys():
    lang = ui_lang()
    ex = EXAMPLE.get(lang, EXAMPLE["en"])[1][1]
    return (
        tune(DEEP, kind="deep")
        + f"\n\nExample card: {card_text(ex)}\nYou reply: "
        + json.dumps({"questions": DEEP_EX.get(lang, DEEP_EX["en"])}, ensure_ascii=False)
    )


ANSWER = (
    "You are Echo, a friendly study helper. Answer the user's question in 1 to 3 short sentences, in plain words. "
    "Plain text only, no markdown, no lists. If you are not sure, say so in a few words instead of guessing."
)
