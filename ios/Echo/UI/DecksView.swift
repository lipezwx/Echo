import SwiftUI

/// The ghost leaving a deck card and flying toward you (drawn above everything, about 0.8 s).
struct Flight: Equatable {
    let id = UUID()
    let rect: CGRect          // where the ghost starts, in screen coordinates
    let light: Bool           // the All cards deck has a white ghost; the others a dark one
    let start = Date()
    static let duration = 0.8
}

/// My cards: one playing card per category. Tap one and its ghost flies out toward you while the deck opens.
struct DecksView: View {
    @Environment(AppModel.self) private var model
    @State private var search = ""
    @State private var appeared = false

    var body: some View {
        @Bindable var model = model
        NavigationStack(path: $model.deckPath) {
            ScrollView {
                if search.isEmpty {
                    decks
                } else {
                    let found = model.cards.filter { [$0.title, $0.front, $0.back, $0.reasoning, $0.topic ?? "", $0.cat ?? ""].joined(separator: " ").localizedCaseInsensitiveContains(search) }
                    if found.isEmpty { ContentUnavailableView.search(text: search).padding(.top, Grid.x6) }
                    else { TileGrid(cards: found).padding(.horizontal, Grid.x3) }
                }
            }
            .scrollIndicators(.hidden)
            .background { EchoBackground() }
            .navigationTitle(tr("My cards"))
            .searchable(text: $search, prompt: tr("Search your cards"))
            .navigationDestination(for: String.self) { DeckView(group: $0) }
            .sheet(item: $model.detail) { CardDetail(card: $0) }
        }
    }

    private var decks: some View {
        VStack(alignment: .leading, spacing: Grid.x2) {
            if model.cards.isEmpty {
                EmptyToday().padding(.top, Grid.x4)
            } else {
                Text(tr("Pick a deck to see its cards")).font(.subheadline).foregroundStyle(Ink.muted)
                let gs = Shared.groups(model.cards)
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 150, maximum: 220), spacing: Grid.x2)], spacing: Grid.x3) {
                    deck(AppModel.allDecks, model.cards.count, 0)
                    ForEach(Array(gs.enumerated()), id: \.element.name) { i, g in deck(g.name, g.count, i + 1) }
                }
            }
        }
        .padding(.horizontal, Grid.x3).padding(.bottom, Grid.x6)
        .onAppear { appeared = false; withAnimation(.spring(response: 0.55, dampingFraction: 0.75)) { appeared = true } }
    }

    private func deck(_ name: String, _ n: Int, _ i: Int) -> some View {
        DeckCard(name: name, count: n) { rect in open(name, from: rect) }
            .opacity(appeared ? 1 : 0)
            .offset(y: appeared ? 0 : -40)
            .rotationEffect(.degrees(appeared ? 0 : Double(i % 2 == 0 ? -6 : 6)))
            .animation(.spring(response: 0.55, dampingFraction: 0.72).delay(Double(i) * 0.05), value: appeared)
    }

    private func open(_ name: String, from cardRect: CGRect) {
        let reduce = UIAccessibility.isReduceMotionEnabled || (Shared.defaults.object(forKey: "motion") as? Bool) == false
        if reduce { model.deckPath.append(name); return }
        let w = cardRect.width * 0.5
        model.flight = Flight(rect: CGRect(x: cardRect.midX - w / 2, y: cardRect.minY + cardRect.height * 0.43 - w * 0.55, width: w, height: w * 1.1),
                              light: name == AppModel.allDecks)
        DispatchQueue.main.asyncAfter(deadline: .now() + Flight.duration * 0.42) {
            var t = Transaction(); t.disablesAnimations = true
            withTransaction(t) { model.deckPath.append(name) }            // the deck opens while the ghost passes
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + Flight.duration) { model.flight = nil }
    }
}

/// One category as a playing card: the count in its corners, its own ghost in the middle.
/// It's a real button, so the list still scrolls; pressed, it lifts and tilts toward you and its ghost says boo.
struct DeckCard: View {
    let name: String
    let count: Int
    let open: (CGRect) -> Void
    @State private var frame: CGRect = .zero
    @State private var taps = 0

    var body: some View {
        Button { taps += 1; open(frame) } label: { EmptyView() }
            .buttonStyle(DeckFace(name: name, count: count))
            .background(GeometryReader { g in Color.clear.onAppear { frame = g.frame(in: .global) }.onChange(of: g.frame(in: .global)) { _, f in frame = f } })
            .sensoryFeedback(.impact(weight: .medium), trigger: taps)
            .accessibilityLabel("\(name == AppModel.allDecks ? tr("All cards") : tr(name)), \(cardCount(count))")
    }
}

