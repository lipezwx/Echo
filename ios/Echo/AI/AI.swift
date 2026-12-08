import Foundation

enum AIError: Error { case unavailable, badKey, badAnswer }

/// What the user wants, decided from what they said.
struct Route {
    var action: String          // cards, search, open, delete, today, answer
    var items: [String] = []
    var query: String = ""
    var reply: String = ""
    var cards: [Card] = []
}

/// Which AI makes the cards. Automatic: Apple Intelligence on this iPhone, then any connected key, then simple cards.
enum Engine: String, CaseIterable, Identifiable {
    case auto, onDevice, claude, chatgpt, gemini, simple
    var id: String { rawValue }
    var label: String {
        switch self {
        case .auto: return tr("Automatic")
        case .onDevice: return tr("On this iPhone") + " · Apple Intelligence"
        case .claude: return "Claude"
        case .chatgpt: return "ChatGPT"
        case .gemini: return "Gemini"
        case .simple: return tr("Simple cards, no AI")
        }
    }
    static var current: Engine { Engine(rawValue: Shared.defaults.string(forKey: "engine") ?? "auto") ?? .auto }
}

enum AI {
    /// The AIs to try, in order. If one fails, the next steps in; the last resort is a simple card, so it never fails.
    static var chain: [Engine] {
        var out: [Engine] = []
        switch Engine.current {
        case .simple: return []
        case .auto: break
        case .onDevice: out.append(.onDevice)
        case .claude, .chatgpt, .gemini: out.append(Engine.current)
        }
        if OnDevice.isAvailable, !out.contains(.onDevice) { out.append(.onDevice) }
        for c in Cloud.allCases where c.isConnected {
            if let e = Engine(rawValue: c.rawValue), !out.contains(e) { out.append(e) }
        }
        return out.filter { $0 != .onDevice || OnDevice.isAvailable }
    }

    static var engineName: String {
        guard let e = chain.first else { return tr("Simple cards, no AI") }
        if let c = Cloud(rawValue: e.rawValue) { return "\(c.name) · \(c.model ?? "")" }
        return "Apple Intelligence"
    }

    /// Plain notes become cards in one AI call; commands and questions are understood first.
    static func handle(_ text: String, smart: Bool = true) async -> Route {
        if !smart || Rules.isPlainNote(text) { return Route(action: "cards", items: [text], cards: await makeCards(text)) }
        var r = await route(text)
        if r.action == "cards" {
            var all: [Card] = []
            for item in (r.items.isEmpty ? [text] : r.items) { all += await makeCards(item) }
            r.cards = all
        }
        return r
    }

    static func makeCards(_ text: String) async -> [Card] {
        for e in chain {
            do {
                let cards: [Card]
                if e == .onDevice { cards = try await OnDevice.cards(for: text) }
                else if let c = Cloud(rawValue: e.rawValue) {
                    cards = try Parse.cards(try await c.ask(system: Prompts.tune(Prompts.card), user: text), source: text, by: c.rawValue)
                } else { continue }
                if !cards.isEmpty { return cards }
            } catch { continue }
        }
        return [Simple.card(text)]
    }

    static func route(_ text: String) async -> Route {
        for e in chain {
            do {
                if e == .onDevice { return try await OnDevice.route(text) }
                if let c = Cloud(rawValue: e.rawValue) { return try Parse.route(try await c.ask(system: Prompts.tune(Prompts.broker), user: text, tokens: 500)) }
            } catch { continue }
        }
        return Rules.route(text)
    }
}

