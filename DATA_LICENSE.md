# Data license and attribution

## Corpus snapshot (`data/corpus/`)

The files `data/corpus/docs.jsonl` and `data/corpus/manifest.json` contain text
extracted from **Microsoft Learn** documentation pages
(<https://learn.microsoft.com>), retrieved on the date recorded in
`manifest.json` (`fetched_at`).

- Source content is licensed under **Creative Commons Attribution 4.0
  International (CC BY 4.0)**: <https://creativecommons.org/licenses/by/4.0/>
- © Microsoft Corporation. Microsoft Learn documentation is published under
  CC BY 4.0; see <https://learn.microsoft.com/legal/termsofuse> and the source
  repository <https://github.com/MicrosoftDocs/azure-docs> (CC-BY-4.0).
- Modifications: pages were converted from HTML to plain text, navigation and
  boilerplate were removed, and body text was truncated to 4,000 characters.
  Titles, headings, and metadata were retained.
- This is an academic research snapshot. It is not affiliated with or endorsed
  by Microsoft.

**Attribution notice to reproduce wherever the dataset is redistributed:**

> Corpus derived from Microsoft Learn documentation, © Microsoft Corporation,
> licensed under CC BY 4.0. Retrieved from https://learn.microsoft.com on
> <fetched_at from manifest.json>. Text extracted and truncated for research.

## Authored queries (`data/seeds/nl_queries.jsonl`, `data/queries/`)

The authored natural-language queries, query sets, splits, and relevance
judgments are released under **CC BY 4.0** by the dataset authors.

## Code (`scripts/`, `src/`)

MIT — see `LICENSE`.
