import SwiftUI

/// Today: a greeting, today's card (tap to flip, swipe for another), three questions to test yourself, and why it's true.
struct TodayView: View {
    @Environment(AppModel.self) private var model

    private var greeting: String {
        let h = Calendar.current.component(.hour, from: Date())
        return tr(h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening")
    }
    private var dateLine: String {
        let lang = Shared.defaults.string(forKey: "ui") ?? "en"
        let f = DateFormatter(); f.locale = Locale(identifier: lang == "pt" ? "pt_BR" : lang == "es" ? "es_ES" : "en_US")
        f.setLocalizedDateFormatFromTemplate("EEEEMMMMd")
        return f.string(from: Date())
    }

    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: Grid.x2) {
                HStack(alignment: .firstTextBaseline) {
                    Text(greeting).font(.hand(54)).foregroundStyle(Ink.white).minimumScaleFactor(0.6).lineLimit(1)
                    Spacer()
                    StreakChip()
                }
                Text("\(dateLine)  ·  \(tr("Card of the day").lowercased())")
                    .font(.subheadline.weight(.semibold)).foregroundStyle(Ink.muted)

                if let c = model.daily {
                    TodayCard(card: c)                                    // outside the scroll area, so swiping it never fights scrolling
                    ScrollView {
                        VStack(alignment: .leading, spacing: Grid.x1) {
                            Text(tr("Test yourself")).handTitle()
                            Surface {
                                ForEach(Array(c.questions.enumerated()), id: \.offset) { i, qa in
                                    QARow(n: i + 1, qa: qa)
                                    if i < c.questions.count - 1 { Divider().overlay(Ink.line) }
                                }
                            }
                            Text(tr(c.simple == true ? "Your notes" : "Why it's true")).handTitle().padding(.top, Grid.x2)
                            Surface { Text(c.reasoning).font(.body).foregroundStyle(Ink.text).padding(.vertical, Grid.x2).textSelection(.enabled) }
                        }
                        .padding(.bottom, Grid.x6)
                        .id(c.id)
                    }
                    .scrollIndicators(.hidden)
                    .transition(.opacity)
                } else {
                    EmptyToday().padding(.top, Grid.x4)
                    Spacer()
                }
            }
            .padding(.horizontal, Grid.x3)
            .background { EchoBackground() }
            .toolbar(.hidden, for: .navigationBar)
            .onAppear { model.ensureDaily() }
        }
    }
}

/// Today's card. Tap to turn it over; swipe it away for another card.
struct TodayCard: View {
    @Environment(AppModel.self) private var model
    @Environment(\.accessibilityReduceMotion) private var reduce
    let card: Card
    @State private var angle = 0.0
    @State private var drag: CGSize = .zero
    @State private var flips = 0
    @State private var swipes = 0

    var body: some View {
        VStack(alignment: .leading, spacing: Grid.x1) {
            Text(card.title).font(.serif(40, relativeTo: .largeTitle)).foregroundStyle(Ink.white).lineLimit(2).minimumScaleFactor(0.7)
            FlipView(angle: angle) {
                face(back: false)
            } back: {
                face(back: true)
            }
            .frame(height: 300)
            .offset(x: drag.width, y: drag.height * 0.25)
            .rotationEffect(.degrees(Double(drag.width) / 18), anchor: .bottom)
            .gesture(
                DragGesture(minimumDistance: 12)
                    .onChanged { drag = $0.translation }
                    .onEnded { v in
                        if abs(v.predictedEndTranslation.width) > 160 { flyAway(to: v.predictedEndTranslation.width > 0 ? 1 : -1) }
                        else { withAnimation(.spring(response: 0.4, dampingFraction: 0.7)) { drag = .zero } }
                    })
            .onTapGesture { flip() }
            .sensoryFeedback(.impact(flexibility: .soft), trigger: flips)
            .sensoryFeedback(.selection, trigger: swipes)
            .accessibilityElement(children: .combine)
            .accessibilityAddTraits(.isButton)
            .accessibilityAction(named: tr("Flip")) { flip() }
            .accessibilityAction(named: tr("Swipe for another card")) { flyAway(to: 1) }
            Text(tr("Swipe for another card")).font(.footnote).foregroundStyle(Ink.muted).frame(maxWidth: .infinity)
        }
    }