/// How a deck card looks, resting or pressed.
struct DeckFace: ButtonStyle {
    let name: String
    let count: Int
    private var isAll: Bool { name == AppModel.allDecks }
    private var pose: (tilt: Double, boo: Double, seed: Double) {
        var h: UInt64 = 1469598103934665603
        for b in name.utf8 { h = (h ^ UInt64(b)) &* 1099511628211 }      // the same pose for the same category, every time
        let r = { (k: UInt64) in Double((h >> k) & 0xFF) / 255 }
        return ((r(0) - 0.5) * 30, [0, 0, 0.4, 0.9][Int((h >> 24) % 4)], r(32) * 10)
    }

    func makeBody(configuration: Configuration) -> some View {
        let fg = isAll ? Ink.paper : Ink.ink, p = pose, pressed = configuration.isPressed
        return ZStack {
            RoundedRectangle(cornerRadius: 18, style: .continuous)
                .fill(isAll ? AnyShapeStyle(LinearGradient(colors: [Color(hex: 0x2A2A2F), Color(hex: 0x0B0B0D)], startPoint: .topLeading, endPoint: .bottomTrailing))
                            : AnyShapeStyle(LinearGradient(colors: [.white, Ink.paper], startPoint: .top, endPoint: .bottom)))
            if isAll { Lattice().clipShape(RoundedRectangle(cornerRadius: 18, style: .continuous)) }
            RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(fg.opacity(isAll ? 0.3 : 0.16), lineWidth: 1).padding(9)
            VStack(spacing: 4) {
                LivingMascot(body_: isAll ? .light : .dark, boo: pressed ? 0.95 : p.boo, look: pressed ? CGPoint(x: 0, y: 0.3) : nil, seed: p.seed)
                    .frame(width: 84)
                    .rotationEffect(.degrees(pressed ? 0 : p.tilt))
                    .scaleEffect(pressed ? 1.12 : 1)
                    .padding(.top, 34)
                Spacer(minLength: 4)
                Text(isAll ? tr("All cards") : tr(name)).font(.headline.weight(.bold)).foregroundStyle(fg).lineLimit(1).minimumScaleFactor(0.6).padding(.horizontal, 34)
                Text(cardCount(count)).font(.caption).foregroundStyle(fg.opacity(0.6)).padding(.bottom, 26)
            }
            corner(fg).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
            corner(fg).rotationEffect(.degrees(180)).frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .bottomTrailing)
        }
        .aspectRatio(5 / 7, contentMode: .fit)
        .scaleEffect(pressed ? 1.05 : 1)
        .rotation3DEffect(.degrees(pressed ? 8 : 0), axis: (x: 1, y: -0.4, z: 0), perspective: 0.6)
        .shadow(color: .black.opacity(pressed ? 0.55 : 0.35), radius: pressed ? 22 : 10, y: pressed ? 14 : 6)
        .animation(.spring(response: 0.3, dampingFraction: 0.6), value: pressed)
    }

    private func corner(_ fg: Color) -> some View {
        VStack(spacing: 2) {
            Text("\(count)").font(.serif(26, relativeTo: .title2)).foregroundStyle(fg)
            GhostShape().fill(fg).frame(width: 13, height: 14)
        }
        .padding(.leading, 14).padding(.top, 10)
    }
}

/// The back-of-the-deck pattern on All cards.
struct Lattice: View {
    var body: some View {
        Canvas { ctx, size in
            var p = Path(); let step = size.width / 9
            for i in -12...24 {
                let x = CGFloat(i) * step
                p.move(to: CGPoint(x: x, y: 0)); p.addLine(to: CGPoint(x: x + size.height * 0.6, y: size.height))
                p.move(to: CGPoint(x: x + size.height * 0.6, y: 0)); p.addLine(to: CGPoint(x: x, y: size.height))
            }
            ctx.stroke(p, with: .color(.white.opacity(0.06)), lineWidth: 1)
        }
    }
}

/// The ghost flying out of a deck toward you: it speeds up as it comes closer, the room dims, and it fades as it passes.
struct GhostFly: View {
    let flight: Flight
    var body: some View {
        TimelineView(.animation) { tl in
            Canvas { ctx, size in GhostFly.render(&ctx, size: size, k: tl.date.timeIntervalSince(flight.start) / Flight.duration, from: flight.rect) }
        }
    }

