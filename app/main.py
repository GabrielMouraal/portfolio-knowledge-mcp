from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from app.github_sync import fetch_all_markdown_files, upsert_markdown_file
from app.rag_engine import HybridKnowledgeEngine

rag_engine = HybridKnowledgeEngine()
mcp = MCPServer("Gabriel Portfolio & Knowledge Base")


async def sync_knowledge_base() -> int:
    docs = await fetch_all_markdown_files()
    rag_engine.index_documents(docs)
    return len(docs)


# --- FERRAMENTAS MCP EXPOSTAS PARA O CLAUDE / CHATGPT ---

@mcp.tool()
async def search_knowledge(query: str, top_k: int = 4) -> str:
    """
    Busca híbrida (semântica + palavra-chave) nos projetos, experiências,
    decisões de arquitetura e notas de vagas do Gabriel Moura.
    """
    results = rag_engine.hybrid_search(query, top_k=top_k)
    if not results:
        return "Nenhuma informação encontrada para essa consulta na base de conhecimento."
    return "\n\n---\n\n".join([r["text"] for r in results])


@mcp.tool()
async def list_knowledge_files() -> str:
    """Lista todos os arquivos de projetos, perfil e notas disponíveis na base."""
    paths = sorted(list({c["path"] for c in rag_engine.chunks}))
    if not paths:
        return "A base de conhecimento está vazia."
    return "Arquivos indexados:\n" + "\n".join(f"- {p}" for p in paths)


@mcp.tool()
async def save_note_to_github(path: str, content: str, commit_message: str = "docs: nova nota via MCP") -> str:
    """
    Salva ou atualiza uma anotação técnica, resumo de vaga ou projeto na base de conhecimento
    (ex: 'vagas-e-notas/vaga-sofira.md') e atualiza o índice de busca automaticamente.
    """
    status = await upsert_markdown_file(path, content, commit_message)
    total = await sync_knowledge_base()
    return f"{status} Base reindexada ({total} arquivos ativos)."


# --- LIFESPAN E SERVIDOR FASTAPI ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    total = await sync_knowledge_base()
    print(f"[MCP Server] Base sincronizada com sucesso: {total} arquivos indexados.")
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Gabriel Knowledge MCP Server", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)


@app.get("/health")
async def health():
    return {"status": "ok", "indexed_chunks": len(rag_engine.chunks)}


@app.post("/webhook/github")
async def github_webhook(request: Request):
    """Recebe eventos de push do GitHub e reindexa a base automaticamente."""
    event = request.headers.get("X-GitHub-Event")
    if event == "ping":
        return {"msg": "pong"}
    if event == "push":
        total = await sync_knowledge_base()
        return {"status": "reindexed", "files_count": total}
    raise HTTPException(status_code=400, detail="Evento não suportado")


# Monta o servidor MCP Streamable HTTP com proteção DNS rebinding desativada para nuvem
app.mount(
    "/",
    mcp.streamable_http_app(
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=False
        )
    ),
)