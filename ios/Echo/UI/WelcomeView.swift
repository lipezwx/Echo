import SwiftUI
import CoreText

/// First launch: "hello" written by hand in a few languages while the ghost flies around and follows your finger.
/// Then two quick choices (language, what Echo is for) and you're in.
struct WelcomeView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.accessibilityReduceMotion) private var reduce
    @AppStorage("ui", store: Shared.defaults) private var ui = "en"
    @AppStorage("mode", store: Shared.defaults) private var mode = "personal"
    @AppStorage("welcomed", store: Shared.defaults) private var welcomed = false
    @State private var stage = 0
    @State private var remind = true
    @State private var flyer = Flyer()
    @State private var boos = 0

    var body: some View {
        ZStack {
            Ink.bg.ignoresSafeArea()
            Sky(flyer: flyer, still: reduce, perched: stage == 1)
                .ignoresSafeArea()
                .gesture(DragGesture(minimumDistance: 0, coordinateSpace: .global)
                    .onChanged { v in flyer.finger = v.location; if v.translation == .zero { if flyer.tap(v.location) { boos += 1 } } }
                    .onEnded { _ in flyer.finger = nil })
                .accessibilityHidden(true)

            if stage == 0 { hello.transition(.asymmetric(insertion: .opacity, removal: .move(edge: .top).combined(with: .opacity))) }
            else { choices.transition(.move(edge: .bottom).combined(with: .opacity)) }
        }
        .sensoryFeedback(.impact(weight: .light), trigger: boos)
        .sensoryFeedback(.selection, trigger: ui)
        .sensoryFeedback(.selection, trigger: mode)
        .statusBarHidden(stage == 0)
    }

    // MARK: stage 1, hello

    private var hello: some View {
        VStack(spacing: Grid.x2) {
            Spacer()
            HelloWriter(still: reduce).frame(height: 150).padding(.horizontal, Grid.x4).allowsHitTesting(false)
            Text(tr("Welcome to Echo")).font(.title2.weight(.bold)).foregroundStyle(Ink.white)
            Text(tr("Say what you want to remember. Echo turns it into flashcards, and brings one back every day."))
                .font(.body).foregroundStyle(Ink.muted).multilineTextAlignment(.center).padding(.horizontal, Grid.x5)
                .allowsHitTesting(false)
            Spacer()
            Text(tr("Tap him for a boo!")).font(.hand(30, relativeTo: .title3)).foregroundStyle(Ink.muted).allowsHitTesting(false)
            Button {
                withAnimation(.spring(response: 0.6, dampingFraction: 0.85)) { stage = 1 }
            } label: {
                Text(tr("Get started")).font(.title3.weight(.bold)).frame(maxWidth: .infinity).frame(height: 56)
            }
            .buttonStyle(.borderedProminent).tint(Ink.white).foregroundStyle(Ink.ink).buttonBorderShape(.capsule)
            .padding(.horizontal, Grid.x3).padding(.bottom, Grid.x2)
        }
    }

    // MARK: stage 2, make Echo yours

    private var choices: some View {
        VStack(spacing: 0) {
            Color.clear.frame(height: 120)                                // the ghost perches here
            Text(tr("Make Echo yours")).font(.hand(52, relativeTo: .largeTitle)).foregroundStyle(Ink.white)
            ScrollView {
                VStack(alignment: .leading, spacing: Grid.x2) {
                    Text(tr("Your main language")).font(.headline).foregroundStyle(Ink.muted)
                    HStack(spacing: Grid.x1) {
                        ForEach(L10n.languages, id: \.code) { l in
                            Choice(selected: ui == l.code) { withAnimation(.snappy) { ui = l.code } } content: {
                                Text(l.name).font(.headline).frame(maxWidth: .infinity).padding(.vertical, Grid.x2)
                            }
                        }
                    }
                    Text(tr("What are you studying for?")).font(.headline).foregroundStyle(Ink.muted).padding(.top, Grid.x2)
                    ForEach([("personal", "Personal study", "Anything you're curious about, in plain words.", "sparkles"),
                             ("university", "University", "Classes and exams, grouped by course.", "graduationcap")], id: \.0) { m in
                        Choice(selected: mode == m.0) { withAnimation(.snappy) { mode = m.0 } } content: {
                            HStack(spacing: Grid.x2) {
                                Image(systemName: m.3).font(.title2).frame(width: 36)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(tr(m.1)).font(.headline)
                                    Text(tr(m.2)).font(.subheadline).opacity(0.7).multilineTextAlignment(.leading)
                                }
                                Spacer(minLength: 0)
                            }
                            .padding(Grid.x2)
                        }
                    }
                    Toggle(isOn: $remind) { Label(tr("Remind me every day"), systemImage: "bell.badge") }
                        .font(.headline).tint(Ink.white).padding(Grid.x2)
                        .background(Ink.surface, in: RoundedRectangle(cornerRadius: Grid.radius, style: .continuous))
                        .padding(.top, Grid.x2)
                }
                .padding(.horizontal, Grid.x3).padding(.vertical, Grid.x3)
            }
            .scrollIndicators(.hidden)
            Button(action: finish) {
                Text(tr("Start using Echo")).font(.title3.weight(.bold)).frame(maxWidth: .infinity).frame(height: 56)
            }
            .buttonStyle(.borderedProminent).tint(Ink.white).foregroundStyle(Ink.ink).buttonBorderShape(.capsule)
            .padding(.horizontal, Grid.x3).padding(.bottom, Grid.x2)
        }
    }

    private func finish() {
        let cards = model.cards
        Task { if remind { _ = await Reminders.enable(true, cards: cards) } }
        model.ensureDaily()
        model.tab = model.cards.isEmpty ? .talk : .today
        welcomed = true
    }
}

