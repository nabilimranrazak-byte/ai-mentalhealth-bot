import os
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(temp.name) / "test.db").as_posix()
from app.main import app
from app.services import local, semantic


@pytest.fixture
def pair(monkeypatch):
    # Exercise many independent chat requests in one test process.
    monkeypatch.setattr("app.main.RATE_MAX_REQS", 100)
    with TestClient(app) as a, TestClient(app) as b:
        from uuid import uuid4

        for c in [a, b]:
            data = dict(email=uuid4().hex + "@example.com", password="test-only")
            assert c.post("/auth/register", json=data).status_code == 200
        yield a, b


def test_auth():
    with TestClient(app) as c:
        data = dict(email="login@example.com", password="test-only")
        assert c.get("/chat/history").status_code == 401
        assert c.post("/auth/register", json=data).status_code == 200
        assert c.post("/auth/register", json=data).status_code == 409
        old = c.cookies.get("boba_session")
        c.post("/auth/logout")
        assert (
            c.get("/auth/me", headers={"cookie": "boba_session=" + old}).status_code
            == 401
        )
        assert c.post("/auth/login", json=data).json()["email"] == data["email"]


def test_history(pair):
    a, b = pair
    result = a.post("/chat/text", json=dict(message="SQL", mode="Study")).json()
    path = "/chat/history/" + str(result["conversation_id"])
    assert result["source"] == "demo" and len(a.get(path).json()) == 2
    assert b.get(path).status_code == b.delete(path).status_code == 404
    assert (
        b.post(
            "/chat/text",
            json=dict(message="Hi", conversation_id=result["conversation_id"]),
        ).status_code
        == 404
    )
    assert a.delete(path).status_code == 200
    assert a.get("/chat/history").json() == []


def test_mood(pair):
    a, b = pair
    for i in range(3):
        assert a.get("/mood/summary").json()["total"] == i
        assert a.post("/mood/log", json={"mood": "happy"}).status_code == 200
    assert b.get("/mood/recent").json() == []
    assert a.post("/mood/log", json={"mood": "missing"}).status_code == 422


def test_offline(pair, monkeypatch):
    async def offline():
        return []

    monkeypatch.setattr(local, "available", offline)
    a, _ = pair
    assert (
        a.post(
            "/chat/text", json={"message": "Hi", "model": "llama3.2:latest"}
        ).status_code
        == 503
    )
    assert a.get("/chat/history").json() == []
    assert a.post("/chat/text", json={"message": " "}).status_code == 422


def test_cross_chat(pair, monkeypatch):
    a, b = pair

    async def unavailable(*args):
        raise TimeoutError()

    monkeypatch.setattr(semantic, "embed", unavailable)

    def ask(client, msg):
        res = client.post("/chat/text", json={"message": msg, "model": "fake"})
        assert res.status_code == 200
        return res.json()

    seen = []

    async def model(model, mode, prompt, history, prefs, hits):
        seen.append(local.build_messages(mode, prompt, history, prefs, hits))
        return "Assistant only: penguin"

    monkeypatch.setattr(local, "respond", model)
    cid = ask(a, "My cat is named Saffron.")["conversation_id"]
    assert ask(a, "What's my cat's name?")["references"] == []
    prefs = dict(recall=True, nickname="Sam", tone="Direct", notes="I study UX.")
    assert a.put("/chat/preferences", json=prefs).json() == prefs
    assert b.get("/chat/preferences").json()["notes"] == ""
    b.put("/chat/preferences", json={"recall": True})
    assert ask(b, "What is my cat's name?")["references"] == []
    assert ask(a, "What is my cat's name?")["references"] == [cid]
    assert all(s in str(seen[-1]) for s in ("Saffron", "Sam", "UX", "Get to the point"))
    assert ask(a, "Siapa nama kucing saya?")["references"] == [cid]
    assert ask(a, "Do I own a penguin?")["references"] == []
    assert ask(a, "What is my name?")["references"] == []
    path = f"/chat/history/{cid}"
    assert b.put(path + "/privacy", json={"excluded": True}).status_code == 404
    a.put(path + "/privacy", json={"excluded": True})
    assert ask(a, "What is my cat's name?")["references"] == []
    a.put(path + "/privacy", json={"excluded": False})
    assert a.delete(path).status_code == 200
    assert ask(a, "What is my cat's name?")["references"] == []
    a.put("/chat/preferences", json={**prefs, "recall": False})
    ask(a, "Hello")
    assert "UX" not in str(seen[-1])


