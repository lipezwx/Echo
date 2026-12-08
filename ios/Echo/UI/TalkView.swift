import SwiftUI

/// Talk to Echo: hold the ghost and speak (or tap to start and stop), or type. The AI decides what to do with it.
struct TalkView: View {
    @Environment(AppModel.self) private var model
    @State private var speech = Speech()
    @State private var typed = ""
    @State private var busy = false
    @State private var reply: String?
    @State private var pressStart: Date?
    @State private var wasRecording = false
    @State private var held = false
    @State private var sent = 0
    @FocusState private var typing: Bool
    @AppStorage("broker", store: Shared.defaults) private var smart = true

    var body: some View {
        NavigationStack {
            VStack(spacing: Grid.x2) {
                VStack(alignment: .leading, spacing: Grid.x1) {
                    Text(tr("Talk to Echo")).font(.hand(52)).foregroundStyle(Ink.white)
                    Text(tr("Hold the ghost to talk, or tap to start and stop.")).font(.subheadline).foregroundStyle(Ink.muted)
                }
                .frame(maxWidth: .infinity, alignment: .leading)

                Spacer(minLength: Grid.x2)
                ghostButton
                Text(status).font(.headline).foregroundStyle(Ink.white).multilineTextAlignment(.center)
                    .contentTransition(.opacity).animation(.easeInOut(duration: 0.2), value: status)

                if !speech.text.isEmpty {
                    Text(speech.text).font(.body).foregroundStyle(Ink.text).frame(maxWidth: .infinity, alignment: .leading)
                        .padding(Grid.x2).background(Ink.surface, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                        .transition(.move(edge: .bottom).combined(with: .opacity))
                }
                if let reply, !reply.isEmpty {
                    HStack(alignment: .top, spacing: 12) {
                        MascotView(body_: .light).frame(width: 26)
                        Text(reply).font(.body).foregroundStyle(Ink.ink)
                    }
                    .padding(Grid.x2).frame(maxWidth: .infinity, alignment: .leading)
                    .background(Ink.white, in: RoundedRectangle(cornerRadius: 16, style: .continuous))
                    .transition(.scale(scale: 0.9).combined(with: .opacity))
                }
                if speech.denied {
                    VStack(spacing: Grid.x1) {
                        Label(tr("Microphone is off"), systemImage: "mic.slash").font(.headline)
                        Text(tr("Allow the microphone and speech recognition in Settings to talk to Echo. You can still type.")).font(.footnote)
                            .foregroundStyle(Ink.muted).multilineTextAlignment(.center)
                        if let url = URL(string: UIApplication.openSettingsURLString) { Link(tr("Open Settings"), destination: url).font(.footnote.weight(.semibold)) }
                    }
                }
                Spacer(minLength: Grid.x2)

                HStack(alignment: .bottom, spacing: 12) {
                    TextField(tr("Or type here"), text: $typed, axis: .vertical)
                        .lineLimit(1...5).focused($typing).submitLabel(.send).onSubmit { send(typed) }
                        .padding(.horizontal, Grid.x2).padding(.vertical, 12)
                        .background(Ink.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous).stroke(typing ? Ink.white : Ink.line, lineWidth: typing ? 2 : 1))
                    Button { send(typed) } label: {
                        Image(systemName: "arrow.up").font(.headline.weight(.bold)).foregroundStyle(Ink.ink)
                            .frame(width: 48, height: 48).background(Ink.white, in: Circle())
                    }
                    .disabled(typed.trimmingCharacters(in: .whitespaces).isEmpty || busy)
                    .opacity(typed.trimmingCharacters(in: .whitespaces).isEmpty ? 0.4 : 1)
                    .accessibilityLabel(tr("Send"))
                }
            }
            .padding(.horizontal, Grid.x3).padding(.bottom, Grid.x2)
            .background { EchoBackground() }
            .toolbar(.hidden, for: .navigationBar)
            .animation(.spring(response: 0.4, dampingFraction: 0.85), value: speech.text.isEmpty)
            .animation(.spring(response: 0.4, dampingFraction: 0.8), value: reply)
            .sensoryFeedback(.success, trigger: sent)
            .sensoryFeedback(.impact(weight: .medium), trigger: speech.isRecording)
        }
    }

    private var status: String {
        if busy { return tr("Thinking…") }
        if speech.isRecording { return held ? tr("Let go to stop") : tr("Tap to stop") }
        return ""
    }

    /// The ghost: rings pulse with your voice while it listens, its mouth moves as you talk, a ring spins while it thinks.
    private var ghostButton: some View {
        TimelineView(.animation(paused: !speech.isRecording && !busy)) { tl in
            let t = tl.date.timeIntervalSinceReferenceDate
            ZStack {
                if speech.isRecording {
                    ForEach(0..<3) { i in
                        let k = (t * 0.6 + Double(i) / 3).truncatingRemainder(dividingBy: 1)
                        Circle().stroke(Ink.white.opacity(0.5 * (1 - k)), lineWidth: 2).frame(width: 150 + k * 110)
                    }
                    Circle().fill(Ink.white.opacity(0.12)).frame(width: 160 + speech.level * 90)
                }
                Circle().fill(speech.isRecording ? Ink.white : Ink.surface).frame(width: 150)
                    .overlay(Circle().stroke(speech.isRecording ? .clear : Ink.line2, lineWidth: 1.5))
                if busy {
                    Circle().trim(from: 0, to: 0.25).stroke(Ink.white, style: StrokeStyle(lineWidth: 3, lineCap: .round))
                        .frame(width: 172).rotationEffect(.radians(t * 4))
                }
                LivingMascot(body_: speech.isRecording ? .dark : .light, boo: speech.isRecording ? min(1, speech.level * 2.2) : 0,
                             look: speech.isRecording ? .zero : nil, seed: 2)
                    .frame(width: 72)
            }
            .frame(width: 260, height: 260)
        }
        .scaleEffect(held ? 1.06 : 1)
        .animation(.spring(response: 0.3, dampingFraction: 0.6), value: held)
        .contentShape(Circle())
        .gesture(
            DragGesture(minimumDistance: 0)
                .onChanged { _ in
                    guard pressStart == nil, !busy else { return }
                    pressStart = Date(); wasRecording = speech.isRecording
                    if !wasRecording { typing = false; reply = nil; Task { await speech.start() } }
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { if pressStart != nil && !wasRecording { held = true } }
                }
                .onEnded { _ in
                    let long = Date().timeIntervalSince(pressStart ?? Date()) > 0.4
                    if wasRecording || long { Task { send(await speech.stop()) } }       // held down, or a second tap: done talking
                    pressStart = nil; held = false
                })
        .accessibilityLabel(tr("Talk to Echo"))
        .accessibilityAddTraits(.isButton)
        .accessibilityAction { Task { if speech.isRecording { send(await speech.stop()) } else { await speech.start() } } }
    }

    private func send(_ text: String) {
        let t = text.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !t.isEmpty, !busy else { return }
        busy = true; typing = false; reply = nil
        Task {
            let r = await AI.handle(t, smart: smart)
            busy = false; sent += 1
            let msg = model.apply(r)
            if r.action != "answer" { typed = ""; speech.text = "" }
            reply = msg
        }
    }
}
