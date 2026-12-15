"""Native quick chat. WebView2 owns authentication and conversation state."""

import json

from quick_voice import QuickVoice


class QuickChat:
    def __init__(self, owner, cat, reopen):
        from System.Drawing import ColorTranslator, Font, FontStyle, Rectangle, Size
        from System.Windows.Forms import (
            BorderStyle,
            Button,
            CloseReason,
            DockStyle,
            FlatStyle,
            Form,
            FormBorderStyle,
            FormStartPosition,
            Keys,
            Label,
            Padding,
            Panel,
            RichTextBox,
            TextBox,
            Timer,
        )

        self.cat = cat
        self.web = owner.webview
        self.session = 0
        self.version = -1
        self.pending = False
        self.history = None
        self.context = None
        self.blocked = True
        self.form = f = Form()
        f.Text = "BOBA  ·  Quick chat"
        f.ShowInTaskbar = False
        f.TopMost = True
        f.FormBorderStyle = FormBorderStyle.FixedToolWindow
        f.StartPosition = FormStartPosition.Manual
        f.KeyPreview = True
        color = ColorTranslator.FromHtml
        ink = color("#482F27")
        accent = color("#984629")
        f.BackColor = color("#FFF9EF")
        scale = owner.DeviceDpi / 96

        def px(n):
            return round(n * scale)

        f.ClientSize = Size(px(362), px(306))
        f.Font = Font("Segoe UI", 10)
        bold = Font("Segoe UI", 9, FontStyle.Bold)

        def add(ctrl, x, y, width, height):
            ctrl.Bounds = Rectangle(px(x), px(y), px(width), px(height))
            ctrl.ForeColor = ink
            f.Controls.Add(ctrl)
            return ctrl

        self.status = add(Label(), 14, 10, 185, 26)
        self.status.Font = bold
        self.status.AutoEllipsis = True
        self.screen = add(Button(), 197, 4, 72, 28)
        self.screen.Text = "Screen"
        self.screen.ForeColor = accent
        self.screen.FlatStyle = FlatStyle.Flat
        self.screen.FlatAppearance.BorderSize = 0
        self.screen.Click += self.inspect
        expand = add(Button(), 267, 4, 86, 28)
        expand.Text = "Full chat"
        expand.ForeColor = accent
        expand.FlatStyle = FlatStyle.Flat
        expand.FlatAppearance.BorderSize = 0
        expand.Click += lambda *_: (self.hide(), reopen())

        self.log = add(RichTextBox(), 14, 37, 334, 194)
        self.log.ReadOnly = True
        self.log.HideSelection = True
        self.log.DetectUrls = False
        self.log.TabStop = False
        self.log.BorderStyle = getattr(BorderStyle, "None")
        self.log.BackColor = f.BackColor
        self.log.AccessibleName = "Recent conversation"
        self.voice = QuickVoice(self)
        self.talk = add(Button(), 14, 247, 66, 44)
        self.talk.ForeColor = accent
        self.talk.FlatStyle = FlatStyle.Flat
        self.talk.Click += self.voice.toggle
        box = add(Panel(), 88, 247, 184, 44)
        box.BackColor = color("#FFFFFF")
        box.Padding = Padding(px(10), px(10), px(10), 0)
        self.input = TextBox()
        self.input.AccessibleName = "Message BOBA"
        self.input.MaxLength = 3000
        self.input.BorderStyle = self.log.BorderStyle
        self.input.Dock = DockStyle.Top
        self.input.ForeColor = ink
        box.Controls.Add(self.input)
        self.button = add(Button(), 280, 247, 68, 44)
        self.button.Text = "Send"
        self.button.BackColor = accent
        self.button.ForeColor = color("#FFFFFF")
        self.button.FlatStyle = FlatStyle.Flat
        self.button.FlatAppearance.BorderSize = 0
        self.button.Click += self.send
        f.AcceptButton = self.button
        self.input.TextChanged += lambda *_: self.controls()

        def key(sender, e):
            if e.KeyCode == Keys.Escape:
                e.SuppressKeyPress = True
                self.hide()

        def closing(sender, e):
            if e.CloseReason == CloseReason.UserClosing:
                e.Cancel = True
                self.hide()

        f.KeyDown += key
        f.FormClosing += closing
        self.web.NavigationStarting += lambda *_: self.reset()
        self.retry = Timer()
        self.retry.Interval = 600
        self.retry.Tick += lambda *_: self.post("open")
        self.controls()

    def post(self, action, spoken=False):
        if self.web.CoreWebView2 is None:
            return
        self.web.CoreWebView2.PostWebMessageAsJson(
            json.dumps(
                {
                    "channel": "boba-quick",
                    "spoken": spoken,
                    "action": action,
                    "session": self.session,
                    "context": self.context,
                    "text": self.input.Text if action == "send" else "",
                }
            )
        )

    def controls(self):
        active = bool(self.voice.active)
        self.talk.Text = "Cancel" if active else "Talk"
        self.talk.Enabled = active or not (
            self.pending or self.blocked or self.input.Text
        )
        self.input.ReadOnly = self.pending or self.blocked or active
        self.screen.Enabled = not self.input.ReadOnly and len(self.input.Text) < 2950
        self.button.Enabled = not self.input.ReadOnly and bool(self.input.Text.strip())

    def open(self, *_):
        from System.Drawing import Point
        from System.Windows.Forms import Screen

        f, cat = self.form, self.cat
        if not f.Visible:
            area = Screen.FromControl(cat).WorkingArea
            x = (
                cat.Left - f.Width - 8
                if cat.Left - area.Left > f.Width + 8
                else cat.Right + 8
            )
            f.Location = Point(
                max(area.Left, min(x, area.Right - f.Width)),
                max(area.Top, min(cat.Bottom - f.Height, area.Bottom - f.Height)),
            )
            self.status.Text = "Connecting…"
            self.blocked = True
            self.controls()
            f.Show()
            self.retry.Start()
            self.post("open")
        f.Activate()
        self.input.Focus()

    def hide(self):
        self.voice.cancel()
        self.retry.Stop()
        self.form.Hide()
        self.log.Clear()
        self.history = None
        if not self.pending:
            self.post("close")

    def reset(self):
        self.voice.cancel()
        self.retry.Stop()
        self.session += 1
        self.version = -1
        self.form.Hide()
        self.context = self.history = None
        self.pending = False
        self.blocked = True
        self.input.Clear()
        self.log.Clear()
        self.controls()

    def inspect(self, *_):
        if not self.screen.Enabled:
            return
        question = self.input.Text.strip() or "What do you see?"
        self.input.Text = "Look at my screen. " + question
        self.send()

    def send(self, *_, spoken=False):
        if not self.button.Enabled:
            return
        self.pending = True
        self.controls()
        self.status.Text = "Thinking…"
        self.post("send", spoken)

    def sync(self, state):
        if state["session"] != self.session or state["version"] <= self.version:
            return
        self.retry.Stop()
        self.version = state["version"]
        if self.pending and state["result"]:
            self.pending = False
            if state["result"] == "sent":
                self.input.Clear()
            if not self.form.Visible:
                self.post("close")
        if self.context != state["context"] and not self.pending:
            self.input.Clear()
        if self.context != state["context"] or state["blocked"]:
            self.voice.cancel()
        self.context = state["context"]
        self.blocked = state["blocked"]
        self.controls()
        if not self.voice.active:
            self.status.Text = state["label"]
        if not self.form.Visible:
            return
        history = state["history"]
        if history != self.history:
            self.history = history
            self.log.Clear()
            for name, message in history:
                if name:
                    self.log.SelectionFont = self.status.Font
                    self.log.SelectionColor = (
                        self.button.BackColor
                        if name == "BOBA"
                        else self.status.ForeColor
                    )
                    self.log.AppendText(name + "  ")
                self.log.SelectionColor = self.log.ForeColor
                self.log.SelectionFont = self.form.Font
                self.log.AppendText(message + "\n\n")
            self.log.SelectionStart = self.log.TextLength
            self.log.ScrollToCaret()
        if not self.input.ReadOnly and self.form.ContainsFocus and not self.log.Focused:
            self.input.Focus()
