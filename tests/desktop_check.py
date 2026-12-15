"""Windows integration check. Run with the desktop environment from repo root."""

import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "BOBA"))
from desktop import desktop


def check(window, tray, pet):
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
    import ctypes as c
    from ctypes import wintypes as w

    user = c.WinDLL("user32")
    hit = user.WindowFromPoint
    hit.argtypes = [w.POINT]
    hit.restype = w.HWND
    send = user.SendMessageW
    send.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    cat = pet.form
    hwnd = cat.Handle.ToInt64()
    assert cat.Visible and cat.TopMost
    x, y = cat.Left, cat.Top
    mid = cat.Width // 2
    assert hit(w.POINT(x + mid, y + mid)) == hwnd
    assert hit(w.POINT(x + 2, y + 2)) != hwnd
    center = (mid << 16) | mid
    send(hwnd, 0x201, 1, center)
    send(hwnd, 0x202, 0, center)
    assert time.monotonic() - pet.pet_time < 1
    send(hwnd, 0x201, 1, center)
    send(hwnd, 0x200, 1, center - 40)
    send(hwnd, 0x202, 0, center - 40)
    assert cat.Left == x - 40
    for visible in (False, True):
        form.Invoke(Action(lambda: tray.ContextMenuStrip.Items[2].PerformClick()))
        assert cat.Visible == visible
    print("Transparent hit test, petting, drag and visibility PASS", flush=True)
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
    assert cat.Visible
    send(hwnd, 0x203, 1, center)
    send(hwnd, 0x202, 0, center)
    wait(lambda: form.Visible)
    print("Restored from tray", flush=True)
    form.BeginInvoke(Action(lambda: tray.ContextMenuStrip.Items[1].PerformClick()))


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
    os.environ["DATABASE_URL"] = "sqlite:///" + Path(folder, "test.db").as_posix()
    desktop(Path(folder, "profile"), port=0, test=check)
    print("Desktop PASS")
