"""Desktop geometry only. No screen captures, titles or application content."""

import ctypes as c
import time
from ctypes import wintypes as w
from math import pi, sin
from random import uniform

user = c.WinDLL("user32")
foreground = user.GetForegroundWindow
foreground.restype = w.HWND
shell = user.GetShellWindow
shell.restype = w.HWND
for name in ("IsWindowVisible", "IsIconic", "IsZoomed"):
    getattr(user, name).argtypes = [w.HWND]
bounds = c.WinDLL("dwmapi").DwmGetWindowAttribute
bounds.argtypes = [w.HWND, w.DWORD, c.c_void_p, w.DWORD]


def ledge(hwnd, area, n):
    if (
        not hwnd
        or hwnd == shell()
        or not user.IsWindowVisible(hwnd)
        or user.IsIconic(hwnd)
        or user.IsZoomed(hwnd)
    ):
        return None
    rect = w.RECT()
    if bounds(hwnd, 9, c.byref(rect), c.sizeof(rect)) != 0:
        return None
    left = max(rect.left, area.Left)
    right = min(rect.right, area.Right) - n
    y = rect.top - round(n * 230 / 256)
    if (
        left > right
        or y < area.Top
        or y + n > area.Bottom
        or rect.bottom - rect.top < 90
    ):
        return None
    return left, right, y


class Motion:
    def __init__(self, form, n):
        self.form = form
        self.n = n
        self.walk = True
        self.perch = True
        self.anchor = None
        self.target = None
        self.direction = 0
        self.next_move = time.monotonic() + 5
        self.last = time.monotonic()
        self.jump = None
        self.next_scan = 0
        self.candidate = None
        self.offset = 0

    def stop(self):
        self.anchor = self.target = self.jump = None
        self.direction = 0
        self.next_move = time.monotonic() + 14

    def travel(self, now, x, y):
        self.jump = (now, self.form.Left, self.form.Top)
        self.destination = (x, y)
        self.target = None
        self.direction = 0

    def step(self, now, area, paused, asleep):
        from System.Drawing import Point

        f, n = self.form, self.n
        floor = area.Bottom - n
        dt = min(0.1, now - self.last)
        self.last = now
        self.direction = 0
        if self.perch and now >= self.next_scan:
            self.next_scan = now + 0.4
            active = foreground()
            if active != f.Handle.ToInt64():
                self.candidate = active
        if self.anchor:
            edge = ledge(self.anchor, area, n) if self.perch else None
            if not edge:
                self.stop()
                self.travel(now, max(area.Left, min(f.Left, area.Right - n)), floor)
            else:
                left, right, y = edge
                x = min(right, left + self.offset)
                if self.jump:
                    self.destination = x, y
                elif (x, y) != (f.Left, f.Top):
                    f.Location = Point(x, y)
        if self.jump:
            start, x, y = self.jump
            u = min(1, (now - start) / 0.72)
            a, b = self.destination
            height = min(n * 0.38, min(y, b) - area.Top)
            f.Location = Point(
                round(x + (a - x) * u),
                round(y + (b - y) * u - max(0, height) * sin(pi * u)),
            )
            if u >= 1:
                self.jump = None
            return
        if paused or asleep:
            return
        if now >= self.next_move and self.target is None:
            self.next_move = now + uniform(16, 27)
            if self.anchor:
                self.anchor = None
                self.travel(now, f.Left, floor)
                return
            edge = ledge(self.candidate, area, n) if self.perch else None
            if edge:
                left, right, y = edge
                self.anchor = self.candidate
                self.offset = round((right - left) * 0.68)
                self.travel(now, left + self.offset, y)
                return
            if self.walk:
                if abs(f.Top - floor) > 3:
                    self.travel(now, f.Left, floor)
                    self.next_move = now + 1
                    return
                direction = -1 if f.Left > area.Left + (area.Width - n) / 2 else 1
                self.target = max(
                    area.Left,
                    min(
                        area.Right - n, f.Left + direction * round(uniform(1, 2.4) * n)
                    ),
                )
        if self.walk and self.target is not None:
            delta = self.target - f.Left
            self.direction = 1 if delta > 0 else -1
            f.Left += self.direction * min(abs(delta), max(1, round(n * 0.45 * dt)))
            if f.Left == self.target:
                self.target = None
                self.direction = 0
