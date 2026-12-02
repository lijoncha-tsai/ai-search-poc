"""Load the pinned snapshot, query sets, judgments, and split.

All loaders read committed files only; nothing here touches the network.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CORPUS = DATA / "corpus" / "docs.jsonl"
QUERY_DIR = DATA / "queries"
QRELS = DATA / "qrels" / "qrels.tsv"
SPLITS = QUERY_DIR / "splits.json"

QUERY_FILES = {
    "title": "titles.jsonl",
    "keyword": "keywords.jsonl",
    "natural_language": "natural_language.jsonl",
}


def _read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def load_docs() -> list[dict]:
    if not CORPUS.exists():
        raise SystemExit(f"missing snapshot {CORPUS}; run scripts/fetch_corpus.py")
    return _read_jsonl(CORPUS)


def load_queries(types: list[str] | None = None) -> list[dict]:
    types = types or list(QUERY_FILES)
    queries = []
    for qtype in types:
        queries.extend(_read_jsonl(QUERY_DIR / QUERY_FILES[qtype]))
    return queries


def load_qrels() -> dict[str, dict[str, int]]:
    """qid -> {docid: rel} with graded relevance (2 same locale, 1 cross locale)."""
    qrels: dict[str, dict[str, int]] = {}
    for line in QRELS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        qid, _, docid, rel = line.split()
        qrels.setdefault(qid, {})[docid] = int(rel)
    return qrels


def load_split(name: str = "all") -> set[str] | None:
    if name == "all":
        return None
    splits = json.loads(SPLITS.read_text(encoding="utf-8"))
    if name not in splits:
        raise SystemExit(f"unknown split {name!r}; expected all|dev|test")
    return set(splits[name])
