<div align="center">

<img src="assets/icon.png" width="128" alt="Echo app icon">

# Echo

**Say something you want to remember. Get it back as a flashcard, one a day.**

[![Download for Windows](https://img.shields.io/badge/Download-installer.exe-f5f5f5?style=for-the-badge&logo=windows&logoColor=0a0a0a&labelColor=f5f5f5)](https://github.com/lipezwx/echo/releases/latest/download/installer.exe)

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![PySide6](https://img.shields.io/badge/PySide6-41CD52?style=flat-square&logo=qt&logoColor=white) ![NVIDIA NIM](https://img.shields.io/badge/NVIDIA%20NIM-76B900?style=flat-square&logo=nvidia&logoColor=white) ![Whisper](https://img.shields.io/badge/Whisper-offline%20voice-0a0a0a?style=flat-square) ![Qwen](https://img.shields.io/badge/Qwen%202.5-offline%20AI-0a0a0a?style=flat-square)

</div>

Echo is a small desktop app for remembering things. Click the ghost and talk. Echo writes down what you said and turns it into a flashcard. Every day it shows you one card, so what you learned sticks.

It lives in a slim black and white panel at the bottom of your screen, over frosted glass, like a native Mac app.

<p align="center">
  <img src="assets/today.png" width="48%" alt="Today">
  <img src="assets/capture.png" width="48%" alt="New card">
  <img src="assets/library.png" width="48%" alt="My cards">
  <img src="assets/settings.png" width="48%" alt="Settings">
</p>
<p align="center"><sub>Screenshots are drawn offscreen over a sample wallpaper, to show the glass.</sub></p>

## Install

1. Download **[installer.exe](https://github.com/lipezwx/echo/releases/latest/download/installer.exe)**
2. Open it and click **Install**. No admin rights needed
3. Open Echo, go to **New card** and click the ghost

Voice and smart cards work right away. The speech model and the AI are included and run on your computer, so nothing you say leaves it and Echo works offline. The installer is about 1.2 GB because of them.

## What it does

- **Talk or type.** Speech is turned into text offline with Whisper, in English, Portuguese, Spanish and more, with a live sound meter while you talk
- **Smart flashcards.** The AI finds the main topic and makes it the card's title, like *Photosynthesis* or *Compound interest*. Every card has a question, a short answer, why it's true, and three questions that go from remembering to using it. If you get a fact wrong, the card has the right one
- **One card a day.** Today's card stays the same all day, and you can ask for another
- **Always smart.** A built-in AI (Qwen 2.5) makes every card on your computer, no key or internet needed
- **My cards.** Your cards in a list, with the open card beside it. Search them all. Deleting takes two clicks, so nothing goes by accident

## The panel

- **Wide and low.** Echo opens at the bottom centre of your screen. Every screen has two sides, so nothing needs a long scroll: the card and its questions, the ghost and your words, the list and the open card
- **Record from anywhere.** The **Record** button in the top strip works on every tab. Press it, talk, press it again
- **Collapse it.** Click the third dot, or double-click the top strip, and the panel shrinks to just the strip. Click any tab to open it again
- **Stays on top.** The pin keeps Echo above your other windows. Click it to let go
- **Resize it.** Drag any edge or corner. Echo remembers its size and place for next time

## Smart cards

Pick the engine in **Settings, Smart cards**.

| Engine | What you need | Notes |
| --- | --- | --- |
| Built-in AI, Qwen 2.5 1.5B | Nothing | The default. Runs on your computer, works offline |
| NVIDIA | A free key from [build.nvidia.com](https://build.nvidia.com) | Bigger models: DeepSeek V3.1 (default), Qwen3 Next 80B, Llama 3.3 70B, or type any model name from NVIDIA |

Echo never loses a card. If NVIDIA doesn't answer, the built-in AI makes it. If that can't run either, Echo makes a simple card from your own words, still titled by its main topic.

## Frosted glass

Echo asks your system to blur whatever is behind the panel.

| System | Glass |
| --- | --- |
| macOS | The system's own vibrancy |
| Windows | Acrylic blur |
| Linux | A dark tint. Whether it also blurs depends on your compositor |

Turn it off in **Settings, Window, Frosted glass** for a solid panel.

## Keyboard

On a Mac, use ⌘ where it says Ctrl.

| Keys | Action |
| --- | --- |
| Ctrl+1 to Ctrl+4 | Today, New card, My cards, Settings |
| Ctrl+R | Start or stop talking |
| Ctrl+N | New card |
| Ctrl+F | Search your cards |
| Ctrl+. | Collapse or open the panel |
| Ctrl+Enter | Make the card |
| Space | Flip today's card |

## Run from source

```bash
pip install -r requirements.txt
python echo.py
```

When run from source, the voice model downloads on first use, and the AI model (about 1 GB) downloads with your first card. On a Mac this also installs PyObjC, which is how Echo asks for the glass. Cards are saved in `%APPDATA%\Echo` on Windows and `~/.local/share/echo` elsewhere. If something goes wrong, `echo.log` in the same folder says what.

Fonts: [Instrument Serif](https://fonts.google.com/specimen/Instrument+Serif) and [Inter](https://rsms.me/inter/), both under the SIL Open Font License.