/// A big, easy-to-hit choice that fills in white when picked.
struct Choice<Content: View>: View {
    let selected: Bool
    let action: () -> Void
    @ViewBuilder var content: Content
    var body: some View {
        Button(action: action) {
            content
                .foregroundStyle(selected ? Ink.ink : Ink.white)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(selected ? Ink.white : Ink.surface, in: RoundedRectangle(cornerRadius: Grid.radius, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: Grid.radius, style: .continuous).stroke(selected ? Ink.white : Ink.line, lineWidth: 1))
                .scaleEffect(selected ? 1 : 0.98)
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(selected ? .isSelected : [])
    }
}

// MARK: - the flying ghost

/// The ghost's physics. A plain class on purpose: it changes every frame, and nothing but the canvas needs to know.
final class Flyer {
    var pos = CGPoint(x: -200, y: -200)
    var vel = CGVector.zero
    var finger: CGPoint?
    var visit: CGPoint?                                                   // a tapped spot to fly to…
    var visitUntil: Double = 0                                            // …and until when
    var boo: CGFloat = 0
    var scale: CGFloat = 1
    var last: Double = 0
    var now: Double = 0
    var puffs: [Puff] = []

    struct Puff { var p: CGPoint; var v: CGVector; var born: Double }

    /// A tap on the ghost says boo and puffs little ghosts; a tap anywhere else calls him over.
    func tap(_ p: CGPoint) -> Bool {
        let d: CGFloat = hypot(p.x - pos.x, p.y - pos.y)
        if d < 80 * scale {
            boo = 1
            for i in 0..<7 {
                let a: CGFloat = CGFloat(i) / 7 * 2 * .pi + CGFloat.random(in: -0.3...0.3)
                let s: CGFloat = CGFloat.random(in: 120...220)
                puffs.append(Puff(p: pos, v: CGVector(dx: cos(a) * s, dy: sin(a) * s - 60), born: now))
            }
            return true
        }
        visit = p; visitUntil = now + 1.4
        return false
    }

    func step(_ t: Double, in size: CGSize, perched: Bool, safeTop: CGFloat) {
        let dt: CGFloat = CGFloat(min(1.0 / 30.0, max(0, t - last)))
        last = t; now = t
        if pos.x < -100 { pos = CGPoint(x: size.width * 0.5, y: size.height + 120) }   // flies in from below
        let tc: CGFloat = CGFloat(t)
        var target: CGPoint = CGPoint(x: size.width * (0.5 + 0.3 * sin(tc * 0.55)), y: size.height * (0.24 + 0.08 * sin(tc * 1.1 + 1)))
        if perched { target = CGPoint(x: size.width / 2, y: safeTop + 64) }
        else if let f = finger { target = CGPoint(x: f.x, y: f.y - 90) }
        else if let v = visit, visitUntil > t { target = v }
        let k: CGFloat = finger == nil ? 14 : 48
        let c: CGFloat = finger == nil ? 4.6 : 10
        vel.dx += ((target.x - pos.x) * k - vel.dx * c) * dt
        vel.dy += ((target.y - pos.y) * k - vel.dy * c) * dt
        pos.x += vel.dx * dt
        pos.y += vel.dy * dt
        boo = max(0, boo - dt * 1.4)
        let goal: CGFloat = perched ? 0.62 : 1
        scale += (goal - scale) * min(1, dt * 6)
        puffs.removeAll { t - $0.born > 1.1 }
        for i in puffs.indices {
            puffs[i].p.x += puffs[i].v.dx * dt
            puffs[i].p.y += puffs[i].v.dy * dt
            puffs[i].v.dx *= 0.96
            puffs[i].v.dy = puffs[i].v.dy * 0.96 - 40 * dt
        }
    }
}

/// The welcome sky: small ghosts rising slowly at the back, the mascot in front.
struct Sky: View {
    let flyer: Flyer
    let still: Bool
    let perched: Bool

