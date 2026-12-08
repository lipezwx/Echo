import SwiftUI

/// The ghost's outline: a dome, straight sides and a zig-zag hem. Fills whatever rect it is given (draw it 10% taller than wide).
struct GhostShape: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        func pt(_ x: CGFloat, _ y: CGFloat) -> CGPoint { CGPoint(x: r.minX + x * r.width, y: r.minY + y * r.height) }
        p.move(to: pt(0, 1)); p.addLine(to: pt(0, 0.5))
        p.addCurve(to: pt(0.5, 0), control1: pt(0, 0.15), control2: pt(0.22, 0))
        p.addCurve(to: pt(1, 0.5), control1: pt(0.78, 0), control2: pt(1, 0.15))
        p.addLine(to: pt(1, 1))
        for (x, y) in [(0.83, 0.88), (0.67, 1.0), (0.5, 0.88), (0.33, 1.0), (0.17, 0.88)] { p.addLine(to: pt(x, y)) }
        p.closeSubpath()
        return p
    }
}

/// Echo's mascot, the same drawing as the app icon: one body, two pie-cut pupils (old-cartoon style), one open "boo!" mouth.
enum Mascot {
    enum Body { case light, dark, flat(Color), none }

    /// A pie-cut pupil in thousandths of the ghost's width/height. Made once.
    static let pupil: Path = {
        let eye = Path(ellipseIn: CGRect(x: -62, y: -104, width: 124, height: 208))
        var cut = Path(); cut.move(to: CGPoint(x: 6, y: -18))
        for deg in stride(from: CGFloat(-82), through: -16, by: 2) {
            let a: CGFloat = deg * .pi / 180
            cut.addLine(to: CGPoint(x: 6 + 170 * cos(a), y: -18 + 170 * sin(a)))
        }
        cut.closeSubpath()
        return eye.subtracting(cut)
    }()

    /// Draws the mascot into `rect`. look (-1...1) moves the pupils, boo (0...1) opens the mouth, blink (0...1) closes the eyes.
    static func draw(_ ctx: inout GraphicsContext, in rect: CGRect, body: Body = .light, face: Color? = nil,
                     look: CGPoint = .zero, boo: Double = 0, blink: Double = 0) {
        let shape = GhostShape().path(in: rect)
        switch body {
        case .light:
            ctx.fill(shape, with: .radialGradient(Gradient(stops: [.init(color: .white, location: 0), .init(color: Color(hex: 0xECECF0), location: 0.55),
                                                                  .init(color: Color(hex: 0xA9A9B2), location: 1)]),
                                                  center: CGPoint(x: rect.minX + rect.width * 0.32, y: rect.minY + rect.height * 0.2),
                                                  startRadius: 0, endRadius: hypot(rect.width, rect.height) * 0.85))
        case .dark:
            ctx.fill(shape, with: .linearGradient(Gradient(colors: [Color(hex: 0x3A3A40), Ink.ink]),
                                                  startPoint: CGPoint(x: rect.minX + rect.width * 0.2, y: rect.minY),
                                                  endPoint: CGPoint(x: rect.minX + rect.width * 0.8, y: rect.maxY)))
        case .flat(let c): ctx.fill(shape, with: .color(c))
        case .none: break
        }
        var ink = Color(hex: 0x0E0E11)
        if case .dark = body { ink = Ink.paper }
        if let face { ink = face }
        ctx.fill(facePath(in: rect, look: look, boo: boo, blink: blink), with: .color(ink))
    }

