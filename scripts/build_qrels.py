#!/usr/bin/env python3
"""Emit TREC-format qrels from the query sets and the corpus snapshot.

Format: ``qid 0 docid rel`` with graded relevance
  rel=2  page in the query's own locale
  rel=1  same slug in another locale (cross-lingual fallback)

Hit@K / MRR treated as binary use rel >= 1, matching URL locale-prefix
normalization (same page in another language still counts as the page).
Same-locale hit rate uses rel == 2 only.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "data" / "corpus" / "docs.jsonl"
QUERY_DIR = ROOT / "data" / "queries"
QRELS_OUT = ROOT / "data" / "qrels" / "qrels.tsv"
QUERY_FILES = ("titles.jsonl", "keywords.jsonl", "natural_language.jsonl")


def main() -> None:
    locales_by_slug: dict[str, set[str]] = {}
    for line in CORPUS.read_text(encoding="utf-8").splitlines():
        if line:
            rec = json.loads(line)
            locales_by_slug.setdefault(rec["slug"], set()).add(rec["locale"])

    lines, n_queries = [], 0
    for name in QUERY_FILES:
        path = QUERY_DIR / name
        if not path.exists():
            raise SystemExit(f"missing {path}; run scripts/build_queries.py first")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            q = json.loads(line)
            n_queries += 1
            for locale in sorted(locales_by_slug[q["slug"]]):
                rel = 2 if locale == q["lang"] else 1
                lines.append(f"{q['qid']} 0 {locale}/{q['slug']} {rel}")

    QRELS_OUT.parent.mkdir(parents=True, exist_ok=True)
    QRELS_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(lines)} judgments for {n_queries} queries -> {QRELS_OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
