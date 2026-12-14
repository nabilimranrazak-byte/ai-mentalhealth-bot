"""Local-only inference. Never forward a user's message to a cloud fallback."""

import httpx
from fastapi import HTTPException
from ..settings import settings

MODES = {
    "Companion": "Be a curious, playful companion. Match the user's energy.",
    "Study": "Tutor step by step. Use a small example and check understanding.",
    "Work": "Organise priorities. Offer one concrete next step and concise reasoning.",
    "Listen": "Listen patiently. Reflect what you heard. Ask before offering advice.",
}
DEMO = {
    "Companion": "Let’s start small. What’s one thing you’d like to make time for today?",
    "Study": "Try explaining the topic in one sentence. Which part feels hardest to put into words?",
    "Work": "Choose one task you can start in ten minutes. What would the first step look like?",
    "Listen": "I’m here to listen. What part of that would you like to talk about?",
}
SYSTEM = """You are BOBA, a warm, thoughtful AI companion for students and workers.
Use natural, short replies in the user's language. Be honest about limitations.
You cannot access devices, send reminders, or take actions. Avoid diagnoses,
medical advice and claims to be human. Encourage real support in urgent situations."""


async def available():
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=3) as client:
            r = await client.get(settings.ollama_base_url + "/api/tags")
            r.raise_for_status()
            names = [
                m["name"]
                for m in r.json()["models"]
                if m.get("name", "").endswith(":latest")
                and m["name"].split(":")[0] in ("llama3.2", "llama3", "mistral")
            ]
            return sorted(names, key=lambda n: n != settings.default_model_name)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return []


async def respond(model, mode, prompt, history):
    if model == "demo":
        return DEMO[mode]
    if model not in await available():
        raise HTTPException(
            503, "Start Ollama or choose Scripted demo, then try again."
        )
    messages = [dict(role="system", content=SYSTEM + " " + MODES[mode])]
    for m in history:
        messages.append(dict(role=m.role, content=m.content[:600]))
    messages.append(dict(role="user", content=prompt))
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=180) as client:
            r = await client.post(
                settings.ollama_base_url + "/api/chat",
                json=dict(
                    model=model,
                    messages=messages,
                    stream=False,
                    options={"num_ctx": 4096, "num_predict": 320},
                ),
            )
            r.raise_for_status()
            reply = r.json()["message"]["content"].strip()
            if not reply:
                raise ValueError()
            return reply
    except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError):
        raise HTTPException(503, "No reply from Ollama. Retry or switch models.")
