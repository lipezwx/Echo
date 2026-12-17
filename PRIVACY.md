# Privacy

Echo is built to keep what you learn on your computer.

## What stays on your computer

- **Your cards**, your streak, XP and achievements. They're saved in `%APPDATA%\Echo` on Windows and `~/.local/share/echo` on macOS and Linux (`cards.json`, `cards.backup.json`, `progress.json`).
- **Your voice.** Whisper turns speech into text on your computer. Recordings are never saved or sent anywhere.
- **The built-in AI.** Qwen3 1.7B runs on your computer, so with it nothing you say or type leaves your computer.

Echo has no account, no analytics, no tracking and no ads.

## When something leaves your computer

Only when you choose it:

| You choose | What is sent | To |
| --- | --- | --- |
| Another AI in **Settings, AI** (NVIDIA, or your Claude, ChatGPT or Gemini plan or key) | The words of the card you're making or checking | That company, under its own privacy policy |
| **Echo Pro**, when it's available | Your license key and a label like "Echo 3.0.0 · Windows", when you activate and about once a week | Lemon Squeezy, the store that sells Echo Pro |
| **Share my streak** | Nothing. The picture is saved in your Pictures folder and copied to your clipboard; you decide where to paste it | — |

Ollama and LM Studio run on your own computer too.

## Deleting your data

Quit Echo and delete the folder above. To turn off Echo Pro on one computer and free it for another, use **Settings, Echo Pro**.

Questions: open an issue at [github.com/lipezwx/echo](https://github.com/lipezwx/echo/issues).