    private func face(back: Bool) -> some View {
        VStack(alignment: .leading, spacing: Grid.x2) {
            Pill(text: tr(back ? "Answer" : "Question"), dark: back)
            Text(back ? card.back : card.front)
                .font(back ? .title3.weight(.medium) : .serif(32))
                .foregroundStyle(back ? Ink.ink : Ink.white).minimumScaleFactor(0.6)
            Spacer(minLength: 0)
            HStack(alignment: .bottom) {
                Text(tr(back ? "Tap to see the question" : "Tap to see the answer")).font(.footnote).foregroundStyle(back ? Ink.ink.opacity(0.6) : Ink.muted)
                Spacer()
                LivingMascot(body_: back ? .dark : .light, boo: back ? 0.6 : 0, seed: 1).frame(width: 52)
            }
        }
        .padding(Grid.x3)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
        .background {
            RoundedRectangle(cornerRadius: 28, style: .continuous)
                .fill(back ? AnyShapeStyle(LinearGradient(colors: [.white, Ink.paper], startPoint: .top, endPoint: .bottom))
                           : AnyShapeStyle(LinearGradient(colors: [Ink.raised, Ink.surface], startPoint: .top, endPoint: .bottom)))
        }
        .overlay(RoundedRectangle(cornerRadius: 28, style: .continuous).stroke(back ? .clear : Ink.line, lineWidth: 1))
        .shadow(color: .black.opacity(0.4), radius: 24, y: 12)
    }

    private func flip() {
        let toBack = (Int(angle / 180) % 2) == 0
        withAnimation(reduce ? .easeInOut(duration: 0.2) : .spring(response: 0.55, dampingFraction: 0.72)) { angle += 180 }
        flips += 1
        if toBack { model.seen(card.id, daily: true) }
    }

    /// The card flies off the side it was thrown to, and the next one swings in from the other side.
    private func flyAway(to side: CGFloat) {
        swipes += 1
        withAnimation(.easeIn(duration: 0.22)) { drag = CGSize(width: side * 520, height: 40) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.22) {
            withAnimation(nil) { model.nextDaily(); angle = 0; drag = CGSize(width: -side * 420, height: 0) }
            withAnimation(.spring(response: 0.45, dampingFraction: 0.78)) { drag = .zero }
        }
    }
}

/// The streak, like Duolingo's: days in a row you've looked at an answer.
struct StreakChip: View {
    var body: some View {
        let n = Shared.streak
        HStack(spacing: 6) {
            Image(systemName: "flame.fill").symbolEffect(.bounce, value: n)
            Text("\(n)").monospacedDigit()
        }
        .font(.subheadline.weight(.bold)).foregroundStyle(n > 0 ? Ink.ink : Ink.muted)
        .padding(.horizontal, 12).padding(.vertical, 6)
        .background(n > 0 ? Ink.white : Ink.surface, in: Capsule())
        .accessibilityLabel(tr("%d-day streak", n))
    }
}

struct EmptyToday: View {
    @Environment(AppModel.self) private var model
    var body: some View {
        VStack(spacing: Grid.x2) {
            LivingMascot(boo: 0.3).frame(width: 140)
            Text(tr("No cards yet")).font(.title2.weight(.bold)).foregroundStyle(Ink.white)
            Text(tr("Say something you want to remember and Echo turns it into a flashcard.")).font(.body)
                .foregroundStyle(Ink.muted).multilineTextAlignment(.center)
            Button(tr("Make my first card")) { withAnimation(.snappy) { model.tab = .talk } }
                .buttonStyle(.borderedProminent).controlSize(.large).foregroundStyle(Ink.ink)
        }
        .frame(maxWidth: .infinity)
    }
}
