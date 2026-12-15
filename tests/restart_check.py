"""Create a temporary desktop profile, quit, then verify the next pet-only launch."""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def verify(window, tray, pet):
    from System import Action

    form = window.native
    js = window.evaluate_js

    def wait(fn, seconds=18):
        deadline = time.monotonic() + seconds
        while not fn():
            if time.monotonic() > deadline:
                raise AssertionError("Timed out waiting for desktop state")
            time.sleep(0.15)

    assert window.events.loaded.wait(20)
    assert not form.Visible
    if sys.argv[1] == "create":
        wait(lambda: js("!!document.querySelector('[name=email]')"))
        js("""(()=>{for (const [name,value] of [['email','restart@example.com'],['password','temporary-example']]) {
          document.querySelector('[name='+name+']').value=value;
        }
        document.querySelector('.primary').click()})()""")
    wait(lambda: js("!!document.querySelector('.deskButton')"))
    if sys.argv[1] == "restore":
        print("Restored signed-in desktop session", flush=True)
        wait(lambda: pet.message == "stretch", 35)
        print("Hidden reminder PASS", flush=True)
    form.Invoke(Action(pet.quick.open))
    wait(lambda: not pet.quick.input.ReadOnly)

    def submit(text):
        def send():
            pet.quick.input.Text = text
            pet.quick.button.PerformClick()

        form.Invoke(Action(send))
        wait(lambda: not pet.quick.pending)

    if sys.argv[1] == "create":
        submit("Add task: Finish portfolio")
        submit("Remind me in 1 minute to stretch")
        import sqlite3

        with sqlite3.connect(Path(sys.argv[2], "test.db")) as db:
            assert db.execute("select count(*) from agenda_items").fetchone()[0] == 2
            assert (
                db.execute("select max(expires) from login_sessions").fetchone()[0]
                > time.time() + 89 * 86400
            )
            db.execute(
                "update agenda_items set due=? where due is not null",
                (int(time.time()) + 6,),
            )
        print("Saved desktop session and agenda", flush=True)
        time.sleep(2)
    else:
        from unittest.mock import patch

        with patch("subprocess.Popen") as launch:
            submit("Open calculator")
            submit("BOBA, launch Notepad")
            assert [Path(call.args[0][0]).name for call in launch.call_args_list] == [
                "calc.exe",
                "notepad.exe",
            ]
        print("App routing PASS (mocked launch)", flush=True)
        submit("Brief me")
        history = []
        form.Invoke(Action(lambda: history.append(pet.quick.log.Text)))
        assert "Finish portfolio" in history[0] and "stretch" in history[0]
        form.Invoke(Action(pet.quick.hide))
        assert not form.Visible
        print("Restored account, briefing and hidden reminder PASS", flush=True)
    form.BeginInvoke(Action(lambda: tray.ContextMenuStrip.Items[1].PerformClick()))


if len(sys.argv) == 1:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        for phase in ("create", "restore"):
            subprocess.run(
                [sys.executable, __file__, phase, folder], check=True, timeout=85
            )
            time.sleep(1)
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "BOBA"))
    from desktop import desktop

    folder = Path(sys.argv[2])
    os.environ["DATABASE_URL"] = "sqlite:///" + (folder / "test.db").as_posix()
    desktop(folder / "profile", port=0, test=verify, pet_only=True)
