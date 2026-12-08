import Foundation
import Security

/// Claude, ChatGPT and Gemini over their APIs. Keys live in the iPhone's Keychain, never in plain settings.
enum Cloud: String, CaseIterable, Identifiable {
    case claude, chatgpt, gemini
    var id: String { rawValue }
    var name: String { ["claude": "Claude", "chatgpt": "ChatGPT", "gemini": "Gemini"][rawValue]! }
    var keyPage: URL {
        URL(string: ["claude": "https://console.anthropic.com/settings/keys", "chatgpt": "https://platform.openai.com/api-keys",
                     "gemini": "https://aistudio.google.com/apikey"][rawValue]!)!
    }

    var key: String? { Keychain.get(rawValue) }
    var model: String? { Shared.defaults.string(forKey: "\(rawValue)_model") }
    var isConnected: Bool { key != nil && model != nil }

    func disconnect() { Keychain.delete(rawValue); Shared.defaults.removeObject(forKey: "\(rawValue)_model") }

    /// Checks the key by listing its models, picks the best one for flashcards, and saves both.
    func connect(key raw: String) async throws -> String {
        let key = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        let models = try await listModels(key)
        guard let best = models.first else { throw AIError.badKey }
        Keychain.set(key, for: rawValue); Shared.defaults.set(best, forKey: "\(rawValue)_model")
        return best
    }

    private func listModels(_ key: String) async throws -> [String] {
        switch self {
        case .claude:
            let d = try await Net.json("https://api.anthropic.com/v1/models", headers: ["x-api-key": key, "anthropic-version": "2023-06-01"])
            let ids = (d["data"] as? [[String: Any]] ?? []).compactMap { $0["id"] as? String }      // newest first already
            return ids.sorted { ($0.contains("sonnet") ? 0 : $0.contains("haiku") ? 1 : 2) < ($1.contains("sonnet") ? 0 : $1.contains("haiku") ? 1 : 2) }
        case .chatgpt:
            let d = try await Net.json("https://api.openai.com/v1/models", headers: ["Authorization": "Bearer \(key)"])
            let skip = ["audio", "realtime", "transcribe", "tts", "image", "search", "instruct", "codex", "nano"]
            let ids = (d["data"] as? [[String: Any]] ?? []).compactMap { $0["id"] as? String }
                .filter { id in id.hasPrefix("gpt-") && !skip.contains(where: { id.contains($0) }) && id.range(of: #"\d{4}-\d\d-\d\d"#, options: .regularExpression) == nil }
            return ids.sorted { (Net.version($0), $0.contains("mini") ? 1 : 0) > (Net.version($1), $1.contains("mini") ? 1 : 0) }
        case .gemini:
            let d = try await Net.json("https://generativelanguage.googleapis.com/v1beta/models?key=\(key)")
            let ids = (d["models"] as? [[String: Any]] ?? []).filter { (($0["supportedGenerationMethods"] as? [String]) ?? []).contains("generateContent") }
                .compactMap { ($0["name"] as? String)?.components(separatedBy: "/").last }
                .filter { id in id.contains("gemini") && !["tts", "image", "embedding", "live", "audio", "exp"].contains(where: { id.contains($0) }) }
            return ids.sorted { (Net.version($0), $0.contains("flash") && !$0.contains("lite") ? 1 : 0) > (Net.version($1), $1.contains("flash") && !$1.contains("lite") ? 1 : 0) }
        }
    }

    /// Asks the model; returns its text (JSON, as the instructions say).
    func ask(system: String, user: String, tokens: Int = 1400) async throws -> String {
        guard let key, let model else { throw AIError.unavailable }
        switch self {
        case .claude:
            let d = try await Net.json("https://api.anthropic.com/v1/messages", body: [
                "model": model, "max_tokens": tokens, "system": system, "messages": [["role": "user", "content": user]]],
                headers: ["x-api-key": key, "anthropic-version": "2023-06-01"])
            return (d["content"] as? [[String: Any]] ?? []).compactMap { $0["text"] as? String }.joined()
        case .chatgpt:
            let d = try await Net.json("https://api.openai.com/v1/chat/completions", body: [
                "model": model, "max_completion_tokens": tokens * 3, "response_format": ["type": "json_object"],
                "messages": [["role": "system", "content": system], ["role": "user", "content": user]]],
                headers: ["Authorization": "Bearer \(key)"])
            return ((d["choices"] as? [[String: Any]])?.first?["message"] as? [String: Any])?["content"] as? String ?? ""
        case .gemini:
            let d = try await Net.json("https://generativelanguage.googleapis.com/v1beta/models/\(model):generateContent?key=\(key)", body: [
                "systemInstruction": ["parts": [["text": system]]], "contents": [["role": "user", "parts": [["text": user]]]],
                "generationConfig": ["responseMimeType": "application/json", "temperature": 0.2]])
            let parts = (((d["candidates"] as? [[String: Any]])?.first?["content"] as? [String: Any])?["parts"] as? [[String: Any]]) ?? []
            return parts.compactMap { $0["text"] as? String }.joined()
        }
    }
}

enum Net {
    static func json(_ url: String, body: [String: Any]? = nil, headers: [String: String] = [:]) async throws -> [String: Any] {
        guard let u = URL(string: url) else { throw AIError.unavailable }
        var r = URLRequest(url: u, timeoutInterval: 90)
        r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        for (k, v) in headers { r.setValue(v, forHTTPHeaderField: k) }
        if let body { r.httpMethod = "POST"; r.httpBody = try JSONSerialization.data(withJSONObject: body) }
        let (data, resp) = try await URLSession.shared.data(for: r)
        guard (resp as? HTTPURLResponse)?.statusCode ?? 500 < 300 else { throw AIError.badKey }
        return (try JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:]
    }
    /// "gpt-5.1-mini" → 5.1, "gemini-2.5-flash" → 2.5
    static func version(_ id: String) -> Double {
        guard let r = id.range(of: #"\d+(\.\d+)?"#, options: .regularExpression) else { return 0 }
        return Double(id[r]) ?? 0
    }
}

enum Keychain {
    private static func query(_ account: String) -> [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "io.github.lipezwx.echo", kSecAttrAccount as String: account]
    }
    static func set(_ value: String, for account: String) {
        delete(account)
        var q = query(account); q[kSecValueData as String] = Data(value.utf8)
        q[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(q as CFDictionary, nil)
    }
    static func get(_ account: String) -> String? {
        var q = query(account); q[kSecReturnData as String] = true; q[kSecMatchLimit as String] = kSecMatchLimitOne
        var out: AnyObject?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess, let d = out as? Data else { return nil }
        return String(data: d, encoding: .utf8)
    }
    static func delete(_ account: String) { SecItemDelete(query(account) as CFDictionary) }
}