    var body: some View {
        let top: CGFloat = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow }.first?.safeAreaInsets.top ?? 47
        TimelineView(.animation(minimumInterval: 1 / 60, paused: still)) { tl in
            Canvas { ctx, size in
                Sky.render(&ctx, size: size, t: tl.date.timeIntervalSinceReferenceDate, flyer: flyer, still: still, perched: perched, top: top)
            }
        }
    }

    /// Everything in the sky, drawn once per frame. Kept out of the view body so the compiler checks it quickly.
    static func render(_ ctx: inout GraphicsContext, size: CGSize, t: Double, flyer: Flyer, still: Bool, perched: Bool, top: CGFloat) {
        let tc: CGFloat = CGFloat(t)
        // the rising ghosts
        for i in 0..<9 {
            let s: CGFloat = CGFloat(i)
            let w: CGFloat = 18 + (s * 7).truncatingRemainder(dividingBy: 30)
            let speed: CGFloat = 16 + (s * 5).truncatingRemainder(dividingBy: 14)
            let span: CGFloat = size.height + 160
            let rise: CGFloat = (tc * speed + s * 230).truncatingRemainder(dividingBy: span)
            let y: CGFloat = size.height + 80 - rise
            let x: CGFloat = size.width * (s * 0.137 + 0.06).truncatingRemainder(dividingBy: 1) + sin(tc * 0.6 + s) * 16
            ctx.opacity = Double(0.06 + 0.03 * s.truncatingRemainder(dividingBy: 3))
            Mascot.draw(&ctx, in: CGRect(x: x, y: y, width: w, height: w * 1.1), body: .flat(.white), face: Ink.bg)
        }
        ctx.opacity = 1
        if still {
            let w: CGFloat = perched ? 70 : 120
            let c: CGPoint = perched ? CGPoint(x: size.width / 2, y: top + 64) : CGPoint(x: size.width / 2, y: size.height * 0.26)
            Mascot.draw(&ctx, in: CGRect(x: c.x - w / 2, y: c.y - w * 0.55, width: w, height: w * 1.1))
            return
        }
        flyer.step(t, in: size, perched: perched, safeTop: top)
        // boo puffs
        for p in flyer.puffs {
            let age: CGFloat = CGFloat((t - p.born) / 1.1)
            let w: CGFloat = 22 * (1 - age * 0.4)
            ctx.opacity = Double(max(0, 0.8 * (1 - age)))
            Mascot.draw(&ctx, in: CGRect(x: p.p.x - w / 2, y: p.p.y - w / 2, width: w, height: w * 1.1), body: .flat(Ink.paper), face: Ink.bg, boo: 0.6)
        }
        ctx.opacity = 1
        // a soft shadow far below, so he reads as flying
        let w: CGFloat = 130 * flyer.scale
        let h: CGFloat = w * 1.1
        var shadow = ctx
        shadow.addFilter(.blur(radius: 14))
        shadow.opacity = 0.35
        let ground = CGRect(x: flyer.pos.x - w * 0.35, y: flyer.pos.y + h * 0.75, width: w * 0.7, height: 16)
        shadow.fill(Path(ellipseIn: ground), with: .color(.black))
        // the ghost, leaning into his speed and looking where he's going
        var g = ctx
        g.translateBy(x: flyer.pos.x, y: flyer.pos.y)
        let lean: CGFloat = max(-0.45, min(0.45, flyer.vel.dx / 1400))
        g.rotate(by: .radians(Double(lean)))
        let squash: CGFloat = 1 + max(-0.08, min(0.08, -flyer.vel.dy / 6000))
        g.scaleBy(x: 1 / squash, y: squash)
        let speed: CGFloat = hypot(flyer.vel.dx, flyer.vel.dy)
        var look = CGPoint(x: sin(tc * 0.8) * 0.5, y: 0.1)
        if speed > 30 { look = CGPoint(x: flyer.vel.dx / speed, y: flyer.vel.dy / speed) }
        let blinkPhase: Double = t.truncatingRemainder(dividingBy: 3.7)
        let blink: Double = blinkPhase < 0.14 ? sin(blinkPhase / 0.14 * Double.pi) : 0
        let boo: Double = Double(max(flyer.boo, min(0.5, speed / 2400)))
        Mascot.draw(&g, in: CGRect(x: -w / 2, y: -h / 2, width: w, height: h), look: look, boo: boo, blink: blink)
    }
}

