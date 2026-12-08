import SwiftUI
import Observation
import UserNotifications

enum Tab: Hashable { case today, talk, cards, settings }

/// Everything the screens share: your cards, which tab is open, the deck path, and short messages.
@Observable
final class AppModel {
    var cards: [Card] = []
    var tab: Tab = .today
    var deckPath: [String] = []
    var toast: String?
    var undo: (Int, Card)?
    var detail: Card?
    var dailyID: String?
    var flight: Flight?

    static let allDecks = "*"

    init() {
        let args = ProcessInfo.processInfo.arguments
        if args.contains("-demo") { Shared.save(Demo.cards); Shared.defaults.set(true, forKey: "welcomed") }
        if args.contains("-welcome") { Shared.defaults.set(false, forKey: "welcomed") }
        if let i = args.firstIndex(of: "-tab"), i + 1 < args.count {
            tab = ["today": .today, "talk": .talk, "cards": .cards, "settings": .settings][args[i + 1]] ?? .today
        }
        cards = Shared.load()
        if args.contains("-deck"), let g = Shared.groups(cards).first?.name { deckPath = [g] }
    }

    func save() { Shared.save(cards); Reminders.reschedule(cards) }

    // MARK: today's card

    var daily: Card? { cards.first { $0.id == dailyID } }
    /// Picks today's card when the day changes (call when Today appears or the app comes back).
    func ensureDaily() {
        let d = Shared.defaults
        if dailyID != nil, daily != nil, d.string(forKey: "daily_date") == Shared.dayKey(), d.string(forKey: "daily_id") == dailyID { return }
        var cs = cards; dailyID = Shared.daily(&cs)?.id; cards = cs
    }
    /// Picks up what the widget changed while Echo was in the background (another card, a flip).
    func reload() { cards = Shared.load(); ensureDaily() }
    func nextDaily() { var cs = cards; dailyID = Shared.daily(&cs, skip: true)?.id; cards = cs }

    // MARK: changes

    func add(_ new: [Card]) {
        cards.insert(contentsOf: new, at: 0); save()
        if new.count == 1, let c = new.first {
            say(tr("Card saved in %@", tr(Shared.group(of: c))))
        } else { say(tr("%d cards saved", new.count)) }
    }

    func delete(_ id: String) {
        guard let i = cards.firstIndex(where: { $0.id == id }) else { return }
        undo = (i, cards.remove(at: i)); save(); say(tr("Deleted"))
    }
    func undoDelete() {
        guard let u = undo else { return }
        cards.insert(u.1, at: min(u.0, cards.count)); undo = nil; save(); toast = nil
    }

    func move(_ id: String, to group: String) {
        guard let i = cards.firstIndex(where: { $0.id == id }) else { return }
        cards[i].cat = group.isEmpty ? nil : group; save()
    }

    /// Counts a review (you looked at the answer), for "Least reviewed" and the streak.
    func seen(_ id: String, daily: Bool = false) {
        if let i = cards.firstIndex(where: { $0.id == id }) { cards[i].seen = (cards[i].seen ?? 0) + 1; save() }
        if daily { Shared.markReviewed() }
    }

    func say(_ msg: String) {
        withAnimation(.spring(response: 0.4, dampingFraction: 0.8)) { toast = msg }
        let m = msg
        DispatchQueue.main.asyncAfter(deadline: .now() + 3.2) { [weak self] in
            if self?.toast == m { withAnimation(.easeOut(duration: 0.25)) { self?.toast = nil; self?.undo = nil } }
        }
    }

    /// Do what the AI decided from what you said.
    func apply(_ r: Route) -> String? {
        switch r.action {
        case "cards":
            add(r.cards)
            let gs = Set(r.cards.map { Shared.group(of: $0) })
            deckPath = gs.count == 1 ? [gs.first!] : [Self.allDecks]
            withAnimation(.snappy) { tab = .cards }
            return nil
        case "search", "open":
            if let c = Rules.bestMatch(cards, r.query) { deckPath = [Shared.group(of: c)]; withAnimation(.snappy) { tab = .cards }; detail = c; return nil }
            return r.reply.isEmpty ? "" : r.reply
        case "delete":
            if let c = Rules.bestMatch(cards, r.query) { delete(c.id); return nil }
            return r.reply
        case "today": withAnimation(.snappy) { tab = .today }; return nil
        default: return r.reply
        }
    }

