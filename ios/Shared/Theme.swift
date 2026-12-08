import SwiftUI

extension Color {
    init(hex: UInt32, opacity: Double = 1) {
        self.init(.sRGB, red: Double((hex >> 16) & 0xFF) / 255, green: Double((hex >> 8) & 0xFF) / 255,
                  blue: Double(hex & 0xFF) / 255, opacity: opacity)
    }
}

/// Echo's palette: near-black graphite, bright text, white for what you act on. Same as the desktop app.
enum Ink {
    static let bg = Color(hex: 0x0B0B0C), panel = Color(hex: 0x131315), surface = Color(hex: 0x1D1D20)
    static let raised = Color(hex: 0x2A2A2E), line = Color(hex: 0x3A3A3F), line2 = Color(hex: 0x6A6A70)
    static let text = Color(hex: 0xEDEDED), muted = Color(hex: 0xBDBDBD), white = Color(hex: 0xF7F7F7)
    static let paper = Color(hex: 0xF6F5F1), ink = Color(hex: 0x121214)
}

/// The 8-point grid everything sits on.
enum Grid {
    static let x1: CGFloat = 8, x2: CGFloat = 16, x3: CGFloat = 24, x4: CGFloat = 32, x5: CGFloat = 40, x6: CGFloat = 48
    static let radius: CGFloat = 20
}

extension Font {
    /// The handwriting, for greetings and titles. Scales with Dynamic Type.
    static func hand(_ size: CGFloat, relativeTo style: Font.TextStyle = .largeTitle) -> Font {
        .custom("Sacramento-Regular", size: size, relativeTo: style)
    }
    /// The serif, for questions on cards.
    static func serif(_ size: CGFloat, relativeTo style: Font.TextStyle = .title) -> Font {
        .custom("InstrumentSerif-Regular", size: size, relativeTo: style)
    }
}
