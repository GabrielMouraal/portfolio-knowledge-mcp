# Portfolio & Knowledge Base MCP Server (`portfolio-knowledge-mcp`)

A production-ready **Model Context Protocol (MCP)** server built with Python and FastAPI that exposes a personal engineering knowledge base, project documentation, and architectural decision logs to AI clients (such as Claude Desktop, Cursor, and custom autonomous agents) over **Streamable HTTP**.

The server combines **Hybrid RAG** (dense vector search via ChromaDB + sparse lexical retrieval via BM25) with **bidirectional GitHub synchronization**, enabling AI assistants both to query structured Markdown notes and to commit new documentation directly back to a private repository with automated webhook re-indexing.

---

## Architecture & Data Flow

```text
┌─────────────────────────┐       Streamable HTTP (/mcp)       ┌──────────────────────────────────────┐
│      MCP Clients        │ ◄────────────────────────────────► │        FastAPI + MCPServer           │
│ (Claude, Cursor, Agent) │                                    │     (Hosted on Render / Docker)      │
└─────────────────────────┘                                    └──────────────────┬───────────────────┘
                                                                                  │
                                                      ┌───────────────────────────┴───────────────────────────┐
                                                      ▼                                                       ▼
                                    ┌──────────────────────────────────┐                    ┌──────────────────────────────────┐
                                    │       Hybrid Search Engine       │                    │     GitHub Sync & Webhooks       │
                                    │  • ChromaDB (Dense Embeddings)   │                    │  • Async REST API (httpx)        │
                                    │  • Rank-BM25 (Keyword Scoring)   │                    │  • POST /webhook/github (push)   │
                                    └──────────────────────────────────┘                    └─────────────────┬────────────────┘
                                                                                                              │
                                                                                                              ▼
                                                                                            ┌──────────────────────────────────┐
                                                                                            │    Private GitHub Repository     │
                                                                                            │    (Markdown Knowledge Base)     │
                                                                                            └──────────────────────────────────┘
```

### Key Technical Decisions

* **Hybrid Retrieval (ChromaDB + BM25):** Combines semantic similarity with exact keyword matching (`rank-bm25`) so queries retrieve accurate technical specifications, error codes, and architectural trade-offs without relying solely on dense embeddings.
* **Event-Driven Re-Indexing:** Exposes a `POST /webhook/github` endpoint subscribed to repository `push` events, keeping the in-memory/vector index synchronized whenever Markdown files are updated locally or via the MCP write tool.
* **Cloud-Ready Streamable HTTP:** Configured with CORS (`Mcp-Session-Id` header exposure) and transport security settings tailored for reverse-proxy cloud deployments (Render / Docker).
* **Deterministic Tooling + Probabilistic Generation:** All file ingestion, chunking, GitHub REST API commits, and retrieval scoring run deterministically in Python, leaving synthesis and reasoning strictly to the connected LLM client.

---

## Exposed MCP Tools

| Tool Name | Parameters | Description |
| :--- | :--- | :--- |
| **`search_knowledge`** | `query: str`, `top_k: int = 4` | Performs hybrid semantic + lexical search across indexed projects, engineering notes, and architecture logs. |
| **`list_knowledge_files`** | *None* | Returns a sorted list of all Markdown file paths currently active in the knowledge index. |
| **`save_note_to_github`** | `path: str`, `content: str`, `commit_message: str` | Creates or updates a Markdown file in the target GitHub repository via REST API and triggers immediate index synchronization. |

---

## Tech Stack

* **Framework & Protocol:** Python 3.12, FastAPI, Uvicorn, Official Python MCP SDK (`MCPServer`, Streamable HTTP)
* **Retrieval & Indexing:** ChromaDB, `rank-bm25`, ONNX Runtime
* **Integration & Async I/O:** `httpx` (GitHub Contents & Trees REST API), GitHub Webhooks
* **Deployment:** Docker, Render Cloud (`https://portfolio-knowledge-mcp.onrender.com/mcp`)

---

## Project Structure

```text
portfolio-knowledge-mcp/
├── app/
│   ├── __init__.py
│   ├── main.py            # FastAPI app, lifespan sync, MCP tools, CORS & GitHub webhook
│   ├── github_sync.py     # Async GitHub REST API client (fetch tree & upsert Markdown)
│   └── rag_engine.py      # Markdown chunking, ChromaDB indexing & BM25 hybrid scoring
├── Dockerfile             # Multi-step container build configured for cloud port binding
├── requirements.txt       # Pinned Python dependencies
└── .env.example           # Required environment variables template
```

---

## Setup & Local Execution

### 1. Environment Variables

Create a `.env` file in the root directory based on the variables below:

```env
GITHUB_TOKEN=your_github_fine_grained_pat
GITHUB_OWNER=GabrielMouraal
GITHUB_REPO=gabriel-knowledge-base
```

*(Note: For fine-grained personal access tokens, grant **Contents: Read and write** permission on the target knowledge repository).*

### 2. Run Locally with Python (`venv`)

```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux / macOS
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 7860 --reload
```

### 3. Run with Docker

```bash
docker build -t portfolio-knowledge-mcp .
docker run -p 7860:7860 --env-file .env portfolio-knowledge-mcp
```

---

## Connecting an MCP Client

### Using MCP Inspector

1. Launch the official inspector:
   ```bash
   npx @modelcontextprotocol/inspector
   ```
2. Add a server with **Transport** set to `Streamable HTTP` and **URL** set to:
   * **Production:** `https://portfolio-knowledge-mcp.onrender.com/mcp`
   * **Local:** `http://localhost:7860/mcp`

### Using Claude Desktop / Cursor (`mcp.json`)

```json
{
  "mcpServers": {
    "portfolio-knowledge-mcp": {
      "transport": "streamable-http",
      "url": "[https://portfolio-knowledge-mcp.onrender.com/mcp](https://portfolio-knowledge-mcp.onrender.com/mcp)"
    }
  }
}
```

---

## Author

**Gabriel Moura** — Software Engineering & AI Automation Developer  
[GitHub](https://github.com/GabrielMouraal)