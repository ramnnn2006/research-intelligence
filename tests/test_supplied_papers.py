import secrets
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app
from app.api import routes, ratelimit, ttlcache


PAPER = {"id": "http://arxiv.org/abs/1706.03762", "title": "Attention Is All You Need", "year": "2017"}


@pytest.fixture
def client(monkeypatch):
    ratelimit.reset()
    ttlcache.clear()
    token = secrets.token_urlsafe(36)
    monkeypatch.setenv("API_AUTH_TOKEN", token)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    calls = {"arxiv": 0, "github": 0, "hf": 0}

    async def arxiv_search(*_a, **_k):
        calls["arxiv"] += 1
        return [PAPER]

    async def empty_search(*_a, **_k):
        return []

    async def hf_search(*_a, **_k):
        calls["hf"] += 1
        return {"models": [], "datasets": []}

    async def github_search(*_a, **_k):
        calls["github"] += 1
        return []

    async def fake_llm(coro):
        coro.close()
        return "a grounded answer"

    monkeypatch.setattr(routes.arxiv, "search", arxiv_search)
    monkeypatch.setattr(routes.scholar, "search", empty_search)
    monkeypatch.setattr(routes.github, "search", github_search)
    monkeypatch.setattr(routes.hf, "search_all", hf_search)
    monkeypatch.setattr(routes, "_llm", fake_llm)
    monkeypatch.setattr(routes, "save_report", lambda *a, **k: "r1")
    monkeypatch.setattr(routes, "add_papers", lambda *a, **k: None)
    monkeypatch.setattr(routes, "save_search", lambda *a, **k: "s1")
    monkeypatch.setattr(routes, "save_hf_artifacts", lambda *a, **k: None)
    monkeypatch.setattr(routes, "build_knowledge_graph", lambda *a, **k: {"nodes": [], "links": [], "edges": []})
    async def no_top_up(topic, papers, min_papers=6):
        return papers

    monkeypatch.setattr(routes.agent, "top_up_papers", no_top_up)
    return TestClient(app), {"Authorization": "Bearer " + token}, calls


@pytest.mark.parametrize("path", ["/api/review", "/api/survey", "/api/gaps", "/api/roadmap"])
def test_supplied_papers_skip_the_paper_search(client, path):
    c, headers, calls = client
    res = c.post(path, json={"topic": "attention", "papers": [PAPER]}, headers=headers)
    assert res.status_code == 200, res.text
    assert calls["arxiv"] == 0


@pytest.mark.parametrize("path", ["/api/review", "/api/survey", "/api/gaps", "/api/roadmap"])
def test_a_topic_without_papers_still_searches(client, path):
    c, headers, calls = client
    res = c.post(path, json={"topic": "attention"}, headers=headers)
    assert res.status_code == 200, res.text
    assert calls["arxiv"] == 1


def test_search_skips_sources_that_were_not_requested(client):
    c, headers, calls = client
    res = c.post("/api/search", json={"query": "attention", "sources": ["arxiv"]}, headers=headers)
    assert res.status_code == 200, res.text
    assert calls["arxiv"] == 1
    assert calls["github"] == 0
    assert calls["hf"] == 0


def test_a_repeated_search_does_not_call_the_connector_again(client):
    c, headers, calls = client
    body = {"query": "attention", "sources": ["arxiv"]}
    assert c.post("/api/search", json=body, headers=headers).status_code == 200
    assert c.post("/api/search", json=body, headers=headers).status_code == 200
    assert calls["arxiv"] == 1


def test_a_streamed_review_sends_deltas_then_the_full_text(client, monkeypatch):
    c, headers, _calls = client

    async def fake_stream(_topic, _papers):
        yield "Hello "
        yield "world"

    monkeypatch.setattr(routes.agent, "stream_literature_review", fake_stream)
    res = c.post("/api/review", json={"topic": "attention", "papers": [PAPER], "stream": True}, headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/event-stream")
    assert "event: delta" in res.text
    assert "Hello " in res.text
    assert '"review": "Hello world"' in res.text


def test_chat_uses_supplied_papers_instead_of_searching(client):
    c, headers, calls = client
    res = c.post("/api/chat", json={"question": "what is attention?", "papers": [PAPER]}, headers=headers)
    assert res.status_code == 200, res.text
    assert calls["arxiv"] == 0
    assert res.json()["sources"][0]["title"] == PAPER["title"]