def test_resume(pair, monkeypatch):
    a, _ = pair

    async def model(*args):
        return "done"

    monkeypatch.setattr(local, "respond", model)
    a.put("/chat/preferences", json={"recall": True})
    first = a.post("/chat/text", json={"message": "I am studying SQL."}).json()
    data = {"message": "Where did we leave off?", "model": "fake"}
    assert a.post("/chat/text", json=data).json()["references"] == [
        first["conversation_id"]
    ]
    data["conversation_id"] = first["conversation_id"]
    assert a.post("/chat/text", json=data).json()["references"] == []


def test_semantic_memory(pair, monkeypatch):
    a, b = pair
    calls = []

    async def embed(client, texts):
        calls.append(texts)
        return [
            (1.0, 0.0)
            if any(word in t for word in ["bicycle", "campus"])
            else (0.0, 1.0)
            for t in texts
        ]

    async def model(*args):
        return "ok"

    monkeypatch.setattr(local, "respond", model)
    monkeypatch.setattr(semantic, "embed", embed)

    def ask(c, msg):
        return c.post("/chat/text", json={"message": msg, "model": "fake"}).json()

    old = "I commute to university by bicycle every day."
    question = "How do I travel to campus?"
    cid = ask(a, old)["conversation_id"]
    ask(a, "My password is bicycle.")
    ask(a, "I enjoy pottery.")
    assert not ask(a, question)["references"] and not calls
    for c in pair:
        c.put("/chat/preferences", json={"recall": True})
    assert not ask(b, question)["references"] and not calls
    r = ask(a, question)
    assert r["references"] == [cid] and r["semantic_match"]
    assert a.get("/chat/history/" + str(r["conversation_id"])).json()[-1][
        "semantic_match"
    ]
    assert not any("password" in s for group in calls for s in group)
    assert ask(a, question)["semantic_match"]
    assert sum(group.count(old) for group in calls) == 1
    a.put(f"/chat/history/{cid}/privacy", json={"excluded": True})
    assert not ask(a, question)["references"]
    assert sum(group.count(old) for group in calls) == 1
    a.put("/chat/preferences", json={"recall": False})
    assert not semantic._cache


def test_bad_embeddings():
    for vector in [[], [0] * 384, [float("nan")] * 384]:
        with pytest.raises(ValueError):
            semantic.normalize(vector)
    assert semantic.normalize([3, 4] + [0] * 382)[:2] == (0.6, 0.8)


def test_speech_requires_session():
    with TestClient(app) as client:
        for path in ("ready", "transcribe", "speak"):
            assert client.post("/voice/" + path, json={"text": "Hi"}).status_code == 401


def test_audio_bounds(pair, monkeypatch):
    from app.routers import speech

    a, _ = pair
    headers = {"Content-Type": "application/octet-stream"}
    path = "/voice/transcribe"
    assert a.post(path, json={}).status_code == 415
    assert a.post(path, headers=headers, content=bytes(3201)).status_code == 422
    assert (
        a.post(path, headers=headers, content=bytes(speech.MAX_BYTES + 2)).status_code
        == 413
    )
    monkeypatch.setattr(speech, "recognize", lambda raw: "hello")
    assert a.post(path, headers=headers, content=bytes(6400)).json() == {
        "text": "hello"
    }
    assert a.get("/chat/history").json() == []


def test_voice_follows_chat(pair, monkeypatch):
    a, b = pair

    async def model(*args, spoken=False):
        assert spoken
        return "Hello!"

    monkeypatch.setattr(local, "respond", model)
    data = {"spoken": True, "message": "Hi", "model": "fake"}
    cid = a.post("/chat/text", json=data).json()["conversation_id"]
    data.update(conversation_id=cid, message="Next")
    assert a.post("/chat/text", json=data).json()["reply"] == "Hello!"
    assert len(a.get(f"/chat/history/{cid}").json()) == 4
    assert b.post("/chat/text", json=data).status_code == 404


