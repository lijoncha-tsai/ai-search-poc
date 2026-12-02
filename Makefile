PY ?= python3

.PHONY: data fetch queries qrels verify clean

data: qrels

fetch:
	$(PY) scripts/fetch_corpus.py

queries:
	$(PY) scripts/build_queries.py

qrels: queries
	$(PY) scripts/build_qrels.py

verify:
	$(PY) scripts/fetch_corpus.py --check

clean:
	rm -f data/corpus/docs.jsonl data/corpus/manifest.json data/queries/*.jsonl data/queries/splits.json data/qrels/qrels.tsv
