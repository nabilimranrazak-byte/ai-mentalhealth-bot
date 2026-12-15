"""Windows integration check. Run with the desktop environment from repo root."""

import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "BOBA"))
from desktop import desktop


def check(window, tray):
    from System import Action

    form = window.native
    js = window.evaluate_js

    def wait(predicate):
        deadline = time.monotonic() + 12
        while not predicate():
            if time.monotonic() > deadline:
                raise AssertionError("Desktop transition timed out")
            time.sleep(0.15)

    assert window.events.loaded.wait(25)
    print("Loaded", js("document.title"), flush=True)
    wait(lambda: js("!!document.querySelector('[name=email]')"))
    js("""(() => {
      for (const [name,value] of [['email','desktop@example.com'],['password','desktop-example']]) {
        const field = document.querySelector('[name='+name+']');
        field.value = value;
        field.dispatchEvent(new Event('input',{bubbles:true}));
      }
      document.querySelector('.primary').click();
    })()""")
    wait(lambda: js("!!document.querySelector('.deskButton')"))
    js("document.querySelector('.deskButton').click()")
    wait(lambda: js("document.body.innerText.includes('Pin on top')"))
    js("document.querySelector('.deskTop button').click()")
    wait(lambda: form.TopMost)
    print("Pinned", js("[innerWidth,innerHeight]"), flush=True)
    js("document.querySelector('.deskTop button').click()")
    wait(lambda: not form.TopMost)
    assert tray.Visible
    form.Invoke(Action(lambda: form.Close()))
    wait(lambda: not form.Visible)
    form.Invoke(Action(lambda: tray.ContextMenuStrip.Items[0].PerformClick()))
    wait(lambda: form.Visible)
    print("Restored from tray", flush=True)
    form.BeginInvoke(Action(lambda: tray.ContextMenuStrip.Items[1].PerformClick()))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    os.environ["DATABASE_URL"] = "sqlite:///" + Path(folder, "test.db").as_posix()
    desktop(Path(folder, "profile"), port=0, test=check)
    print("Desktop PASS")
