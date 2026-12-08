import WidgetKit
import SwiftUI
import AppIntents

@main
struct EchoWidgets: WidgetBundle {
    var body: some Widget {
        DailyCardWidget()
    }
}

/// Today's card on the Home Screen and Lock Screen, like Duolingo's: the ghost, your streak, and a card you can flip in place.
struct DailyCardWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "EchoDaily", provider: DailyProvider()) { e in
            DailyView(e)
                .containerBackground(for: .widget) { WidgetBack(family: e.family) }
                .widgetURL(URL(string: "echo://today"))
        }
        .configurationDisplayName(tr("Today's card"))
        .description(tr("One card a day, with your streak. Flip it right on your Home Screen."))
        .supportedFamilies([.systemSmall, .systemMedium, .systemLarge, .accessoryRectangular, .accessoryInline, .accessoryCircular])
        .contentMarginsDisabled()
    }
}

struct DailyEntry: TimelineEntry {
    var date: Date
    var card: Card?
    var back: Bool
    var streak: Int
    var reviewed: Bool
    var count: Int
    var family: WidgetFamily = .systemSmall
    /// Late in the day and not looked at yet: the ghost gets a little anxious, the way Duolingo's owl does.
    var nudge: Bool { !reviewed && card != nil && Calendar.current.component(.hour, from: date) >= 18 }
}

struct DailyProvider: TimelineProvider {
    func placeholder(in context: Context) -> DailyEntry {
        DailyEntry(date: Date(), card: WidgetDemo.card, back: false, streak: 3, reviewed: false, count: 12, family: context.family)
    }

    func getSnapshot(in context: Context, completion: @escaping (DailyEntry) -> Void) {
        var e = entry(at: Date(), family: context.family)
        if e.card == nil, context.isPreview { e.card = WidgetDemo.card; e.streak = 3 }
        completion(e)
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<DailyEntry>) -> Void) {
        let now = Date(), cal = Calendar.current
        var entries = [entry(at: now, family: context.family)]
        // The nudge appears at six in the evening; a new card arrives just after midnight.
        if let six = cal.date(bySettingHour: 18, minute: 0, second: 0, of: now), six > now {
            var e = entries[0]; e.date = six; entries.append(e)
        }
        let midnight = cal.startOfDay(for: now.addingTimeInterval(86_400)).addingTimeInterval(60)
        completion(Timeline(entries: entries, policy: .after(midnight)))
    }

    private func entry(at date: Date, family: WidgetFamily) -> DailyEntry {
        var cards = Shared.load()
        let card = Shared.daily(&cards)
        return DailyEntry(date: date, card: card, back: Shared.defaults.bool(forKey: "widget_back"),
                          streak: Shared.streak, reviewed: Shared.reviewedToday, count: cards.count, family: family)
    }
}

// MARK: - views

struct WidgetBack: View {
    let family: WidgetFamily
    var body: some View {
        switch family {
        case .accessoryRectangular, .accessoryInline, .accessoryCircular: AccessoryWidgetBackground()
        default: LinearGradient(colors: [.white, Ink.paper], startPoint: .top, endPoint: .bottom)
        }
    }
}

struct DailyView: View {
    let e: DailyEntry
    @Environment(\.widgetFamily) private var family
    init(_ e: DailyEntry) { self.e = e }

    var body: some View {
        switch family {
        case .accessoryInline: inline
        case .accessoryCircular: circular
        case .accessoryRectangular: rectangular
        case .systemMedium: medium
        case .systemLarge: large
        default: small
        }
    }

    // MARK: Home Screen

    private var small: some View {
        VStack(alignment: .leading, spacing: 6) {
            header
            Spacer(minLength: 0)
            face(lines: 4, font: .subheadline)
            Spacer(minLength: 0)
            HStack(alignment: .bottom) {
                StaticMascot(dark: true, look: CGPoint(x: 0.6, y: -0.2), boo: e.nudge ? 0.8 : 0).frame(width: 28).widgetAccentable()
                Spacer()
                if e.card != nil { flipButton }
            }
        }
        .padding(14)
    }

    private var medium: some View {
        HStack(spacing: 14) {
            VStack(spacing: 6) {
                StaticMascot(dark: true, look: CGPoint(x: 0.7, y: 0), boo: e.nudge ? 0.9 : e.reviewed ? 0 : 0.3)
                    .frame(width: 64).widgetAccentable()
                streakChip
            }
            .frame(width: 84)
            VStack(alignment: .leading, spacing: 6) {
                header
                Spacer(minLength: 0)
                face(lines: 4, font: .headline)
                Spacer(minLength: 0)
                if e.card != nil {
                    HStack(spacing: 8) {
                        flipButton
                        Button(intent: NextCardIntent()) { Image(systemName: "arrow.forward").font(.caption.weight(.bold)) }
                            .buttonStyle(.plain).foregroundStyle(Ink.ink).frame(width: 30, height: 26)
                            .background(Ink.ink.opacity(0.08), in: Capsule())
                    }
                }
            }
        }
        .padding(16)
    }

