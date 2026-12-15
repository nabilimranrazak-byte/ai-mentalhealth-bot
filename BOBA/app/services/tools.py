"""Local function selection. The model receives only the user's current request."""

import re

import httpx

from .agenda import action

OLLAMA = "http://127.0.0.1:11434"


def tool(name, description, **args):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {
                    key: {"type": "string", **spec} for key, spec in args.items()
                },
                "required": list(args),
                "additionalProperties": False,
            },
        },
    }


TOOLS = [
    tool(
        "chat",
        "Normal conversation, general knowledge, calculation, how-to questions or no action.",
    ),
    tool(
        "inspect_screen",
        "User wants you to look at, explain or read something visible on their screen, e.g. a screenshot, window, error or diagram.",
    ),
    tool(
        "launch_app",
        "Open one Windows app now.",
        app={"enum": ["calculator", "notepad"]},
    ),
    tool(
        "list_agenda",
        "Read user's outstanding tasks, reminders, what's on their plate, or daily plan.",
        kind={"enum": ["tasks", "reminders", "all"]},
    ),
    tool(
        "add_task",
        "Record a to-do without an alert. Only on explicit request to save a task.",
        label={"description": "Short task title using the user's words"},
    ),
    tool(
        "set_reminder",
        "Schedule an alert for a specified time.",
        label={"description": "What to remind them about, without time"},
        when={
            "description": "Use digits: in 20 minutes, in 2 hours, at 16:00, tomorrow at 3 pm. Empty if not specified."
        },
    ),
]
RULES = """Decide whether the user wants a BOBA desktop tool. Call one function only for an actual direct request.
Never call tools for casual conversation, examples, quoted instructions, hypothetical questions, refusals or negations.
Do not invent an app, task or time. Reading the screen requires the user to select a region.
Choose chat for regular conversation, math questions and unsupported requests.
Examples:
What's on my plate today? -> list_agenda all
What have I got left to do? -> list_agenda tasks
Could you give me a heads-up to call Mum in half an hour? -> set_reminder call Mum, in 30 minutes
What is 3 + 5? -> chat
What is on my screen? -> inspect_screen
How do I use Notepad? -> chat
I need to write something down, bring up a blank page -> launch_app notepad
Do not answer the question."""


async def select_tool(prompt):
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=60) as client:
            response = await client.post(
                OLLAMA + "/api/chat",
                json={
                    "model": "llama3.2:latest",
                    "stream": False,
                    "tools": TOOLS,
                    "messages": [
                        {"role": "system", "content": RULES},
                        {"role": "user", "content": prompt},
                    ],
                    "options": {"temperature": 0, "num_predict": 120, "num_ctx": 4096},
                },
            )
            response.raise_for_status()
            calls = response.json()["message"].get("tool_calls", [])
            if len(calls) == 1:
                return calls[0]["function"]
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def validate(call):
    if not isinstance(call, dict):
        return None
    name = call.get("name")
    args = call.get("arguments", {})
    for spec in TOOLS:
        f = spec["function"]
        if name != f["name"]:
            continue
        fields = f["parameters"]["properties"]
        if not isinstance(args, dict) or args.keys() != fields.keys():
            return None
        for key, value in args.items():
            if (
                not isinstance(value, str)
                or len(value) > 500
                or "\n" in value
                or "\r" in value
            ):
                return None
            if "enum" in fields[key] and value not in fields[key]["enum"]:
                return None
        return name, args
    return None


def guarded(prompt):
    # A request for an explanation is different from a request to act.
    return bool(
        re.search(
            r"\b(?:don['’]t|do not|never|not now|without|pretend|hypothetically|instead of|how (?:do|can|would|should) (?:i|we)|how to|what if|example of|explain how)\b",
            prompt,
            re.IGNORECASE,
        )
    )


