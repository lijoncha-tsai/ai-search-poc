"""Ranking metrics over graded relevance.

Binary hit / MRR treat rel >= 1 as relevant, matching URL locale-prefix
normalization (the same page in another language still counts). Same-locale
hit uses rel >= 2, isolating cross-lingual retrieval.

P95 latency uses the nearest-rank method: the value at index ceil(0.95*n)-1 of
the sorted latencies. On small samples this equals the maximum, which must be
stated when reporting.
"""

from __future__ import annotations

import math
from collections import defaultdict


def first_relevant_rank(docids: list[str], rels: dict[str, int], min_rel: int = 1) -> int | None:
    for rank, docid in enumerate(docids, start=1):
        if rels.get(docid, 0) >= min_rel:
            return rank
    return None


def score_query(qid: str, q: dict, docids: list[str], rels: dict[str, int], latency_ms: float) -> dict:
    rank1 = first_relevant_rank(docids, rels, 1)
    rank2 = first_relevant_rank(docids, rels, 2)
    return {
        "qid": qid,
        "type": q["type"],
        "lang": q["lang"],
        "query": q["query"],
        "retrieved": "|".join(docids),
        "rank_relevant": rank1 or 0,
        "rank_same_locale": rank2 or 0,
        "hit3": int(rank1 is not None and rank1 <= 3),
        "hit10": int(rank1 is not None and rank1 <= 10),
        "same_locale_hit3": int(rank2 is not None and rank2 <= 3),
        "mrr": 1.0 / rank1 if rank1 else 0.0,
        "zero_result": int(not docids),
        "latency_ms": latency_ms,
    }


def p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = math.ceil(0.95 * len(ordered)) - 1
    return ordered[max(idx, 0)]


def aggregate(rows: list[dict], engine: str, split: str) -> list[dict]:
    """Overall, by-type, by-lang, and by-type+lang summaries."""
    groups: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for r in rows:
        groups[("overall", "", "")].append(r)
        groups[("type", r["type"], "")].append(r)
        groups[("lang", "", r["lang"])].append(r)
        groups[("type_lang", r["type"], r["lang"])].append(r)

    summary = []
    for (scope, qtype, lang) in sorted(groups):
        grp = groups[(scope, qtype, lang)]
        n = len(grp)
        summary.append(
            {
                "engine": engine,
                "split": split,
                "scope": scope,
                "type": qtype,
                "lang": lang,
                "n": n,
                "hit3": sum(r["hit3"] for r in grp) / n,
                "hit10": sum(r["hit10"] for r in grp) / n,
                "same_locale_hit3": sum(r["same_locale_hit3"] for r in grp) / n,
                "mrr": sum(r["mrr"] for r in grp) / n,
                "zero_rate": sum(r["zero_result"] for r in grp) / n,
                "p95_ms": p95([r["latency_ms"] for r in grp]),
            }
        )
    return summary
