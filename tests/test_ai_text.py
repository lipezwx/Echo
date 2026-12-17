from echo_app.ai import router, text


def test_topic_without_ai():
    assert text.topic("Photosynthesis is how plants make sugar from light.") == "Photosynthesis"
    assert text.topic("black holes bend light. black holes are dense.") == "Black holes"


def test_parse_keeps_cards_short():
    raw = (
        '<think>hmm</think>{"title": "the Tides", "topic": "Earth science", "back": "The Moon. Its gravity pulls the sea. More.", '
        '"front": "What causes tides", "reasoning": "a. b. c. d.", "fix": "none"}'
    )
    c = text.parse(raw, "tides")
    assert c["title"] == "Tides" and c["front"].endswith("?")
    assert c["back"] == "The Moon. Its gravity pulls the sea." and "fix" not in c and c["q_pending"]


def test_overlap_and_split_notes():
    assert text.overlap("plants make sugar", "Plants make sugar from light") > 0.5
    parts = text.split_notes(("A sentence that is long enough to count. " * 40 + "\n\n") * 3, size=300)
    assert parts and all(len(p) <= 320 for p in parts)


def test_router_commands_need_a_card():
    cards = [{"id": "x", "title": "Black holes", "front": "What is a black hole?", "source": ""}]
    assert router.command("delete my card about black holes", cards)["action"] == "delete"
    assert router.command("show me my cards about chemistry", cards)["action"] == "search"
    assert router.command("antibodies remove germs", cards) is None
    assert router.command("let's review")["action"] == "today"
    assert router.is_question("why is the sky blue")
