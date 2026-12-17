"""Reading and saving your cards."""

import json
from echo_app.config import CARDS


def load_cards():
    try:
        return json.loads(CARDS.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_cards(c):
    CARDS.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
