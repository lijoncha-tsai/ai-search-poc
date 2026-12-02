#!/usr/bin/env python3
"""Run adapters over the query set and report ranking metrics.

    python3 scripts/evaluate.py --engine lexical
    python3 scripts/evaluate.py --engine lexical solr azure_vector azure_hybrid --split test

Writes per-query rows to results/<engine>_<split>.csv and grouped summaries
(overall / by type / by lang / by type+lang) to results/summary_<split>.csv.

Metrics are binary over graded judgments (rel>=1); same_locale_hit3 uses rel=2.
P95 latency is nearest-rank (equals the max on small samples).
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ai_search_poc import dataset, metrics  # noqa: E402

RESULTS = ROOT / "results"
ENGINES = ("lexical", "solr", "azure_vector", "azure_hybrid")


def build_engine(name: str, docs: list[dict]):
    if name == "lexical":
        from ai_search_poc.adapters.lexical import LexicalBM25Adapter

        return LexicalBM25Adapter(docs)
    if name == "solr":
        from ai_search_poc.adapters.solr import SolrAdapter

        return SolrAdapter()
    if name == "azure_vector":
        from ai_search_poc.adapters.azure_search import AzureVectorAdapter

        return AzureVectorAdapter()
    if name == "azure_hybrid":
        from ai_search_poc.adapters.azure_search import AzureHybridSemanticAdapter

        return AzureHybridSemanticAdapter()
    raise SystemExit(f"unknown engine {name!r}; choose from {', '.join(ENGINES)}")


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def print_markdown(summary: list[dict], scope: str) -> None:
    subset = [r for r in summary if r["scope"] == scope]
    if not subset:
        return
    if scope == "overall":
        print("\n| Engine | n | Hit@3 | Hit@10 | Same-locale Hit@3 | MRR | Zero | P95 ms |")
        print("|---|---|---|---|---|---|---|---|")
        for r in subset:
            print(
                f"| {r['engine']} | {r['n']} | {r['hit3']:.3f} | {r['hit10']:.3f} | "
                f"{r['same_locale_hit3']:.3f} | {r['mrr']:.3f} | {r['zero_rate']:.3f} | {r['p95_ms']:.1f} |"
            )
    else:
        key = "type" if scope == "type" else "lang"
        print(f"\n| Engine | {key} | n | Hit@3 | MRR |")
        print("|---|---|---|---|---|")
        for r in subset:
            print(f"| {r['engine']} | {r[key]} | {r['n']} | {r['hit3']:.3f} | {r['mrr']:.3f} |")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", nargs="+", default=["lexical"], choices=ENGINES)
    parser.add_argument("--split", default="all", choices=("all", "dev", "test"))
    parser.add_argument("--k", type=int, default=10)
    args = parser.parse_args()

    queries = dataset.load_queries()
    split = dataset.load_split(args.split)
    if split is not None:
        queries = [q for q in queries if q["qid"] in split]
    qrels = dataset.load_qrels()
    docs = dataset.load_docs()

    print(f"queries={len(queries)} split={args.split} k={args.k}")
    summary: list[dict] = []
    for name in args.engine:
        adapter = build_engine(name, docs)
        rows = []
        for q in queries:
            result = adapter.search(q["query"], args.k)
            rows.append(metrics.score_query(q["qid"], q, result.docids, qrels.get(q["qid"], {}), result.latency_ms))
        write_csv(RESULTS / f"{adapter.name}_{args.split}.csv", rows)
        summary.extend(metrics.aggregate(rows, adapter.name, args.split))
        print(f"ran {adapter.name} on {len(rows)} queries")

    write_csv(RESULTS / f"summary_{args.split}.csv", summary)
    print_markdown(summary, "overall")
    print_markdown(summary, "type")
    print_markdown(summary, "lang")
    print(f"\nwrote {len(summary)} summary rows -> results/summary_{args.split}.csv")


if __name__ == "__main__":
    main()