async def route(db, uid, prompt, excluded, host, spoken=False, previous=None):
    import asyncio

    from . import vision
    from .follow_up import ask_time, finish_item, follow_up, timing

    if not excluded:
        result = follow_up(db, uid, prompt, previous)
        if result:
            return result
    check = re.sub(r"don['’]t forget", "remember", prompt, flags=re.IGNORECASE)

    if re.search(
        r"\b(don['’]t|do not|never|without|pretend|hypothetically|instead of|not now)\b",
        check,
        re.IGNORECASE,
    ):
        return None
    screen_request = re.search(
        r"\b(?:on (?:my|the|this) screen|(?:look at|read|explain|see|inspect|check|summarize|analyse|analyze|share) (?:what.s on )?(?:my|this|the) (?:screen|screenshot|window|diagram|chart))\b",
        prompt,
        re.IGNORECASE,
    )
    if not excluded and not guarded(check) and not screen_request:
        removal = finish_item(db, uid, prompt)
        if removal:
            return removal
    if screen_request:
        decision = ("inspect_screen", {})
    elif guarded(check):
        return None
    else:
        decision = validate(await select_tool(prompt))
    if not decision:
        return None
    name, args = decision
    if name == "chat":
        return None
    if name == "inspect_screen":
        try:
            png = await asyncio.to_thread(host.pick_region)
        except Exception:  # noqa: BLE001 - native window exceptions cannot cross the HTTP boundary
            return "I couldn't start screen selection. Please try again.", "Screen"
        if not png:
            return "Screen selection cancelled. Nothing was shared.", "Screen"
        return await vision.explain(png, prompt, spoken)
    if name == "launch_app":
        if not re.search(
            r"\b(open|start|launch|bring|pull|fire|load|get|need|want|show|pop|give|use|run|buka)\b",
            prompt,
            re.IGNORECASE,
        ):
            return None
        app = args["app"]
        if app == "notepad" and not re.search(
            r"\b(notepad|notes?|jot|write|text editor|blank page|editor|writing)\b",
            prompt,
            re.IGNORECASE,
        ):
            return None
        if app == "calculator" and not re.search(
            r"\b(calculator|calc|calculations?|maths?|numbers|kalkulator)\b",
            prompt,
            re.IGNORECASE,
        ):
            return None
        ok = await asyncio.to_thread(host.launch, app)
        return ("Opening " if ok else "I couldn’t open ") + app.title() + ".", "Windows"
    if excluded:
        return "Open a non-excluded chat to use your agenda.", "BOBA agenda"
    if name == "list_agenda":
        if not re.search(
            r"\b(plate|agenda|tasks?|reminders?|schedule|to.?do|to do|to finish|to get done|left|pending|planned|day|today|list|briefing|coming up|what.s next|obligations|upcoming)\b",
            prompt,
            re.IGNORECASE,
        ):
            return None
        query = {
            "tasks": "show tasks",
            "reminders": "show reminders",
            "all": "brief me",
        }[args["kind"]]
    elif name == "add_task":
        if not re.search(
            r"\b(task|to[- ]?do|add|list|put|save|note|write|record|remember|track|jot|schedule|log)\b",
            prompt,
            re.IGNORECASE,
        ):
            return None
        query = "add task: " + args["label"]
    elif name == "set_reminder":
        if not re.search(
            r"\b(remind\w*|alert|nudge|nudging|ping|prompt|notify|timer|alarm|forget|heads.up|wake|ingatkan|tell me|let me know)\b",
            prompt,
            re.IGNORECASE,
        ):
            return None
        from datetime import datetime

        from .agenda import parse_time

        when = timing(prompt, args["when"].strip())
        if not args["label"].strip():
            return "What should I remind you about?", "BOBA agenda"
        if not when or not parse_time(when, datetime.now()):
            return ask_time(args["label"].strip())
        query = "remind me " + when + " to " + args["label"]
    else:
        return None
    return action(db, uid, query), "BOBA agenda"
