"""Listens for "Hi Billu" on the PC itself. No audio leaves the computer here."""
import struct
import threading

from PySide6.QtCore import QThread, Signal

from . import config


class WakeWordListener(QThread):
    detected = Signal()
    failed = Signal(str)

    def __init__(self, access_key: str, parent=None):
        super().__init__(parent)
        self._access_key = access_key
        self._stop = threading.Event()

    def stop(self):
        self._stop.set()
        self.wait(3000)

    def run(self):
        try:
            import pvporcupine
            import sounddevice as sd
        except Exception as e:
            self.failed.emit(f"Wake word libraries missing: {e}")
            return

        if not config.WAKE_WORD_FILE.exists():
            self.failed.emit(f"Wake word file not found: {config.WAKE_WORD_FILE.name}")
            return

        try:
            porcupine = pvporcupine.create(
                access_key=self._access_key,
                keyword_paths=[str(config.WAKE_WORD_FILE)],
                sensitivities=[config.WAKE_SENSITIVITY],
            )
        except Exception as e:
            self.failed.emit(f"Porcupine could not start: {e}")
            return

        frame_len = porcupine.frame_length
        fmt = f"{frame_len}h"
        try:
            with sd.RawInputStream(samplerate=porcupine.sample_rate, channels=1,
                                   dtype="int16", blocksize=frame_len) as stream:
                while not self._stop.is_set():
                    data, _ = stream.read(frame_len)
                    pcm = struct.unpack_from(fmt, bytes(data))
                    if porcupine.process(pcm) >= 0:
                        self.detected.emit()
                        break  # the app stops us and opens the conversation
        except Exception as e:
            self.failed.emit(f"Microphone error: {e}")
        finally:
            porcupine.delete()
