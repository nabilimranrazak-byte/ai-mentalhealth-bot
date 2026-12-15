"""One user-drawn rectangle. No pixels are read before the selection is released."""

import ctypes
import time


def select_region(owner, quick=None):
    from System import Action
    from System.Drawing import Bitmap, Brushes, Color, Font, Graphics, Pens, Rectangle
    from System.Drawing.Imaging import ImageFormat
    from System.IO import MemoryStream
    from System.Windows.Forms import (
        Cursors,
        DialogResult,
        Form,
        FormBorderStyle,
        FormStartPosition,
        Keys,
        MouseButtons,
        SystemInformation,
        Timer,
    )

    result = []

    def pick():
        overlay = Form()
        overlay.Text = "BOBA screen selection"
        overlay.FormBorderStyle = getattr(FormBorderStyle, "None")
        overlay.StartPosition = FormStartPosition.Manual
        overlay.Bounds = SystemInformation.VirtualScreen
        overlay.TopMost = True
        overlay.ShowInTaskbar = False
        overlay.BackColor = Color.Black
        overlay.Opacity = 0.48
        overlay.Cursor = Cursors.Cross
        start = selection = None
        font = Font("Segoe UI", 15)
        timer = Timer()
        timer.Interval = 45000

        def cancel(*_):
            overlay.DialogResult = DialogResult.Cancel

        def key(sender, e):
            if e.KeyCode == Keys.Escape:
                cancel()

        def paint(sender, e):
            if selection:
                e.Graphics.FillRectangle(Brushes.White, selection)
                e.Graphics.DrawRectangle(Pens.Orange, selection)
            else:
                from System.Windows.Forms import Screen

                for display in Screen.AllScreens:
                    b = display.Bounds
                    e.Graphics.DrawString(
                        "BOBA   /   Drag to share one area locally.   Esc to cancel.",
                        font,
                        Brushes.White,
                        float(b.Left - overlay.Left + 24),
                        float(b.Top - overlay.Top + 32),
                    )

        def down(sender, e):
            nonlocal start
            if e.Button != MouseButtons.Left:
                cancel()
                return
            start = e.Location
            overlay.Capture = True

        def move(sender, e):
            nonlocal selection
            if start is not None:
                selection = Rectangle(
                    min(start.X, e.X),
                    min(start.Y, e.Y),
                    abs(start.X - e.X),
                    abs(start.Y - e.Y),
                )
                overlay.Invalidate()

        def up(sender, e):
            move(sender, e)
            overlay.DialogResult = (
                DialogResult.OK
                if selection and selection.Width >= 20 and selection.Height >= 20
                else DialogResult.Cancel
            )

        overlay.MouseDown += down
        overlay.MouseMove += move
        overlay.MouseUp += up
        overlay.KeyDown += key
        overlay.Paint += paint
        timer.Tick += cancel
        timer.Start()
        restore = quick is not None and quick.Visible
        if restore:
            quick.Hide()
        try:
            if overlay.ShowDialog() != DialogResult.OK:
                return
            overlay.Hide()
            ctypes.windll.dwmapi.DwmFlush()
            time.sleep(0.06)
            if selection.Width * selection.Height > 24_000_000:
                return
            bitmap = Bitmap(selection.Width, selection.Height)
            g = Graphics.FromImage(bitmap)
            stream = MemoryStream()
            try:
                g.CopyFromScreen(
                    overlay.Left + selection.X,
                    overlay.Top + selection.Y,
                    0,
                    0,
                    selection.Size,
                )
                bitmap.Save(stream, ImageFormat.Png)
                result.append(bytes(stream.ToArray()))
            finally:
                stream.Dispose()
                g.Dispose()
                bitmap.Dispose()
        finally:
            timer.Dispose()
            font.Dispose()
            overlay.Dispose()
            if restore and not quick.IsDisposed:
                quick.Show()
                quick.Activate()

    owner.Invoke(Action(pick))
    return result[0] if result else None
