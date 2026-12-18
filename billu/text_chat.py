"""Typed chat with Gemini. History stays in memory and is gone when Billu quits."""
from PySide6.QtCore import QThread, Signal

from . import config


class TextChat:
    def __init__(self, api_key: str):
        from google import genai
        from google.genai import types
        self._client = genai.Client(api_key=api_key)
        self._chat = self._client.chats.create(
            model=config.TEXT_MODEL,
            config=types.GenerateContentConfig(system_instruction=config.SYSTEM_PROMPT),
        )

    def ask(self, text: str) -> str:
        reply = self._chat.send_message(text)
        return (reply.text or "").strip() or "..."


class AskWorker(QThread):
    answered = Signal(str)
    error = Signal(str)

    def __init__(self, chat: TextChat, text: str, parent=None):
        super().__init__(parent)
        self._chat = chat
        self._text = text

    def run(self):
        try:
            self.answered.emit(self._chat.ask(self._text))
        except Exception as e:
            self.error.emit(str(e))
