# ResearchIQ

ResearchIQ is a research assistant for one owner. It searches live academic sources, keeps what it finds in a graph, and writes reviews, surveys, gap analyses, comparisons, roadmaps, and answers with a Groq model.

The backend is FastAPI. The frontend is React and Vite. Papers, authors, topics, and repositories live in Neo4j. MongoDB mirrors searches, reports, and chat. Every `/api` route requires the owner's token. There is no public API and no hosted docs site.

The default model is `openai/gpt-oss-120b` (`DEFAULT_GROQ_MODEL` in `backend/app/agents/research_agent.py`). Set `GROQ_MODEL` to another Groq chat model id if you want a different one.

## Features

- Search arXiv, Semantic Scholar, CrossRef, PubMed, GitHub, and Hugging Face together. Papers are deduplicated and stored as you search.
- Literature review, survey, research-gap analysis, paper comparison, and a research roadmap, each grounded in the papers just retrieved.
- Chat over those papers, or over PDFs you upload or fetch by arXiv id, with page citations.
- A citation network and an author portfolio, including citing and referenced papers.
- An interactive graph in the browser, plus Graph Intel (PageRank, betweenness, degree, HITS, communities).
- History of searches and generated reports.
- A local MCP server so an outside client can search the same sources. The web app does not go through that server.

When arXiv and Semantic Scholar return too little for a review, survey, gap analysis, or roadmap, the agent fills the list from CrossRef and PubMed.

## Architecture

```text
User
  │
  ▼
React + Vite                         Discover, Review, Survey, Gaps,
                                     Compare, Chat, Roadmap, History,
                                     Graph Intel, Analytics
  │  /api
  ▼
FastAPI                              routes, owner auth, rate limit
  │
  ├── research agent                 Groq, via GROQ_MODEL
  ├── source connectors              arXiv, Semantic Scholar, GitHub,
  │                                  CrossRef, PubMed, Hugging Face
  ├── OpenAlex                       citations and author profiles
  ├── PDF store                      page-cited answers
  │
  ├── Neo4j                          papers, authors, topics, citations
  └── MongoDB                        searches, reports, chat
```

Connectors in `backend/app/mcp/` are ordinary HTTP clients. The folder name is historical. Blocking Neo4j, MongoDB, and PDF work runs through `run_in_threadpool`, so one slow call does not stall the event loop.

## Graph

```text
(:Author)-[:AUTHORED]->(:Paper)-[:BELONGS_TO]->(:Topic)
(:Paper)-[:CITES]->(:Paper)
(:Repository)-[:IMPLEMENTS]->(:Paper)
(:Search)-[:FOUND_PAPER]->(:Paper)
(:Search)-[:FOUND_REPO]->(:Repository)
(:Report)-[:INCLUDES_PAPER]->(:Paper)
(:Report)-[:INCLUDES_REPO]->(:Repository)
(:Report)-[:COVERS_TOPIC]->(:Topic)
(:Topic)-[:HAS_MODEL]->(:Model)
(:Topic)-[:USES_DATASET]->(:Dataset)
```

Paper ids go through `canonical_paper_id` in `backend/app/db/ids.py`. An arXiv paper is stored as `http://arxiv.org/abs/<id>` with no version suffix, a DOI is lowercased, and anything else keeps its source URL. The same paper from arXiv, Semantic Scholar, or OpenAlex is one node.

Constraints and indexes are created on startup by `neo4j_client.init_schema()`. `scripts/export_cypher.cql` is a loadable snapshot of the same shape. The query catalog, PageRank, and Louvain communities live in `backend/app/db/queries.py`. Multi-hop traversals use a small in-process cache of about two minutes. Subgraph export uses APOC when the plugin is present (the Compose file enables it) and falls back to Cypher otherwise.

Community Edition does not include the Graph Data Science library. PageRank is plain Cypher: damping 0.85, stop after 20 passes or when the change drops below `1e-4`. Louvain runs in NetworkX on edges loaded from Cypher, then the community id is written back onto each paper.

## Requirements

- Python 3.10 or newer
- Node.js and npm
- Docker, for Neo4j and MongoDB

## Quick start

Neo4j will not start until `NEO4J_PASSWORD` is set in the environment. It has to be a private password of at least 16 characters. The app also refuses well-known defaults.

```bash
git clone https://github.com/ramnnn2006/research-intelligence.git
cd research-intelligence

export NEO4J_PASSWORD="your private password of 16+ characters"
docker compose up -d

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # fill the values below
```

Put the same password in `.env`, plus a Groq key and an API token of at least 32 characters. `CORS_ORIGINS` must list real origins. A missing or short token, a placeholder token, or a `*` origin makes every `/api` route return 503 on purpose.

```bash
python run.py                      # http://127.0.0.1:8000
```

For frontend work, run Vite instead of relying on a production build:

```bash
cd frontend
npm ci
npm run dev                        # http://127.0.0.1:5173
```

`npm run build` writes `frontend/dist`. `python run.py` serves that build when it is present.

In the browser the login user is `API_AUTH_USER` (default `researchiq`) and the password is `API_AUTH_TOKEN`. Scripts send `Authorization: Bearer <token>`.

Neo4j Browser is at `http://127.0.0.1:7474` and Bolt is `bolt://localhost:7687`. MongoDB is at `mongodb://localhost:27017`. Both ports are bound to localhost. If Neo4j is down, search still runs and the graph is built in memory. MongoDB is optional: leave `MONGODB_URI` blank to disable it. Saved chats are stored only in MongoDB, so with it down the chat history is empty rather than kept in process memory.

