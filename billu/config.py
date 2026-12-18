"""All tunable settings for Billu in one place.

Model names change often. If Gemini says a model is not found, check
https://ai.google.dev/gemini-api/docs/models and change the names here
(or set the BILLU_LIVE_MODEL / BILLU_TEXT_MODEL environment variables).
"""
import os
import sys
from pathlib import Path

APP_NAME = "Billu"

# Folder that holds the assets (works both from source and from a PyInstaller exe)
BASE_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
ASSETS_DIR = BASE_DIR / "assets"

# --- Gemini ---------------------------------------------------------------
LIVE_MODEL = os.environ.get("BILLU_LIVE_MODEL", "gemini-3.8-live")
TEXT_MODEL = os.environ.get("BILLU_TEXT_MODEL", "gemini-flash-latest")

SYSTEM_PROMPT = (
    "You are Billu, a small, friendly cat who lives on Sakib's Windows desktop. "
    "Answer in the same language the user speaks: Bangla, English, or a mix of both. "
    "Keep answers short and natural, like talking to a friend: usually one to three sentences, "
    "unless the user asks for detail. You may be a little playful, but stay helpful."
)

# --- Wake word (Picovoice Porcupine) --------------------------------------
# Make a "Hi Billu" keyword for Windows at https://console.picovoice.ai
# and put the .ppn file in the assets folder with this name.
WAKE_WORD_FILE = ASSETS_DIR / "hi_billu_windows.ppn"
WAKE_SENSITIVITY = 0.6  # 0..1, higher = easier to trigger, more false wakes

# --- Conversation ---------------------------------------------------------
AUTO_CLOSE_SECONDS = 30      # close the conversation after this much silence
MIC_LEVEL_THRESHOLD = 600    # int16 RMS above this counts as "user is talking"
# With speakers, Billu can hear its own voice. When False, the mic is muted while
# Billu is talking (you can't interrupt it). Set True if you use headphones.
HEADPHONES = os.environ.get("BILLU_HEADPHONES", "0") == "1"
ECHO_TAIL_SECONDS = 0.5      # keep the mic muted this long after Billu stops

MIC_RATE = 16000             # Gemini Live input: 16-bit PCM, 16 kHz
SPEAKER_RATE = 24000         # Gemini Live output: 16-bit PCM, 24 kHz
MIC_CHUNK = 1600             # 100 ms of audio per chunk

# --- Pet ------------------------------------------------------------------
PET_SIZE = 140
FPS = 20
BUBBLE_SECONDS = 7           # how long a finished answer stays on screen
FULLSCREEN_CHECK_MS = 1500
