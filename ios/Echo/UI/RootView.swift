import SwiftUI

/// Four native tabs, Echo's background behind them, short messages on top, and the ghost's fly-out above everything.
struct RootView: View {
    @Environment(AppModel.self) private var model
    @AppStorage("welcomed", store: Shared.defaults) private var welcomed = false
    @AppStorage("ui", store: Shared.defaults) private var ui = "en"

    var body: some View {
        @Bindable var model = model
        ZStack {
            TabView(selection: $model.tab) {
                TodayView().tabItem { Label(tr("Today"), systemImage: "sun.max") }.tag(Tab.today)
                TalkView().tabItem { Label(tr("Talk"), systemImage: "waveform") }.tag(Tab.talk)
                DecksView().tabItem { Label(tr("Cards"), systemImage: "rectangle.stack") }.tag(Tab.cards)
                SettingsView().tabItem { Label(tr("Settings"), systemImage: "gearshape") }.tag(Tab.settings)
            }
            .toolbarBackground(Ink.panel.opacity(0.92), for: .tabBar)
            .toolbarBackground(.visible, for: .tabBar)
            .id(ui)                                                        // a new language redraws every screen at once

            if let f = model.flight { GhostFly(flight: f).ignoresSafeArea().allowsHitTesting(false) }
        }
        .overlay(alignment: .bottom) { Toast().padding(.bottom, 64) }
        .fullScreenCover(isPresented: Binding(get: { !welcomed }, set: { welcomed = !$0 })) { WelcomeView() }
    }
}

/// A short message near the bottom, with Undo after a delete.
struct Toast: View {
    @Environment(AppModel.self) private var model
    var body: some View {
        if let msg = model.toast {
            HStack(spacing: Grid.x2) {
                Text(msg).font(.subheadline.weight(.semibold)).foregroundStyle(Ink.ink)
                if model.undo != nil {
                    Button(tr("Undo")) { model.undoDelete() }
                        .font(.subheadline.weight(.bold)).foregroundStyle(Ink.white)
                        .padding(.horizontal, 14).padding(.vertical, 6).background(Ink.ink, in: Capsule())
                }
            }
            .padding(.leading, 20).padding(.trailing, model.undo != nil ? 8 : 20).padding(.vertical, 10)
            .background(Ink.white, in: Capsule())
            .shadow(color: .black.opacity(0.35), radius: 16, y: 6)
            .transition(.move(edge: .bottom).combined(with: .opacity))
            .accessibilityElement(children: .combine)
        }
    }
}

/// The room behind every screen: deep graphite, one big soft ghost, and a few small ones drifting by.
struct EchoBackground: View {
    @Environment(\.accessibilityReduceMotion) private var reduce
    @AppStorage("motion", store: Shared.defaults) private var motion = true

    var body: some View {
        GeometryReader { g in
            ZStack {
                LinearGradient(colors: [Color(hex: 0x17171A), Ink.bg], startPoint: .top, endPoint: .bottom)
                MascotView(body_: .flat(.white), face: Ink.bg.opacity(0.9))
                    .frame(width: g.size.width * 0.9).opacity(0.05)
                    .position(x: g.size.width * 0.8, y: g.size.height * 0.86)
                TimelineView(.animation(minimumInterval: 1 / 20, paused: reduce || !motion)) { tl in
                    Canvas { ctx, size in EchoBackground.drift(&ctx, size: size, t: tl.date.timeIntervalSinceReferenceDate) }
                }
            }
        }
        .ignoresSafeArea()
        .accessibilityHidden(true)
    }

    /// Five small ghosts drifting slowly.
    static func drift(_ ctx: inout GraphicsContext, size: CGSize, t raw: Double) {
        let t: CGFloat = CGFloat(raw)
        let widths: [CGFloat] = [26, 40, 22, 56, 32]
        for i in 0..<5 {
            let s: CGFloat = CGFloat(i)
            let w: CGFloat = widths[i]
            let x: CGFloat = size.width * (0.12 + 0.19 * s) + sin(t * (0.21 + 0.05 * s) + s) * 18
            let y: CGFloat = size.height * (0.15 + 0.17 * s) + cos(t * (0.17 + 0.04 * s) + s * 2) * 22
            ctx.opacity = i % 2 == 0 ? 0.07 : 0.09
            Mascot.draw(&ctx, in: CGRect(x: x, y: y, width: w, height: w * 1.1), body: .flat(.white), face: Ink.bg)
        }
    }
}

/// A card that turns over in 3D. The face switches exactly at the edge-on moment, so it never shows mirrored.
struct FlipView<Front: View, Back: View>: View, Animatable {
    var angle: Double
    let front: Front
    let back: Back

    init(angle: Double, @ViewBuilder front: () -> Front, @ViewBuilder back: () -> Back) {
        self.angle = angle; self.front = front(); self.back = back()
    }
    var animatableData: Double { get { angle } set { angle = newValue } }

    var body: some View {
        let a = (angle.truncatingRemainder(dividingBy: 360) + 360).truncatingRemainder(dividingBy: 360)
        let showBack = a > 90 && a < 270
        ZStack {
            front.opacity(showBack ? 0 : 1)
            back.rotation3DEffect(.degrees(180), axis: (x: 0, y: 1, z: 0)).opacity(showBack ? 1 : 0)
        }
        .rotation3DEffect(.degrees(angle), axis: (x: 0, y: 1, z: 0), perspective: 0.45)
    }
}

/// A small rounded label, like "Question".
struct Pill: View {
    let text: String
    var dark = false
    var body: some View {
        Text(text).font(.caption.weight(.bold)).foregroundStyle(dark ? Ink.ink : Ink.white)
            .padding(.horizontal, 12).padding(.vertical, 4)
            .background(dark ? Ink.ink.opacity(0.1) : Ink.line, in: Capsule())
    }
}

/// "Test yourself": a question that opens to show its answer.
struct QARow: View {
    let n: Int
    let qa: QA
    @State private var open = false
    var body: some View {
        Button { withAnimation(.spring(response: 0.35, dampingFraction: 0.85)) { open.toggle() } } label: {
            VStack(alignment: .leading, spacing: Grid.x1) {
                HStack(alignment: .firstTextBaseline, spacing: 12) {
                    Image(systemName: "plus").font(.subheadline.weight(.bold)).rotationEffect(.degrees(open ? 45 : 0)).foregroundStyle(Ink.muted)
                    Text("\(n).  \(qa.q)").font(.body.weight(.medium)).foregroundStyle(Ink.white).multilineTextAlignment(.leading)
                    Spacer(minLength: 0)
                }
                if open { Text(qa.a).font(.body).foregroundStyle(Ink.muted).padding(.leading, 28).transition(.opacity.combined(with: .move(edge: .top))) }
            }
            .padding(.vertical, 14).contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .sensoryFeedback(.selection, trigger: open)
        .accessibilityHint(open ? "" : tr("Tap to see the answer"))
    }
}

/// A rounded, slightly raised surface for grouped content.
struct Surface<Content: View>: View {
    @ViewBuilder var content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 0) { content }
            .padding(.horizontal, Grid.x3).padding(.vertical, Grid.x1)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Ink.surface, in: RoundedRectangle(cornerRadius: Grid.radius, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: Grid.radius, style: .continuous).stroke(Ink.line, lineWidth: 1))
    }
}

extension View {
    /// A section title in Echo's handwriting, sized with Dynamic Type.
    func handTitle() -> some View { self.font(.hand(40, relativeTo: .title)).foregroundStyle(Ink.white) }
}
