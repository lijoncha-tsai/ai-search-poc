"""Docid and URL conventions shared by ingestion and evaluation.

A corpus document is identified by ``<locale>/<slug>`` (lowercase locale).
The locale-independent target of a query is its ``slug``; relevance grades in
``qrels.tsv`` encode the locale relationship:

    rel=2  document in the query's own locale
    rel=1  same slug in another locale (cross-lingual fallback)

This mirrors URL locale-prefix normalization (``/en-us/``, ``/ja-jp/``,
``/zh-tw/`` denote the same page) while still allowing same-locale and
cross-lingual hit rates to be reported separately.
"""

from urllib.parse import urlsplit

LOCALES = ("en-us", "ja-jp", "zh-tw")
BASE_URL = "https://learn.microsoft.com"


def normalize_url(url: str) -> str:
    """Lowercase scheme/host/path, strip locale prefix, query, fragment, trailing slash."""
    parts = urlsplit(url)
    host = parts.netloc.lower()
    path = parts.path.lower()
    for locale in LOCALES:
        if path.startswith(f"/{locale}/"):
            path = path[len(locale) + 1 :]
            break
    return f"https://{host}{path.rstrip('/')}"


def url_to_docid(url: str, locale: str) -> str:
    return f"{locale}/{normalize_url(url).split('https://learn.microsoft.com/', 1)[-1]}"


def docid_to_url(docid: str) -> str:
    locale, slug = docid.split("/", 1)
    return f"{BASE_URL}/{locale}/{slug}"


def slug_of(docid: str) -> str:
    return docid.split("/", 1)[1]
