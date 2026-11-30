import asyncio
import json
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


def _payload(res):
    """The client returns each list item as its own text block, and a dict as one block."""
    parsed = []
    for block in getattr(res, "content", None) or []:
        text = getattr(block, "text", "")
        if not text:
            continue
        try:
            parsed.append(json.loads(text))
        except ValueError:
            parsed.append(text)
    if len(parsed) == 1 and isinstance(parsed[0], dict) and not isinstance(parsed[0], list):
        # a one-item list and a bare dict look the same; callers compare either form
        return parsed[0]
    return parsed


CASES = [
    ("search_arxiv", "_arxiv", "search", {"query": " graphs ", "max_results": 999}, ("graphs", 25), {"query": "  "}, [{"id": "a"}, {"id": "a2"}]),
    ("search_semantic_scholar", "_scholar", "search", {"query": " bert ", "max_results": 0}, ("bert", 1), {"query": ""}, [{"id": "s"}, {"id": "s2"}]),
    ("search_crossref", "_crossref", "search", {"query": " doi ", "max_results": 40}, ("doi", 25), {"query": " "}, [{"id": "c"}, {"id": "c2"}]),
    ("resolve_doi", "_crossref", "resolve_doi", {"doi": " 10.1000/xyz "}, ("10.1000/xyz",), {"doi": "  "}, {"id": "d"}),
    ("search_pubmed", "_pubmed", "search", {"query": " cancer ", "max_results": 999}, ("cancer", 25), {"query": ""}, [{"id": "p"}, {"id": "p2"}]),
    ("search_github_repos", "_github", "search", {"query": " rust ", "max_results": 99}, ("rust", 25), {"query": " "}, [{"id": "g"}, {"id": "g2"}]),
    ("search_huggingface", "_hf", "search_all", {"query": " llama ", "max_models": 99, "max_datasets": 0}, ("llama", 25, 1), {"query": ""}, {"models": ["m"], "datasets": ["d"]}),
]


@pytest.mark.parametrize("tool,owner,method,args,expected_args,empty,body", CASES)
def test_each_tool_strips_clamps_and_returns_connector_value(monkeypatch, tool, owner, method, args, expected_args, empty, body):
    seen = {}

    async def fake(*a):
        seen["args"] = a
        return body

    monkeypatch.setattr(getattr(mcp_server, owner), method, fake)

    async def go():
        async with Client(mcp_server.server) as c:
            return await c.call_tool(tool, args)

    res = run(go())
    assert not res.is_error
    assert seen["args"] == expected_args
    assert _payload(res) == body


@pytest.mark.parametrize("tool,empty", [(c[0], c[5]) for c in CASES])
def test_each_tool_rejects_an_empty_query(tool, empty):
    async def go():
        async with Client(mcp_server.server) as c:
            return await c.call_tool(tool, empty)
    assert run(go()).is_error
