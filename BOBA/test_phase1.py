import os
import tempfile
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["DATABASE_URL"] = "sqlite:///" + (Path(temp.name) / "test.db").as_posix()
from app.main import app
from app.services import local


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
