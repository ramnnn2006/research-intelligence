import secrets
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.main import app
from app.api import ratelimit


@pytest.fixture(autouse=True)
def clean():
    ratelimit.reset()
    yield
    ratelimit.reset()


def test_window_blocks_then_recovers():
    for i in range(3):
        assert ratelimit.check("a", "/api/rag/count", now=100.0 + i) is None
    # default general limit is high, so use the expensive bucket for a small cap
    ratelimit.reset()
    import os
    os.environ["RATE_LIMIT_EXPENSIVE_PER_MIN"] = "2"
    try:
        assert ratelimit.check("a", "/api/chat", now=0) is None
        assert ratelimit.check("a", "/api/chat", now=1) is None
        wait = ratelimit.check("a", "/api/chat", now=2)
        assert wait == 58
        assert ratelimit.check("b", "/api/chat", now=2) is None, "other clients are unaffected"
        assert ratelimit.check("a", "/api/rag/count", now=2) is None, "buckets are separate"
        assert ratelimit.check("a", "/api/chat", now=61) is None, "window slides"
    finally:
        del os.environ["RATE_LIMIT_EXPENSIVE_PER_MIN"]


def test_zero_disables_bucket(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_EXPENSIVE_PER_MIN", "0")
    assert all(ratelimit.check("a", "/api/chat", now=i) is None for i in range(100))


def test_api_returns_429_with_retry_after(monkeypatch):
    token = secrets.token_urlsafe(36)
    monkeypatch.setenv("API_AUTH_TOKEN", token)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "3")
    client = TestClient(app)
    h = {"Authorization": "Bearer " + token}
    codes = [client.get("/api/rag/count", headers=h).status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3:] == [429, 429]
    r = client.get("/api/rag/count", headers=h)
    assert int(r.headers["Retry-After"]) >= 1


def test_unauthenticated_requests_do_not_consume_the_budget(monkeypatch):
    token = secrets.token_urlsafe(36)
    monkeypatch.setenv("API_AUTH_TOKEN", token)
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:5173")
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "2")
    client = TestClient(app)
    for _ in range(10):
        assert client.get("/api/rag/count").status_code == 401
    assert client.get("/api/rag/count", headers={"Authorization": "Bearer " + token}).status_code == 200