// MARK: - hello, written by hand

/// Writes a word the way a pen would: the outline draws itself, then the ink fills in from the left.
struct HelloWriter: View {
    let still: Bool
    static let words = ["hello", "olá", "hola", "bonjour", "ciao", "hallo"]
    @State private var i = 0
    @State private var stroke = 0.0
    @State private var ink = 0.0
    @State private var fade = 1.0

    var body: some View {
        ZStack {
            WordShape(word: Self.words[i]).trim(from: 0, to: stroke)
                .stroke(Ink.white, style: StrokeStyle(lineWidth: 1.4, lineCap: .round, lineJoin: .round))
            WordShape(word: Self.words[i]).fill(Ink.white).mask { RevealMask(amount: ink) }
        }
        .opacity(fade)
        .shadow(color: .white.opacity(0.25), radius: 16)
        .accessibilityElement().accessibilityLabel(Self.words[i])
        .task(id: still) {
            if still { stroke = 1; ink = 1; return }
            while !Task.isCancelled {
                stroke = 0; ink = 0; fade = 1
                withAnimation(.easeInOut(duration: 1.7)) { stroke = 1 }
                withAnimation(.easeInOut(duration: 1.4).delay(0.45)) { ink = 1 }
                try? await Task.sleep(for: .seconds(3.6))
                withAnimation(.easeIn(duration: 0.35)) { fade = 0 }
                try? await Task.sleep(for: .seconds(0.4))
                i = (i + 1) % Self.words.count
            }
        }
    }
}

/// Uncovers its content from left to right.
struct RevealMask: Shape {
    var amount: Double
    var animatableData: Double { get { amount } set { amount = newValue } }
    func path(in r: CGRect) -> Path {
        Path(CGRect(x: r.minX - 20, y: r.minY - 40, width: (r.width + 40) * amount, height: r.height + 80))
    }
}

/// A word in Echo's handwriting font as a shape, centered in whatever rect it gets.
struct WordShape: Shape {
    let word: String
    private static var cache: [String: CGPath] = [:]

    func path(in r: CGRect) -> Path {
        let base = Self.outline(word)
        let b = base.boundingBoxOfPath
        guard b.width > 0, b.height > 0 else { return Path() }
        let s = min(r.width / b.width, r.height / b.height)
        let t = CGAffineTransform(translationX: r.midX, y: r.midY)
            .scaledBy(x: s, y: -s)
            .translatedBy(x: -b.midX, y: -b.midY)
        return Path(base).applying(t)
    }

    private static func outline(_ word: String) -> CGPath {
        if let p = cache[word] { return p }
        let font = CTFontCreateWithName("Sacramento-Regular" as CFString, 200, nil)
        let line = CTLineCreateWithAttributedString(NSAttributedString(string: word, attributes: [NSAttributedString.Key(kCTFontAttributeName as String): font]))
        let out = CGMutablePath()
        for run in (CTLineGetGlyphRuns(line) as? [CTRun]) ?? [] {
            let attrs = CTRunGetAttributes(run) as NSDictionary
            let runFont = attrs[kCTFontAttributeName as String].map { $0 as! CTFont } ?? font
            let n = CTRunGetGlyphCount(run)
            var glyphs = [CGGlyph](repeating: 0, count: n), at = [CGPoint](repeating: .zero, count: n)
            CTRunGetGlyphs(run, CFRange(location: 0, length: n), &glyphs)
            CTRunGetPositions(run, CFRange(location: 0, length: n), &at)
            for k in 0..<n {
                if let g = CTFontCreatePathForGlyph(runFont, glyphs[k], nil) {
                    out.addPath(g, transform: CGAffineTransform(translationX: at[k].x, y: at[k].y))
                }
            }
        }
        cache[word] = out
        return out
    }
}
