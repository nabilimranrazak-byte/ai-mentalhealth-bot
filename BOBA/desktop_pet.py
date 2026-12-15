"""A per-pixel alpha Windows pet. All callbacks run on the WinForms UI thread."""

import ctypes as c
import time
from ctypes import wintypes as w

from pet_art import frame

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
    def __init__(self, owner, reopen, menu):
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
        f.Location = Point(area.Right - n - 35, area.Bottom - n - 12)
        self.surface = Surface(f.Handle.ToInt64(), n)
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
            sleeping = now - self.last_touch > 90 and self.down is None
            self.timer.Interval = 130 if sleeping else 50
            self.surface.paint(
                frame(
                    now - self.started,
                    n,
                    gaze,
                    now - self.pet_time,
                    sleeping,
                    self.dragged,
                )
            )

        def down(sender, e):
            if e.Button != MouseButtons.Left:
                return
            self.last_touch = time.monotonic()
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
                reopen()

        def toggle(*_):
            if f.Visible:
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
        toggle()

    def close(self):
        self.timer.Dispose()
        self.surface.close()
        self.form.Dispose()
