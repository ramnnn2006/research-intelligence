import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
pytest.importorskip("mcp")

from mcp import Client
from app import mcp_server

EXPECTED = {"search_arxiv", "search_semantic_scholar", "search_crossref", "resolve_doi",
            "search_pubmed", "search_github_repos", "search_huggingface"}


def run(coro):
    return asyncio.run(coro)


def test_server_lists_all_tools():
    async def go():
        async with Client(mcp_server.server) as c:
            return {t.name for t in (await c.list_tools()).tools}
    assert run(go()) == EXPECTED


def test_tool_call_reaches_connector_and_clamps(monkeypatch):
    seen = {}

    async def fake(query, max_results):
        seen["args"] = (query, max_results)
        return [{"id": "x", "title": "t", "source": "arxiv"}]

    monkeypatch.setattr(mcp_server._arxiv, "search", fake)

    async def go():
        async with Client(mcp_server.server) as c:
            return await c.call_tool("search_arxiv", {"query": " graphs ", "max_results": 999})
    res = run(go())
    assert not res.is_error
    assert seen["args"] == ("graphs", mcp_server.MAX_RESULTS_CAP)


def test_empty_query_is_an_error():
    async def go():
        async with Client(mcp_server.server) as c:
            return await c.call_tool("search_arxiv", {"query": "  "})
    assert run(go()).is_error
