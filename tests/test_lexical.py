import unittest

from ai_search_poc.adapters.lexical import LexicalBM25Adapter, tokenize

DOCS = [
    {"docid": "en-us/a", "title": "Vector search quickstart", "content": "Create an index and query vectors."},
    {"docid": "zh-tw/a", "title": "向量搜尋快速入門", "content": "建立索引並查詢向量。"},
    {"docid": "ja-jp/a", "title": "ベクター検索クイックスタート", "content": "インデックスを作成してベクターを検索します。"},
]


class LexicalTest(unittest.TestCase):
    def test_cjk_bigrams(self):
        self.assertEqual(tokenize("向量搜尋"), ["向量", "量搜", "搜尋"])
        self.assertEqual(tokenize("Vector search"), ["vector", "search"])

    def test_english_query_prefers_english_doc(self):
        adapter = LexicalBM25Adapter(DOCS)
        self.assertEqual(adapter.search("vector search", 3).docids[0], "en-us/a")

    def test_chinese_query_prefers_chinese_doc(self):
        adapter = LexicalBM25Adapter(DOCS)
        self.assertEqual(adapter.search("向量搜尋", 3).docids[0], "zh-tw/a")

    def test_no_match_returns_empty(self):
        adapter = LexicalBM25Adapter(DOCS)
        self.assertEqual(adapter.search("kubernetes", 3).docids, [])


if __name__ == "__main__":
    unittest.main()
