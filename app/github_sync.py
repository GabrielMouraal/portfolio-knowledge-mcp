import base64
import httpx
import os
from dotenv import load_dotenv

load_dotenv()

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
GITHUB_OWNER = os.getenv("GITHUB_OWNER")
GITHUB_REPO = os.getenv("GITHUB_REPO")
GITHUB_BRANCH = os.getenv("GITHUB_BRANCH", "main")

HEADERS = {
    "Authorization": f"Bearer {GITHUB_TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}

BASE_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}"


async def fetch_all_markdown_files() -> list[dict]:
    """Busca todos os arquivos .md do repositório privado no GitHub."""
    tree_url = f"{BASE_URL}/git/trees/{GITHUB_BRANCH}?recursive=1"
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.get(tree_url, headers=HEADERS)
        res.raise_for_status()
        tree = res.json().get("tree", [])

        md_files = [item["path"] for item in tree if item["type"] == "blob" and item["path"].endswith(".md")]
        documents = []

        for path in md_files:
            file_res = await client.get(f"{BASE_URL}/contents/{path}?ref={GITHUB_BRANCH}", headers=HEADERS)
            if file_res.status_code == 200:
                data = file_res.json()
                content = base64.b64decode(data["content"]).decode("utf-8")
                documents.append({"path": path, "content": content})

    return documents


async def upsert_markdown_file(path: str, content: str, commit_message: str) -> str:
    """Cria ou atualiza um arquivo .md no repositório do GitHub."""
    if not path.endswith(".md"):
        path = f"{path}.md"

    url = f"{BASE_URL}/contents/{path}"
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Verifica se o arquivo já existe para pegar o SHA
        existing = await client.get(f"{url}?ref={GITHUB_BRANCH}", headers=HEADERS)
        sha = existing.json().get("sha") if existing.status_code == 200 else None

        payload = {
            "message": commit_message,
            "content": base64.b64encode(content.encode("utf-8")).decode("utf-8"),
            "branch": GITHUB_BRANCH,
        }
        if sha:
            payload["sha"] = sha

        put_res = await client.put(url, headers=HEADERS, json=payload)
        put_res.raise_for_status()
        return f"Arquivo '{path}' salvo com sucesso no GitHub."