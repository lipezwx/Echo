import AppIntents
import Foundation
#if canImport(WidgetKit)
import WidgetKit
#endif

/// Turns today's card over right on the Home Screen. Seeing the answer counts for your streak.
struct FlipCardIntent: AppIntent {
    static var title: LocalizedStringResource = "Flip today's card"
    static var description = IntentDescription("Shows the answer to today's Echo card, or the question again.")
    static var isDiscoverable = false

    func perform() async throws -> some IntentResult {
        let d = Shared.defaults
        let back = !d.bool(forKey: "widget_back")
        d.set(back, forKey: "widget_back")
        if back { Shared.markReviewed() }
        #if canImport(WidgetKit)
        WidgetCenter.shared.reloadAllTimelines()
        #endif
        return .result()
    }
}

/// Another card for today, straight from the widget.
struct NextCardIntent: AppIntent {
    static var title: LocalizedStringResource = "Another Echo card"
    static var description = IntentDescription("Swaps today's Echo card for another one.")
    static var isDiscoverable = false

    func perform() async throws -> some IntentResult {
        var cards = Shared.load()
        _ = Shared.daily(&cards, skip: true)                            // saves, and reloads the widget
        return .result()
    }
}
