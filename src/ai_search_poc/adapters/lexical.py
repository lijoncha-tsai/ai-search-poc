"""Reference lexical baseline: in-process BM25 with CJK character bigrams.

This adapter exists so the harness can run end-to-end with no external service
and so every hosted engine has a literal-matching reference point. It is a
simplified BM25 (k1=1.2, b=0.75) over title (weighted x3) + content, with one
tokenizer shared by indexing and querying:

* Latin/digit runs -> one token each
* CJK (Han, Hiragana, Katakana) runs -> character bigrams (single char kept as-is)

The bigram choice mirrors the Solr ``text_cjk`` field and avoids dictionary
dependence across English, Japanese, and Traditional Chinese.
"""

from __future__ import annotations

import math
import re
import time
from collections import Counter

from ..types import SearchResult

TOKEN_RE = re.compile(r"[a-z0-9]+|[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]+")
CJK_RE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
K1 = 1.2
B = 0.75
TITLE_WEIGHT = 3


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for match in TOKEN_RE.finditer(text.lower()):
        run = match.group()
        if CJK_RE.match(run):
            tokens.extend(run if len(run) == 1 else (run[i : i + 2] for i in range(len(run) - 1)))
        else:
            tokens.append(run)
    return tokens


class LexicalBM25Adapter:
    name = "lexical_bm25"

    def __init__(self, docs: list[dict]):
        self.docids: list[str] = []
        self.term_freqs: list[Counter] = []
        self.doc_len: list[int] = []
        self.df: Counter = Counter()
        for doc in docs:
            tokens = tokenize(doc["title"]) * TITLE_WEIGHT + tokenize(doc["content"])
            tf = Counter(tokens)
            self.docids.append(doc["docid"])
            self.term_freqs.append(tf)
            self.doc_len.append(len(tokens))
            self.df.update(tf.keys())
        self.n_docs = len(self.docids)
        self.avgdl = (sum(self.doc_len) / self.n_docs) if self.n_docs else 0.0

    def _idf(self, term: str) -> float:
        df = self.df.get(term, 0)
        return math.log(1 + (self.n_docs - df + 0.5) / (df + 0.5))

    def search(self, query: str, top_k: int) -> SearchResult:
        started = time.perf_counter()
        q_terms = tokenize(query)
        scores: list[tuple[float, str]] = []
        for i, tf in enumerate(self.term_freqs):
            score = 0.0
            norm = K1 * (1 - B + B * self.doc_len[i] / self.avgdl) if self.avgdl else K1
            for term in q_terms:
                freq = tf.get(term)
                if freq:
                    score += self._idf(term) * freq * (K1 + 1) / (freq + norm)
            if score > 0:
                scores.append((score, self.docids[i]))
        scores.sort(key=lambda pair: (-pair[0], pair[1]))
        docids = [docid for _, docid in scores[:top_k]]
        return SearchResult(docids=docids, latency_ms=(time.perf_counter() - started) * 1000)
