"""Reciprocal Rank Fusion: joins rankings whose scores cannot be compared.

Cormack, Clarke and Büttcher, SIGIR 2009.
"""

from __future__ import annotations

from collections.abc import Hashable, Mapping, Sequence

K = 60  # from the paper. A larger value makes the first places matter less.


def fuse[T: Hashable](
    rankings: Mapping[str, Sequence[T]], weights: Mapping[str, float] | None = None, k: int = K
) -> list[tuple[T, float]]:
    """Best first. Equal scores keep the order in which they were first seen."""
    scores: dict[T, float] = {}
    for name, ranking in rankings.items():
        weight = (weights or {}).get(name, 1.0)
        for position, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + weight / (k + position)
    return sorted(scores.items(), key=lambda entry: -entry[1])
