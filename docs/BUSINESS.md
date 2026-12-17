# Making Echo sustainable

A working plan for turning Echo from a free side project into something that pays for itself, without breaking what people like about it: it's private, it works offline, and the core is free.

## The model: free core, optional Echo Pro

Everything Echo did before 3.0 stays free, and so does the daily loop (streak, goal, XP, achievements), because that loop is what brings people back. Duolingo works the same way: the habit is free, and the paid plan adds comfort on top.

**Echo Pro (in the code, switched off until the store exists):**

| Pro adds | Why people pay for it |
| --- | --- |
| Every outfit for the ghost right away | Cosmetic, fun, no one loses anything without it |
| Up to 5 streak freezes instead of 2 | Protects a long streak, which is what daily users care about most |
| Repair a streak lost in the last 3 days | The moment of highest willingness to pay is right after losing a streak |

Ideas for later Pro features, once there are paying users to ask: sync between desktop and iPhone, extra ghost themes, more detailed stats, and exam plans for university students.

**Suggested starting prices (test them):** a yearly plan around US$ 24–30 as the main offer, monthly around US$ 3.99, and regional prices for Brazil (for example R$ 9,90 a month or R$ 79 a year). A lifetime option can work well for a first launch, to reward early supporters.

## Turning Pro on

1. Create a store at [Lemon Squeezy](https://www.lemonsqueezy.com). It acts as the merchant of record, so it handles sales tax and VAT around the world, which matters for a solo developer selling from Brazil.
2. Add a product, **Echo Pro**, with the plans above, and turn on **license keys** for it (1 activation per key is too strict; 3 suits people with a laptop and a desktop).
3. In `echo_app/pro.py`, set:
   - `CHECKOUT_URL`: the product's checkout link
   - `STORE_ID` and `PRODUCT_ID`: from the Lemon Squeezy dashboard, so keys for other products don't work
4. Release a new version. Pro appears in Settings, in the outfits panel and on streak repair. Without step 3, users see no Pro anything.

To try it before releasing, run Echo with `ECHO_CHECKOUT_URL=https://... python echo.py`.

## Reaching people

- **Students first.** University mode (courses, exam dates, exam-style questions) is the clearest reason to pay. Post in Brazilian university groups (USF and others), r/GetStudying, r/medicalschool, r/Anki (as "Anki, but you just talk")
- **Show the ghost.** Short screen recordings of the card flip, the confetti and the ghost flying out of a deck, on TikTok, Instagram Reels and YouTube Shorts. The **Share my streak** picture is made for these
- **Launch days.** Product Hunt, Hacker News (Show HN: private, offline flashcards you make by talking), and a post on the Raining Company site
- **Be easy to install.** Signed installers (Windows code signing, Apple notarization) remove the scary warnings; this is worth paying for once there's revenue. Microsoft Store and the Mac App Store come after

## What to watch

Echo has no analytics, on purpose. Watch instead:

- Downloads per release on GitHub
- Pro sales and renewals in Lemon Squeezy
- What people say in issues, reviews and messages, and how many mention their streak
