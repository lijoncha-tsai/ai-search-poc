# Trilingual Retrieval Benchmark: Sparse vs. Dense vs. Hybrid

A reproducible benchmark that compares lexical (BM25), dense vector, and hybrid +
semantic retrieval on the **same trilingual corpus** (English, Japanese, Traditional
Chinese), stratified by query type.

**Research questions**

- **RQ1** — How do Hit@K, MRR, and latency change across engines as a function of query
  type (title, keyword, natural language)?
- **RQ2** — How valid is human/auto-linked ground truth as a relevance standard
  (inter-annotator agreement)?
- **RQ3** — When retrieval feeds a RAG pipeline, how do source ranking and citation
  correctness affect verifiability and injection resistance?

## Corpus

Public **Microsoft Learn** documentation (CC BY 4.0), fetched once and pinned as a
snapshot. Each article exists in `en-us`, `ja-jp`, and `zh-tw` under the same slug, so
the corpus is natively aligned across languages and mirrors the locale-prefixed URLs of
real support portals. See [`data/README.md`](data/README.md) for the data card and
[`DATA_LICENSE.md`](DATA_LICENSE.md) for attribution.

## Layout

```
data/
  seeds/slugs.txt            canonical article slugs (locale-independent)
  seeds/nl_queries.jsonl     authored natural-language queries
  corpus/docs.jsonl          pinned snapshot (one row per locale page)
  corpus/manifest.json       provenance: URLs, hashes, fetch time, license
  queries/{titles,keywords,natural_language}.jsonl
  queries/splits.json        deterministic dev/test split (seed 42)
  qrels/qrels.tsv            TREC format, graded rel=2 same-locale / rel=1 cross-locale
scripts/
  fetch_corpus.py            fetch + hash + manifest (--check audits drift)
  build_queries.py           build the three query sets + split
  build_qrels.py             emit TREC qrels
  ingest_solr.py             create core + CJK schema, index snapshot
  ingest_azure.py            create index, embed (cached), upload
  evaluate.py                run engines, write per-query + summary CSVs
src/ai_search_poc/
  normalize.py               docid / URL conventions
  metrics.py                 Hit@K, MRR, same-locale hit, nearest-rank P95
  dataset.py                 load snapshot, queries, qrels, split
  adapters/                  lexical_bm25, solr_bm25, azure_vector, azure_hybrid_semantic
tests/                       unit tests (metrics, tokenizer, normalization)
results/                     run outputs (per-query + summary CSVs)
```

## Reproduce the dataset

```bash
python3 scripts/fetch_corpus.py          # snapshot corpus -> docs.jsonl + manifest.json
python3 scripts/build_queries.py         # build the three query sets + split
python3 scripts/build_qrels.py           # emit TREC qrels
python3 scripts/fetch_corpus.py --check  # audit drift against learn.microsoft.com (exit 1 on change)
```

(`make fetch|queries|qrels|verify` runs the same commands where `make` is available.)

`make qrels` depends only on the committed snapshot — **evaluation never re-fetches**.
`make verify` is an audit, not a build step; it exits non-zero if any page changed.

## Relevance convention

Queries target a locale-independent `slug`. Judgments are graded:

- `rel=2` — the page in the query's own language
- `rel=1` — the same page in another language

Binary Hit@K / MRR use `rel ≥ 1` (matching locale-prefix URL normalization); same-locale
hit rate uses `rel = 2`, which isolates cross-lingual retrieval.

## Run the benchmark

```bash
pip install -r requirements.txt

# no external service (in-process BM25 reference baseline)
PYTHONPATH=src python3 scripts/evaluate.py --engine lexical

# hosted engines (see .env.example)
docker compose up -d solr             # local Solr 9
python3 scripts/ingest_solr.py        # create core + CJK schema, index
python3 scripts/ingest_azure.py       # BILLING: creates index + embeddings
PYTHONPATH=src python3 scripts/evaluate.py --engine lexical solr azure_vector azure_hybrid --split test
```

Outputs: `results/<engine>_<split>.csv` (per query) and
`results/summary_<split>.csv` (overall / by type / by lang / by type+lang).

| Engine | Retrieval |
|---|---|
| `lexical` | in-process BM25, Latin words + CJK character bigrams, title weighted ×3 |
| `solr` | Solr 9 `edismax`, `qf=title^3 content`, `text_cjk` bigram field, Lucene-escaped |
| `azure_vector` | Azure AI Search, HNSW over 1536-d `text-embedding-3-small`, no lexical |
| `azure_hybrid` | BM25 + vector recall, Semantic Ranker (title prioritized) rerank |

Latency is measured client-side and includes query embedding for Azure engines.
`same_locale_hit3` counts only `rel=2` and isolates cross-lingual retrieval.
Reference numbers on this snapshot (204 queries, `k=10`): the lexical baseline
reaches Hit@3 = 0.936 overall — but 1.000 on title queries, where the query *is*
the title; that circularity is why NL queries are the meaningful comparison.

## Status

- [x] Dataset skeleton, fetcher, query sets, TREC qrels, data card
- [x] Engine adapters (BM25 baseline, Solr, Azure vector, Azure hybrid + semantic)
- [x] Evaluation harness (Hit@K, MRR, same-locale Hit@3, P95) + unit tests
- [ ] Annotation study for RQ2 (Cohen's κ for NL judgments)
- [ ] RAG citation / injection extension for RQ3

## License

Code: MIT (see [`LICENSE`](LICENSE)). Corpus snapshot: CC BY 4.0, © Microsoft
Corporation — see [`DATA_LICENSE.md`](DATA_LICENSE.md).
