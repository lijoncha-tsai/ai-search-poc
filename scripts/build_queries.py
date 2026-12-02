#!/usr/bin/env python3
"""Build the three query sets from the corpus snapshot.

Outputs (data/queries/):
  titles.jsonl            one query per (locale page, its <h1> title)
  keywords.jsonl          sub-topic queries from page <h2>/<h3> headings
  natural_language.jsonl  authored questions from data/seeds/nl_queries.jsonl
  splits.json             deterministic 70/30 dev/test split of qids (seed 42)

Every query carries ``slug`` (locale-independent target). Relevance is graded
in qrels.tsv: rel=2 for the query's own locale, rel=1 for the same slug in
another locale. See data/README.md for the rationale.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "data" / "corpus" / "docs.jsonl"
NL_SEEDS = ROOT / "data" / "seeds" / "nl_queries.jsonl"
OUT_DIR = ROOT / "data" / "queries"
SPLIT_SEED = 42
DEV_RATIO = 0.7


def load_corpus() -> list[dict]:
    if not CORPUS.exists():
        raise SystemExit(f"missing corpus snapshot: {CORPUS}; run scripts/fetch_corpus.py first")
    return [json.loads(line) for line in CORPUS.read_text(encoding="utf-8").splitlines() if line]


def qid_slug(slug: str) -> str:
    return slug.replace("/", ".")


def build_titles(docs: list[dict]) -> list[dict]:
    return [
        {
            "qid": f"t.{d['locale']}.{qid_slug(d['slug'])}",
            "type": "title",
            "lang": d["locale"],
            "query": d["title"],
            "slug": d["slug"],
            "source": "page_title",
        }
        for d in docs
    ]


def build_keywords(docs: list[dict]) -> list[dict]:
    queries = []
    for d in docs:
        for idx, heading in enumerate(d["headings"], 1):
            queries.append(
                {
                    "qid": f"k.{d['locale']}.{qid_slug(d['slug'])}.{idx}",
                    "type": "keyword",
                    "lang": d["locale"],
                    "query": heading,
                    "slug": d["slug"],
                    "source": "page_heading",
                }
            )
    return queries


def build_nl(docs: list[dict]) -> list[dict]:
    known = {d["slug"] for d in docs}
    queries = []
    for line in NL_SEEDS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        q = json.loads(line)
        if q["slug"] not in known:
            raise SystemExit(f"NL seed {q['qid']} targets unknown slug {q['slug']}")
        queries.append(q)
    return queries


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def make_split(rows: list[dict]) -> dict:
    rng = random.Random(SPLIT_SEED)
    dev, test = [], []
    for kind in sorted({(r["type"], r["lang"]) for r in rows}):
        qids = sorted(r["qid"] for r in rows if (r["type"], r["lang"]) == kind)
        rng.shuffle(qids)
        cut = max(1, round(len(qids) * DEV_RATIO)) if len(qids) > 1 else 1
        dev.extend(qids[:cut])
        test.extend(qids[cut:])
    return {"seed": SPLIT_SEED, "unit": "qid", "dev": sorted(dev), "test": sorted(test)}


def main() -> None:
    docs = load_corpus()
    titles = build_titles(docs)
    keywords = build_keywords(docs)
    nl = build_nl(docs)

    all_qids = [q["qid"] for q in titles + keywords + nl]
    dupes = [q for q, n in Counter(all_qids).items() if n > 1]
    if dupes:
        raise SystemExit(f"duplicate qids: {dupes[:5]}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_jsonl(OUT_DIR / "titles.jsonl", titles)
    write_jsonl(OUT_DIR / "keywords.jsonl", keywords)
    write_jsonl(OUT_DIR / "natural_language.jsonl", nl)
    (OUT_DIR / "splits.json").write_text(
        json.dumps(make_split(titles + keywords + nl), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    for name, rows in (("titles", titles), ("keywords", keywords), ("natural_language", nl)):
        by_lang = Counter(r["lang"] for r in rows)
        print(f"{name:17s} total={len(rows):3d}  " + "  ".join(f"{k}={v}" for k, v in sorted(by_lang.items())))


if __name__ == "__main__":
    main()
