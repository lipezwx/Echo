import Foundation
import Speech
import AVFoundation
import Observation

/// Turns your voice into text, on the iPhone itself when it can (offline). Also measures loudness, so the ghost's mouth moves with you.
@Observable
final class Speech {
    var text = ""
    var level: Double = 0
    var isRecording = false
    var denied = false

    private let engine = AVAudioEngine()
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?

    private var locale: Locale {
        switch Shared.defaults.string(forKey: "ui") ?? "en" {
        case "pt": return Locale(identifier: "pt-BR")
        case "es": return Locale(identifier: "es-ES")
        default: return Locale(identifier: "en-US")
        }
    }

    /// Asks for the microphone and speech recognition the first time you talk (not before).
    func authorize() async -> Bool {
        let speech = await withCheckedContinuation { c in SFSpeechRecognizer.requestAuthorization { c.resume(returning: $0) } }
        let mic = await AVAudioApplication.requestRecordPermission()
        denied = !(speech == .authorized && mic)
        return !denied
    }

    func start() async {
        guard !isRecording, await authorize(), let rec = SFSpeechRecognizer(locale: locale), rec.isAvailable else { return }
        text = ""; level = 0
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.record, mode: .measurement, options: .duckOthers)
        try? session.setActive(true, options: .notifyOthersOnDeactivation)
        let req = SFSpeechAudioBufferRecognitionRequest()
        req.shouldReportPartialResults = true
        if rec.supportsOnDeviceRecognition { req.requiresOnDeviceRecognition = true }
        req.addsPunctuation = true
        request = req
        let input = engine.inputNode, format = input.outputFormat(forBus: 0)
        input.removeTap(onBus: 0)
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buf, _ in
            req.append(buf)
            guard let ch = buf.floatChannelData?[0] else { return }
            var sum: Float = 0
            for i in 0..<Int(buf.frameLength) { sum += ch[i] * ch[i] }
            let rms = sqrt(sum / Float(max(1, buf.frameLength)))
            DispatchQueue.main.async { self?.level = (self?.level ?? 0) * 0.6 + Double(min(1, rms * 12)) * 0.4 }
        }
        engine.prepare()
        do { try engine.start() } catch { return }
        isRecording = true
        task = rec.recognitionTask(with: req) { [weak self] result, error in
            if let result { DispatchQueue.main.async { self?.text = result.bestTranscription.formattedString } }
            if error != nil || result?.isFinal == true { DispatchQueue.main.async { self?.finish() } }
        }
    }

    /// Stops listening; the final words arrive a moment later.
    func stop() async -> String {
        guard isRecording else { return text }
        request?.endAudio()
        engine.stop(); engine.inputNode.removeTap(onBus: 0)
        try? await Task.sleep(nanoseconds: 600_000_000)
        finish()
        return text
    }

    private func finish() {
        guard isRecording else { return }
        isRecording = false; level = 0
        task?.cancel(); task = nil; request = nil
        if engine.isRunning { engine.stop(); engine.inputNode.removeTap(onBus: 0) }
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}
