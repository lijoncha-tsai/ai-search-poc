"""Azure AI Search adapters: pure vector and hybrid + semantic ranking.

Requires the index built by ``scripts/ingest_azure.py`` (fields: docid, slug,
locale, title, content, content_vector; HNSW profile ``default``; semantic
configuration named by AZURE_SEMANTIC_CONFIG, default ``learn-semantic``).

Latency includes query embedding plus the REST round trip, because both are
part of serving a query.

Configuration via environment:
  AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_API_KEY, AZURE_SEARCH_INDEX (learn-docs)
  AZURE_SEARCH_API_VERSION (2024-07-01)
  AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY,
  AZURE_OPENAI_EMBEDDING_DEPLOYMENT (text-embedding-3-small),
  AZURE_OPENAI_API_VERSION (2024-10-21)
  AZURE_SEMANTIC_CONFIG (learn-semantic)

The SDK is imported lazily so the package works without Azure dependencies.
"""

from __future__ import annotations

import os
import time

from ..types import SearchResult


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if not value:
        raise SystemExit(f"missing environment variable {name} (see .env.example)")
    return value


class _AzureBase:
    def __init__(self) -> None:
        from azure.core.credentials import AzureKeyCredential
        from azure.search.documents import SearchClient
        from openai import AzureOpenAI

        self.index = _env("AZURE_SEARCH_INDEX", "learn-docs")
        self.semantic_config = _env("AZURE_SEMANTIC_CONFIG", "learn-semantic")
        self._search = SearchClient(
            endpoint=_env("AZURE_SEARCH_ENDPOINT"),
            index_name=self.index,
            credential=AzureKeyCredential(_env("AZURE_SEARCH_API_KEY")),
            api_version=_env("AZURE_SEARCH_API_VERSION", "2024-07-01"),
        )
        self._openai = AzureOpenAI(
            azure_endpoint=_env("AZURE_OPENAI_ENDPOINT"),
            api_key=_env("AZURE_OPENAI_API_KEY"),
            api_version=_env("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )
        self._embedding_model = _env("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")

    def embed(self, text: str) -> list[float]:
        reply = self._openai.embeddings.create(model=self._embedding_model, input=text)
        return reply.data[0].embedding

    @staticmethod
    def _collect(results, top_k: int) -> list[str]:
        return [r["docid"] for r in results][:top_k]


class AzureVectorAdapter(_AzureBase):
    """Dense-only: HNSW nearest neighbours, no lexical component."""

    name = "azure_vector"

    def search(self, query: str, top_k: int) -> SearchResult:
        from azure.search.documents.models import VectorizedQuery

        started = time.perf_counter()
        vector = self.embed(query)
        results = self._search.search(
            search_text=None,
            vector_queries=[
                VectorizedQuery(vector=vector, k_nearest_neighbors=top_k, fields="content_vector")
            ],
            top=top_k,
            select=["docid"],
        )
        docids = self._collect(results, top_k)
        return SearchResult(docids=docids, latency_ms=(time.perf_counter() - started) * 1000)


class AzureHybridSemanticAdapter(_AzureBase):
    """BM25 + vector recall, then Semantic Ranker reranks the merged top list."""

    name = "azure_hybrid_semantic"

    def search(self, query: str, top_k: int) -> SearchResult:
        from azure.search.documents.models import VectorizedQuery

        started = time.perf_counter()
        vector = self.embed(query)
        results = self._search.search(
            search_text=query,
            vector_queries=[
                VectorizedQuery(vector=vector, k_nearest_neighbors=top_k, fields="content_vector")
            ],
            query_type="semantic",
            semantic_configuration_name=self.semantic_config,
            top=top_k,
            select=["docid"],
        )
        docids = self._collect(results, top_k)
        return SearchResult(docids=docids, latency_ms=(time.perf_counter() - started) * 1000)
