"""Shared result and adapter contracts.

The evaluation harness depends on nothing but this interface: any retrieval
backend that returns a ranked list of ``docid`` values plus a latency can be
compared on the same queries and judgments.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class SearchResult:
    docids: list[str]
    latency_ms: float
    raw: dict = field(default_factory=dict)


class SearchAdapter(Protocol):
    name: str

    def search(self, query: str, top_k: int) -> SearchResult:
        ...