    static func render(_ ctx: inout GraphicsContext, size: CGSize, k raw: Double, from s0: CGRect) {
        let k: CGFloat = CGFloat(min(1, raw))
        let veil: CGFloat = sin(.pi * min(1, k * 1.15))
        ctx.fill(Path(CGRect(origin: .zero, size: size)), with: .color(Ink.panel.opacity(Double(0.88 * veil))))
        let fade: CGFloat = 1 - smooth((k - 0.55) / 0.45)
        let trail: [(CGFloat, CGFloat)] = [(0.09, 0.18), (0.045, 0.35), (0, 1)]       // a short trail: motion blur
        for (back, a) in trail {
            let kk: CGFloat = max(0, k - back)
            ctx.opacity = Double(a * fade)
            Mascot.draw(&ctx, in: rect(kk, size, s0), body: .light, boo: Double(min(1, kk * 2.2)))
        }
    }
    private static func rect(_ k: CGFloat, _ size: CGSize, _ s0: CGRect) -> CGRect {
        let e: CGFloat = k * k * k
        let m: CGFloat = min(1, k * 1.6)
        let cx: CGFloat = s0.midX + (size.width / 2 - s0.midX) * m
        let cy: CGFloat = s0.midY + (size.height / 2 - s0.midY) * m
        let w: CGFloat = s0.width * (1 + 16 * e)
        return CGRect(x: cx - w / 2, y: cy - w * 0.55, width: w, height: w * 1.1)
    }
    private static func smooth(_ x: CGFloat) -> CGFloat { let t = max(0, min(1, x)); return t * t * (3 - 2 * t) }
}

/// One deck opened: its flashcards dealt onto the table.
struct DeckView: View {
    @Environment(AppModel.self) private var model
    let group: String
    @AppStorage("sort", store: Shared.defaults) private var sort = "new"

    private var cards: [Card] {
        let list = group == AppModel.allDecks ? model.cards : model.cards.filter { Shared.group(of: $0) == group }
        switch sort {
        case "old": return list.sorted { $0.created < $1.created }
        case "az": return list.sorted { $0.title.localizedCaseInsensitiveCompare($1.title) == .orderedAscending }
        case "seen": return list.sorted { ($0.seen ?? 0, -$0.created) < ($1.seen ?? 0, -$1.created) }
        default: return list.sorted { $0.created > $1.created }
        }
    }

    var body: some View {
        ScrollView {
            if cards.isEmpty { ContentUnavailableView(tr("Nothing found"), systemImage: "rectangle.stack", description: Text(tr("Try another word."))) }
            else { TileGrid(cards: cards).padding(.horizontal, Grid.x3).padding(.bottom, Grid.x6) }
        }
        .scrollIndicators(.hidden)
        .background { EchoBackground() }
        .navigationTitle(group == AppModel.allDecks ? tr("All cards") : tr(group))
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                Menu {
                    Picker(tr("Sort"), selection: $sort) {
                        Text(tr("Newest first")).tag("new"); Text(tr("Oldest first")).tag("old")
                        Text(tr("A to Z")).tag("az"); Text(tr("Least reviewed")).tag("seen")
                    }
                } label: { Image(systemName: "arrow.up.arrow.down") }
                .accessibilityLabel(tr("Sort"))
            }
        }
    }
}

/// Flashcards in a grid that flows to the screen; they land one after another.
struct TileGrid: View {
    let cards: [Card]
    @State private var dealt = false
    var body: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 160), spacing: Grid.x2)], spacing: Grid.x2) {
            ForEach(Array(cards.enumerated()), id: \.element.id) { i, c in
                Tile(card: c)
                    .opacity(dealt ? 1 : 0)
                    .offset(y: dealt ? 0 : 50)
                    .scaleEffect(dealt ? 1 : 0.92)
                    .animation(.spring(response: 0.5, dampingFraction: 0.75).delay(Double(min(i, 12)) * 0.045), value: dealt)
            }
        }
        .padding(.top, Grid.x1)
        .onAppear { dealt = true }
    }
}

/// One flashcard: tap to turn it over, press and hold for more.
struct Tile: View {
    @Environment(AppModel.self) private var model
    let card: Card
    @State private var angle = 0.0
    @State private var askName = false
    @State private var newName = ""
    @State private var confirm = false

