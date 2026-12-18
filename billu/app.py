"""Ties the pet, wake word, voice session, text chat and game-sleep together."""
import os

from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QInputDialog, QLineEdit, QMessageBox

from . import config, keystore
from .bubble import Bubble, TypeBox
from .fullscreen import FullscreenWatcher
from .pet_window import PetWindow


class BilluApp(QObject):
    def __init__(self, app: QApplication):
        super().__init__()
        self.app = app
        self.pet = PetWindow()
        self.bubble = Bubble()
        self.bubble.follow(self.pet)
        self.typebox = TypeBox()

        self.sleeping = False      # fullscreen app in front
        self.quitting = False
        self.wake = None           # WakeWordListener
        self.voice = None          # LiveVoiceSession
        self.text_chat = None      # TextChat (created on first use)
        self._ask_worker = None
        self._wake_warned = False

        self.pet.talk_requested.connect(self.start_conversation)
        self.pet.type_requested.connect(lambda: self.typebox.open_near(self.pet))
        self.pet.close_conversation.connect(self.end_conversation)
        self.pet.hide_requested.connect(self.hide_pet)
        self.pet.quit_requested.connect(self.quit)
        self.pet.moved.connect(self.bubble.reposition)
        self.typebox.submitted.connect(self.ask_text)

        self.watcher = FullscreenWatcher(os.getpid(), self)
        self.watcher.changed.connect(self.on_fullscreen)

        self._make_tray()
        self.pet.show()
        self.ensure_keys(first_run=True)
        self.start_wake_listener()

    # --- keys -------------------------------------------------------------
    def ensure_keys(self, first_run=False):
        if first_run and keystore.get(keystore.GEMINI):
            return
        key, ok = QInputDialog.getText(None, "Billu setup", "Gemini API key:", QLineEdit.Password,
                                       keystore.get(keystore.GEMINI) or "")
        if ok and key.strip():
            keystore.save(keystore.GEMINI, key)
            self.text_chat = None
        pv, ok = QInputDialog.getText(
            None, "Billu setup",
            "Picovoice AccessKey (for \"Hi Billu\" wake word).\nLeave empty to skip, then double-click Billu to talk:",
            QLineEdit.Password, keystore.get(keystore.PICOVOICE) or "")
        if ok:
            if pv.strip():
                keystore.save(keystore.PICOVOICE, pv)
            else:
                keystore.delete(keystore.PICOVOICE)
            if not first_run:
                self.restart_wake_listener()

    # --- wake word --------------------------------------------------------
    def start_wake_listener(self):
        if self.sleeping or self.quitting or self.voice or self.wake:
            return
        key = keystore.get(keystore.PICOVOICE)
        if not key:
            return
        from .wakeword import WakeWordListener
        self.wake = WakeWordListener(key)
        self.wake.detected.connect(self.on_wake)
        self.wake.failed.connect(self.on_wake_failed)
        self.wake.finished.connect(self._wake_finished)
        self.wake.start()

    def stop_wake_listener(self):
        if self.wake:
            w, self.wake = self.wake, None
            w.stop()

    def restart_wake_listener(self):
        self.stop_wake_listener()
        self.start_wake_listener()

    def _wake_finished(self):
        if self.sender() is self.wake:
            self.wake = None

    def on_wake(self):
        if not self.pet.isVisible() and not self.sleeping:
            self.pet.show()
        self.start_conversation()

    def on_wake_failed(self, msg):
        self.wake = None
        if not self._wake_warned:
            self._wake_warned = True
            self.bubble.say(f"Wake word off: {msg}\nDouble-click me to talk instead.", keep=False, small=True)

    # --- voice conversation -------------------------------------------------
    def start_conversation(self):
        if self.voice or self.sleeping:
            return
        api_key = keystore.get(keystore.GEMINI)
        if not api_key:
            self.ensure_keys()
            api_key = keystore.get(keystore.GEMINI)
            if not api_key:
                return
        self.stop_wake_listener()  # free the microphone
        from .live_voice import LiveVoiceSession
        self.voice = LiveVoiceSession(api_key)
        self.voice.state.connect(self.pet.set_mode)
        self.voice.user_said.connect(lambda t: self.bubble.say("🎤 " + t, small=True))
        self.voice.billu_said.connect(lambda t: self.bubble.say(t))
        self.voice.turn_done.connect(self.bubble.fade_later)
        self.voice.error.connect(lambda e: self.bubble.say(f"Oops: {e}", keep=False, small=True))
        self.voice.finished.connect(self._conversation_finished)
        self.pet.set_conversation(True)
        self.pet.set_mode("listening")
        self.bubble.say("Hmm? Bolo, shunchi… 🐾", keep=False, small=True)
        self.voice.start()

    def end_conversation(self):
        if self.voice:
            self.voice.stop()

    def _conversation_finished(self):
        self.voice = None
        self.pet.set_conversation(False)
        if not self.sleeping:
            self.pet.set_mode("idle")
        self.bubble.fade_later()
        self.start_wake_listener()

    # --- typed chat ---------------------------------------------------------
    def ask_text(self, text):
        api_key = keystore.get(keystore.GEMINI)
        if not api_key:
            self.ensure_keys()
            return
        from .text_chat import TextChat, AskWorker
        if self.text_chat is None:
            try:
                self.text_chat = TextChat(api_key)
            except Exception as e:
                self.bubble.say(f"Oops: {e}", keep=False, small=True)
                return
        if self._ask_worker and self._ask_worker.isRunning():
            return
        self.pet.set_mode("thinking")
        self._ask_worker = AskWorker(self.text_chat, text)
        self._ask_worker.answered.connect(self._show_answer)
        self._ask_worker.error.connect(lambda e: self._show_answer(f"Oops: {e}"))
        self._ask_worker.start()

    def _show_answer(self, text):
        if not self.voice:
            self.pet.set_mode("idle")
        self.bubble.say(text, keep=False)

    # --- game sleep ---------------------------------------------------------
    def on_fullscreen(self, active: bool):
        self.sleeping = active
        if active:
            self.end_conversation()
            self.stop_wake_listener()  # microphone fully off
            self.typebox.hide()
            self.bubble.hide()
            self.pet.set_mode("sleeping")
            self.pet.pause()
            self._was_visible = self.pet.isVisible()
            self.pet.hide()
        else:
            self.pet.set_mode("idle")
            self.pet.resume()
            if getattr(self, "_was_visible", True):
                self.pet.show()
            self.start_wake_listener()

    # --- tray ---------------------------------------------------------------
    def _make_tray(self):
        pix = QPixmap(64, 64)
        pix.fill(Qt.transparent)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawPixmap(0, 0, self.pet.grab().scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        painter.end()
        icon = QIcon(pix)
        self.app.setWindowIcon(icon)

        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(config.APP_NAME)
        menu = QMenu()
        menu.addAction("Show / Hide Billu", self.toggle_pet)
        menu.addAction("Talk to Billu", self.start_conversation)
        menu.addAction("Type to Billu", lambda: (self.pet.show(), self.typebox.open_near(self.pet)))
        menu.addSeparator()
        menu.addAction("Set API keys…", self.ensure_keys)
        menu.addSeparator()
        menu.addAction("Quit", self.quit)
        self.tray.setContextMenu(menu)
        self._tray_menu = menu
        self.tray.activated.connect(
            lambda reason: self.toggle_pet() if reason == QSystemTrayIcon.Trigger else None)
        self.tray.show()

    def toggle_pet(self):
        if self.pet.isVisible():
            self.hide_pet()
        elif not self.sleeping:
            self.pet.show()

    def hide_pet(self):
        self.pet.hide()
        self.bubble.hide()
        self.typebox.hide()

    def quit(self):
        self.quitting = True
        self.end_conversation()
        self.stop_wake_listener()
        if self.voice:
            self.voice.wait(3000)
        self.text_chat = None
        self.tray.hide()
        self.app.quit()
