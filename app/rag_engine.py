import re
import chromadb
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from rank_bm25 import BM25Okapi


class HybridKnowledgeEngine:
    def __init__(self):
        self.client = chromadb.Client()
        self.embed_fn = ONNXMiniLM_L6_V2()
        self.collection = self.client.get_or_create_collection(
            name="gabriel_knowledge",
            embedding_function=self.embed_fn
        )
        self.chunks: list[dict] = []
        self.bm25 = None

    def _chunk_markdown(self, path: str, content: str) -> list[dict]:
        """Divide o Markdown por seções (##) mantendo o contexto do arquivo."""
        sections = re.split(r"(?=\n## )", content)
        result = []
        for idx, section in enumerate(sections):
            clean_text = section.strip()
            if not clean_text:
                continue
            result.append({
                "id": f"{path}::chunk_{idx}",
                "path": path,
                "text": f"[Fonte: {path}]\n{clean_text}"
            })
        return result

    def index_documents(self, documents: list[dict]):
        """Reindexa toda a base no ChromaDB e no índice lexical BM25."""
        # Limpa coleção anterior
        existing = self.collection.get()
        if existing["ids"]:
            self.collection.delete(ids=existing["ids"])

        self.chunks = []
        for doc in documents:
            self.chunks.extend(self._chunk_markdown(doc["path"], doc["content"]))

        if not self.chunks:
            return

        self.collection.add(
            ids=[c["id"] for c in self.chunks],
            documents=[c["text"] for c in self.chunks],
            metadatas=[{"path": c["path"]} for c in self.chunks]
        )

        tokenized_corpus = [re.findall(r"\w+", c["text"].lower()) for c in self.chunks]
        self.bm25 = BM25Okapi(tokenized_corpus)

    def hybrid_search(self, query: str, top_k: int = 4) -> list[dict]:
        """Combina resultados vetoriais (ChromaDB) e lexicais (BM25) via Reciprocal Rank Fusion."""
        if not self.chunks or self.bm25 is None:
            return []

        n_results = min(top_k * 2, len(self.chunks))

        # 1. Busca Vetorial (Semântica)
        vec_res = self.collection.query(query_texts=[query], n_results=n_results)
        vec_ids = vec_res["ids"][0] if vec_res["ids"] else []

        # 2. Busca Lexical (BM25)
        tokenized_query = re.findall(r"\w+", query.lower())
        bm25_scores = self.bm25.get_scores(tokenized_query)
        ranked_indices = sorted(range(len(bm25_scores)), key=lambda i: bm25_scores[i], reverse=True)[:n_results]
        bm25_ids = [self.chunks[i]["id"] for i in ranked_indices if bm25_scores[i] > 0]

        # 3. Reciprocal Rank Fusion (RRF)
        rrf_scores: dict[str, float] = {}
        k = 60
        for rank, doc_id in enumerate(vec_ids):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)
        for rank, doc_id in enumerate(bm25_ids):
            rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k + rank + 1)

        best_ids = sorted(rrf_scores.keys(), key=lambda d: rrf_scores[d], reverse=True)[:top_k]
        chunk_map = {c["id"]: c for c in self.chunks}
        return [chunk_map[d] for d in best_ids if d in chunk_map]