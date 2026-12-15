"""Ground common spoken times and bind follow-ups to a recent BOBA question."""

import re
import time
from datetime import datetime

from ..models import AgendaItem
from .agenda import action, parse_time

ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
NUMBERS = {word: i for i, word in enumerate(ONES)}
for base, word in enumerate(["twenty", "thirty", "forty", "fifty", "sixty"], 2):
    NUMBERS[word] = base * 10
    for i in range(1, 10):
        NUMBERS[word + " " + ONES[i]] = base * 10 + i
WORDS = re.compile(r"\b(?:" + "|".join(sorted(NUMBERS, key=len, reverse=True)) + r")\b")


def timing(prompt, suggested=""):
    text = (
        prompt.casefold()
        .replace("-", " ")
        .replace("a.m.", "am")
        .replace("p.m.", "pm")
        .strip()
        .rstrip(".!?")
    )
    text = WORDS.sub(lambda m: str(NUMBERS[m[0]]), text)
    text = re.sub(r"\bhalf (?:an? )?hour\b", "30 minutes", text)
    text = re.sub(r"\b(?:a|an) (minute|hour|day)\b", r"1 \1", text)
    duration = re.search(r"\b(\d{1,4}) (minutes?|mins?|hours?|hrs?|days?)\b", text)
    if duration:
        if len(re.findall(r"\d+ (?:minutes?|mins?|hours?|hrs?|days?)\b", text)) > 1:
            return ""
        return "in " + duration[0]
    text = text.replace("noon", "12 pm").replace("midnight", "12 am")
    clock = re.search(r"\b(\d{1,2})(?::(\d\d))?\s*(am|pm)\b", text)
    if clock:
        when = "at " + clock[0]
        return (
            "tomorrow " if "tomorrow" in text else "today " if "today" in text else ""
        ) + when
    if re.search(r"\b(?:at )?\d{1,2}:\d\d\b", text):
        stamp = re.search(r"\b\d{1,2}:\d\d\b", text)[0]
        return ("tomorrow " if "tomorrow" in text else "") + "at " + stamp
    if re.search(r"\b(?:at )?\d{1,2}\b", text) and re.search(
        r"\b(morning|afternoon|evening|tonight|o.clock)\b", text
    ):
        return suggested
    return ""


def ask_time(label):
    return (
        f"When should I remind you to {label}? Try “in 20 minutes” or “tomorrow at 3 pm”.",
        "BOBA agenda",
        {"label": label, "expires": time.time() + 300},
    )


def follow_up(db, uid, prompt, previous):
    if not previous or previous.role != "assistant":
        return None
    pending = (previous.annotations or {}).get("pending_tool")
    if not pending or pending["expires"] < time.time():
        return None
    answer = prompt.lower().strip().rstrip(".!?")
    if answer in ("no", "cancel", "never mind", "nevermind", "no thanks", "forget it"):
        return "Okay, nothing changed.", "BOBA agenda"
    if "remove" in pending:
        if answer not in (
            "yes",
            "yes please",
            "confirm",
            "go ahead",
            "do it",
            "that's right",
        ):
            return None
        item = (
            db.query(AgendaItem)
            .filter_by(
                id=pending["remove"],
                owner=uid,
                label=pending["label"],
                due=pending["due"],
            )
            .first()
        )
        if not item:
            return "That item changed. Nothing was removed.", "BOBA agenda"
        return action(db, uid, f"done #{item.id}"), "BOBA agenda"
    if not re.match(
        r"^(?:please |make it |in |at |tomorrow |today |after |half |noon|midnight|\d|"
        + "|".join(NUMBERS)
        + r"\b)",
        answer,
    ):
        return None
    when = timing(answer)
    if not when or not parse_time(when, datetime.now()):
        return None
    return action(
        db, uid, "remind me " + when + " to " + pending["label"]
    ), "BOBA agenda"


def finish_item(db, uid, prompt):
    text = prompt.casefold()
    if not re.search(
        r"\b(mark|tick off|check off|cross off|remove|cancel|complete|delete|clear)\b",
        text,
    ):
        return None
    if not re.search(
        r"\b(task|reminder|to.do|as done|as complete|off my list)\b", text
    ):
        return None
    items = db.query(AgendaItem).filter_by(owner=uid)
    if "reminder" in text:
        items = items.filter(AgendaItem.due.is_not(None))
    elif "task" in text:
        items = items.filter(AgendaItem.due.is_(None))
    number = re.search(r"(?:#|task |reminder )(\d{1,9})\b", text)
    words = set(re.findall(r"\w{3,}", text)) - {
        "the",
        "for",
        "you",
        "could",
        "would",
        "can",
        "and",
        "from",
        "that",
        "item",
        "task",
        "reminder",
        "mark",
        "done",
        "complete",
        "cancel",
        "remove",
        "please",
        "with",
        "this",
        "delete",
        "your",
        "list",
    }
    matches = [
        item
        for item in items
        if (
            item.id == int(number[1])
            if number
            else words.intersection(re.findall(r"\w+", item.label.casefold()))
        )
    ]
    if len(matches) != 1:
        return (
            "Which item? Ask for your list, then use its number, like “remove task #3”.",
            "BOBA agenda",
        )
    item = matches[0]
    return (
        f"Remove #{item.id} “{item.label}” from your agenda? Say yes or no.",
        "BOBA agenda",
        {
            "remove": item.id,
            "label": item.label,
            "due": item.due,
            "expires": time.time() + 300,
        },
    )
