"""Groups passages by meaning, and names each group with the words that set it apart."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(slots=True)
class Topic:
    members: list[int]  # positions in the input, the most typical first
    words: list[str]


def find_topics(
    vectors: np.ndarray, words: Sequence[Sequence[str]], most: int = 12, smallest: int = 3
) -> list[Topic]:
    """`vectors` have length 1. `words` are the meaningful words of each passage."""
    count = len(vectors)
    if count < 2 * smallest:
        return []
    groups = min(most, max(2, round(math.sqrt(count / 2))))
    labels = _cluster(vectors, groups)
    found = []
    for label in range(groups):
        members = np.flatnonzero(labels == label)
        if len(members) >= smallest:
            centre = vectors[members].mean(axis=0)
            order = np.argsort(-(vectors[members] @ centre), kind="stable")
            found.append([int(i) for i in members[order]])
    names = _names(found, words)
    topics = [Topic(members, name) for members, name in zip(found, names, strict=True) if name]
    return sorted(topics, key=lambda topic: -len(topic.members))


def _cluster(vectors: np.ndarray, groups: int, rounds: int = 40) -> np.ndarray:
    """k-means on the sphere. Each new centre starts far from the others, without chance."""
    centre = vectors.mean(axis=0)
    centres = [vectors[int(np.argmin(vectors @ centre))]]
    nearest = vectors @ centres[0]
    for _ in range(groups - 1):
        centres.append(vectors[int(np.argmin(nearest))])
        nearest = np.maximum(nearest, vectors @ centres[-1])
    current = np.stack(centres)
    labels = np.full(len(vectors), -1)
    for _ in range(rounds):
        chosen = np.argmax(vectors @ current.T, axis=1)
        if np.array_equal(chosen, labels):
            break
        labels = chosen
        for label in range(groups):
            members = vectors[labels == label]
            if len(members):
                middle = members.sum(axis=0)
                current[label] = middle / (np.linalg.norm(middle) or 1)
    return labels


def _names(groups: Sequence[Sequence[int]], words: Sequence[Sequence[str]]) -> list[list[str]]:
    """Words of many passages of one group and of few passages of the others."""
    counts = [Counter(w for i in members for w in set(words[i])) for members in groups]
    everywhere: Counter[str] = Counter()
    for count in counts:
        everywhere.update(count)
    total = sum(len(members) for members in groups)
    names = []
    for members, count in zip(groups, counts, strict=True):
        scores = {
            word: (n / len(members)) * math.log(1 + total / everywhere[word])
            for word, n in count.items()
            if n >= 2
        }
        names.append(sorted(scores, key=lambda word: (-scores[word], word))[:5])
    return names
