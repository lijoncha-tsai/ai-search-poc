#!/usr/bin/env python3
"""Create the Azure AI Search index and upload embedded documents.

Index shape (mirrors the Solr fields, plus a 1536-d vector):
  docid (key) | slug | locale | title | content | content_vector (HNSW)
Semantic configuration ranks ``title`` first, then ``content``.

Embedding text is ``title + "\\n" + content`` (title carries the strongest
intent). Vectors are cached in ``data/embedding_cache.jsonl`` keyed by the
SHA-256 of the text, so reruns do not re-bill embeddings.

BILLING: creates a search index and calls Azure OpenAI embeddings. Confirm the
service tier and expected token cost before running against a subscription.

Env: AZURE_SEARCH_ENDPOINT, AZURE_SEARCH_API_KEY, AZURE_SEARCH_INDEX
     (learn-docs), AZURE_SEARCH_API_VERSION (2024-07-01), AZURE_SEMANTIC_CONFIG
     (learn-semantic), AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY,
     AZURE_OPENAI_EMBEDDING_DEPLOYMENT (text-embedding-3-small),
     AZURE_OPENAI_API_VERSION (2024-10-21)
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "corpus" / "docs.jsonl"
CACHE = ROOT / "data" / "embedding_cache.jsonl"
BATCH_SIZE = 64
UPLOAD_CHUNK = 200
DIMENSIONS = 1536


def _env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if not value:
        sys.exit(f"missing environment variable {name} (see .env.example)")
    return value


def build_index() -> None:
    from azure.core.credentials import AzureKeyCredential
    from azure.search.documents.indexes import SearchIndexClient
    from azure.search.documents.indexes.models import (
        HnswAlgorithmConfiguration,
        SearchableField,
        SearchField,
        SearchFieldDataType,
        SearchIndex,
        SemanticConfiguration,
        SemanticField,
        SemanticPrioritizedFields,
        SemanticSearch,
        SimpleField,
        VectorSearch,
        VectorSearchProfile,
    )

    client = SearchIndexClient(
        endpoint=_env("AZURE_SEARCH_ENDPOINT"),
        credential=AzureKeyCredential(_env("AZURE_SEARCH_API_KEY")),
        api_version=_env("AZURE_SEARCH_API_VERSION", "2024-07-01"),
    )
    index = SearchIndex(
        name=_env("AZURE_SEARCH_INDEX", "learn-docs"),
        fields=[
            SimpleField(name="docid", type=SearchFieldDataType.String, key=True),
            SimpleField(name="slug", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="locale", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="title", type=SearchFieldDataType.String),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=DIMENSIONS,
                vector_search_profile_name="default",
            ),
        ],
        vector_search=VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="default-hnsw")],
            profiles=[VectorSearchProfile(name="default", algorithm_configuration_name="default-hnsw")],
        ),
        semantic_search=SemanticSearch(
            configurations=[
                SemanticConfiguration(
                    name=_env("AZURE_SEMANTIC_CONFIG", "learn-semantic"),
                    prioritized_fields=SemanticPrioritizedFields(
                        title_field=SemanticField(field_name="title"),
                        content_fields=[SemanticField(field_name="content")],
                    ),
                )
            ]
        ),
    )
    client.create_or_update_index(index)
    print(f"index {index.name!r} ready")


def load_cache() -> dict[str, list[float]]:
    cache: dict[str, list[float]] = {}
    if CACHE.exists():
        for line in CACHE.read_text(encoding="utf-8").splitlines():
            if line:
                row = json.loads(line)
                cache[row["key"]] = row["vector"]
    return cache


def embed_documents(docs: list[dict], cache: dict[str, list[float]]) -> None:
    from openai import AzureOpenAI

    client = AzureOpenAI(
        azure_endpoint=_env("AZURE_OPENAI_ENDPOINT"),
        api_key=_env("AZURE_OPENAI_API_KEY"),
        api_version=_env("AZURE_OPENAI_API_VERSION", "2024-10-21"),
    )
    model = _env("AZURE_OPENAI_EMBEDDING_DEPLOYMENT", "text-embedding-3-small")

    pending = []
    for doc in docs:
        text = f"{doc['title']}\n{doc['content']}"
        key = hashlib.sha256(text.encode("utf-8")).hexdigest()
        if key not in cache:
            pending.append((doc, text, key))

    print(f"embeddings: {len(docs) - len(pending)} cached, {len(pending)} to request")
    with CACHE.open("a", encoding="utf-8") as fh:
        for start in range(0, len(pending), BATCH_SIZE):
            batch = pending[start : start + BATCH_SIZE]
            for attempt in range(5):
                try:
                    reply = client.embeddings.create(model=model, input=[t for _, t, _ in batch])
                    break
                except Exception as exc:  # noqa: BLE001 - retry on throttling
                    wait = 2**attempt
                    print(f"  embedding error ({exc.__class__.__name__}), retry in {wait}s")
                    time.sleep(wait)
            else:
                sys.exit("embedding failed after retries")
            for (doc, _, key), item in zip(batch, reply.data):
                cache[key] = item.embedding
                fh.write(json.dumps({"key": key, "vector": item.embedding}) + "\n")
            fh.flush()
            print(f"  embedded {min(start + BATCH_SIZE, len(pending))}/{len(pending)}")


def upload(docs: list[dict], cache: dict[str, list[float]]) -> None:
    from azure.core.credentials import AzureKeyCredential
    from azure.search.documents import SearchClient

    client = SearchClient(
        endpoint=_env("AZURE_SEARCH_ENDPOINT"),
        index_name=_env("AZURE_SEARCH_INDEX", "learn-docs"),
        credential=AzureKeyCredential(_env("AZURE_SEARCH_API_KEY")),
        api_version=_env("AZURE_SEARCH_API_VERSION", "2024-07-01"),
    )
    rows = []
    for doc in docs:
        text = f"{doc['title']}\n{doc['content']}"
        key = hashlib.sha256(text.encode("utf-8")).hexdigest()
        rows.append(
            {
                "docid": doc["docid"],
                "slug": doc["slug"],
                "locale": doc["locale"],
                "title": doc["title"],
                "content": doc["content"],
                "content_vector": cache[key],
            }
        )
    for start in range(0, len(rows), UPLOAD_CHUNK):
        batch = rows[start : start + UPLOAD_CHUNK]
        client.upload_documents(documents=batch)
        print(f"  uploaded {min(start + UPLOAD_CHUNK, len(rows))}/{len(rows)}")


def main() -> None:
    if not DOCS.exists():
        sys.exit("missing corpus snapshot; run scripts/fetch_corpus.py first")
    docs = [json.loads(line) for line in DOCS.read_text(encoding="utf-8").splitlines() if line]
    build_index()
    cache = load_cache()
    embed_documents(docs, cache)
    upload(docs, cache)


if __name__ == "__main__":
    main()
