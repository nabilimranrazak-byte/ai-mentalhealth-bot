"""Local actions are recognized from the authenticated user turn."""

import re
from datetime import datetime, timedelta

from ..models import AgendaItem

HELP = """With local AI, ask in your own words. Try “What’s on my plate?” or “What does this error on my screen mean?” Drag to select the area to read. Esc cancels.
Shortcuts:
• Add task: finish my portfolio
• Remind me in 20 minutes to stretch
• Remind me tomorrow at 3pm to submit my report
• Show reminders / Show tasks / Brief me
• Done #1 / Cancel reminder #2
• Open Calculator / Open Notepad
Tasks and reminders stay on this profile until completed or cancelled."""


def parse_time(value, now):
    match = re.fullmatch(
        r"in (\d{1,4}) (minutes?|mins?|hours?|hrs?|days?)", value, re.IGNORECASE
    )
    if match:
        count = int(match[1])
        minutes = count * {"m": 1, "h": 60, "d": 1440}[match[2][0].lower()]
        if 0 < minutes <= 525600:
            return now + timedelta(minutes=minutes)
        return None
    match = re.fullmatch(
        r"(?:(today|tomorrow) )?at (\d{1,2})(?::(\d\d))?\s*(am|pm)?", value.lower()
    )
    if not match:
        return None
    day, hour, minute, ampm = match.groups()
    h, m = int(hour), int(minute or 0)
    if m > 59 or h > 23 or (ampm and not 1 <= h <= 12):
        return None
    if ampm:
        h = h % 12 + (12 if ampm == "pm" else 0)
    target = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if day == "tomorrow" or (not day and target <= now):
        target += timedelta(days=1)
    return target if target > now else None


def describe(item):
    when = (
        datetime.fromtimestamp(item.due).strftime("%a %d %b, %I:%M %p")
        if item.due
        else ""
    )
    return f"#{item.id}  {item.label}" + (f" — {when}" if when else "")


def action(db, uid, prompt, excluded=False):
    text = (
        re.sub(r"^(?:hey )?boba[, ]+|^please ", "", prompt, flags=re.IGNORECASE)
        .strip()
        .rstrip(".?!")
    )
    command = text.casefold()
    if command in ("boba help", "help", "what can you do", "show commands", "/help"):
        return HELP
    if not re.match(
        r"^(?:add (?:a )?task\b|remind me\b|show (?:my )?(?:tasks|reminders)$|brief me$|daily briefing$|done #?\d+$|cancel reminder #?\d+$)",
        command,
    ):
        return None
    if excluded:
        return "Open a non-excluded chat to use your agenda."
    items = db.query(AgendaItem).filter_by(owner=uid)
    now = datetime.now()
    if command.startswith("show ") or command in ("brief me", "daily briefing"):
        if command.endswith("tasks"):
            items = items.filter(AgendaItem.due.is_(None))
        if command.endswith("reminders"):
            items = items.filter(AgendaItem.due.is_not(None))
        rows = items.order_by(AgendaItem.due.asc().nullslast(), AgendaItem.id).all()
        if not rows:
            return "Nothing on that list yet."
        return (
            now.strftime("%A, %d %B") + "\n" + "\n".join(describe(row) for row in rows)
        )
    if command.startswith(("done ", "cancel ")):
        number = command.split()[-1].strip("#")
        item = items.filter_by(id=int(number)).first() if len(number) <= 10 else None
        if not item or (command.startswith("cancel") and not item.due):
            return "I couldn't find that item. Try 'brief me'."
        db.delete(item)
        return "Removed from your agenda: " + item.label
    due = None
    if command.startswith("remind me"):
        rest = text[9:].strip()
        if rest.lower().startswith("to "):
            match = re.fullmatch(
                r"to (.+?) (in \d+ \w+|(?:(?:tomorrow|today) )?at \d{1,2}(?::\d\d)?\s*(?:am|pm)?)",
                rest,
                re.IGNORECASE,
            )
            label, when = match.groups() if match else ("", "")
        else:
            when, _, label = (
                re.split(r"( to )", rest, maxsplit=1, flags=re.IGNORECASE)
                if " to " in rest.lower()
                else ("", "", "")
            )
        due = parse_time(when, now)
        if not due:
            return "No reminder saved. Try 'remind me tomorrow at 3pm to submit my report'."
    else:
        label = re.sub(r"^add (?:a )?task\s*:?\s*", "", text, flags=re.IGNORECASE)
    if not 1 <= len(label.strip()) <= 500:
        return "Use a description between 1 and 500 characters."
    item = AgendaItem(
        owner=uid, label=label.strip(), due=int(due.timestamp()) if due else None
    )
    db.add(item)
    db.flush()
    return ("Reminder set" if due else "Task added") + " · " + describe(item)