## Configuration

Copy `.env.example` and fill it in. Do not commit `.env`.

| Variable | Required | Purpose |
| --- | --- | --- |
| `GROQ_API_KEY` | for AI features | Groq API key |
| `GROQ_MODEL` | no | Overrides the default model |
| `NEO4J_URI` | no | Default `bolt://localhost:7687` |
| `NEO4J_USER` | no | Default `neo4j` |
| `NEO4J_PASSWORD` | yes | Private, 16 characters or more. Also read by Docker Compose |
| `NEO4J_DATABASE` | no | Default `neo4j` |
| `MONGODB_URI` | no | Blank disables the document store |
| `MONGODB_DATABASE` | no | Default `researchiq` |
| `CORS_ORIGINS` | yes | Comma-separated browser origins. No wildcard |
| `API_AUTH_USER` | no | Browser login name. Default `researchiq` |
| `API_AUTH_TOKEN` | yes | Private token, 32 characters or more |
| `PDF_MAX_MB` | no | Upload cap. Default 25 |
| `SEMANTIC_SCHOLAR_API_KEY` | no | Higher Semantic Scholar quota |
| `GITHUB_TOKEN` | no | Higher GitHub quota |
| `HUGGINGFACE_TOKEN` | no | Hugging Face Hub |
| `NCBI_API_KEY` | no | PubMed, above the anonymous rate |
| `CROSSREF_MAILTO` | no | Contact address for CrossRef's polite pool |
| `RATE_LIMIT_PER_MIN` | no | Per client address. Default 240. `0` disables |
| `RATE_LIMIT_EXPENSIVE_PER_MIN` | no | AI and PDF routes. Default 20. `0` disables |

Rate limits are per process. They slow a runaway script on one server. They are not a shared limit across separate processes.

Optional keys may stay blank. Placeholder values are not sent to the upstream APIs.

A Groq key comes from [console.groq.com](https://console.groq.com).

## API

All of these are under `/api` and require the owner token.

| Method and path | What it does |
| --- | --- |
| `POST /search` | Papers, repositories, Hugging Face models and datasets, and the topic graph |
| `POST /citations` | Citing and referenced papers for a title, stored as `:CITES` |
| `POST /author/search`, `GET /author` | Author profile, papers, and co-authors |
| `POST /review`, `/survey`, `/gaps`, `/roadmap` | Generate from a topic and save a report |
| `POST /compare` | Compare two papers |
| `POST /chat` | Answer a question from live papers, or from the PDF store when `use_rag` is set |
| `GET /chat/history`, `DELETE /chat/history` | Saved chat, MongoDB only |
| `GET /reports`, `GET /reports/{id}`, `GET /searches` | History |
| `POST /pdf/upload`, `POST /pdf/fetch_arxiv`, `POST /pdf/chat` | Load a PDF and ask questions with page citations |
| `GET /graph/analytics`, `POST /graph/sync_metrics` | Centrality and communities |
| `GET /graph/export/json`, `GET /graph/export/csv` | Subgraph download, 1 to 3 hops |
| `GET /db/health` | Neo4j pool, counts, indexes, heap |
| `GET /neo4j/status`, `GET /mongodb/status`, `GET /nosql/status` | Store status |

Generation returns HTTP 502, and saves nothing, when the model call fails. A missing `GROQ_API_KEY` is reported that way.

## Development

With Neo4j and MongoDB running:

```bash
python -m pytest tests -q
cd frontend && npm run lint && npm test && npm run build
```

Backend tests talk to the real databases. A few MongoDB cases skip when the document store is not configured. Guard tests reject blocking database calls inside `async def`, a README claim that disagrees with the code, and any `/api` route that answers without the owner token.

Useful scripts, from the repo root:

```bash
python scripts/ingest_live.py
python scripts/backup_restore.py --backup
python scripts/backup_restore.py --verify
python scripts/benchmark_queries.py          # writes scripts/query_evidence.json locally
python scripts/benchmark_persistence.py --papers 500 --runs 5
```

`benchmark_queries.py` writes its output next to the script. That file is generated and is not part of the repo. To load the Cypher snapshot into the running container, pass `NEO4J_PASSWORD` into `cypher-shell` yourself. Do not put the password in a command that gets committed.

## Project layout

```text
backend/app/
  api/            routes, auth, rate limit
  agents/         research prompts, PDF agent
  mcp/            HTTP source clients
  mcp_server.py   MCP server for outside clients
  db/             Neo4j, MongoDB, paper ids, queries
  rag/            PDF chunking and retrieval
  services/       OpenAlex citations, in-memory graph
  analytics/      NetworkX centrality
frontend/src/     React pages, the graph, the landing page
scripts/          ingest, backup, benchmarks, Cypher snapshot
tests/            pytest
docker-compose.yml
run.py            API on 127.0.0.1:8000
```

`requirements.txt` and `backend/requirements.txt` are the same list.

## MCP server

`backend/app/mcp_server.py` is a real MCP server on the official Python SDK. It exposes the source connectors to Claude Desktop, an editor, or another agent. The website keeps calling the connectors directly.

Tools: `search_arxiv`, `search_semantic_scholar`, `search_crossref`, `resolve_doi`, `search_pubmed`, `search_github_repos`, `search_huggingface`. Each returns at most 25 results and rejects an empty query.

From `backend/`:

```bash
python -m app.mcp_server
```

```json
{
  "mcpServers": {
    "researchiq": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "/path/to/research-intelligence/backend"
    }
  }
}
```

The server has no login. Keep it on stdio. Do not expose `python -m app.mcp_server --http` to a network.
