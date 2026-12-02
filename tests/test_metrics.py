import unittest

from ai_search_poc import metrics


class MetricsTest(unittest.TestCase):
    def _query(self, **kw):
        base = {"type": "title", "lang": "en-us", "query": "q"}
        base.update(kw)
        return base

    def test_rank_metrics_from_graded_qrels(self):
        rels = {"en-us/a": 2, "zh-tw/a": 1}
        row = metrics.score_query(
            "q1", self._query(), ["x", "zh-tw/a", "en-us/a"], rels, latency_ms=5.0
        )
        self.assertEqual(row["rank_relevant"], 2)      # rel>=1 at rank 2
        self.assertEqual(row["rank_same_locale"], 3)   # rel=2 at rank 3
        self.assertEqual(row["hit3"], 1)
        self.assertEqual(row["same_locale_hit3"], 1)
        self.assertAlmostEqual(row["mrr"], 0.5)

    def test_miss_and_zero_result(self):
        row = metrics.score_query("q", self._query(), [], {"en-us/a": 2}, 1.0)
        self.assertEqual(row["hit3"], 0)
        self.assertEqual(row["mrr"], 0.0)
        self.assertEqual(row["zero_result"], 1)

    def test_cross_locale_hit_not_same_locale(self):
        rels = {"en-us/a": 2, "ja-jp/a": 1}
        row = metrics.score_query("q", self._query(), ["ja-jp/a", "en-us/a"], rels, 1.0)
        self.assertEqual(row["hit3"], 1)
        self.assertEqual(row["same_locale_hit3"], 1)  # rel=2 also inside top 3
        row = metrics.score_query("q", self._query(), ["ja-jp/a"], rels, 1.0)
        self.assertEqual(row["hit3"], 1)
        self.assertEqual(row["same_locale_hit3"], 0)

    def test_p95_nearest_rank_equals_max_on_small_samples(self):
        self.assertEqual(metrics.p95([float(i) for i in range(1, 21)]), 19.0)
        self.assertEqual(metrics.p95([3.0]), 3.0)
        self.assertEqual(metrics.p95([]), 0.0)

    def test_aggregate_groups(self):
        rels = {"en-us/a": 2}
        rows = [
            metrics.score_query("q1", self._query(type="title"), ["en-us/a"], rels, 2.0),
            metrics.score_query("q2", self._query(type="natural_language"), [], rels, 4.0),
        ]
        summary = metrics.aggregate(rows, "engine", "all")
        overall = next(r for r in summary if r["scope"] == "overall")
        self.assertEqual(overall["n"], 2)
        self.assertAlmostEqual(overall["hit3"], 0.5)
        self.assertEqual(len([r for r in summary if r["scope"] == "type"]), 2)


if __name__ == "__main__":
    unittest.main()
