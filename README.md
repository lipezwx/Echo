<div align="center">

<img src="assets/icon.png" width="160" alt="Echo app icon: a friendly ghost waving hello">

# Echo

**Say something you want to remember. Get it back as a flashcard, one a day.**

[![Windows](https://img.shields.io/badge/Windows-.exe-f5f5f5?style=for-the-badge&logo=windows&logoColor=0a0a0a&labelColor=f5f5f5)](https://github.com/lipezwx/echo/releases/latest/download/echo-installer-windows.exe)
[![macOS](https://img.shields.io/badge/macOS-.dmg-f5f5f5?style=for-the-badge&logo=apple&logoColor=0a0a0a&labelColor=f5f5f5)](https://github.com/lipezwx/echo/releases/latest/download/echo-installer-macos.dmg)
[![Linux](https://img.shields.io/badge/Linux-.run-f5f5f5?style=for-the-badge&logo=linux&logoColor=0a0a0a&labelColor=f5f5f5)](https://github.com/lipezwx/echo/releases/latest/download/echo-installer-linux.run)
[![iPhone](https://img.shields.io/badge/iPhone-.ipa-f5f5f5?style=for-the-badge&logo=apple&logoColor=0a0a0a&labelColor=f5f5f5)](#iphone)

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) ![PySide6](https://img.shields.io/badge/PySide6-41CD52?style=flat-square&logo=qt&logoColor=white) ![NVIDIA NIM](https://img.shields.io/badge/NVIDIA%20NIM-76B900?style=flat-square&logo=nvidia&logoColor=white) ![Whisper](https://img.shields.io/badge/Whisper-offline%20voice-0a0a0a?style=flat-square) ![Qwen](https://img.shields.io/badge/Qwen3%201.7B-offline%20AI-0a0a0a?style=flat-square)

</div>

Echo is a small app for remembering things, on your computer and on your iPhone. Click the ghost and talk about something you learned, and Echo writes the flashcard: a question on the front, the answer on the back. Each day it brings back the card you're closest to forgetting. Say your answer out loud (or type it) and Echo checks it, then flip the card and tell Echo whether you knew it. Cards you know come back less and less often, so what you learned sticks.

It lives in a deep graphite panel at the bottom of your screen, with big, high-contrast text and buttons and one soft ghost resting behind it. The first time you open it, Echo says *hello* in handwriting, the way a new Mac does, and its ghost flies around the screen. He follows your pointer, leans into his turns, watches where you are, and goes *boo!* when you click him (or press B), puffing out little ghosts. Then you pick two things:

- **Your main language: English, Português or Español.** The whole app switches on the spot, Echo listens for that language, and the AI writes your cards in it
- **Personal study or University.** Personal study gives friendly cards with everyday examples. University gives precise cards with the key definition or formula, exam-style questions (recall, application, why), and groups them by course, like *Calculus I* or *Organic Chemistry*

Both can be changed any time in **Settings, You and Echo**. Then pick a daily goal, and Echo becomes a habit, the way Duolingo does: review one card a day and your **streak** grows.

<p align="center">
  <img src="assets/decks.png" width="100%" alt="My cards: each deck is a playing card with its own ghost, a due badge, a mastery bar and an exam countdown">
  <br><sub><b>My cards.</b> Each deck is a playing card: due today, how well you know it, an exam countdown, and silver foil once it's mastered.</sub>
</p>

<table>
  <tr>
    <td width="50%" valign="top"><img src="assets/today.png" alt="Today: the card you're closest to forgetting, with a box to say or type your answer"><br><sub><b>Today.</b> The card you're closest to forgetting. Say or type your answer before you flip it.</sub></td>
    <td width="50%" valign="top"><img src="assets/checked.png" alt="Your answer checked: Almost, with what was missing, a Heads up note and why it's true"><br><sub><b>Checked.</b> Echo says how close you were and what you missed, and flags mix-ups under <i>Heads up</i>.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="assets/capture.png" alt="New card: click the ghost and talk, type, paste notes or drop a PDF"><br><sub><b>New card.</b> Talk, type, paste your notes or drop a PDF. One card per topic.</sub></td>
    <td width="50%" valign="top"><img src="assets/settings.png" alt="Settings: study mode, language, microphone, AI and daily card"><br><sub><b>Settings.</b> Study mode, language, microphone, which AI, and the daily card.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="assets/celebrate.png" alt="Rating a card: it flies off with a spin, sparks and +10 XP float up, the streak flame flares"><br><sub><b>I knew it.</b> The card is tossed away, sparks and <i>+10 XP</i> float up, the ghosts hop and the streak flame flares.</sub></td>
    <td width="50%" valign="top"><img src="assets/session.png" alt="Session complete: cards today, how many you knew, XP and the streak"><br><sub><b>Session complete.</b> Cards today, how many you knew, XP and your streak, counting up.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="assets/progress.png" alt="Your progress: the streak, freezes, a calendar of 16 weeks, the daily goal, this week's XP and achievements"><br><sub><b>Your progress.</b> Streak, freezes, 16 weeks of days, your goal, this week's XP and achievements.</sub></td>
    <td width="50%" valign="top"><img src="assets/deck-open.png" alt="A deck opened: its flashcards, which lift and tilt toward your pointer"><br><sub><b>Inside a deck.</b> Cards lift and tilt toward your pointer and turn over in 3D.</sub></td>
  </tr>
  <tr>
    <td width="50%" valign="top"><img src="assets/welcome.png" alt="Welcome: hello written by hand while the ghost flies around"><br><sub><b>Welcome.</b> <i>hello</i> writes itself by hand while the ghost flies around.</sub></td>
    <td width="50%" valign="top"><img src="assets/welcome-setup.png" alt="Pick your language, Personal study or University, and a daily goal"><br><sub><b>Make it yours.</b> Your language, Personal study or University, and a daily goal.</sub></td>
  </tr>
</table>

<p align="center">
  <img src="assets/folded.png" width="100%" alt="The panel folded down to its dock: window buttons, tabs and the record button">
  <br><sub><b>Folded.</b> The whole panel folds down to its dock, with the record button beside it.</sub>
  <br><br><sub>Screenshots are drawn offscreen over a sample wallpaper.</sub>
</p>

## Install

| System | Download | How |
| --- | --- | --- |
| Windows 10 and 11 | **[echo-installer-windows.exe](https://github.com/lipezwx/echo/releases/latest/download/echo-installer-windows.exe)** | Open it and click **Install**. No admin rights needed |
| macOS 14+ (Apple Silicon) | **[echo-installer-macos.dmg](https://github.com/lipezwx/echo/releases/latest/download/echo-installer-macos.dmg)** | Drag Echo to Applications. The first time, right-click Echo and choose **Open**, since the app isn't notarized by Apple |
| Linux (x86-64) | **[echo-installer-linux.run](https://github.com/lipezwx/echo/releases/latest/download/echo-installer-linux.run)** | Run `sh echo-installer-linux.run`. Echo appears in your app menu, or run `echo-app`. Remove it with `sh echo-installer-linux.run --uninstall` |

Then open Echo, go to **New card** and click the ghost.

Voice and smart cards work right away. The speech model and the AI are included and run on your computer, so nothing you say leaves it and Echo works offline. Each installer is about 1.2 GB because of them.

## iPhone

Echo for iPhone is a native SwiftUI app with the same ghost, the same cards and the same AI choices, made for one hand.

<p align="center">
  <img src="assets/iphone-welcome.jpg" width="24%" alt="Welcome: hello written by hand">
  <img src="assets/iphone-today.jpg" width="24%" alt="Today's card">
  <img src="assets/iphone-talk.jpg" width="24%" alt="Talk to Echo">
  <img src="assets/iphone-cards.jpg" width="24%" alt="Cards as a deck of playing cards">
</p>

- **Today.** A big card you tap to turn over in 3D, and swipe away for another. Your streak sits next to the greeting, Duolingo style: it grows each day you look at an answer
- **Talk.** Touch and hold the ghost and talk; let go and the AI does the rest. His mouth opens with your voice and rings pulse around him. Speech is turned into text on the iPhone. You can also type
- **Cards, as a deck.** Each category is a playing card with its own living ghost. Press one and it lifts and tilts toward your finger; let go and the ghost flies out at you, the screen dims, and that deck's cards are dealt onto the table. Tap a card to flip it, touch and hold to open, move or delete it
- **Home Screen widget, like Duolingo's.** Today's card in small, medium and large sizes, and on the Lock Screen. Flip it or get another without opening the app, and seeing the answer counts for your streak. After 6 pm, if you haven't looked yet, the ghost on the widget gets a little anxious. Add a daily reminder in **Settings, Daily card**
- **Welcome.** *hello* writes itself by hand in a few languages while the ghost flies around; drag him with your finger or tap him for a boo. Then pick your language and Personal study or University

**AI on iPhone.** **Automatic** uses Apple Intelligence on the iPhone itself, offline and private (iPhone 15 Pro or newer, iOS 26, with Apple Intelligence turned on). You can also connect Claude, ChatGPT or Gemini: copy an API key from the company's site, then tap **Paste** next to its name in **Settings, Your AI subscription**. Echo checks the key, picks the best model and keeps the key in the Keychain. Pro, Plus and Gemini plans can't be signed into from other iPhone apps, so on iPhone it's the key. Without any AI, Echo makes simple cards from your own words, so it never fails.

**Your cards on both.** **Settings, My cards** imports the `cards.json` from Echo for desktop and exports yours, with the same fields.

**Install.** Apple only lets App Store apps install with one tap, so for now there are two ways:

1. Download **[echo-ios-unsigned.ipa](https://github.com/lipezwx/echo/releases/latest/download/echo-ios-unsigned.ipa)** and install it with [AltStore](https://altstore.io) or [Sideloadly](https://sideloadly.io) using your Apple ID
2. Or build it: on a Mac with Xcode 26, run `cd ios && brew install xcodegen && xcodegen generate && open Echo.xcodeproj`, pick your team under **Signing & Capabilities** for both targets, and press Run

Needs iOS 17 or newer. Apple Intelligence needs iOS 26.

## What it does

- **Talk, and it knows what you mean.** Talk about three topics and you get three cards. Say *find my cards about chemistry*, *open the card on black holes*, *delete the mitochondria card* (with Undo right there) or *let's review*, and it happens at once, with no AI to wait for. Ask a question and Echo answers in a few sentences, with **Keep as a card** under the answer
- **Talk or type.** Speech is turned into text offline with Whisper, in English, Portuguese, Spanish and more, with a live sound meter while you talk
- **Short, clear flashcards.** The AI finds the main topic and makes it the card's title, like *Photosynthesis* or *Compound interest*. Every card asks about one idea and has a one-sentence answer, plus a line on why it's true and three short questions to go deeper, which stay hidden until you've answered
- **It catches mix-ups.** Say something that isn't quite right (*the wind causes the tides*) and the card teaches the right fact, with a **Heads up** note saying what was wrong. Bigger AIs catch more of these than the small built-in one
- **Say your answer, and Echo checks it.** On **Today**, click the microphone (or press S) and answer out loud, or type it. Echo tells you **You got it**, **Almost** or **Not quite**, with one line on what you missed, and suggests the right button. Saying an answer is what makes it stick (psychologists call it the production effect), and checking it beats guessing whether you knew it
- **It remembers for you.** **Today** shows the card you're closest to forgetting. Answer, flip, then **I knew it** (or 2) and it comes back in 2 days, then 4, 8, up to 64; **Not yet** (or 1) and it comes back tomorrow. One card a day is enough; if more are due, keep going or **Skip**. Each card in My cards says when it's back
- **Notes and PDFs.** Paste your class notes, or drop a `.txt`, `.md` or `.pdf` on **New card**, and Echo reads them a passage at a time, a few cards per passage, saving each batch as it goes. Send turns into **Stop** while it works
- **Exams (University).** Give a course its exam date (right-click its deck, or **Set exam date** inside it) and every card in it comes back by the day before the exam. Today counts down to your next exam
- **Always smart, no setup.** A built-in AI (Qwen3 1.7B) makes every card on your computer, with no key and no internet. Other AIs are optional
- **My cards, as a deck.** Each category is a playing card with its own ghost, the number of cards in its corners, and *All cards* drawn as the back of the deck. Bigger decks sit on a thicker stack. A badge says how many are due today, a thin bar shows how well you know the deck, and a deck you've mastered gets a silver foil edge. Each card's ghost is alive: it bobs, blinks, watches your pointer and says boo when you point at its card, which lifts and tilts toward your pointer, catching the light. Click it and the ghost flies out of the card toward you, the room dims as it passes, and that deck's flashcards are dealt out from where the deck was. Inside, **Study** reviews just that deck on Today; click a card to flip it, double-click or ↗ to open it, right-click to move or delete it, and switch categories with the chips. Right-click a deck to study it, rename it or set its exam date. **← Decks** or Esc goes back. Search finds cards across every deck
- **Grouped your way.** Pick in **Settings, Your cards**: the AI gives every card a topic (*Biology*, *Finance*…) and groups them, or you sort them into your own categories. Move a card from its right-click menu or the Category box on the open card. Your own categories always win. **Sort all my cards with AI now** groups older cards too
- **Handwriting and a calm grid.** Titles and greetings (*Good morning*) are handwritten, while category names and card text stay in clean type; everything else sits on an 8-pixel grid, so spacing is the same everywhere
- **Organized cards.** Sort My cards by newest, oldest, A to Z, or the ones you've reviewed least. Click a section's name to fold it, or fold them all. Echo counts a review each time you answer a card in Today, flip one in My cards, or open it
- **Made for any window size.** Maximize Echo (the third window button, double-click the top bar, or F11) and text, cards and the talk button grow with it, while lines stay short enough to read
- **Motion that feels alive.** Cards turn over in real 3D, lifting off the page and catching the light as they pass edge-on. Rated cards fly away and the next one rises in. Cards in My cards lift and tilt toward your pointer. The ghosts behind the pages live at different depths: they drift, shy away from your pointer and watch it, blink, gather round the record button and pulse with your voice while Echo listens, circle while it thinks, and hop when you get a card right. The big ghost in the corner follows your pointer with its eyes. Everything runs on one shared clock that only ticks while something moves, so an idle Echo costs almost nothing. Turn it off in **Settings, Look and feel, Motion effects**
- **Undo.** Deleting a card shows an **Undo** button (or press Ctrl+Z)
- **Your cards are safe.** Echo writes the whole file and then swaps it in, so a crash or a full disk never leaves a broken file, and keeps yesterday's copy as `cards.backup.json`, which it reads if `cards.json` ever gets damaged

## A daily habit, like Duolingo

Remembering works best a little every day, so Echo makes coming back feel good.

- **Streak.** The flame in the top bar counts the days in a row you've reviewed at least one card. It's an outline until you've done today's card, and it flares up when the streak grows
- **Streak freezes.** Miss a day and a freeze keeps your streak going on its own. You earn one every 7 days and can hold 2
- **Daily goal.** Casual (10 XP, about one card), Regular (30), Serious (50) or Intense (100), picked in the welcome or in **Settings, Daily goal and streak**. The ring next to the flame and the bar at the top of Today fill as you go
- **XP and combos.** A card you knew is 10 XP, one you didn't yet is 6 (trying counts), saying or typing the answer first adds 2, and 3 or more right in a row add a combo bonus. New cards are 5 XP each, up to 25 a day. XP adds up to levels
- **Celebrations.** The card you rated flies off, sparks and *+10 XP* float up, and the ghosts behind the page hop. Reaching your goal rains silver confetti. Achievements, new freezes and levels drop in as banners
- **Session complete.** When nothing is due, Today shows how many cards you did, how many you knew, your XP and your streak, and offers one more for practice, which still counts toward your goal
- **Your progress.** Click the flame for your streak and best, your freezes, a calendar of the last 16 weeks, this week's XP, your goal, 18 achievements (*First echo*, *One week*, *In the zone*, *Night owl*…) and the ghost's outfits
- **The ghost's outfits.** A party hat, a scarf, headphones, a graduation cap, a wizard hat and a crown, each unlocked by an achievement. The ghost wears it on New card, in the welcome and on your shared streak, smiles once your goal is done, and looks a little worried late in the day if your streak is waiting
- **An evening nudge.** With Echo in the tray, if you have a streak and haven't reviewed by 7 pm (you choose the hour), one notification reminds you. A dot on the Today tab says the same while Echo is open
- **Share your streak.** **Share my streak** makes a portrait picture with your ghost, the flame and your days, saves it in Pictures and copies it, ready to paste into a story or a chat

<p align="center">
  <img src="assets/share-streak.png" width="32%" alt="A shareable streak picture: the ghost in a scarf, a flame and 13 day streak">
</p>

Everything here is saved next to your cards in `progress.json`, on your computer.

## Today's card, outside the app

In **Settings, Daily card**, choose what happens when you log in:

| Option | What you get |
| --- | --- |
| Open Echo on today's card | The panel opens with the card of the day |
| Send today's card as a notification | A notification with today's question. Click it to see the answer |

It works the native way on each system: a startup app entry on Windows, a login item (LaunchAgent) on macOS, and `~/.config/autostart` on Linux. With **Keep Echo in the tray** on (the menu bar on a Mac), closing the window keeps Echo running quietly, so a new day brings a new card, and the tray icon opens today's card, talking, or your cards. Only one copy of Echo runs at a time. **Show the notification now** tries it out. The uninstallers on Windows and Linux remove the login entry; on a Mac, set Daily card to Off before you drag Echo to the Trash.

## The panel

- **Wide and low.** Echo opens at the bottom centre of your screen. Every screen has two sides, so nothing needs a long scroll: the card and its questions, the ghost and your words
- **A floating dock.** The tabs sit in a glass pill floating at the bottom of the panel, each with its own icon. A bright lens glides to the tab you pick
- **Record from anywhere.** The round button beside the dock works on every tab: white with a microphone, red with a stop square while it listens (rings swell with your voice), a spinning ring while Echo thinks
- **Window buttons you can tell apart.** Close is red with ×, minimize amber with −, maximize green with arrows, fold graphite with a chevron, and each says what it does when you point at it
- **Fold it.** Click the fourth button, or press Ctrl+., and the panel folds down to just its dock. Click any tab to open it again
- **Stays on top.** The pin keeps Echo above your other windows. Click it to let go
- **Resize it.** Drag any edge or corner. Echo remembers its size and place for next time

## AI

### How Echo thinks

- **Answer first, then the question.** The AI decides the one fact worth remembering and writes it as the answer before it writes the question, so the question asks for exactly that answer. The rules come from Andy Matuschak's guide to good prompts: one idea, one right answer, no yes-or-no questions, makes sense on its own
- **Quicker to a card.** The three *go deeper* questions are written in the background right after the card appears, a card at a time, and pause whenever you're waiting on the AI yourself. In the build's tests with the built-in AI, a card shows up about 30% sooner on Linux and 40% sooner on Windows
- **Fair checking.** When you answer out loud, clear cases are decided at once without AI (all the key words are there, or you said *I don't know*); otherwise one short AI call decides **right**, **close** or **wrong** and writes one line of feedback. It never calls an answer wrong when most of the key words are in it
- **Hears your subject's words.** Whisper gets a short glossary of your latest card titles (and the card's topic when you answer), so technical terms come out spelled right, and it skips timestamps it doesn't need, which makes it faster

The built-in AI does everything out of the box, so there's nothing to choose. **Settings, AI** says which AI is writing your cards; if you want a bigger one, click **Use another AI (optional)**. [Ollama](https://ollama.com) and [LM Studio](https://lmstudio.ai) (Windows, macOS and Linux) run larger models such as Qwen3, Qwen 2.5 or Gemma 3 at around 4 to 14B on your computer, and Settings lists the models it finds. Whichever you pick, every AI gets the same card instructions, so cards look the same.

| Engine | What you need | Notes |
| --- | --- | --- |
| Built-in AI, Qwen3 1.7B | Nothing | The default. Runs on your computer, private and offline |
| Ollama / LM Studio | The app running with a model downloaded | Bigger, more reliable local models, still offline and private |
| Claude / ChatGPT / Gemini | Your subscription (via its app) or an API key | See below |
| NVIDIA | A free key from [build.nvidia.com](https://build.nvidia.com) | Bigger models: DeepSeek V3.1 (default), Qwen3 Next 80B, Llama 3.3 70B, or type any model name from NVIDIA |

### Your AI subscription: Claude, ChatGPT or Gemini

**Settings, Your AI subscription** has a **Connect** button for each. Paid plans (Claude Pro or Max, ChatGPT Plus or Pro, Google AI Pro or Ultra) don't come with API keys, but each company's own app signs in with your plan, and Echo uses that app:

| Subscription | App Echo uses | Sign-in |
| --- | --- | --- |
| Claude | [Claude Code](https://claude.com/claude-code) (`claude`) | Your Claude account |
| ChatGPT | [Codex CLI](https://developers.openai.com/codex/cli) (`codex`) | Your ChatGPT account |
| Gemini | [Gemini CLI](https://geminicli.com) (`gemini`) | Your Google account |

If the app is installed and signed in, one click connects it. If it's installed but not signed in, Echo opens its sign-in for you; click Connect again when you're done. If it isn't installed, paste an API key instead and Echo checks it and picks the best model for that key. Echo runs the app in an empty folder with nothing of yours in it, only to write cards. If the subscription can't answer, the built-in AI steps in.

**Fast on a laptop.** Commands like find, open and delete are worked out by rule, so they need no AI. Everything else takes one AI call that names the topics you mentioned, then writes a card for each; if the built-in AI stops after the first, a second short call is held to exactly the cards still missing. Cards are short by design, which is also what makes them quick: the built-in AI writes about half the words it used to. It follows a finished example card in your language, answers directly instead of thinking out loud first, reads its instructions once at startup and reuses them, and uses all CPU cores to read your words. Its output is held to the card's exact shape as it's written, then tidied: an answer that runs long is cut to its first sentences. With ChatGPT's reasoning models Echo asks for light reasoning, which is plenty for a flashcard and much quicker.

Echo never loses a card. If the AI you picked doesn't answer, the built-in AI makes it. If that can't run either, Echo makes a simple card from your own words, still titled by its main topic.

## Frosted glass

Echo asks your system to blur whatever is behind the panel.

| System | Glass |
| --- | --- |
| macOS | The system's own vibrancy |
| Windows | Acrylic blur |
| Linux | A dark tint. Whether it also blurs depends on your compositor |

Turn it off in **Settings, Window, Frosted glass** for a solid panel.

## Keyboard and gestures

Press **?** (or click **?** in the top bar) to see all of them in the app. On a Mac, use ⌘ where it says Ctrl.

| Keys | Action |
| --- | --- |
| Ctrl+1 to Ctrl+4, Ctrl+Tab | Today, New card, My cards, Settings / next tab |
| Ctrl+R | Start or stop talking |
| Hold Space | Talk while you hold it, on New card. Or just start typing |
| Ctrl+Enter | Send what you typed |
| Space | Flip the card |
| S | Say your answer on Today (S again to stop and check it) |
| 1 and 2 | Not yet / I knew it, after you flip a card on Today |
| → or N | Skip a card for now, on Today |
| Arrow keys, Enter, Delete | Move between cards, open one, delete it, in My cards |
| / | Search your cards |
| Esc | Go back, or stop listening |
| Ctrl+Z | Undo a delete |
| Ctrl+ +, Ctrl+ −, Ctrl+0 | Bigger, smaller or normal cards |
| Ctrl+. | Fold or open the panel |
| F11, Ctrl+Shift+M | Maximize or restore |
| Ctrl+W, Ctrl+Q | Hide Echo, quit Echo |

| Gesture | Action |
| --- | --- |
| Hold the ghost | Push to talk: it listens while you hold it. A quick click starts and stops instead |
| Two-finger swipe sideways | Next or previous tab |
| Pinch, or Ctrl+scroll | Bigger or smaller cards in My cards |
| Mouse back and forward buttons | Close the open card or go to the previous tab, next tab |
| Double-click the top bar | Maximize or restore |
| Right-click a deck | Study it, set its exam date, rename it |

## Echo Pro

Echo stays free, and everything above is part of it. An optional **Echo Pro** is on the way for people who use Echo every day and want to help keep it going: every outfit for the ghost right away, up to 5 streak freezes instead of 2, and repairing a streak you lost in the last 3 days. Until it's out, nothing in the app mentions it.

## Privacy

Your cards, your voice and the built-in AI stay on your computer. Echo has no account, no analytics and no ads. Something leaves your computer only when you choose another AI in Settings. Details in [PRIVACY.md](PRIVACY.md).

## Speed

Echo 3.0 was rebuilt for speed and measured against 2.4.1 on the same machine, with the same sample cards ([tools/bench.py](tools/bench.py), median of three runs):

With 2,000 cards:

| | 2.4.1 | 3.0 | |
| --- | --- | --- | --- |
| Open **All cards** in My cards | 2.65 s | 0.33 s | 8× faster (600 cards: 0.80 s → 0.14 s) |
| Search as you type | 1.34 s | 0.10 s | 13× faster |
| Deck numbers (cards, due, mastery) | 3.8 ms | 0.8 ms | 5× faster |
| CPU while the decks are on screen | 21% of a core | 13% | 1.6× less, with twice as many ghosts moving |
| CPU while Today is on screen | 6% | 4% | 1.4× less |
| Rate a card | 22 ms | 21 ms | The same, while also counting XP, the streak and achievements |
| Start to the first screen | 0.17 s | 0.20 s | A little slower: it also builds the streak and the goal now. Settings is built when you first open it |

Measured offscreen on a small two-core Linux machine. Most computers are quicker, but the differences hold.

Most of it comes from drawing each flashcard in one go instead of building it from labels and layouts, one animation clock for everything instead of a timer per widget, settings read from memory instead of the settings store on every frame, deck numbers worked out in one pass, and saving your cards a moment later and off the interface's thread, so several changes in a row become one write. Saving is also safer now: the file is written in full and then swapped in, and yesterday's copy is kept as `cards.backup.json`.

## Run from source

```bash
pip install -r requirements.txt
python echo.py
```

The app lives in the `echo_app` package: `srs.py` (when cards come back), `progress.py` (streaks, XP, achievements), `store.py` (saving), `speech.py`, `ai/` (prompts, engines, cards, the router) and `ui/` (one module per page, plus `fx.py` for motion and `art.py` for the ghost). Checks:

```bash
pip install pytest ruff black
ruff check . && black --check echo_app tests tools echo.py && QT_QPA_PLATFORM=offscreen pytest -q
python tools/screenshots.py   # redraws the screenshots in assets/
```

When run from source, the voice model downloads on first use, and the AI model (about 1 GB) downloads with your first card. On a Mac this also installs PyObjC, which is how Echo asks for the glass. Cards are saved in `%APPDATA%\Echo` on Windows and `~/.local/share/echo` elsewhere. If something goes wrong, `echo.log` in the same folder says what.

Fonts: [Instrument Serif](https://fonts.google.com/specimen/Instrument+Serif), [Inter](https://rsms.me/inter/) and [Sacramento](https://fonts.google.com/specimen/Sacramento) for the handwritten hello, all under the SIL Open Font License. **Show the welcome again** is in Settings, Help.
