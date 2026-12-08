import Foundation

/// The same instructions the desktop app gives its AI, so cards come out the same on both.
enum Prompts {
    static let card = """
    You are a study coach. The user says something they want to remember. Find the main topic and make a flashcard that teaches it well. \
    If they talk about several clearly different topics, make one card per topic, at most 5. If the user got a fact wrong, give the correct fact. \
    Plain text only, no markdown. Reply ONLY with JSON: {"cards": [ one or more of {"title": the main topic as a short name of 1 to 4 words, \
    like "Photosynthesis" or "Compound interest". A name, never a sentence or a question.
     "topic": the broad subject the card belongs to, 1 or 2 words, like "Biology", "Finance", "History" or "Programming",
     "front": one clear question about the key idea,
     "back": the answer in 1 or 2 short sentences,
     "reasoning": why it is true, explained simply step by step, 80 to 140 words,
     "questions": exactly 3 items {"q": question, "a": answer}: first recall a fact, then explain why, then use it in a real situation}]}
    """

    static let broker = """
    You are Echo's assistant inside a flashcard app. The user just spoke (speech to text, so expect small transcription errors). \
    Decide what they want and reply ONLY with JSON:
    {"action": one of "cards", "search", "open", "delete", "today", "answer",
     "items": only for "cards": a list of 1 to 5 separate things to remember, one per topic, each rewritten as a short self-contained note keeping every fact,
     "query": for "search", "open" and "delete": the few words that name the card or topic,
     "reply": one short sentence for the user; for "answer" this is the answer itself, 1 to 3 sentences}
    Choose "cards" when the user explains facts or ideas, or asks for cards about topics. "search" when they want to find or list cards. \
    "open" for one specific card. "delete" to remove a card. "today" for today's card or to review. "answer" for a question without a card. Plain text only.
    """

    static let languageNames = ["en": "English", "pt": "Brazilian Portuguese", "es": "Spanish"]

    /// Who the cards are for (personal study or university) and which language to write in.
    static func tune(_ base: String) -> String {
        var extra: [String] = []
        if Shared.mode == "university" {
            extra.append("The user is a university student. Be precise and use the correct technical terms, include the key definition, formula or rule, "
                + "and make the questions exam-style: one recall, one application, one that asks why or compares. "
                + "For the topic, use the name of the university course or subject, like Calculus I, Organic Chemistry or Microeconomics.")
        } else {
            extra.append("The user studies on their own for fun. Keep it friendly and plain, with an everyday example.")
        }
        if let lang = languageNames[Shared.defaults.string(forKey: "ui") ?? "en"] {
            extra.append("Write everything in \(lang), unless the user clearly speaks another language.")
        }
        return base + "\n" + extra.joined(separator: " ")
    }
}