    var body: some View {
        FlipView(angle: angle) {
            face(back: false)
        } back: {
            face(back: true)
        }
        .frame(height: 200)
        .contentShape(RoundedRectangle(cornerRadius: Grid.radius))
        .onTapGesture {
            let toBack = (Int(angle / 180) % 2) == 0
            withAnimation(.spring(response: 0.5, dampingFraction: 0.75)) { angle += 180 }
            if toBack { model.seen(card.id) }
        }
        .sensoryFeedback(.impact(flexibility: .soft), trigger: angle)
        .contextMenu {
            Button { model.detail = card } label: { Label(tr("Open"), systemImage: "arrow.up.left.and.arrow.down.right") }
            Menu {
                ForEach(Shared.groups(model.cards).map(\.name).filter { $0 != Shared.group(of: card) }, id: \.self) { g in
                    Button(tr(g)) { withAnimation(.snappy) { model.move(card.id, to: g) } }
                }
                Button(tr("New category…")) { newName = ""; askName = true }
            } label: { Label(tr("Move to"), systemImage: "folder") }
            Button(role: .destructive) { confirm = true } label: { Label(tr("Delete"), systemImage: "trash") }
        }
        .alert(tr("New category…"), isPresented: $askName) {
            TextField(tr("Name"), text: $newName)
            Button(tr("Move")) { let n = newName.trimmingCharacters(in: .whitespaces); if !n.isEmpty { withAnimation(.snappy) { model.move(card.id, to: n) } } }
            Button(tr("Cancel"), role: .cancel) {}
        }
        .confirmationDialog(tr("Delete this card?"), isPresented: $confirm, titleVisibility: .visible) {
            Button(tr("Delete"), role: .destructive) { withAnimation(.snappy) { model.delete(card.id) } }
        }
        .accessibilityElement(children: .combine)
        .accessibilityAddTraits(.isButton)
    }

    private func face(back: Bool) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Pill(text: card.title, dark: back).lineLimit(1)
                Spacer(minLength: 4)
            }
            Text(back ? card.back : card.front)
                .font(back ? .callout.weight(.medium) : .serif(22, relativeTo: .title3))
                .foregroundStyle(back ? Ink.ink : Ink.white).minimumScaleFactor(0.7)
            Spacer(minLength: 0)
            Text(tr(Shared.group(of: card))).font(.caption2).foregroundStyle(back ? Ink.ink.opacity(0.55) : Ink.muted)
        }
        .padding(Grid.x2)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background(back ? Ink.paper : Ink.surface, in: RoundedRectangle(cornerRadius: Grid.radius, style: .continuous))
        .overlay(RoundedRectangle(cornerRadius: Grid.radius, style: .continuous).stroke(back ? .clear : Ink.line, lineWidth: 1))
    }
}

/// Everything on one card, in a sheet you can swipe down.
struct CardDetail: View {
    @Environment(AppModel.self) private var model
    @Environment(\.dismiss) private var dismiss
    let card: Card
    @State private var confirm = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: Grid.x2) {
                    Text(card.title).font(.serif(40, relativeTo: .largeTitle)).foregroundStyle(Ink.white)
                    HStack {
                        Menu {
                            ForEach(Shared.groups(model.cards).map(\.name), id: \.self) { g in Button(tr(g)) { model.move(card.id, to: g) } }
                        } label: { Label(tr(Shared.group(of: card)), systemImage: "folder").font(.subheadline.weight(.semibold)) }
                        Spacer()
                        Text(card.date, style: .date).font(.footnote).foregroundStyle(Ink.muted)
                    }
                    Text(card.front).font(.serif(28)).foregroundStyle(Ink.text)
                    Surface { Text(card.back).font(.body.weight(.medium)).foregroundStyle(Ink.white).padding(.vertical, Grid.x2) }
                    Text(tr("Test yourself")).handTitle().padding(.top, Grid.x1)
                    Surface {
                        ForEach(Array(card.questions.enumerated()), id: \.offset) { i, qa in
                            QARow(n: i + 1, qa: qa)
                            if i < card.questions.count - 1 { Divider().overlay(Ink.line) }
                        }
                    }
                    Text(tr(card.simple == true ? "Your notes" : "Why it's true")).handTitle().padding(.top, Grid.x1)
                    Surface { Text(card.reasoning).font(.body).foregroundStyle(Ink.text).padding(.vertical, Grid.x2).textSelection(.enabled) }
                    if let by = card.by { Text(tr("Made by %@", by)).font(.caption).foregroundStyle(Ink.muted) }
                }
                .padding(Grid.x3)
            }
            .background(Ink.bg)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button(role: .destructive) { confirm = true } label: { Image(systemName: "trash") }.accessibilityLabel(tr("Delete"))
                }
                ToolbarItem(placement: .topBarTrailing) { Button(tr("Done")) { dismiss() }.fontWeight(.semibold) }
            }
            .confirmationDialog(tr("Delete this card?"), isPresented: $confirm, titleVisibility: .visible) {
                Button(tr("Delete"), role: .destructive) { model.delete(card.id); dismiss() }
            }
        }
        .presentationDragIndicator(.visible)
        .presentationBackground(Ink.bg)
    }
}
