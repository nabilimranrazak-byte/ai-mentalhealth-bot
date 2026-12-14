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
def pair():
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
