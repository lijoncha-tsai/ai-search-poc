#!/usr/bin/env python3
"""Create the Solr core/schema for the snapshot and index all documents.

Uses Solr's schema API on a `_default` configset core, so no XML config files
are shipped. The CJK field is StandardTokenizer + CJKWidthFilter +
LowerCaseFilter + CJKBigramFilter with positionIncrementGap=100, matching the
bigram tokenizer of the lexical baseline.

    docker compose up -d solr          # or any Solr 9 at SOLR_URL
    python3 scripts/ingest_solr.py     # idempotent: creates core+fields, re-indexes
    python3 scripts/ingest_solr.py --reset   # clear documents first

Env: SOLR_URL (http://localhost:8983/solr), SOLR_CORE (learn)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "data" / "corpus" / "docs.jsonl"
SOLR_URL = os.environ.get("SOLR_URL", "http://localhost:8983/solr").rstrip("/")
CORE = os.environ.get("SOLR_CORE", "learn")

FIELD_TYPE = {
    "add-field-type": {
        "name": "text_cjk",
        "class": "solr.TextField",
        "positionIncrementGap": "100",
        "analyzer": {
            "tokenizer": {"class": "solr.StandardTokenizerFactory"},
            "filters": [
                {"class": "solr.CJKWidthFilterFactory"},
                {"class": "solr.LowerCaseFilterFactory"},
                {"class": "solr.CJKBigramFilterFactory"},
            ],
        },
    }
}
FIELDS = {
    "add-field": [
        {"name": "docid", "type": "string", "stored": True, "indexed": True},
        {"name": "slug", "type": "string", "stored": True, "indexed": True},
        {"name": "locale", "type": "string", "stored": True, "indexed": True},
        {"name": "title", "type": "text_cjk", "stored": True},
        {"name": "content", "type": "text_cjk", "stored": False},
    ]
}


def request(method: str, path: str, **kwargs) -> requests.Response:
    return requests.request(method, f"{SOLR_URL}{path}", timeout=60, **kwargs)


def ensure_core() -> None:
    resp = request("GET", f"/admin/cores?action=STATUS&core={CORE}&wt=json")
    if resp.status_code == 200 and CORE in resp.json().get("status", {}):
        print(f"core {CORE!r} exists")
        return
    resp = request("GET", f"/admin/cores?action=CREATE&name={CORE}&configSet=_default&wt=json")
    if resp.status_code != 200:
        raise SystemExit(f"core creation failed: {resp.status_code} {resp.text[:200]}")
    print(f"created core {CORE!r}")


def add_schema() -> None:
    for payload in (FIELD_TYPE, FIELDS):
        resp = request("POST", f"/{CORE}/schema", json=payload)
        if resp.status_code not in (200, 400):  # 400 = already defined
            raise SystemExit(f"schema update failed: {resp.status_code} {resp.text[:300]}")
    print("schema ready (text_cjk, docid/slug/locale/title/content)")


def clear_docs() -> None:
    resp = request("POST", f"/{CORE}/update?commit=true", json={"delete": {"query": "*:*"}})
    resp.raise_for_status()
    print("cleared existing documents")


def index_docs(batch_size: int = 100) -> None:
    docs = [json.loads(line) for line in DOCS.read_text(encoding="utf-8").splitlines() if line]
    payload = [
        {
            "id": d["docid"],
            "docid": d["docid"],
            "slug": d["slug"],
            "locale": d["locale"],
            "title": d["title"],
            "content": d["content"],
        }
        for d in docs
    ]
    for start in range(0, len(payload), batch_size):
        batch = payload[start : start + batch_size]
        resp = request("POST", f"/{CORE}/update?commit=true", json=batch)
        if resp.status_code != 200:
            raise SystemExit(f"indexing failed at {start}: {resp.status_code} {resp.text[:300]}")
        print(f"  indexed {min(start + batch_size, len(payload))}/{len(payload)}")
    print(f"indexed {len(payload)} documents into {CORE!r}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true", help="delete all documents before indexing")
    args = parser.parse_args()
    if not DOCS.exists():
        sys.exit("missing corpus snapshot; run scripts/fetch_corpus.py first")
    ensure_core()
    add_schema()
    if args.reset:
        clear_docs()
    index_docs()


if __name__ == "__main__":
    main()
