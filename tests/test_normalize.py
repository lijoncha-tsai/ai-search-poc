import unittest

from ai_search_poc.normalize import docid_to_url, normalize_url, url_to_docid


class NormalizeTest(unittest.TestCase):
    def test_locale_prefix_and_case_are_normalized(self):
        self.assertEqual(
            normalize_url("https://Learn.Microsoft.com/ja-jp/azure/search/search-synonyms/"),
            "https://learn.microsoft.com/azure/search/search-synonyms",
        )

    def test_round_trip(self):
        url = "https://learn.microsoft.com/zh-tw/azure/search/search-synonyms"
        docid = url_to_docid(url, "zh-tw")
        self.assertEqual(docid, "zh-tw/azure/search/search-synonyms")
        self.assertEqual(
            docid_to_url(docid),
            "https://learn.microsoft.com/zh-tw/azure/search/search-synonyms",
        )


if __name__ == "__main__":
    unittest.main()
