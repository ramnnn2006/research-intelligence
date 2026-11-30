"""ResearchIQ as a Model Context Protocol server.

Exposes the source connectors in app/mcp/ as MCP tools so any MCP client
(Claude Desktop, an IDE, another agent) can search the same sources the web app uses.

Run over stdio:   python -m app.mcp_server        (from backend/)
Run over HTTP:    python -m app.mcp_server --http
"""
import sys
from mcp.server.mcpserver import MCPServer

from app.mcp.arxiv import ArxivMCP
from app.mcp.crossref import CrossRefMCP
from app.mcp.github import GitHubMCP
from app.mcp.huggingface import HuggingFaceMCP
from app.mcp.pubmed import PubMedMCP
from app.mcp.semantic_scholar import SemanticScholarMCP

MAX_RESULTS_CAP = 25

server = MCPServer(
    "researchiq",
    instructions="Search academic papers (arXiv, Semantic Scholar, CrossRef, PubMed), "
                 "GitHub repositories and Hugging Face models or datasets.",
)

_arxiv = ArxivMCP()
_scholar = SemanticScholarMCP()
_crossref = CrossRefMCP()
_pubmed = PubMedMCP()
_github = GitHubMCP()
_hf = HuggingFaceMCP()


def _clamp(n: int) -> int:
    return max(1, min(int(n), MAX_RESULTS_CAP))


def _need(text: str, field: str) -> str:
    text = (text or "").strip()
    if not text:
        raise ValueError(f"{field} must not be empty")
    return text


@server.tool()
async def search_arxiv(query: str, max_results: int = 10) -> list:
    """Search arXiv for papers. Returns id, title, summary, authors, year, url."""
    return await _arxiv.search(_need(query, "query"), _clamp(max_results))


@server.tool()
async def search_semantic_scholar(query: str, max_results: int = 10) -> list:
    """Search Semantic Scholar for papers, with citation counts when available."""
    return await _scholar.search(_need(query, "query"), _clamp(max_results))


@server.tool()
async def search_crossref(query: str, max_results: int = 10) -> list:
    """Search CrossRef for published works by free text."""
    return await _crossref.search(_need(query, "query"), _clamp(max_results))


@server.tool()
async def resolve_doi(doi: str) -> dict:
    """Look up one work on CrossRef by DOI."""
    return await _crossref.resolve_doi(_need(doi, "doi"))


@server.tool()
async def search_pubmed(query: str, max_results: int = 10) -> list:
    """Search PubMed (NCBI E-utilities) for biomedical papers."""
    return await _pubmed.search(_need(query, "query"), _clamp(max_results))


@server.tool()
async def search_github_repos(query: str, max_results: int = 6) -> list:
    """Search GitHub for repositories related to a research topic."""
    return await _github.search(_need(query, "query"), _clamp(max_results))


@server.tool()
async def search_huggingface(query: str, max_models: int = 6, max_datasets: int = 6) -> dict:
    """Search the Hugging Face Hub for models and datasets."""
    return await _hf.search_all(_need(query, "query"), _clamp(max_models), _clamp(max_datasets))


def main() -> None:
    server.run("streamable-http" if "--http" in sys.argv else "stdio")


if __name__ == "__main__":
    main()
