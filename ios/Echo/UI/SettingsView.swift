import SwiftUI
import UniformTypeIdentifiers

/// Everything you can change, in one native list. Same choices as Echo for desktop.
struct SettingsView: View {
    @Environment(AppModel.self) private var model
    @AppStorage("ui", store: Shared.defaults) private var ui = "en"
    @AppStorage("mode", store: Shared.defaults) private var mode = "personal"
    @AppStorage("engine", store: Shared.defaults) private var engine = "auto"
    @AppStorage("group", store: Shared.defaults) private var group = "auto"
    @AppStorage("motion", store: Shared.defaults) private var motion = true
    @AppStorage("reminder", store: Shared.defaults) private var reminder = false
    @AppStorage("reminder_min", store: Shared.defaults) private var reminderMin = 9 * 60
    @AppStorage("welcomed", store: Shared.defaults) private var welcomed = true
    @State private var importing = false
    @State private var keyFor: Cloud?
    @State private var refresh = 0                                     // redraws the key rows after a change

    var body: some View {
        NavigationStack {
            Form {
                Section(tr("You and Echo")) {
                    Picker(tr("Language"), selection: $ui) {
                        ForEach(L10n.languages, id: \.code) { Text($0.name).tag($0.code) }
                    }
                    Picker(tr("Echo is for"), selection: $mode) {
                        Text(tr("Personal study")).tag("personal")
                        Text(tr("University")).tag("university")
                    }
                }

                Section {
                    Picker(tr("Engine"), selection: $engine) {
                        ForEach(Engine.allCases) { e in Text(e.label).tag(e.rawValue) }
                    }
                    .pickerStyle(.navigationLink)
                    HStack(alignment: .top, spacing: Grid.x2) {
                        Image(systemName: OnDevice.isAvailable ? "checkmark.seal.fill" : "info.circle")
                            .foregroundStyle(OnDevice.isAvailable ? Ink.white : Ink.muted).font(.title3)
                        Text(OnDevice.isAvailable
                             ? tr("Apple Intelligence is ready. Cards are made on this iPhone, offline and private.")
                             : tr("Apple Intelligence isn't available on this iPhone, or is still getting ready. Add a key below, or Echo makes simple cards from your own words."))
                            .font(.subheadline).foregroundStyle(Ink.muted)
                    }
                    .padding(.vertical, 4)
                } header: { Text(tr("Smart cards")) }

                Section {
                    ForEach(Cloud.allCases) { c in CloudRow(cloud: c, edit: { keyFor = c }).id("\(c.rawValue)\(refresh)") }
                } header: { Text(tr("Your AI subscription")) } footer: {
                    Text(tr("On iPhone, Claude, ChatGPT and Gemini connect with an API key from each company. Pro, Plus and Gemini plans don't include one; their apps can't be signed into from other apps. The key stays in your iPhone's Keychain."))
                }

                Section {
                    Toggle(tr("Remind me every day"), isOn: Binding(get: { reminder }, set: { on in
                        Task { reminder = await Reminders.enable(on, cards: model.cards) }
                    }))
                    if reminder {
                        DatePicker(tr("Time"), selection: Binding(
                            get: { Calendar.current.date(bySettingHour: reminderMin / 60, minute: reminderMin % 60, second: 0, of: Date()) ?? Date() },
                            set: { d in
                                let c = Calendar.current.dateComponents([.hour, .minute], from: d)
                                reminderMin = (c.hour ?? 9) * 60 + (c.minute ?? 0); Reminders.reschedule(model.cards)
                            }), displayedComponents: .hourAndMinute)
                    }
                    NavigationLink { WidgetHelp() } label: { Label(tr("Home Screen widget"), systemImage: "square.grid.2x2") }
                } header: { Text(tr("Daily card")) }

                Section(tr("Organize")) {
                    Picker(tr("Organize"), selection: $group) {
                        Text(tr("The AI groups them by topic")).tag("auto")
                        Text(tr("I sort them myself")).tag("manual")
                    }
                    .pickerStyle(.inline).labelsHidden()
                }

                Section(tr("Motion")) {
                    Toggle(tr("Motion effects"), isOn: $motion)
                }

                Section(tr("My cards")) {
                    Button { importing = true } label: { Label(tr("Import from Echo for desktop"), systemImage: "square.and.arrow.down") }
                    ShareLink(item: model.exportURL) { Label(tr("Export my cards"), systemImage: "square.and.arrow.up") }
                        .disabled(model.cards.isEmpty)
                }

                Section(tr("About")) {
                    LabeledContent(tr("Version"), value: Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "")
                    Link(destination: URL(string: "https://github.com/lipezwx/Echo")!) {
                        LabeledContent("GitHub", value: "lipezwx/Echo")
                    }
                    Button(tr("Show the welcome again")) { welcomed = false }
                }
            }
            .scrollContentBackground(.hidden)
            .background { EchoBackground() }
            .navigationTitle(tr("Settings"))
            .onChange(of: group) { _, _ in model.cards = model.cards }    // decks regroup at once
            .fileImporter(isPresented: $importing, allowedContentTypes: [.json]) { r in
                if case .success(let url) = r { model.importCards(from: url) }
            }
            .sheet(item: $keyFor, onDismiss: { refresh += 1 }) { c in KeySheet(cloud: c).presentationDetents([.medium, .large]) }
        }
    }
}

/// One AI company: connected (with its model) or a one-tap Paste key button.
struct CloudRow: View {
    let cloud: Cloud
    let edit: () -> Void
    @State private var busy = false
    @State private var error = false
    @State private var model = ""

