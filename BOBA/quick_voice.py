"""One microphone turn, initiated from a visible native Quick Chat button."""

from threading import Event, Thread


def capture(cancel, ready):
    import numpy as np
    import sounddevice as sd

    audio = bytearray()
    heard = silence = 0
    with sd.RawInputStream(
        samplerate=16000, channels=1, dtype="int16", blocksize=800
    ) as microphone:
        ready()
        for step in range(600):
            if cancel.is_set():
                return b""
            chunk, _ = microphone.read(800)
            audio.extend(chunk)
            samples = np.frombuffer(chunk, dtype="<i2").astype(float)
            if np.mean(samples * samples) > 260**2:
                heard += 1
                silence = 0
            else:
                silence += 1
            if heard >= 4 and silence >= 23:
                break
            if step >= 160 and heard < 4:
                return b""
    return bytes(audio) if heard >= 4 else b""


class QuickVoice:
    def __init__(self, chat):
        self.chat = chat
        self.active = None

    def cancel(self):
        if self.active:
            self.active.set()
            self.active = None
            self.chat.controls()

    def toggle(self, *_):
        chat = self.chat
        if self.active:
            self.cancel()
            chat.status.Text = "Cancelled"
            return
        if chat.blocked or chat.pending or chat.input.Text:
            return
        token = Event()
        self.active = token
        chat.status.Text = "Starting microphone…"
        chat.controls()

        def ui(callback):
            from System import Action

            if not token.is_set() and not chat.form.IsDisposed:
                chat.form.BeginInvoke(
                    Action(lambda: callback() if self.active is token else None)
                )

        def status(text):
            ui(lambda: setattr(chat.status, "Text", text))

        def finish(text, problem):
            self.active = None
            chat.controls()
            if problem or not text:
                chat.status.Text = problem or "I missed that. Try again."
                return
            chat.input.Text = text
            chat.send(spoken=True)

        def run():
            text = problem = ""
            try:
                from app.routers.speech import recognize

                raw = capture(token, lambda: status("Listening… Pause to send."))
                if raw and not token.is_set():
                    status("Transcribing…")
                    text = recognize(raw)
            except ImportError:
                problem = "Run Setup Voice.cmd first."
            except Exception as exc:  # noqa: BLE001 - always restore microphone controls after driver errors
                problem = (
                    "Run Setup Voice.cmd first."
                    if getattr(exc, "status_code", 0) == 503
                    else "Check your microphone."
                )
            ui(lambda: finish(text, problem))

        Thread(target=run, daemon=True).start()
