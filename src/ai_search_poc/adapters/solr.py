"""Apache Solr BM25 adapter (edismax over a CJK bigram field).

Expects the core created by ``scripts/ingest_solr.py`` with fields:
``docid`` (string), ``title``/``content`` (text_cjk), ``slug``/``locale``.

Configuration via environment:
  SOLR_URL   default http://localhost:8983/solr
  SOLR_CORE  default learn
"""

from __future__ import annotations

import os
import time

import requests

from ..types import SearchResult

RESERVED = r'+-&|!(){}[]^"~*?:\\/'
ESCAPE_MAP = {ch: "\\" + ch for ch in RESERVED}


def escape_lucene(query: str) -> str:
    return "".join(ESCAPE_MAP.get(ch, ch) for ch in query)


class SolrAdapter:
    name = "solr_bm25"

    def __init__(self, url: str | None = None, core: str | None = None):
        self.url = (url or os.environ.get("SOLR_URL", "http://localhost:8983/solr")).rstrip("/")
        self.core = core or os.environ.get("SOLR_CORE", "learn")

    def search(self, query: str, top_k: int) -> SearchResult:
        params = {
            "q": escape_lucene(query),
            "defType": "edismax",
            "qf": "title^3 content",
            "fl": "docid",
            "rows": top_k,
            "wt": "json",
        }
        started = time.perf_counter()
        resp = requests.get(f"{self.url}/{self.core}/select", params=params, timeout=30)
        latency_ms = (time.perf_counter() - started) * 1000
        resp.raise_for_status()
        docs = resp.json().get("response", {}).get("docs", [])
        return SearchResult(docids=[d["docid"] for d in docs], latency_ms=latency_ms)
