"""Live Ollama check for desktop tools using a throwaway account and test window."""

import ctypes
import os
import sys
import tempfile
import time
from ctypes import wintypes
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "BOBA"))
from desktop import desktop


def check(window, tray, pet):
    from System import Action
    from System.Drawing import Color, Font, Point, Size
    from System.Windows.Forms import Application, Form, FormStartPosition, Label

    owner = window.native
    js = window.evaluate_js
    quick = pet.quick

    def ui(read):
        out = []
        owner.Invoke(Action(lambda: out.append(read())))
        return out[0]

    def wait(fn, timeout=90):
        start = time.monotonic()
        while not fn():
            if time.monotonic() - start > timeout:
                raise AssertionError("Desktop timeout")
            time.sleep(0.12)

    assert window.events.loaded.wait(30)
    wait(lambda: js("!!document.querySelector('[name=email]')"))
    js("""(()=>{document.querySelector('[name=email]').value='tools@example.com';
    document.querySelector('[name=password]').value='tools-test'; document.querySelector('.primary').click()})()""")
    wait(
        lambda: js("document.querySelector('header select')?.value==='llama3.2:latest'")
    )
    ui(quick.open)
    wait(lambda: not quick.input.ReadOnly)

    def submit(message):
        def click():
            quick.input.Text = message
            quick.button.PerformClick()

        ui(click)

    def result():
        wait(lambda: not quick.pending, 240)
        value = ui(lambda: quick.log.Text).split("BOBA  ")[-1].strip()
        print(value[:180], flush=True)
        return value

    with patch("subprocess.Popen") as launch:
        submit("Could you bring up something to jot down some notes?")
        assert "Opening Notepad" in result()
        assert (
            len(launch.call_args_list) == 1
            and Path(launch.call_args.args[0][0]).name == "notepad.exe"
        )
    if "--speech" in sys.argv:
        import io
        import wave

        import numpy as np
        import sounddevice as sd
        from app.routers.speech import synthesize

        with wave.open(
            io.BytesIO(
                synthesize("Could you bring up the calculator for me please?", "amy")
            )
        ) as wav:
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
            pcm = (
                np.interp(
                    np.arange(0, len(samples), wav.getframerate() / 16000),
                    np.arange(len(samples)),
                    samples,
                )
                .astype("<i2")
                .tobytes()
            )

        class SyntheticMic:
            def __init__(self, **kwargs):
                self.stream = io.BytesIO(pcm)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                pass

            def read(self, n):
                return self.stream.read(2 * n).ljust(2 * n, b"\0"), False

        with (
            patch.object(sd, "RawInputStream", SyntheticMic),
            patch("subprocess.Popen") as launch,
        ):
            ui(quick.talk.PerformClick)
            wait(lambda: not quick.voice.active and not quick.pending)
            assert "Opening Calculator" in result(), ui(lambda: quick.status.Text)
            assert (
                len(launch.call_args_list) == 1
                and Path(launch.call_args.args[0][0]).name == "calc.exe"
            )
            print("Generated speech to native tool PASS", flush=True)

    submit("Mind nudging me to grab my laundry in fifteen minutes?")
    assert "Reminder set" in result()
    submit("What's on my plate today?")
    assert "laundry" in result().lower()

    def test_window():
        form = Form()
        form.Text = "BOBA synthetic test"
        form.TopMost = True
        form.StartPosition = FormStartPosition.Manual
        form.Location = Point(45, 115)
        form.ClientSize = Size(610, 170)
        form.BackColor = Color.White
        label = Label()
        label.Location = Point(25, 48)
        label.Size = Size(550, 78)
        label.Font = Font("Segoe UI", 19)
        label.Text = "Build failed: Missing file data.csv"
        form.Controls.Add(label)
        form.Show()
        return form

    sample = ui(test_window)

    def selection():
        return ui(
            lambda: next(
                (f for f in Application.OpenForms if f.Text == "BOBA screen selection"),
                None,
            )
        )

    send = ctypes.WinDLL("user32").SendMessageW
    send.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    question = "Could you tell me what that error on my screen means?"
    submit(question)
    wait(selection, 15)

    def drag():
        overlay = next(
            f for f in Application.OpenForms if f.Text == "BOBA screen selection"
        )

        def pos(x, y):
            p = overlay.PointToClient(sample.PointToScreen(Point(x, y)))
            return p.X + (p.Y << 16)

        hwnd = overlay.Handle.ToInt64()
        send(hwnd, 0x201, 1, pos(10, 10))
        send(hwnd, 0x200, 1, pos(595, 152))
        send(hwnd, 0x202, 0, pos(595, 152))

    ui(drag)
    assert "data.csv" in result().lower()
    assert not pet.bubble.Visible
    ui(quick.screen.PerformClick)
    wait(selection, 15)
    overlay = selection()
    ui(lambda: send(overlay.Handle.ToInt64(), 0x204, 2, 0))
    ui(sample.Close)
    assert "cancelled" in result()
    print("Live desktop tools PASS", flush=True)
    owner.BeginInvoke(Action(lambda: tray.ContextMenuStrip.Items[1].PerformClick()))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    os.environ["DATABASE_URL"] = "sqlite:///" + Path(folder, "tools.db").as_posix()
    desktop(Path(folder, "profile"), port=0, test=check, pet_only=True)