    var body: some View {
        HStack(spacing: Grid.x2) {
            Image(systemName: cloud.isConnected ? "checkmark.circle.fill" : "circle.dashed")
                .font(.title3).foregroundStyle(cloud.isConnected ? Ink.white : Ink.line2)
                .contentTransition(.symbolEffect(.replace))
            VStack(alignment: .leading, spacing: 2) {
                Text(cloud.name).font(.body.weight(.semibold))
                if busy { Text(tr("Checking…")).font(.caption).foregroundStyle(Ink.muted) }
                else if error { Text(tr("That key didn't work.")).font(.caption).foregroundStyle(.red) }
                else if cloud.isConnected { Text(tr("Connected · %@", cloud.model ?? "")).font(.caption).foregroundStyle(Ink.muted).lineLimit(1) }
            }
            Spacer()
            if busy { ProgressView() }
            else if cloud.isConnected {
                Button(tr("Remove"), role: .destructive) { cloud.disconnect(); error = false; model = "" }
                    .buttonStyle(.bordered).controlSize(.small)
            } else {
                // PasteButton reads the clipboard without iOS asking first: copy a key, tap once, done.
                PasteButton(payloadType: String.self) { s in
                    guard let k = s.first else { return }
                    Task { await connect(k) }
                }
                .labelStyle(.titleOnly).buttonBorderShape(.capsule).controlSize(.small).tint(Ink.white)
            }
        }
        .contentShape(Rectangle())
        .onTapGesture { if !busy { edit() } }
        .sensoryFeedback(.success, trigger: model)
        .sensoryFeedback(.error, trigger: error) { _, new in new }
        .animation(.snappy, value: busy)
        .accessibilityAction(named: tr("API key")) { edit() }
    }

    private func connect(_ key: String) async {
        busy = true; error = false
        do { model = try await cloud.connect(key: key) } catch { self.error = true }
        busy = false
    }
}

/// Typing or pasting a key by hand, with a link to the page where each company gives one out.
struct KeySheet: View {
    let cloud: Cloud
    @Environment(\.dismiss) private var dismiss
    @State private var key = ""
    @State private var busy = false
    @State private var error = false
    @FocusState private var focused: Bool

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    SecureField(tr("API key"), text: $key)
                        .textContentType(.password).textInputAutocapitalization(.never).autocorrectionDisabled()
                        .focused($focused).submitLabel(.done).onSubmit { Task { await connect() } }
                    PasteButton(payloadType: String.self) { s in if let k = s.first { key = k; Task { await connect() } } }
                        .labelStyle(.titleAndIcon)
                } footer: {
                    if error { Text(tr("That key didn't work.")).foregroundStyle(.red) }
                    else if cloud.isConnected { Text(tr("Connected · %@", cloud.model ?? "")) }
                }
                Section {
                    Link(destination: cloud.keyPage) { Label(tr("Get a key"), systemImage: "arrow.up.right.square") }
                    if cloud.isConnected {
                        Button(tr("Remove"), role: .destructive) { cloud.disconnect(); dismiss() }
                    }
                }
            }
            .navigationTitle(cloud.name).navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button(tr("Cancel")) { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    if busy { ProgressView() } else {
                        Button(tr("Done")) { Task { await connect() } }.disabled(key.trimmingCharacters(in: .whitespaces).isEmpty)
                    }
                }
            }
            .onAppear { focused = !cloud.isConnected }
            .sensoryFeedback(.error, trigger: error) { _, new in new }
        }
    }

    private func connect() async {
        guard !key.trimmingCharacters(in: .whitespaces).isEmpty else { return }
        busy = true; error = false
        do { _ = try await cloud.connect(key: key); dismiss() } catch { self.error = true }
        busy = false
    }
}

/// How to add the widget, with a live preview of what it looks like.
struct WidgetHelp: View {
    @Environment(AppModel.self) private var model
    var body: some View {
        ScrollView {
            VStack(spacing: Grid.x4) {
                WidgetPreview(card: model.daily ?? model.cards.first)
                    .frame(width: 170, height: 170)
                    .rotation3DEffect(.degrees(-8), axis: (x: 1, y: 1, z: 0))
                    .shadow(color: .black.opacity(0.5), radius: 24, y: 14)
                    .padding(.top, Grid.x4)
                Text(tr("Touch and hold your Home Screen, tap Edit, then Add Widget, and pick Echo. It shows today's card and your streak, and you can flip it right there."))
                    .font(.body).foregroundStyle(Ink.text).multilineTextAlignment(.center).padding(.horizontal, Grid.x3)
            }
        }
        .background { EchoBackground() }
        .navigationTitle(tr("Home Screen widget")).navigationBarTitleDisplayMode(.inline)
    }
}

/// A small, still picture of the widget for the help page.
struct WidgetPreview: View {
    let card: Card?
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text(tr("Today's card")).font(.caption2.weight(.bold)).foregroundStyle(Ink.ink.opacity(0.55))
                Spacer()
                Label("\(max(Shared.streak, 1))", systemImage: "flame.fill").font(.caption2.weight(.bold)).foregroundStyle(Ink.ink)
            }
            Spacer(minLength: 0)
            Text(card?.front ?? tr("Open Echo to make your first card"))
                .font(.subheadline.weight(.semibold)).foregroundStyle(Ink.ink).lineLimit(4)
            Spacer(minLength: 0)
            HStack {
                MascotView(body_: .dark).frame(width: 26)
                Spacer()
                Text(tr("Flip")).font(.caption.weight(.bold)).foregroundStyle(Ink.paper)
                    .padding(.horizontal, 12).padding(.vertical, 5).background(Ink.ink, in: Capsule())
            }
        }
        .padding(14)
        .background(LinearGradient(colors: [.white, Ink.paper], startPoint: .top, endPoint: .bottom), in: RoundedRectangle(cornerRadius: 24, style: .continuous))
    }
}