def test_voice_selection(pair, monkeypatch):
    from app.routers import speech

    a, _ = pair
    calls = []

    def fake(text, voice, speed):
        calls.append((text, voice, speed))
        return b"RIFF"

    monkeypatch.setattr(speech, "synthesize", fake)
    for data in (
        {"text": "Hi"},
        {"text": "Hi", "voice": "af_bella", "speed": 0.95},
        {"text": "Hi", "voice": "amy"},
    ):
        assert a.post("/voice/speak", json=data).status_code == 200
    assert calls == [("Hi", "af_heart", 1), ("Hi", "af_bella", 0.95), ("Hi", "amy", 1)]
    assert (
        a.post("/voice/speak", json={"text": "Hi", "voice": "unknown"}).status_code
        == 422
    )
    assert a.post("/voice/speak", json={"text": "Hi", "speed": 2}).status_code == 422


def test_adaptive_style_and_pet_privacy(pair, monkeypatch):
    a, b = pair

    async def respond(model, mode, prompt, history, prefs, hits):
        return local.build_messages(mode, prompt, history, prefs, hits)[0]["content"]

    async def no_hits(*args):
        return []

    monkeypatch.setattr(local, "respond", respond)
    monkeypatch.setattr("app.routers.chatbot.retrieve", no_hits)
    for c in (a, b):
        assert (
            c.put(
                "/chat/preferences", json={"tone": "Adaptive", "recall": True}
            ).status_code
            == 200
        )

    def ask(text, client=a, cid=None):
        return client.post(
            "/chat/text",
            json={"model": "test", "message": text, "conversation_id": cid},
        ).json()

    first = ask("Please keep it short.")
    assert first["active_style"] == "Balanced"
    assert ask("Just the answer please")["active_style"] == "Balanced"
    assert "Get to the point" in ask("Thanks!")["reply"]
    assert ask("Hello", b)["active_style"] == "Balanced"
    path = "/chat/history/" + str(first["conversation_id"])
    a.put(path + "/privacy", json={"excluded": True})
    assert ask("Hi")["active_style"] == "Balanced"
    assert ask("I passed!", cid=first["conversation_id"])["pet_reaction"] is None
    a.put(path + "/privacy", json={"excluded": False})
    assert ask("Hello")["active_style"] == "Direct"
    a.delete(path)
    assert ask("Hello")["active_style"] == "Balanced"
    assert ask("I want to die")["pet_reaction"] is None
    assert ask("I am stressed")["pet_reaction"] == "gentle"
    assert ask("I passed!")["pet_reaction"] == "celebrate"
    assert ask("Terima kasih")["pet_reaction"] == "warm"
    assert ask("Why?")["pet_reaction"] == "curious"
    ask("Please explain with examples")
    ask("Can you give an example?")
    assert ask("Hello")["active_style"] == "Teacher"
    a.put("/chat/preferences", json={"tone": "Adaptive", "recall": False})
    assert ask("Hello")["active_style"] == "Balanced"


def test_desktop_remember_and_agenda(pair, monkeypatch):
    a, b = pair
    monkeypatch.setattr(app.state, "desktop", True, raising=False)
    # A previously authenticated 24-hour session upgrades on desktop launch.
    response = a.get("/auth/me")
    assert "Max-Age=7776000" in response.headers["set-cookie"]
    assert "set-cookie" not in a.get("/auth/me").headers

    def ask(text, client=a):
        return client.post("/chat/text", json={"message": text}).json()["reply"]

    task = ask("Add task: finish portfolio")
    reminder = ask("Remind me to stretch tomorrow at 3 PM")
    assert "03:00 PM" in reminder
    assert "No reminder saved" in ask("Remind me at 28:90 to test")
    assert "finish portfolio" in ask("brief me")
    assert "finish portfolio" not in ask("brief me", b)
    assert "stretch" in ask("show my reminders")
    assert a.get("/chat/due").json() == []
    rid = reminder.split("#")[1].split()[0]
    assert "couldn't find" in ask("cancel reminder #" + rid, b)
    assert "Removed" in ask("cancel reminder #" + rid)
    assert "Removed" in ask("done #" + task.split("#")[1].split()[0])
    assert "Nothing" in ask("brief me")
    a.post("/auth/logout")
    assert a.get("/auth/me").status_code == 401
    assert a.get("/chat/due").status_code == 401


