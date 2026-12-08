import SwiftUI
import UIKit

@main
struct EchoApp: App {
    @State private var model = AppModel()
    @Environment(\.scenePhase) private var phase

    init() {
        // Large titles in Echo's handwriting; small (inline) titles stay in the system font.
        let bar = UINavigationBarAppearance()
        bar.configureWithTransparentBackground()
        let scrolled = UINavigationBarAppearance()
        scrolled.configureWithDefaultBackground()
        scrolled.backgroundEffect = UIBlurEffect(style: .systemChromeMaterialDark)
        bar.largeTitleTextAttributes = [.font: UIFont(name: "Sacramento-Regular", size: 50) ?? .systemFont(ofSize: 34, weight: .bold),
                                        .foregroundColor: UIColor(white: 0.97, alpha: 1)]
        bar.titleTextAttributes = [.font: UIFont.systemFont(ofSize: 17, weight: .semibold), .foregroundColor: UIColor(white: 0.97, alpha: 1)]
        scrolled.largeTitleTextAttributes = bar.largeTitleTextAttributes
        scrolled.titleTextAttributes = bar.titleTextAttributes
        UINavigationBar.appearance().standardAppearance = scrolled
        UINavigationBar.appearance().scrollEdgeAppearance = bar
        UINavigationBar.appearance().compactAppearance = scrolled
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environment(model)
                .preferredColorScheme(.dark)
                .tint(Ink.white)
                .onOpenURL { url in if url.host == "today" { model.tab = .today } }
                .task { OnDevice.prewarm() }
        }
        .onChange(of: phase) { _, p in if p == .active { model.reload(); Reminders.reschedule(model.cards) } }
    }
}
