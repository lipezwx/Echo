import Foundation
#if canImport(FoundationModels)
import FoundationModels
#endif

/// Apple Intelligence, running on the iPhone itself: offline and private (iPhone 15 Pro or newer, iOS 26).
/// Guided generation returns real Swift values, so a card never comes back broken.
enum OnDevice {
    static var isAvailable: Bool {
        #if canImport(FoundationModels)
        if #available(iOS 26.0, *) {
            if case .available = SystemLanguageModel.default.availability { return true }
        }
        #endif
        return false
    }

    static func prewarm() {
        #if canImport(FoundationModels)
        if #available(iOS 26.0, *), isAvailable {
            LanguageModelSession(instructions: Prompts.tune(Prompts.card)).prewarm()
        }
        #endif
    }

    static func cards(for text: String) async throws -> [Card] {
        #if canImport(FoundationModels)
        if #available(iOS 26.0, *) {
            let session = LanguageModelSession(instructions: Prompts.tune(Prompts.card))
            let out = try await session.respond(to: text, generating: GenCards.self, options: GenerationOptions(temperature: 0.3)).content
            return out.cards.prefix(5).map { g in
                Card(title: Clean.title(g.title, fallback: text), topic: Clean.topic(g.topic), front: g.front, back: g.back, reasoning: g.reasoning,
                     questions: g.questions.prefix(3).map { QA(q: $0.q, a: $0.a) }, source: text, by: "on-device")
            }
        }
        #endif
        throw AIError.unavailable
    }

    static func route(_ text: String) async throws -> Route {
        #if canImport(FoundationModels)
        if #available(iOS 26.0, *) {
            let session = LanguageModelSession(instructions: Prompts.tune(Prompts.broker))
            let r = try await session.respond(to: text, generating: GenRoute.self, options: GenerationOptions(temperature: 0.2)).content
            return Route(action: r.action.rawValue, items: Array(r.items.prefix(5)), query: r.query, reply: r.reply)
        }
        #endif
        throw AIError.unavailable
    }
}

#if canImport(FoundationModels)
@available(iOS 26.0, *)
@Generable
struct GenQA {
    @Guide(description: "A question")
    var q: String
    @Guide(description: "Its short answer")
    var a: String
}

@available(iOS 26.0, *)
@Generable
struct GenCard {
    @Guide(description: "The main topic as a short name of 1 to 4 words, never a sentence or a question")
    var title: String
    @Guide(description: "The broad subject, 1 or 2 words, like Biology or Finance (or the university course)")
    var topic: String
    @Guide(description: "One clear question about the key idea; the back answers exactly this")
    var front: String
    @Guide(description: "The answer in one short sentence, at most 20 words")
    var back: String
    @Guide(description: "Why it is true, in 1 or 2 short sentences, at most 40 words")
    var reasoning: String
    @Guide(description: "Exactly 3: recall a fact, explain why, use it in a real situation", .count(3))
    var questions: [GenQA]
}

@available(iOS 26.0, *)
@Generable
struct GenCards {
    @Guide(description: "One card per clearly different topic the user talked about, at most 5")
    var cards: [GenCard]
}

@available(iOS 26.0, *)
@Generable
enum GenAction: String {
    case cards, search, open, delete, today, answer
}

@available(iOS 26.0, *)
@Generable
struct GenRoute {
    @Guide(description: "What the user wants")
    var action: GenAction
    @Guide(description: "For cards: 1 to 5 separate notes to remember, one per topic, each self-contained")
    var items: [String]
    @Guide(description: "For search, open and delete: the words that name the card or topic")
    var query: String
    @Guide(description: "One short sentence for the user; for answer, the answer itself")
    var reply: String
}
#endif