    private var large: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .center) {
                StaticMascot(dark: true, look: CGPoint(x: 0.5, y: 0.1), boo: e.nudge ? 0.9 : 0.2).frame(width: 44).widgetAccentable()
                VStack(alignment: .leading, spacing: 0) {
                    Text(tr("Today's card")).font(.custom("Sacramento-Regular", size: 30)).foregroundStyle(Ink.ink)
                    if let c = e.card { Text(c.title).font(.caption.weight(.semibold)).foregroundStyle(Ink.ink.opacity(0.55)).lineLimit(1) }
                }
                Spacer()
                streakChip
            }
            if let c = e.card {
                Text(tr("Question").uppercased()).font(.caption2.weight(.heavy)).foregroundStyle(Ink.ink.opacity(0.45))
                Text(c.front).font(.title3.weight(.semibold)).foregroundStyle(Ink.ink).lineLimit(4)
                Divider().overlay(Ink.ink.opacity(0.12))
                Text(tr("Answer").uppercased()).font(.caption2.weight(.heavy)).foregroundStyle(Ink.ink.opacity(0.45))
                Text(e.back ? c.back : tr("Tap Flip to see the answer"))
                    .font(.body).foregroundStyle(Ink.ink.opacity(e.back ? 1 : 0.4)).lineLimit(5)
                    .contentTransition(.opacity)
                Spacer(minLength: 0)
                HStack {
                    Text(cardCount(e.count)).font(.caption).foregroundStyle(Ink.ink.opacity(0.5))
                    Spacer()
                    Button(intent: NextCardIntent()) { Label(tr("Another"), systemImage: "arrow.forward") }
                        .buttonStyle(.plain).font(.caption.weight(.bold)).foregroundStyle(Ink.ink)
                        .padding(.horizontal, 12).padding(.vertical, 6).background(Ink.ink.opacity(0.08), in: Capsule())
                    flipButton
                }
            } else { empty }
        }
        .padding(18)
    }

    private var header: some View {
        HStack(spacing: 4) {
            Text(e.nudge ? tr("Your card is waiting") : tr(e.back ? "Answer" : "Today's card"))
                .font(.caption2.weight(.bold)).foregroundStyle(Ink.ink.opacity(0.55)).lineLimit(1)
            Spacer(minLength: 2)
            if family == .systemSmall { flame }
        }
    }

    @ViewBuilder private func face(lines: Int, font: Font) -> some View {
        if let c = e.card {
            Text(e.back ? c.back : c.front)
                .font(font.weight(.semibold)).foregroundStyle(Ink.ink).lineLimit(lines).minimumScaleFactor(0.8)
                .contentTransition(.opacity)
                .id(e.back)
                .transition(.push(from: .trailing))
        } else { empty }
    }

    private var empty: some View {
        Text(tr("Open Echo to make your first card")).font(.subheadline.weight(.semibold)).foregroundStyle(Ink.ink.opacity(0.7))
    }

    private var flipButton: some View {
        Button(intent: FlipCardIntent()) {
            Text(tr(e.back ? "Question" : "Flip")).font(.caption.weight(.bold)).foregroundStyle(Ink.paper)
                .padding(.horizontal, 14).padding(.vertical, 6).background(Ink.ink, in: Capsule())
        }
        .buttonStyle(.plain)
        .widgetAccentable()
    }

    private var flame: some View {
        Label("\(e.streak)", systemImage: e.reviewed ? "flame.fill" : "flame")
            .font(.caption2.weight(.heavy)).foregroundStyle(Ink.ink).labelStyle(Tight())
    }

    private var streakChip: some View {
        Label("\(e.streak)", systemImage: e.reviewed ? "flame.fill" : "flame")
            .font(.subheadline.weight(.heavy)).foregroundStyle(e.reviewed ? Ink.paper : Ink.ink).labelStyle(Tight())
            .padding(.horizontal, 10).padding(.vertical, 4)
            .background(e.reviewed ? Ink.ink : Ink.ink.opacity(0.08), in: Capsule())
            .accessibilityLabel(tr("%d-day streak", e.streak))
    }

    // MARK: Lock Screen

    private var inline: some View {
        Label(e.card.map { "\(e.streak) · \($0.title)" } ?? tr("Today's card"), systemImage: "flame.fill")
    }

    private var circular: some View {
        ZStack {
            VStack(spacing: 0) {
                StaticMascot(dark: false, boo: e.nudge ? 0.8 : 0).frame(width: 22)
                Text("\(e.streak)").font(.headline.weight(.heavy))
            }
        }
        .widgetAccentable()
    }

    private var rectangular: some View {
        VStack(alignment: .leading, spacing: 2) {
            Label(e.nudge ? tr("Your card is waiting") : tr("Today's card"), systemImage: "flame.fill").font(.caption2.weight(.bold))
            Text(e.card?.front ?? tr("Open Echo to make your first card")).font(.headline).lineLimit(2)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

/// An icon and a number, close together.
struct Tight: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 3) { configuration.icon; configuration.title }
    }
}

enum WidgetDemo {
    /// What the widget gallery shows before you have cards.
    static var card: Card {
        Card(title: "Photosynthesis", topic: "Biology", front: "What do plants make from light, water and CO₂?",
             back: "Glucose and oxygen. Light energy is stored in sugar; oxygen is released.",
             reasoning: "", questions: [])
    }
}
