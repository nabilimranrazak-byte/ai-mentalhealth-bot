"""A per-pixel alpha Windows pet. All callbacks run on the WinForms UI thread."""

import ctypes as c
import json
import time
from ctypes import wintypes as w

from pet_art import frame
from pet_bubble import bubble_image
from pet_motion import Motion
from quick_chat import QuickChat

user = c.WinDLL("user32", use_last_error=True)
gdi = c.WinDLL("gdi32", use_last_error=True)
handle = c.c_void_p


def api(lib, name, result, *args):
    f = getattr(lib, name)
    f.restype = result
    f.argtypes = args
    return f


get_style = api(user, "GetWindowLongW", w.LONG, handle, c.c_int)
set_style = api(user, "SetWindowLongW", w.LONG, handle, c.c_int, w.LONG)
make_dc = api(gdi, "CreateCompatibleDC", handle, handle)
make_bitmap = api(
    gdi, "CreateDIBSection", handle, handle, handle, w.UINT, handle, handle, w.DWORD
)
select = api(gdi, "SelectObject", handle, handle, handle)
delete = api(gdi, "DeleteObject", w.BOOL, handle)
delete_dc = api(gdi, "DeleteDC", w.BOOL, handle)
update = api(
    user,
    "UpdateLayeredWindow",
    w.BOOL,
    handle,
    handle,
    handle,
    handle,
    handle,
    handle,
    w.DWORD,
    handle,
    w.DWORD,
)


class Surface:
    def __init__(self, hwnd, n):
        self.hwnd = hwnd
        set_style(hwnd, -20, get_style(hwnd, -20) | 0x80000 | 0x80 | 0x08000000)
        self.dc = make_dc(None)
        self.data = handle()
        # Top-down, 32-bit BGRA DIB shared between Python and Windows.
        info = (w.LONG * 10)(40, n, -n, 1 | (32 << 16))
        self.bitmap = make_bitmap(self.dc, info, 0, c.byref(self.data), None, 0)
        if not self.bitmap:
            delete_dc(self.dc)
            raise c.WinError(c.get_last_error())
        self.old = select(self.dc, self.bitmap)
        self.size = w.SIZE(n, n)

    def paint(self, image):
        pixels = image.convert("RGBa").tobytes("raw", "BGRa")
        c.memmove(self.data, pixels, len(pixels))
        blend = (c.c_byte * 4)(0, 0, -1, 1)
        if not update(
            self.hwnd,
            None,
            None,
            c.byref(self.size),
            self.dc,
            c.byref(w.POINT()),
            0,
            blend,
            2,
        ):
            raise c.WinError(c.get_last_error())

    def close(self):
        select(self.dc, self.old)
        delete(self.bitmap)
        delete_dc(self.dc)


