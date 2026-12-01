<div align="center">

<img src="assets/icon.png" width="128" alt="Echo app icon">

# Echo

**Say something you want to remember. Get it back as a flashcard, one a day.**

[![Download for Windows](https://img.shields.io/badge/Download-installer.exe-efe6c4?style=for-the-badge&logo=windows&logoColor=0e1311&labelColor=efe6c4)](https://github.com/lipezwx/echo/releases/latest/download/installer.exe)

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![PySide6](https://img.shields.io/badge/PySide6-41CD52?style=flat-square&logo=qt&logoColor=white) ![NVIDIA NIM](https://img.shields.io/badge/NVIDIA%20NIM-76B900?style=flat-square&logo=nvidia&logoColor=white) ![Whisper](https://img.shields.io/badge/Whisper-offline%20voice-0e1311?style=flat-square)

</div>

Echo is a small desktop app for remembering things. Click the ghost and talk. Echo writes down what you said and turns it into a flashcard. Every day it shows you one card, so what you learned sticks.

<p align="center">
  <img src="assets/today.png" width="24%" alt="Today">
  <img src="assets/capture.png" width="24%" alt="New card">
  <img src="assets/library.png" width="24%" alt="My cards">
  <img src="assets/settings.png" width="24%" alt="Settings">
</p>

## Install

1. Download **[installer.exe](https://github.com/lipezwx/echo/releases/latest/download/installer.exe)**
2. Open it and click **Install**. No admin rights needed
3. Open Echo, go to **New card** and click the ghost

Voice works right away: the speech model is included and runs on your computer, so nothing you say leaves it.

## What it does

- **Talk or type.** Speech is turned into text offline with Whisper, in English, Portuguese, Spanish and more, with a live sound meter while you talk
- **Flashcards.** Every card has a question, an answer and three questions to test yourself
- **One card a day.** Today's card stays the same all day, and you can ask for another
- **Smarter cards (optional).** Add a free NVIDIA key in Settings and AI writes the answer, the reasoning and the test questions
- **My cards.** Search everything you saved. Deleting takes two clicks, so nothing goes by accident

## Keyboard

| Keys | Action |
| --- | --- |
| Ctrl+1 to Ctrl+4 | Today, New card, My cards, Settings |
| Ctrl+R | Start or stop talking |
| Ctrl+Enter | Make the card |
| Space | Flip today's card |

## Run from source

```bash
pip install -r requirements.txt
python echo.py
```

The voice model downloads on first use when run from source. Cards are saved in `%APPDATA%\Echo` on Windows and `~/.local/share/echo` elsewhere.

Fonts: [Instrument Serif](https://fonts.google.com/specimen/Instrument+Serif) and [Inter](https://rsms.me/inter/), both under the SIL Open Font License.