/// Reading the JSON a cloud model returns.
enum Parse {
    static func object(_ raw: String) throws -> [String: Any] {
        let s = raw.replacingOccurrences(of: #"<think>[\s\S]*?</think>"#, with: "", options: .regularExpression)
        guard let a = s.firstIndex(of: "{"), let b = s.lastIndex(of: "}"), a < b,
              let o = try JSONSerialization.jsonObject(with: Data(s[a...b].utf8)) as? [String: Any] else { throw AIError.badAnswer }
        return o
    }

    static func cards(_ raw: String, source: String, by: String) throws -> [Card] {
        let o = try object(raw)
        let list = (o["cards"] as? [[String: Any]]) ?? [o]
        let out: [Card] = list.prefix(5).compactMap { c in
            let qs = (c["questions"] as? [[String: Any]] ?? []).compactMap { q -> QA? in
                guard let a = q["q"] as? String, let b = q["a"] as? String else { return nil }
                return QA(q: Clean.md(a), a: Clean.md(b))
            }
            guard let front = c["front"] as? String, let back = c["back"] as? String, !front.isEmpty, qs.count >= 3 else { return nil }
            return Card(title: Clean.title(c["title"] as? String ?? "", fallback: source), topic: Clean.topic(c["topic"] as? String ?? ""),
                        front: Clean.md(front), back: Clean.md(back), reasoning: Clean.md(c["reasoning"] as? String ?? ""),
                        questions: Array(qs.prefix(3)), source: source, by: by)
        }
        if out.isEmpty { throw AIError.badAnswer }
        return out
    }

    static func route(_ raw: String) throws -> Route {
        let o = try object(raw)
        let a = (o["action"] as? String ?? "").lowercased()
        guard ["cards", "search", "open", "delete", "today", "answer"].contains(a) else { throw AIError.badAnswer }
        return Route(action: a, items: (o["items"] as? [String] ?? []).prefix(5).map(Clean.md), query: Clean.md(o["query"] as? String ?? ""),
                     reply: Clean.md(o["reply"] as? String ?? ""))
    }
}

enum Clean {
    static func md(_ s: String) -> String {
        s.replacingOccurrences(of: #"(\*\*|__|`)"#, with: "", options: .regularExpression)
            .replacingOccurrences(of: #"(?m)^\s{0,3}#{1,6}\s*"#, with: "", options: .regularExpression)
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }
    static func title(_ s: String, fallback: String) -> String {
        let t = md(s).trimmingCharacters(in: CharacterSet(charactersIn: " \"'“”‘’.,;:!?")).split(separator: " ").prefix(4).joined(separator: " ")
        return t.isEmpty ? Simple.topic(fallback) : t.prefix(1).uppercased() + t.dropFirst()
    }
    static func topic(_ s: String) -> String? {
        let t = md(s).split(separator: " ").prefix(3).joined(separator: " ")
        return t.isEmpty ? nil : t.prefix(1).uppercased() + t.dropFirst()
    }
}

/// Without AI: a card made from your own words, still titled by its main topic.
enum Simple {
    static let stop: Set<String> = ["the", "a", "an", "and", "or", "of", "to", "in", "on", "is", "are", "was", "it", "this", "that", "for", "with",
                                    "o", "os", "as", "de", "do", "da", "e", "é", "um", "uma", "que", "em", "el", "la", "los", "las", "es", "y", "en"]
    static func topic(_ text: String) -> String {
        let words = text.split(whereSeparator: { !$0.isLetter && $0 != "-" }).map(String.init)
        if let i = words.firstIndex(where: { ["is", "are", "was", "means", "é", "são", "es", "son"].contains($0.lowercased()) }), i > 0, i <= 4 {
            let t = words[..<i].filter { !stop.contains($0.lowercased()) }.joined(separator: " ")
            if !t.isEmpty { return t.prefix(1).uppercased() + t.dropFirst() }
        }
        var count: [String: Int] = [:]
        for w in words where w.count > 3 && !stop.contains(w.lowercased()) { count[w.lowercased(), default: 0] += 1 }
        let best = count.max { $0.value < $1.value || ($0.value == $1.value && $0.key.count < $1.key.count) }?.key ?? (words.first ?? "Note")
        return best.prefix(1).uppercased() + best.dropFirst()
    }
    static func card(_ text: String) -> Card {
        let s = text.split(omittingEmptySubsequences: true, whereSeparator: { ".!?".contains($0) }).map { $0.trimmingCharacters(in: .whitespaces) }
        let t = topic(text)
        return Card(title: t, topic: Shared.general, front: "What do you remember about \(t)?", back: s.prefix(2).joined(separator: ". "),
                    reasoning: s.joined(separator: ".\n"), questions: [
                        QA(q: "Can you explain \(t) in one sentence?", a: s.first ?? text),
                        QA(q: "Why does it matter?", a: s.count > 1 ? s[1] : "Think about where you'd use it."),
                        QA(q: "What's one real example?", a: s.count > 2 ? s[2] : "Think of a situation from your day.")],
                    source: text, simple: true, by: "simple")
    }
}

/// Clear voice commands by keyword, so they work without AI too. Same rules as the desktop app.
enum Rules {
    static let commands: [(String, String)] = [
        ("delete", #"\b(delete|remove|erase|apag\w*|exclu\w*|remov\w*|borr\w*|elimin\w*)\b"#),
        ("search", #"\b(find|search|look for|list|show me (my )?cards|procur\w*|busc\w*|encontr\w*)\b"#),
        ("today", #"\b(today'?s card|review|card of the day|card do dia|cartão de hoje|revis\w*|tarjeta de hoy|repas\w*)\b"#)]
    static let questionWords = #"^(what|why|how|who|when|where|which|is|are|can|could|does|do|did|should|o que|por ?que|como|quem|quando|onde|qual|quais|qu[eé]|c[oó]mo|qui[eé]n|cu[aá]ndo|d[oó]nde|cu[aá]l)\b"#

    static func command(_ text: String) -> (String, String)? {
        let low = text.lowercased()
        guard low.split(separator: " ").count <= 12 else { return nil }
        for (action, pattern) in commands {
            if let r = low.range(of: pattern, options: .regularExpression) {
                let rest = low[r.upperBound...].replacingOccurrences(of: #"\b(the|a|an|my|card|cards|about|on|o|os|as|meu|meus|cart\w*|sobre|de|do|da|el|la|mi|mis|tarjeta\w*)\b"#,
                                                                      with: " ", options: .regularExpression)
                return (action, rest.split(separator: " ").joined(separator: " "))
            }
        }
        return nil
    }
    /// Plainly something to remember: skip asking the AI what to do (about twice as fast).
    static func isPlainNote(_ text: String) -> Bool {
        let low = text.lowercased().trimmingCharacters(in: .whitespacesAndNewlines)
        return command(text) == nil && !low.hasSuffix("?") && low.range(of: questionWords, options: .regularExpression) == nil
    }
    static func route(_ text: String) -> Route {
        if let c = command(text) { return Route(action: c.0, query: c.1) }
        return Route(action: "cards", items: [text])
    }

    /// The card whose title and text share the most words with the query.
    static func bestMatch(_ cards: [Card], _ q: String) -> Card? {
        let words = Set(q.lowercased().split(whereSeparator: { !$0.isLetter }).map(String.init).filter { $0.count > 2 && !Simple.stop.contains($0) })
        guard !words.isEmpty else { return nil }
        func score(_ c: Card) -> Int {
            let t = Set(c.title.lowercased().split(whereSeparator: { !$0.isLetter }).map(String.init))
            let b = Set((c.front + " " + (c.source ?? "")).lowercased().split(whereSeparator: { !$0.isLetter }).map(String.init))
            return 3 * words.intersection(t).count + words.intersection(b).count
        }
        guard let best = cards.max(by: { score($0) < score($1) }), score(best) > 0 else { return nil }
        return best
    }
}