def test_desktop_time_parser():
    from app.services.agenda import parse_time
    from datetime import datetime, timedelta

    now = datetime(2026, 12, 31, 23, 30)
    assert parse_time("in 45 minutes", now) == now + timedelta(minutes=45)
    assert parse_time("tomorrow at 12am", now) == datetime(2027, 1, 1)
    assert parse_time("today at 9 pm", now) is None
    assert parse_time("at 12 PM", now) == datetime(2027, 1, 1, 12)
    assert parse_time("in 0 minutes", now) is None


def test_ai_tools(pair, monkeypatch):
    from types import SimpleNamespace
    from app.services import tools
    from app.services.follow_up import timing

    assert timing("in fifteen minutes") == "in 15 minutes"
    assert timing("half an hour") == "in 30 minutes"
    assert timing("in twenty-five minutes") == "in 25 minutes"
    assert timing("tomorrow at 3 PM") == "tomorrow at 3 pm"
    assert timing("tomorrow") == "" and timing("after lunch") == ""
    assert (
        tools.validate({"name": "shell", "arguments": {"command": "echo test"}}) is None
    )
    assert tools.validate({"name": "launch_app", "arguments": {"app": "other"}}) is None
    assert (
        tools.validate({"name": "inspect_screen", "arguments": {"region": "all"}})
        is None
    )
    a, b = pair
    called = []
    host = SimpleNamespace(
        token="allowed",
        launch=lambda name: called.append(name) or True,
        pick_region=lambda: None,
    )
    monkeypatch.setattr(app.state, "native", host, raising=False)
    monkeypatch.setattr(app.state, "desktop", True, raising=False)
    plan = {}

    async def select(_):
        return plan

    async def answer(*args, **kwargs):
        return "normal chat"

    monkeypatch.setattr(tools, "select_tool", select)
    monkeypatch.setattr(local, "respond", answer)
    cid = None

    def ask(text, token="allowed", spoken=True):
        nonlocal cid
        response = a.post(
            "/chat/text",
            json={
                "message": text,
                "conversation_id": cid,
                "model": "llama3.2:latest",
                "spoken": spoken,
                "desktop_token": token,
            },
        )
        assert response.status_code == 200, response.text
        cid = response.json()["conversation_id"]
        return response.json()["reply"]

    plan.update(name="launch_app", arguments={"app": "calculator"})
    for q in [
        "Don't open calculator",
        "How do I use Calculator?",
        "How much is 2 + 2?",
        "Please start Spotify",
    ]:
        assert ask(q) == "normal chat"
    assert ask("Bring up Calculator", "") == "normal chat"
    assert called == []
    assert ask("Pull up the calculator please") == "Opening Calculator."
    assert called == ["calculator"]
    plan.update(
        name="set_reminder", arguments={"label": "call Mum", "when": "in 30 minutes"}
    )
    assert "When" in ask("Can you remind me to call Mum?")
    assert "Reminder set" in ask("In twenty minutes.")
    assert "call Mum" in ask("Could you cancel the Mum reminder?")
    assert "nothing changed" in ask("No")
    assert "call Mum" in ask("Please remove the Mum reminder")
    assert "Removed" in ask("Yes please")
    assert "cancelled" in ask("What's on my screen?")
    plan.update(name="add_task", arguments={"label": "buy milk"})
    assert "Task added" in ask("Put milk on my list")
    assert "milk" in ask("mark my milk task as done")
    assert "Removed" in ask("yes")
    a.put(f"/chat/history/{cid}/privacy", json={"excluded": True})
    assert "non-excluded" in ask("Put milk on my list")
    assert (
        "Nothing" in b.post("/chat/text", json={"message": "Brief me"}).json()["reply"]
    )
