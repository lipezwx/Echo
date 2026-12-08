import Foundation
#if canImport(WidgetKit)
import WidgetKit
#endif

/// A question and its answer, for "Test yourself".
struct QA: Codable, Hashable {
    var q: String
    var a: String
}

/// One flashcard. Same fields as the desktop app's cards.json, so cards move between them as they are.
struct Card: Codable, Identifiable, Hashable {
    var id: String
    var created: Double
    var title: String
    var topic: String?
    var front: String
    var back: String
    var reasoning: String
    var questions: [QA]
    var source: String?
    var cat: String?
    var seen: Int?
    var last: Double?
    var simple: Bool?
    var by: String?

    init(title: String, topic: String?, front: String, back: String, reasoning: String, questions: [QA],
         source: String? = nil, simple: Bool? = nil, by: String? = nil, created: Double = Date().timeIntervalSince1970) {
        self.id = UUID().uuidString.replacingOccurrences(of: "-", with: "").lowercased()
        self.created = created; self.title = title; self.topic = topic; self.front = front; self.back = back
        self.reasoning = reasoning; self.questions = questions; self.source = source; self.simple = simple; self.by = by
    }

    /// Reads cards written by older versions or by the desktop app, where some fields may be missing.
    init(from d: Decoder) throws {
        let c = try d.container(keyedBy: CodingKeys.self)
        id = try c.decodeIfPresent(String.self, forKey: .id) ?? UUID().uuidString
        created = try c.decodeIfPresent(Double.self, forKey: .created) ?? Date().timeIntervalSince1970
        title = try c.decodeIfPresent(String.self, forKey: .title) ?? "Note"
        topic = try c.decodeIfPresent(String.self, forKey: .topic)
        front = try c.decodeIfPresent(String.self, forKey: .front) ?? ""
        back = try c.decodeIfPresent(String.self, forKey: .back) ?? ""
        reasoning = try c.decodeIfPresent(String.self, forKey: .reasoning) ?? ""
        questions = try c.decodeIfPresent([QA].self, forKey: .questions) ?? []
        source = try c.decodeIfPresent(String.self, forKey: .source)
        cat = try c.decodeIfPresent(String.self, forKey: .cat)
        seen = try c.decodeIfPresent(Int.self, forKey: .seen)
        last = try c.decodeIfPresent(Double.self, forKey: .last)
        simple = try c.decodeIfPresent(Bool.self, forKey: .simple)
        by = try c.decodeIfPresent(String.self, forKey: .by)
    }

    var date: Date { Date(timeIntervalSince1970: created) }
}

/// Storage shared by the app and the home-screen widget (an App Group), plus the daily card and the streak.
enum Shared {
    static let group = "group.io.github.lipezwx.echo"
    static let general = "General", unsorted = "Unsorted"

    static var defaults: UserDefaults { UserDefaults(suiteName: group) ?? .standard }

    static var folder: URL {
        FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group)
            ?? FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    }
    static var cardsURL: URL { folder.appendingPathComponent("cards.json") }

    static func load() -> [Card] {
        guard let data = try? Data(contentsOf: cardsURL) else { return [] }
        return (try? JSONDecoder().decode([Card].self, from: data)) ?? []
    }

    static func save(_ cards: [Card]) {
        let enc = JSONEncoder(); enc.outputFormatting = [.prettyPrinted, .withoutEscapingSlashes]
        if let data = try? enc.encode(cards) { try? data.write(to: cardsURL, options: .atomic) }
        #if canImport(WidgetKit)
        WidgetCenter.shared.reloadAllTimelines()
        #endif
    }

    // MARK: who it's for

    static var mode: String { defaults.string(forKey: "mode") ?? "personal" }
    static var groupMode: String { defaults.string(forKey: "group") ?? "auto" }

    /// Your own category always wins; otherwise the AI's topic (or Unsorted when you sort by hand).
    static func group(of c: Card) -> String {
        if let cat = c.cat, !cat.isEmpty { return cat }
        return groupMode == "auto" ? (c.topic?.isEmpty == false ? c.topic! : general) : unsorted
    }

    /// Group names with how many cards each has, biggest first; General / Unsorted last.
    static func groups(_ cards: [Card]) -> [(name: String, count: Int)] {
        var n: [String: Int] = [:]
        for c in cards { n[group(of: c), default: 0] += 1 }
        return n.map { ($0.key, $0.value) }.sorted {
            let a = [general, unsorted].contains($0.name), b = [general, unsorted].contains($1.name)
            if a != b { return !a }
            if $0.count != $1.count { return $0.count > $1.count }
            return $0.name.localizedCaseInsensitiveCompare($1.name) == .orderedAscending
        }
    }

    // MARK: today's card: the same all day, the least recently seen one when the day changes

    static func dayKey(_ d: Date = Date()) -> String {
        let f = DateFormatter(); f.calendar = Calendar(identifier: .gregorian); f.dateFormat = "yyyy-MM-dd"; return f.string(from: d)
    }

    static func daily(_ cards: inout [Card], skip: Bool = false) -> Card? {
        guard !cards.isEmpty else { return nil }
        let d = defaults, today = dayKey(), current = d.string(forKey: "daily_id")
        if d.string(forKey: "daily_date") == today, !skip, let c = cards.first(where: { $0.id == current }) { return c }
        let pool = skip && cards.count > 1 ? cards.filter { $0.id != current } : cards
        guard let pick = pool.min(by: { ($0.last ?? 0) < ($1.last ?? 0) }), let i = cards.firstIndex(where: { $0.id == pick.id }) else { return nil }
        cards[i].last = Date().timeIntervalSince1970
        d.set(today, forKey: "daily_date"); d.set(pick.id, forKey: "daily_id"); d.set(false, forKey: "widget_back")
        save(cards)
        return cards[i]
    }

    /// Like Duolingo: how many days in a row you've looked at an answer.
    static var streak: Int {
        let d = defaults, last = d.string(forKey: "review_date") ?? ""
        let yesterday = dayKey(Date().addingTimeInterval(-86_400))
        return last == dayKey() || last == yesterday ? d.integer(forKey: "streak") : 0
    }
    static var reviewedToday: Bool { defaults.string(forKey: "review_date") == dayKey() }

    static func markReviewed() {
        let d = defaults, today = dayKey()
        guard d.string(forKey: "review_date") != today else { return }
        let yesterday = dayKey(Date().addingTimeInterval(-86_400))
        d.set(d.string(forKey: "review_date") == yesterday ? d.integer(forKey: "streak") + 1 : 1, forKey: "streak")
        d.set(today, forKey: "review_date")
        #if canImport(WidgetKit)
        WidgetCenter.shared.reloadAllTimelines()
        #endif
    }
}
