"""Voice conversation with Gemini Live.

You talk, Gemini notices when you stop, Billu answers out loud, then listens
again. Ends when the user presses the X, or after AUTO_CLOSE_SECONDS of silence.
Nothing is written to disk; audio only lives in memory while it is streamed.
"""
import asyncio
import threading
import time

import numpy as np
from PySide6.QtCore import QThread, Signal

from . import config


class _Speaker:
    """Plays 24 kHz PCM from a memory buffer."""

    def __init__(self, sd):
        self._buf = bytearray()
        self._lock = threading.Lock()
        self.last_sound = 0.0
        self._stream = sd.RawOutputStream(samplerate=config.SPEAKER_RATE, channels=1,
                                          dtype="int16", callback=self._callback)
        self._stream.start()

    def _callback(self, outdata, frames, _time, _status):
        need = frames * 2
        with self._lock:
            chunk = bytes(self._buf[:need])
            del self._buf[:need]
        if chunk:
            self.last_sound = time.monotonic()
        outdata[:len(chunk)] = chunk
        if len(chunk) < need:
            outdata[len(chunk):] = b"\x00" * (need - len(chunk))

    def add(self, pcm: bytes):
        with self._lock:
            self._buf.extend(pcm)

    def clear(self):
        with self._lock:
            self._buf.clear()

    @property
    def playing(self) -> bool:
        with self._lock:
            if self._buf:
                return True
        return time.monotonic() - self.last_sound < config.ECHO_TAIL_SECONDS

    def close(self):
        self.clear()
        self._stream.stop()
        self._stream.close()


class LiveVoiceSession(QThread):
    state = Signal(str)        # "listening" | "talking" | "thinking"
    user_said = Signal(str)    # running transcript of what the user said
    billu_said = Signal(str)   # running transcript of Billu's answer
    turn_done = Signal()
    error = Signal(str)

    def __init__(self, api_key: str, parent=None):
        super().__init__(parent)
        self._api_key = api_key
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop_event: asyncio.Event | None = None
        self._stopped = threading.Event()

    # Called from the UI thread
    def stop(self):
        self._stopped.set()
        if self._loop and self._stop_event:
            self._loop.call_soon_threadsafe(self._stop_event.set)

    def run(self):
        try:
            asyncio.run(self._main())
        except Exception as e:
            self.error.emit(str(e))

    async def _main(self):
        import sounddevice as sd
        from google import genai
        from google.genai import types

        self._loop = asyncio.get_running_loop()
        self._stop_event = asyncio.Event()
        if self._stopped.is_set():
            return

        client = genai.Client(api_key=self._api_key)
        live_config = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            system_instruction=config.SYSTEM_PROMPT,
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
        )

        mic_queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=50)
        last_activity = time.monotonic()

        def on_mic(indata, _frames, _time, _status):
            data = bytes(indata)
            try:
                self._loop.call_soon_threadsafe(mic_queue.put_nowait, data)
            except Exception:
                pass  # queue full: drop a chunk rather than block the audio thread

        speaker = _Speaker(sd)
        mic = sd.RawInputStream(samplerate=config.MIC_RATE, channels=1, dtype="int16",
                                blocksize=config.MIC_CHUNK, callback=on_mic)
        try:
            async with client.aio.live.connect(model=config.LIVE_MODEL, config=live_config) as session:
                mic.start()
                self.state.emit("listening")

                async def send_mic():
                    nonlocal last_activity
                    silence = b"\x00" * (config.MIC_CHUNK * 2)
                    while True:
                        chunk = await mic_queue.get()
                        if not config.HEADPHONES and speaker.playing:
                            chunk = silence  # don't let Billu hear itself
                        else:
                            level = np.sqrt(np.mean(np.frombuffer(chunk, np.int16).astype(np.float32) ** 2))
                            if level > config.MIC_LEVEL_THRESHOLD:
                                last_activity = time.monotonic()
                        await session.send_realtime_input(
                            audio=types.Blob(data=chunk, mime_type=f"audio/pcm;rate={config.MIC_RATE}"))

                async def receive():
                    nonlocal last_activity
                    heard, answer = "", ""
                    while True:
                        async for msg in session.receive():
                            sc = msg.server_content
                            if not sc:
                                continue
                            if sc.interrupted:
                                speaker.clear()
                            if sc.input_transcription and sc.input_transcription.text:
                                heard += sc.input_transcription.text
                                last_activity = time.monotonic()
                                self.user_said.emit(heard.strip())
                            if sc.model_turn:
                                for part in sc.model_turn.parts or []:
                                    if part.inline_data and part.inline_data.data:
                                        speaker.add(part.inline_data.data)
                                        last_activity = time.monotonic()
                                        self.state.emit("talking")
                            if sc.output_transcription and sc.output_transcription.text:
                                answer += sc.output_transcription.text
                                self.billu_said.emit(answer.strip())
                            if sc.turn_complete:
                                heard, answer = "", ""
                                self.turn_done.emit()

                async def watchdog():
                    nonlocal last_activity
                    was_playing = False
                    while True:
                        await asyncio.sleep(0.3)
                        playing = speaker.playing
                        if playing:
                            last_activity = time.monotonic()  # Billu talking counts as activity
                        if was_playing and not playing:
                            self.state.emit("listening")
                        was_playing = playing
                        if time.monotonic() - last_activity > config.AUTO_CLOSE_SECONDS:
                            self._stop_event.set()
                            return

                tasks = [asyncio.create_task(t()) for t in (send_mic, receive, watchdog)]
                stopper = asyncio.create_task(self._stop_event.wait())
                done, _ = await asyncio.wait(tasks + [stopper], return_when=asyncio.FIRST_COMPLETED)
                for t in tasks + [stopper]:
                    t.cancel()
                for t in done:
                    if t is not stopper and not t.cancelled() and t.exception():
                        raise t.exception()
        finally:
            mic.stop()
            mic.close()
            speaker.close()
