"""Windows desktop host for BOBA. Run from the backend directory."""

import ctypes
import os
import secrets
import socket
import sys
import time
from pathlib import Path
from threading import Thread

import uvicorn
import webview

ROOT = Path(__file__).resolve().parents[1]


def install_tray(form, profile):
    from System.Drawing import Bitmap, Icon, Size
    from System.Windows.Forms import (
        CloseReason,
        ContextMenuStrip,
        FormWindowState,
        NotifyIcon,
        Timer,
        ToolTipIcon,
    )

    bitmap = Bitmap(str(ROOT / "frontend/dist/boba_happy.png"))
    small = Bitmap(bitmap, Size(32, 32))
    handle = small.GetHicon()
    icon = Icon.FromHandle(handle).Clone()
    ctypes.windll.user32.DestroyIcon(ctypes.c_void_p(handle.ToInt64()))
    small.Dispose()
    bitmap.Dispose()
    form.Icon = icon
    tray = NotifyIcon()
    tray.Icon = icon
    tray.Text = "BOBA Desktop"
    menu = ContextMenuStrip()
    quitting = False

    def reopen(*_):
        form.Show()
        if form.WindowState == FormWindowState.Minimized:
            form.WindowState = FormWindowState.Normal
        form.Activate()

    def quit_app(*_):
        nonlocal quitting
        quitting = True
        form.Close()

    def closing(sender, event):
        if not quitting and event.CloseReason == CloseReason.UserClosing:
            event.Cancel = True
            form.Hide()
            tray.ShowBalloonTip(
                2500,
                "BOBA is still here",
                "Right-click my tray icon to open or quit BOBA.",
                ToolTipIcon.Info,
            )

    def cleanup(*_):
        pulse.Dispose()
        pet.close()
        tray.Visible = False
        tray.Dispose()
        menu.Dispose()
        icon.Dispose()

    menu.Items.Add("Open BOBA").Click += reopen
    menu.Items.Add("Quit BOBA").Click += quit_app
    from desktop_pet import DesktopPet

    pet = DesktopPet(form, reopen, menu, profile)
    # Hidden WebView2 pages can throttle JavaScript intervals.
    pulse = Timer()
    pulse.Interval = 15000

    def check_due(*_):
        if form.webview.CoreWebView2 is not None:
            form.webview.CoreWebView2.PostWebMessageAsString("boba-reminders")

    pulse.Tick += check_due
    pulse.Start()
    tray.ContextMenuStrip = menu
    tray.DoubleClick += reopen
    form.FormClosing += closing
    form.FormClosed += cleanup
    tray.Visible = True
    return tray, pet


def desktop(profile, port=8765, test=None, pet_only=False):
    if not (ROOT / "frontend/dist/index.html").exists():
        raise RuntimeError("Build the frontend before starting BOBA Desktop.")
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            raise RuntimeError(
                "Check the BOBA tray icon. The desktop port is already in use."
            ) from exc
        url = "http://127.0.0.1:" + str(sock.getsockname()[1])
        from app.main import app

        app.state.desktop = True
        server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False))
        worker = Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            deadline = time.monotonic() + 45
            while not server.started:
                if not worker.is_alive() or time.monotonic() > deadline:
                    raise RuntimeError("BOBA could not start its local server.")
                time.sleep(0.05)
            window = webview.create_window(
                "BOBA Desktop",
                url,
                hidden=pet_only,
                width=1120,
                height=780,
                min_size=(360, 520),
                background_color="#FFFCF7",
            )
            previous = None
            errors = []

            def compact(enabled):
                from System import Action
                from System.Drawing import Size
                from System.Windows.Forms import FormWindowState

                def change():
                    nonlocal previous
                    form = window.native
                    if enabled and previous is None:
                        state = form.WindowState
                        form.WindowState = FormWindowState.Normal
                        previous = (form.Bounds, state)
                        scale = form.CreateGraphics()
                        dpi = scale.DpiX / 96
                        scale.Dispose()
                        form.ClientSize = Size(round(402 * dpi), round(610 * dpi))
                        form.TopMost = True
                    elif not enabled and previous:
                        form.TopMost = False
                        form.Bounds, form.WindowState = previous
                        previous = None

                window.native.Invoke(Action(change))

            tray = []

            def react_pet(face, message):
                from System import Action

                if tray and isinstance(face, str) and isinstance(message, str):
                    window.native.Invoke(
                        Action(lambda: tray[0][1].react(face, message[:320]))
                    )

            def quick_state(state):
                from System import Action

                if tray:
                    window.native.Invoke(Action(lambda: tray[0][1].quick.sync(state)))

            def open_tool(name):
                import subprocess

                from System import Environment

                tools = {"calculator": "calc.exe", "notepad": "notepad.exe"}
                if name not in tools:
                    return False
                try:
                    subprocess.Popen(
                        [str(Path(Environment.SystemDirectory) / tools[name])]
                    )
                    return True
                except OSError:
                    return False

            def alert_pet(message):
                from System import Action
                from System.Windows.Forms import ToolTipIcon

                if not tray or not isinstance(message, str):
                    return False

                def notify():
                    icon, pet = tray[0]
                    body = (
                        message[:200]
                        if pet.bubbles
                        else "Type 'show reminders' in Quick chat."
                    )
                    icon.ShowBalloonTip(9000, "BOBA reminder", body, ToolTipIcon.Info)
                    pet.react("curious", body)

                window.native.Invoke(Action(notify))
                return True

            from types import SimpleNamespace

            from screen_picker import select_region

            capability = secrets.token_urlsafe(32)

            def desktop_token():
                return capability

            app.state.native = SimpleNamespace(
                token=capability,
                launch=open_tool,
                pick_region=lambda: (
                    select_region(window.native, tray[0][1].quick.form)
                    if tray
                    else None
                ),
            )
            window.expose(
                compact, react_pet, quick_state, open_tool, alert_pet, desktop_token
            )

            def start():
                window.events.shown.wait()
                from System import Action

                try:
                    window.native.Invoke(
                        Action(
                            lambda: tray.append(install_tray(window.native, profile))
                        )
                    )
                    if test:
                        test(window, *tray[0])
                except Exception as exc:  # noqa: BLE001 - propagate UI thread errors after shutdown
                    errors.append(exc)

                    def close():
                        if tray:
                            tray[0][0].ContextMenuStrip.Items[1].PerformClick()
                        else:
                            window.native.Close()

                    window.native.BeginInvoke(Action(close))

            webview.start(
                start, gui="edgechromium", private_mode=False, storage_path=str(profile)
            )
            if errors:
                raise errors[0]
        finally:
            server.should_exit = True
            worker.join(timeout=8)


if __name__ == "__main__":
    os.chdir(ROOT / "BOBA")
    try:
        desktop(ROOT / ".desktop-profile", pet_only="--pet" in sys.argv)
    except Exception as exc:
        if sys.stderr:
            raise
        ctypes.windll.user32.MessageBoxW(None, str(exc), "BOBA Desktop", 16)
        sys.exit(1)
