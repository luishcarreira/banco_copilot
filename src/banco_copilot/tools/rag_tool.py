"""Ferramenta de RAG sobre a base documental interna (pgvector persistente).

Pipeline: chunking → embeddings (OpenAI) → PGVector (pgvector) → reranking (flashrank)
→ RagResult com citações de fonte. Gated por ``RAG_ENABLED``: quando desligado retorna
lista vazia sem exceção, mantendo o pipeline funcional.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from pydantic import SecretStr
from flashrank import Ranker, RerankRequest

from banco_copilot.config import Settings
from banco_copilot.logging_config import get_logger

logger = get_logger(__name__)


@dataclass
class RagResult:
    """Trecho recuperado com metadados de citação."""

    content: str
    source: str
    chunk_index: int


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> list[str]:
    """Chunking por janela deslizante de caracteres com sobreposição."""
    text = text.strip()
    if len(text) <= chunk_size:
        return [text] if text else []
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return chunks


class RagTool:
    """Recuperador de trechos relevantes da base documental com reranking e citações."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._store = None
        if settings.rag_enabled and settings.openai_api_key:
            self._build_index()

    @property
    def enabled(self) -> bool:
        return self._store is not None

    def _load_documents(self) -> list:
        from langchain_core.documents import Document

        docs_dir = Path(self._settings.rag_docs_path)
        if not docs_dir.exists():
            logger.warning("rag_docs_missing", path=str(docs_dir))
            return []
        docs = []
        for md_file in sorted(docs_dir.glob("*.md")):
            text = md_file.read_text(encoding="utf-8")
            for i, chunk in enumerate(_chunk_text(text)):
                docs.append(
                    Document(
                        page_content=chunk,
                        metadata={"source": md_file.stem, "chunk_index": i},
                    )
                )
        return docs

    def _build_index(self) -> None:
        try:
            from langchain_openai import OpenAIEmbeddings
            from langchain_postgres import PGVector

            open_api_key = SecretStr(secret_value=self._settings.openai_api_key or "")
            embeddings = OpenAIEmbeddings(api_key=open_api_key)
            docs = self._load_documents()

            self._store = PGVector.from_documents(
                documents=docs,
                embedding=embeddings,
                collection_name=self._settings.rag_collection,
                connection=self._settings.psycopg_database_url,
                pre_delete_collection=True,
                use_jsonb=True,
            )
            logger.info(
                "rag_enabled",
                collection=self._settings.rag_collection,
                docs_indexed=len(docs),
            )
        except Exception as exc:  # noqa: BLE001 — RAG é opcional
            logger.warning("rag_init_failed", error=str(exc))
            self._store = None

    def _rerank(self, query: str, docs: list, top_n: int) -> list:
        """Reranking via flashrank; fallback para top-n por score do pgvector."""
        if not self._settings.rag_rerank_enabled:
            return docs[:top_n]
        try:
            ranker = Ranker()
            passages = [{"id": i, "text": doc.page_content} for i, doc in enumerate(docs)]
            request = RerankRequest(query=query, passages=passages)
            results = ranker.rerank(request)
            top_indices = [r["id"] for r in results[:top_n]]
            return [docs[i] for i in top_indices]
        except Exception as exc:  # noqa: BLE001 — flashrank é opcional
            logger.warning("rag_rerank_failed", error=str(exc))
            return docs[:top_n]

    def retrieve(self, query: str, k: int | None = None) -> list[RagResult]:
        """Retorna trechos relevantes com metadados de citação (vazio se RAG desligado)."""
        if not self.enabled:
            return []
        try:
            candidates = self._store.similarity_search(query, k=self._settings.rag_fetch_k) # type: ignore
            top_n = k if k is not None else self._settings.rag_rerank_top_n
            ranked = self._rerank(query, candidates, top_n)
            return [
                RagResult(
                    content=doc.page_content,
                    source=doc.metadata.get("source", "unknown"),
                    chunk_index=doc.metadata.get("chunk_index", 0),
                )
                for doc in ranked
            ]
        except Exception as exc:  # noqa: BLE001
            logger.warning("rag_retrieve_failed", error=str(exc))
            return []