class DesktopPet:
    def __init__(self, owner, reopen, menu, profile):
        from System.Drawing import Point, Size
        from System.Windows.Forms import (
            CloseReason,
            Cursor,
            Form,
            FormBorderStyle,
            FormStartPosition,
            MouseButtons,
            Screen,
            Timer,
        )

        self.form = f = Form()
        f.Text = "BOBA Pet"
        f.FormBorderStyle = getattr(FormBorderStyle, "None")
        f.StartPosition = FormStartPosition.Manual
        f.ShowInTaskbar = False
        f.TopMost = True
        f.ContextMenuStrip = menu
        area = Screen.FromControl(owner).WorkingArea
        n = min(440, round(214 * owner.DeviceDpi / 96))
        f.ClientSize = Size(n, n)
        f.Location = Point(area.Right - n - 35, area.Bottom - n)
        self.surface = Surface(f.Handle.ToInt64(), n)
        self.quick = QuickChat(owner, f, reopen)
        self.motion = Motion(f, n)
        self.face = "idle"
        self.until = 0
        self.message = ""
        self.bubbles = True
        self.bubble_key = None
        self.bubble = b = Form()
        b.FormBorderStyle = getattr(FormBorderStyle, "None")
        b.StartPosition = FormStartPosition.Manual
        b.ShowInTaskbar = False
        b.TopMost = True
        self.width = round(n * 1.32)
        b.ClientSize = Size(self.width, self.width)
        bh = b.Handle.ToInt64()
        self.preview = Surface(bh, self.width)
        set_style(bh, -20, get_style(bh, -20) | 0x20)
        self.timer = Timer()
        self.timer.Interval = 50
        self.down = None
        self.dragged = False
        self.pet_time = -100
        self.started = self.last_touch = time.monotonic()

        def tick(*_):
            now = time.monotonic()
            pos = Cursor.Position
            gaze = tuple(
                max(-1, min(1, d / (n * 1.5)))
                for d in (pos.X - f.Left - n / 2, pos.Y - f.Top - n / 2)
            )
            sleeping = (now - self.last_touch) % 135 > 90 and self.down is None
            if self.quick.form.Visible:
                sleeping = False
            if now >= self.until and (self.face != "idle" or self.message):
                self.react("idle", "")
            area = Screen.FromControl(f).WorkingArea
            if not self.down and not self.quick.form.Visible:
                self.motion.step(
                    now,
                    area,
                    now < self.until or now - self.pet_time < 2 or menu.Visible,
                    sleeping,
                )
            if self.message and self.bubbles and not self.quick.form.Visible:
                width = self.width
                left = max(
                    area.Left, min(area.Right - width, f.Left + (n - width) // 2)
                )
                below = f.Top - area.Top < width * 0.53
                top = (
                    f.Top + round(n * 0.89)
                    if below
                    else f.Top + round(n * 0.16) - width
                )
                tip = (f.Left + n / 2 - left) / width
                key = (self.message, below, round(tip, 2))
                if self.bubble_key != key:
                    self.preview.paint(bubble_image(self.message, width, below, tip))
                    self.bubble_key = key
                if (left, top) != (b.Left, b.Top):
                    b.Location = Point(left, top)
                if not b.Visible:
                    b.Show()
            elif b.Visible:
                b.Hide()
            self.timer.Interval = 130 if sleeping and not self.motion.jump else 50
            self.surface.paint(
                frame(
                    now - self.started,
                    n,
                    gaze,
                    now - self.pet_time,
                    sleeping,
                    self.dragged or bool(self.motion.jump),
                    0 if self.quick.form.Visible else self.motion.direction,
                    self.face,
                )
            )

        def down(sender, e):
            if e.Button != MouseButtons.Left:
                return
            self.last_touch = time.monotonic()
            self.motion.stop()
            self.down = (f.PointToScreen(e.Location), f.Location)
            f.Capture = True

        def move(sender, e):
            if not self.down:
                return
            start, origin = self.down
            pos = f.PointToScreen(e.Location)
            dx, dy = pos.X - start.X, pos.Y - start.Y
            if self.dragged or abs(dx) + abs(dy) > 5:
                self.dragged = True
                f.Location = Point(origin.X + dx, origin.Y + dy)

        def release(*_):
            if self.down:
                if not self.dragged:
                    self.pet_time = time.monotonic()
                else:
                    bounds = Screen.FromControl(f).WorkingArea
                    f.Location = Point(
                        max(bounds.Left, min(bounds.Right - n, f.Left)),
                        max(bounds.Top, min(bounds.Bottom - n, f.Top)),
                    )
                self.down = None
                self.dragged = False
                f.Capture = False
                self.last_touch = time.monotonic()

        def double_click(sender, e):
            if e.Button == MouseButtons.Left:
                self.quick.open()

        def toggle(*_):
            if f.Visible:
                self.react("idle", "")
                self.motion.stop()
                self.quick.hide()
                f.Hide()
                self.timer.Stop()
                item.Text = "Show desktop pet"
            else:
                self.last_touch = time.monotonic()
                tick()
                f.Show()
                self.timer.Start()
                item.Text = "Hide desktop pet"

        def hide_on_close(sender, event):
            if event.CloseReason == CloseReason.UserClosing:
                event.Cancel = True
                if f.Visible:
                    toggle()

        f.FormClosing += hide_on_close
        f.MouseDown += down
        f.MouseMove += move
        f.MouseUp += release
        f.MouseCaptureChanged += release
        f.MouseDoubleClick += double_click
        self.timer.Tick += tick
        item = menu.Items.Add("Show desktop pet")
        item.Click += toggle
        config = profile / "pet-settings.json"
        try:
            saved = json.loads(config.read_text())
            if not isinstance(saved, dict):
                saved = {}
        except (ValueError, OSError):
            saved = {}

        def option(text, callback):
            entry = menu.Items.Add(text)
            entry.CheckOnClick = True
            entry.Checked = saved.get(text) is not False
            if not entry.Checked:
                callback(False)

            def apply(*_):
                callback(entry.Checked)
                saved[text] = entry.Checked
                try:
                    config.write_text(json.dumps(saved))
                except OSError:
                    pass

            entry.Click += apply

        def walking(enabled):
            self.motion.walk = enabled
            self.motion.target = None
            self.motion.next_move = time.monotonic() + 3

        def previews(enabled):
            self.bubbles = enabled
            self.react("idle", "")

        option("Walk around", walking)
        option("Sit on windows", lambda enabled: setattr(self.motion, "perch", enabled))
        option("Show reply bubbles", previews)
        menu.Items.Add("Quick chat").Click += self.quick.open
        toggle()

    def react(self, face, message):
        if face not in ("thinking", "warm", "celebrate", "gentle", "curious", "idle"):
            return
        now = time.monotonic()
        self.face = face
        self.message = message.strip() if self.bubbles and self.form.Visible else ""
        self.until = now + (
            185 if face == "thinking" else 12 if message or face != "idle" else 0
        )
        if not self.message:
            self.bubble.Hide()
            self.bubble_key = None
        if face != "idle" or message:
            self.last_touch = now
        if face in ("celebrate", "warm"):
            self.pet_time = now

    def close(self):
        self.quick.voice.cancel()
        self.quick.retry.Dispose()
        self.quick.form.Dispose()
        self.timer.Dispose()
        self.preview.close()
        self.bubble.Dispose()
        self.surface.close()
        self.form.Dispose()