    // MARK: import / export (the same cards.json as Echo for desktop)

    func importCards(from url: URL) {
        let ok = url.startAccessingSecurityScopedResource(); defer { if ok { url.stopAccessingSecurityScopedResource() } }
        guard let data = try? Data(contentsOf: url), let list = try? JSONDecoder().decode([Card].self, from: data) else {
            say(tr("Couldn't read that file")); return
        }
        let have = Set(cards.map(\.id)); let new = list.filter { !have.contains($0.id) }
        cards += new; save(); say(tr("Imported %d cards", new.count))
    }
    var exportURL: URL { Shared.cardsURL }
}

/// The daily reminder, like Duolingo's: a gentle nudge with that day's card.
enum Reminders {
    static var on: Bool { Shared.defaults.bool(forKey: "reminder") }
    static var minutes: Int { Shared.defaults.object(forKey: "reminder_min") as? Int ?? 9 * 60 }

    static func enable(_ yes: Bool, cards: [Card]) async -> Bool {
        if yes {
            let ok = (try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge])) ?? false
            Shared.defaults.set(ok, forKey: "reminder"); reschedule(cards); return ok
        }
        Shared.defaults.set(false, forKey: "reminder"); reschedule(cards); return false
    }

    /// The next seven days, each with the card most likely to come up that day.
    static func reschedule(_ cards: [Card]) {
        let center = UNUserNotificationCenter.current()
        center.removePendingNotificationRequests(withIdentifiers: (0..<7).map { "echo-daily-\($0)" })
        guard on, !cards.isEmpty else { return }
        let upcoming = cards.sorted { ($0.last ?? 0) < ($1.last ?? 0) }
        let cal = Calendar.current
        for day in 0..<7 {
            guard let date = cal.date(byAdding: .day, value: day, to: Date()) else { continue }
            var when = cal.dateComponents([.year, .month, .day], from: date); when.hour = minutes / 60; when.minute = minutes % 60
            if let fire = cal.date(from: when), fire < Date() { continue }
            let c = upcoming[day % upcoming.count]
            let content = UNMutableNotificationContent()
            content.title = tr("Echo is ready with today's card 👻"); content.body = "\(c.title): \(c.front)"; content.sound = .default
            content.userInfo = ["link": "echo://today"]
            center.add(UNNotificationRequest(identifier: "echo-daily-\(day)", content: content,
                                             trigger: UNCalendarNotificationTrigger(dateMatching: when, repeats: false)))
        }
    }
}

/// Sample cards, for the screenshots the build takes (launched with -demo).
enum Demo {
    static var cards: [Card] {
        let now = Date().timeIntervalSince1970
        func c(_ t: String, _ g: String, _ f: String, _ b: String, _ ago: Double) -> Card {
            Card(title: t, topic: g, front: f, back: b, reasoning: "Plants capture light with chlorophyll, use it to split water, and fix carbon dioxide into sugar, releasing oxygen as a by-product.",
                 questions: [QA(q: "Where does it happen?", a: "In the chloroplasts."), QA(q: "Why do plants need light?", a: "It powers the reactions."),
                             QA(q: "Where do you see it?", a: "Leaves turning sunlight into food.")], by: "on-device", created: now - ago * 86_400)
        }
        return [c("Photosynthesis", "Biology", "How do plants make sugar?", "They use sunlight, water and CO₂ to make glucose and oxygen.", 0),
                c("Mitochondria", "Biology", "What do mitochondria do?", "They make ATP, the cell's energy.", 1),
                c("Compound interest", "Finance", "Why does money grow faster over time?", "Interest is earned on past interest too.", 2),
                c("Safety stock", "Supply chain", "What is safety stock?", "Extra stock that absorbs swings in demand and lead time.", 3),
                c("Lead time", "Supply chain", "What is lead time?", "The time from ordering to receiving.", 4),
                c("Event horizon", "Physics", "What is an event horizon?", "The boundary around a black hole that nothing escapes.", 5)]
    }
}
