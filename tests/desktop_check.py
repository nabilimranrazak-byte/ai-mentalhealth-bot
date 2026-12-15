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
    # Exercise actual DWM bounds on a controlled test form.
    from System.Drawing import Point, Size
    from System.Windows.Forms import Form, FormStartPosition, Screen

    ledges = []

    def walk():
        pet.motion.perch = False
        pet.pet_time = -100
        cat.Top = Screen.FromControl(cat).WorkingArea.Bottom - cat.Height
        pet.motion.next_move = 0

    form.Invoke(Action(walk))
    wait(lambda: abs(cat.Left - (x - 40)) > 10)

    def perch():
        edge = Form()
        edge.StartPosition = FormStartPosition.Manual
        area = Screen.FromControl(cat).WorkingArea
        edge.Location = Point(area.Left + 40, area.Top + cat.Height + 40)
        edge.Size = Size(cat.Width + 160, 220)
        edge.Show()
        ledges.append(edge)
        pet.motion.stop()
        pet.motion.perch = True
        pet.motion.next_scan = time.monotonic() + 15
        pet.motion.candidate = edge.Handle.ToInt64()
        pet.motion.next_move = 0

    form.Invoke(Action(perch))
    wait(lambda: pet.motion.anchor and not pet.motion.jump)
    old = cat.Left
    form.Invoke(Action(lambda: setattr(ledges[0], "Left", ledges[0].Left + 55)))
    wait(lambda: cat.Left == old + 55)
    form.Invoke(Action(lambda: ledges[0].Close()))
    wait(lambda: not pet.motion.anchor and not pet.motion.jump)
    print("Walking, perching, following and dismount PASS", flush=True)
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
    live = "--live" in sys.argv
    if live:
        wait(
            lambda: js(
                "document.querySelector('header select').value==='llama3.2:latest'"
            )
        )
    else:
        js(
            """(()=>{const s = document.querySelector('header select');s.value='demo';s.dispatchEvent(new Event('change',{bubbles:true}))})()"""
        )
    js("""(()=>{const t=document.querySelector('main textarea');
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(t,'I passed my exam! Respond in one short sentence.');
    t.dispatchEvent(new Event('input',{bubbles:true}));})()""")
    js("""document.querySelector('[aria-label="Send"]').click()""")
    deadline = time.monotonic() + (185 if live else 12)
    while not pet.bubble.Visible and time.monotonic() < deadline:
        time.sleep(0.1)
    assert pet.face == "celebrate" and pet.bubble.Visible, (
        pet.face,
        js("document.body.innerText.slice(-350)"),
    )
    assert js("document.querySelector('article.assistant').innerText").startswith(
        pet.message.removeprefix("Demo · ")
    )
    print("Bubble PASS", pet.message, flush=True)
    form.Invoke(Action(lambda: tray.ContextMenuStrip.Items[5].PerformClick()))
    assert not pet.bubble.Visible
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
