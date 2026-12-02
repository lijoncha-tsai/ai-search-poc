#!/usr/bin/env python3
"""Fetch and snapshot localized Microsoft Learn pages into data/corpus/.

Reproducibility contract
------------------------
* Slugs come from data/seeds/slugs.txt (locale-independent paths).
* Every slug is fetched once per locale (en-us, ja-jp, zh-tw).
* The rendered page text is extracted, truncated to MAX_CONTENT chars, and
  stored together with SHA-256 hashes of the raw HTML and the extracted
  content. manifest.json pins the snapshot (fetched_at, counts, hashes).
* Evaluation must read the snapshot, never re-fetch. Run with --check to audit
  drift against learn.microsoft.com (exits 1 if any content hash changed).

Microsoft Learn content is licensed CC BY 4.0. See DATA_LICENSE.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
SEEDS = ROOT / "data" / "seeds" / "slugs.txt"
OUT_DIR = ROOT / "data" / "corpus"
DOCS_OUT = OUT_DIR / "docs.jsonl"
MANIFEST_OUT = OUT_DIR / "manifest.json"

BASE_URL = "https://learn.microsoft.com"
LOCALES = ("en-us", "ja-jp", "zh-tw")
MAX_CONTENT = 4000
MAX_HEADINGS = 6
POLITE_DELAY_S = 0.7
HEADERS = {
    "User-Agent": "ai-search-poc-benchmark/0.1 (academic reproduction; contact via repo)"
}

# Boilerplate headings that carry no topical signal in any of the locales.
STOP_HEADINGS = {
    "prerequisites", "next steps", "see also", "in this article",
    "必要條件", "後續步驟", "另請參閱", "本文內容", "下一步",
    "前提条件", "次のステップ", "関連項目", "関連情報", "この記事の内容",
}
STRIP_SELECTORS = (
    "script", "style", "nav", "header", "footer", "aside", "noscript", "form",
    "button", "svg",
    # Tabbed SDK samples are language-agnostic code, ~40% of raw text. Drop
    # block code but keep inline <code> (API names carry topical signal).
    "pre",
    # Learn layout chrome inside <main>
    "#ms--content-header", "#action-panel", "#article-header", "#article-metadata",
    "#user-feedback", "#ms--ai-summary-cta", "#ms--ai-summary-header",
    "#ms--inline-notifications", "#site-user-feedback-footer",
    "#ms--additional-resources-mobile", "#article-metadata-footer",
    ".notification", ".visually-hidden", ".page-metadata", ".metadata", ".feedback",
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_slugs() -> list[str]:
    slugs = []
    for line in SEEDS.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            slugs.append(line)
    return slugs


def fetch(url: str, session: requests.Session) -> requests.Response:
    for attempt in range(3):
        resp = session.get(url, headers=HEADERS, timeout=30)
        if resp.status_code in (429, 500, 502, 503, 504):
            wait = 2**attempt
            print(f"  HTTP {resp.status_code}, retrying in {wait}s", file=sys.stderr)
            time.sleep(wait)
            continue
        return resp
    return resp


def meta(soup: BeautifulSoup, name: str) -> str:
    tag = soup.find("meta", attrs={"name": name})
    return (tag.get("content") or "").strip() if tag else ""


def extract(resp: requests.Response, slug: str, locale: str) -> dict:
    html = resp.content
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main") or soup.find("article") or soup.body
    for selector in STRIP_SELECTORS:
        for el in main.select(selector):
            el.decompose()

    h1 = soup.find("h1")
    title = (
        h1.get_text(strip=True) if h1
        else meta(soup, "og:title") or slug.rsplit("/", 1)[-1]
    )

    headings = []
    for h in main.find_all(["h2", "h3"]):
        text = " ".join(h.get_text(" ", strip=True).split())
        if 3 <= len(text) <= 60 and text.lower() not in STOP_HEADINGS and text not in headings:
            headings.append(text)
        if len(headings) >= MAX_HEADINGS:
            break

    full_text = "\n".join(
        line for line in (t.strip() for t in main.get_text("\n").splitlines()) if line
    )
    content = full_text[:MAX_CONTENT]
    canonical = soup.find("link", rel="canonical")

    return {
        "docid": f"{locale}/{slug}",
        "slug": slug,
        "locale": locale,
        "url": (canonical.get("href") if canonical else f"{BASE_URL}/{locale}/{slug}"),
        "title": title,
        "description": meta(soup, "description"),
        "headings": headings,
        "ms_topic": meta(soup, "ms.topic"),
        "updated_at": meta(soup, "updated_at"),
        "content": content,
        "content_truncated": len(full_text) > MAX_CONTENT,
        "chars_full": len(full_text),
        "http_status": resp.status_code,
        "sha256_html": sha256(html),
        "sha256_content": sha256(content.encode("utf-8")),
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "license": "CC-BY-4.0",
    }


def run_fetch(slugs: list[str]) -> None:
    session = requests.Session()
    records, missing = [], []
    for i, slug in enumerate(slugs, 1):
        for locale in LOCALES:
            url = f"{BASE_URL}/{locale}/{slug}"
            print(f"[{i}/{len(slugs)}] {locale:5s} {slug}")
            resp = fetch(url, session)
            if resp.status_code != 200:
                missing.append({"slug": slug, "locale": locale, "http_status": resp.status_code})
            else:
                records.append(extract(resp, slug, locale))
            time.sleep(POLITE_DELAY_S)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with DOCS_OUT.open("w", encoding="utf-8") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    docs_hash = sha256(DOCS_OUT.read_bytes())
    complete = sorted({r["slug"] for r in records if sum(x["slug"] == r["slug"] for x in records) == len(LOCALES)})
    manifest = {
        "dataset": "learn-docs-trilingual",
        "version": "v1",
        "snapshot_id": docs_hash[:16],
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": BASE_URL,
        "source_license": "CC-BY-4.0",
        "locales": list(LOCALES),
        "slugs": slugs,
        "trilingual_slugs": complete,
        "documents": len(records),
        "max_content_chars": MAX_CONTENT,
        "missing": missing,
        "docs_sha256": docs_hash,
        "records": [
            {
                "docid": r["docid"],
                "url": r["url"],
                "sha256_html": r["sha256_html"],
                "sha256_content": r["sha256_content"],
                "content_truncated": r["content_truncated"],
            }
            for r in records
        ],
    }
    MANIFEST_OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"\nwrote {len(records)} docs -> {DOCS_OUT.relative_to(ROOT)}")
    print(f"snapshot_id={manifest['snapshot_id']}  trilingual_slugs={len(complete)}/{len(slugs)}")
    if missing:
        print(f"missing {len(missing)} locale variants (see manifest.json)")


def run_check() -> int:
    if not DOCS_OUT.exists():
        print("no snapshot to check; run fetch first", file=sys.stderr)
        return 2
    old = {json.loads(line)["docid"]: json.loads(line) for line in DOCS_OUT.read_text(encoding="utf-8").splitlines() if line}
    session = requests.Session()
    changed, unchanged, failed = [], 0, []
    for docid, rec in old.items():
        resp = fetch(rec["url"], session)
        if resp.status_code != 200:
            failed.append(docid)
        else:
            new = extract(resp, rec["slug"], rec["locale"])
            if new["sha256_content"] == rec["sha256_content"]:
                unchanged += 1
            else:
                changed.append(docid)
        time.sleep(POLITE_DELAY_S)

    print(f"unchanged={unchanged} changed={len(changed)} failed={len(failed)}")
    for docid in changed:
        print(f"  DRIFT {docid}")
    for docid in failed:
        print(f"  FAIL  {docid}")
    return 1 if (changed or failed) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="audit drift against the live site instead of writing")
    args = parser.parse_args()
    if args.check:
        return run_check()
    run_fetch(read_slugs())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
