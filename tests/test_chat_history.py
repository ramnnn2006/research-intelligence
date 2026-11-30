import secrets
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app
from app.api import routes, ratelimit


@pytest.fixture
def client(monkeypatch):
    ratelimit.reset()
    token = secrets.token_urlsafe(36)
    monkeypatch.setenv("API_AUTH_TOKEN", token)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    store = []

    def save(session, role, content, sources=None):
        store.append({"id": str(len(store)), "session_id": session, "role": role, "content": content, "sources": sources or []})
        return "x"

    monkeypatch.setattr(routes.mongo_client, "save_chat_message", save)
    monkeypatch.setattr(routes.mongo_client, "get_chat_messages", lambda s, limit=100: [m for m in store if m["session_id"] == s][:limit])
    monkeypatch.setattr(routes.mongo_client, "clear_chat_messages", lambda s: [store.clear(), 2][1])
    monkeypatch.setattr(routes.mongo_client, "is_available", lambda: True)

    async def fake_search(*a, **k):
        return [{"id": "p1", "title": "Paper", "source": "arxiv"}]

    async def fake_llm(coro):
        return "an answer"

    monkeypatch.setattr(routes.arxiv, "search", fake_search)
    monkeypatch.setattr(routes.scholar, "search", fake_search)
    monkeypatch.setattr(routes, "add_papers", lambda papers: None)
    monkeypatch.setattr(routes, "_llm", fake_llm)
    monkeypatch.setattr(routes.agent, "answer_question", lambda q, p: None)
    return TestClient(app), {"Authorization": "Bearer " + token}


def test_chat_is_saved_and_returned_in_order(client):
    c, h = client
    assert c.post("/api/chat", json={"question": "what is rag?"}, headers=h).status_code == 200
    r = c.get("/api/chat/history", headers=h).json()
    assert [m["role"] for m in r["messages"]] == ["user", "bot"]
    assert r["messages"][0]["content"] == "what is rag?" and r["messages"][1]["content"] == "an answer"
    assert r["saved"] is True


def test_history_can_be_cleared(client):
    c, h = client
    c.post("/api/chat", json={"question": "q"}, headers=h)
    assert c.delete("/api/chat/history", headers=h).json() == {"deleted": 2}
    assert c.get("/api/chat/history", headers=h).json()["messages"] == []


def test_history_requires_auth(client):
    c, _ = client
    assert c.get("/api/chat/history").status_code == 401
    assert c.delete("/api/chat/history").status_code == 401