    /// The two pupils and the mouth, as one path in `rect`.
    static func facePath(in rect: CGRect, look: CGPoint = .zero, boo booD: Double = 0, blink blinkD: Double = 0) -> Path {
        let boo: CGFloat = CGFloat(booD), blink: CGFloat = CGFloat(blinkD)
        let toRect = CGAffineTransform(scaleX: rect.width / 1000, y: rect.height / 1100)
            .concatenating(CGAffineTransform(translationX: rect.minX, y: rect.minY))
        let lx: CGFloat = max(-1, min(1, look.x)) * 34
        let ly: CGFloat = max(-1, min(1, look.y)) * 30
        var out = Path()
        let eyes: [(x: CGFloat, tilt: CGFloat)] = [(372, 8), (618, -4)]
        for e in eyes {
            let sx: CGFloat = 1 + 0.06 * boo
            let sy: CGFloat = (1 + 0.12 * boo) * (1 - 0.88 * blink)
            let t = CGAffineTransform(scaleX: sx, y: sy)
                .concatenating(CGAffineTransform(rotationAngle: e.tilt * .pi / 180))
                .concatenating(CGAffineTransform(translationX: e.x + lx, y: 360 + ly))
                .concatenating(toRect)
            out.addPath(pupil.applying(t))
        }
        let mw: CGFloat = 116 * (1 + 0.35 * boo), mh: CGFloat = 148 * (1 + 0.55 * boo)
        let mouth = Path(ellipseIn: CGRect(x: -mw / 2, y: -mh / 2, width: mw, height: mh))
        let mt = CGAffineTransform(rotationAngle: -6 * .pi / 180)
            .concatenating(CGAffineTransform(translationX: 498 + lx * 0.4, y: 575 + ly * 0.3)).concatenating(toRect)
        out.addPath(mouth.applying(mt))
        return out
    }
}

/// The face alone as a shape, for places where a Canvas isn't welcome (widgets).
struct MascotFace: Shape {
    var look: CGPoint = .zero
    var boo: Double = 0
    func path(in r: CGRect) -> Path { Mascot.facePath(in: r, look: look, boo: boo) }
}

/// The mascot built from plain shapes: cheap, sharp at any size, and fine inside a widget.
struct StaticMascot: View {
    var dark = false
    var look: CGPoint = .zero
    var boo: Double = 0
    var body: some View {
        ZStack {
            if dark {
                GhostShape().fill(LinearGradient(colors: [Color(hex: 0x3A3A40), Ink.ink], startPoint: .topLeading, endPoint: .bottomTrailing))
            } else {
                GhostShape().fill(RadialGradient(colors: [.white, Color(hex: 0xECECF0), Color(hex: 0xA9A9B2)], center: UnitPoint(x: 0.32, y: 0.2), startRadius: 0, endRadius: 140))
            }
            MascotFace(look: look, boo: boo).fill(dark ? Ink.paper : Color(hex: 0x0E0E11))
        }
        .aspectRatio(1 / 1.1, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// The mascot as a view. It keeps the ghost's 1 : 1.1 shape inside whatever space it gets.
struct MascotView: View {
    var body_: Mascot.Body = .light
    var face: Color? = nil
    var look: CGPoint = .zero
    var boo: Double = 0
    var blink: Double = 0

    var body: some View {
        Canvas { ctx, size in
            let w = min(size.width, size.height / 1.1), h = w * 1.1
            Mascot.draw(&ctx, in: CGRect(x: (size.width - w) / 2, y: (size.height - h) / 2, width: w, height: h),
                        body: body_, face: face, look: look, boo: boo, blink: blink)
        }
        .aspectRatio(1 / 1.1, contentMode: .fit)
        .accessibilityHidden(true)
    }
}

/// A mascot that lives on its own: it bobs, blinks now and then and glances around. Pauses when motion is off.
struct LivingMascot: View {
    var body_: Mascot.Body = .light
    var face: Color? = nil
    var boo: Double = 0
    var look: CGPoint? = nil
    var seed: Double = 0
    @Environment(\.accessibilityReduceMotion) private var reduce
    @AppStorage("motion", store: Shared.defaults) private var motion = true

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: reduce || !motion)) { tl in
            let p = Pose(time: tl.date.timeIntervalSinceReferenceDate, seed: seed, still: reduce || !motion)
            MascotView(body_: body_, face: face, look: look ?? p.look, boo: boo, blink: p.blink).offset(y: p.bob)
        }
    }
}

/// Where a living mascot looks, how far it has bobbed and whether it is blinking, at a moment in time.
struct Pose {
    var look: CGPoint
    var blink: Double
    var bob: CGFloat

    init(time: Double, seed: Double, still: Bool) {
        let t: Double = time + seed * 7
        let phase: Double = (t + seed).truncatingRemainder(dividingBy: 4.3)
        blink = phase < 0.14 ? sin(phase / 0.14 * Double.pi) : 0
        let lx: Double = sin(t * 0.7 + seed) * 0.6
        let ly: Double = cos(t * 0.5 + seed) * 0.3 - 0.2
        look = CGPoint(x: lx, y: ly)
        bob = still ? 0 : CGFloat(sin(t * 1.6 + seed) * 3)
    }
}
