<div align="center">

<img src="assets/icon.png" width="128" alt="Echo app icon">

# Echo

**Say a thought out loud. Get it back as a flashcard, one a day.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![PySide6](https://img.shields.io/badge/PySide6-41CD52?style=flat-square&logo=qt&logoColor=white) ![NVIDIA](https://img.shields.io/badge/NVIDIA%20NIM-76B900?style=flat-square&logo=nvidia&logoColor=white)

</div>

Echo is a small desktop app for remembering things. Tap the ghost and speak, or type, and Echo turns what you said into a study card: a question, a short answer, the reasoning behind it and three questions to check yourself. Each day it brings back one card, the one you've seen least recently.

<p align="center">
  <img src="assets/today.png" width="24%" alt="Today">
  <img src="assets/capture.png" width="24%" alt="Capture">
  <img src="assets/library.png" width="24%" alt="Library">
  <img src="assets/settings.png" width="24%" alt="Settings">
</p>

## Features

- **Voice or text capture.** Speech is transcribed by NVIDIA Riva Parakeet, with a live recording timer
- **AI study cards.** Llama 3.1 70B on NVIDIA NIM writes the question, answer, reasoning and three questions
- **One echo a day.** Today's card stays fixed for the day, and you can swap it for another
- **Flip card.** Click it or press Space to see the answer
- **Searchable library.** Delete takes two taps, so you can't remove a card by accident
- **Works offline.** Without an API key, Echo still makes a simpler card from your own sentences
- Frameless rounded window with a ghost-and-rain look, in RainingMD's ink-and-cream palette

## Run it

```bash
pip install PySide6 nvidia-riva-client
python echo.py
```

Paste a free key from [build.nvidia.com](https://build.nvidia.com) into **Settings** to turn on voice and full AI cards.

## Keyboard

| Keys | Action |
| --- | --- |
| Ctrl+1 to Ctrl+4 | Today, Capture, Library, Settings |
| Ctrl+R | Start or stop recording |
| Ctrl+N | New card (focus the text box) |
| Ctrl+Enter | Make the flashcard |
| Space | Flip today's card |

Cards are stored locally in `~/.local/share/echo/cards.json`.
