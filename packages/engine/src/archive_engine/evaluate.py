"""Measures of a search, from the places that a person marked as the right ones.

A passage is relevant when it contains enough of an expected quotation. This depends on the text and
not on how it was split, so two ways of splitting can be compared.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

ENOUGH = 0.5  # of the quotation


@dataclass(frozen=True, slots=True)
class Span:
    document: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Scores:
    precision: float  # share of the results that are relevant
    recall: float  # share of the expected quotations that were found
    reciprocal_rank: float  # 1 when the first result is relevant, 1/2 for the second
    ndcg: float  # 1 when relevant results come before every other


def found_by(passage: Span, expected: Span) -> bool:
    if passage.document != expected.document:
        return False
    shared = min(passage.end, expected.end) - max(passage.start, expected.start)
    return shared >= ENOUGH * (expected.end - expected.start)


def score(passages: Sequence[Span], expected: Sequence[Span], k: int) -> Scores:
    """`passages` in the order of the search. `expected` must not be empty."""
    if not expected:
        raise ValueError("nothing is expected, so there is nothing to measure")
    top = passages[:k]
    seen: set[int] = set()
    relevant, gains = 0, []
    for passage in top:
        matches = {i for i, span in enumerate(expected) if found_by(passage, span)}
        relevant += bool(matches)
        # A second passage with the same quotation is relevant, but it brings nothing new.
        gains.append(len(matches - seen))
        seen |= matches
    first = next(
        (i for i, p in enumerate(top, start=1) if any(found_by(p, e) for e in expected)), None
    )
    ideal = _discounted([1] * min(len(expected), k))
    return Scores(
        precision=relevant / len(top) if top else 0.0,
        recall=len(seen) / len(expected),
        reciprocal_rank=1 / first if first else 0.0,
        ndcg=min(1.0, _discounted(gains) / ideal),
    )


def _discounted(gains: Sequence[int]) -> float:
    return sum(gain / math.log2(position + 1) for position, gain in enumerate(gains, start=1))


def mean(values: Sequence[float | None]) -> float | None:
    """None when there is nothing to average, which is not the same as zero."""
    known = [value for value in values if value is not None]
    return sum(known) / len(known) if known else None
