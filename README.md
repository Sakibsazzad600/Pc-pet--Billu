# Billu 🐾 — Gemini desktop pet for Windows

Billu is a small cat that sits on your desktop. Say **"Hi Billu"** and talk to it; it answers out loud with Gemini.

- Animated cat (breathing, blinking, tail), drag it anywhere
- Says nothing until you call it
- **"Hi Billu"** opens a voice conversation: you talk, Billu answers when you stop, then listens again
- **✕** button ends the conversation; it also ends by itself after **30 s** of silence
- Double-click Billu (or right-click → *Type to Billu*) if you don't want to use the wake word
- Goes to sleep while a **fullscreen game or app** is in front: hidden, microphone off, no reaction
- Nothing is saved to disk. Chat history only lives in memory and disappears when Billu quits
- API keys are stored in Windows Credential Manager, not in a file

## Setup

### 1. Gemini API key
1. With Google AI Pro, open the Google Developer Program portal and activate your benefits (monthly Cloud credit).
2. In Google AI Studio, create an API key in a project with **Cloud Billing** enabled, so the credit is used and your data is treated as paid-tier.
3. Set a budget alert on the billing account.

### 2. "Hi Billu" wake word (optional)
1. Make a free account at https://console.picovoice.ai and copy your **AccessKey**.
2. Porcupine → create keyword **"Hi Billu"** → platform **Windows** → download the `.ppn`.
3. Rename it to `hi_billu_windows.ppn` and put it in the `assets` folder.

Without this, everything else still works: double-click Billu to talk.

### 3. Run
Install Python 3.11+ (from python.org, tick "Add to PATH"), then double-click **`run.bat`**.
The first run installs the packages and asks for the keys. Later you can change them from the tray icon → *Set API keys…*.

## Tips
- **Speakers vs headphones:** with speakers, Billu mutes your mic while it talks so it doesn't hear itself (you can't interrupt). With headphones, set the environment variable `BILLU_HEADPHONES=1` so you can cut in.
- **Model not found?** Model names change. Check https://ai.google.dev/gemini-api/docs/models and edit `billu/config.py` (`LIVE_MODEL`, `TEXT_MODEL`).
- All settings (auto-close time, wake sensitivity, size) are in `billu/config.py`.

## Files
```
main.py              start here
billu/app.py         wires everything together
billu/pet_window.py  the cat (drawn in code, no images)
billu/bubble.py      speech bubble + typing box
billu/wakeword.py    "Hi Billu" (Porcupine, runs locally)
billu/live_voice.py  voice conversation (Gemini Live)
billu/text_chat.py   typed chat
billu/fullscreen.py  game / fullscreen detection
billu/keystore.py    keys in Windows Credential Manager
billu/config.py      settings
```
